import { expect, test, type Page } from '@playwright/test';

// Minimal mocked API so the UI can be exercised without backend or SDR.
const cwStarts: Record<string, unknown>[] = [];
const skimmerStarts: Record<string, unknown>[] = [];
async function mockApi(page: Page) {
  const json = (body: unknown, status = 200) => ({
    status,
    contentType: 'application/json',
    body: JSON.stringify(body),
  });
  await page.route('**/api/**', async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname.replace(/^\/api/, '');
    if (path === '/events')
      return route.fulfill({ status: 200, contentType: 'text/event-stream', body: 'retry: 3000\n\n' });
    if (path === '/sdr/status')
      return route.fulfill(json({ busy: false, holder: null, active_sessions: [] }));
    if (path === '/sdr/detect')
      return route.fulfill(
        json({
          detected: true,
          type: 'rtlsdr',
          frequency_range: { min_hz: 24e6, max_hz: 1766e6, min_mhz: 24, max_mhz: 1766 },
        }),
      );
    if (path === '/dashboard/stats')
      return route.fulfill(
        json({
          hours: 24,
          counts: { captures: 3, aprs: 7, pocsag: 0, adsb: 0, ais: 0, alerts: 1 },
          timeline: [],
          latest: {
            aprs: [{ source_callsign: '<img src=x onerror=alert(1)>', message_text: 'hi' }],
            pocsag: [],
            captures: [],
          },
        }),
      );
    if (path === '/alerts/recent') return route.fulfill(json({ alerts: [] }));
    if (path === '/bookmarks')
      return route.fulfill(
        json({
          bookmarks: [],
          defaults: [{ name: 'APRS Europe', frequency: 144800000, modulation: 'FM', mode: 'aprs' }],
        }),
      );
    if (path === '/aprs/search') return route.fulfill(json({ results: [], count: 0 }));
    if (path === '/aprs/map') return route.fulfill(json({ type: 'FeatureCollection', features: [] }));
    if (path === '/stream-decode')
      return route.fulfill(json({ error: 'SDR device is busy — in use by capture' }, 409));
    if (path === '/stats') return route.fulfill(json({ statistics: {} }));
    if (path === '/rbn/status')
      return route.fulfill(
        json({ enabled: true, configured: true, connected: true, host: 'x', spots_per_minute: 12 }),
      );
    if (path === '/rbn/spots')
      return route.fulfill(
        json({
          spots: [
            {
              callsign: 'OH6BG',
              frequency: 14025500,
              khz: 14025.5,
              band: '20m',
              mode: 'CW',
              snr_db: 22,
              wpm: 27,
              type: 'CQ',
              skimmers: ['DK9IP'],
              skimmer_count: 3,
              best_skimmer: 'DK9IP',
              first_seen: 0,
              last_seen: 0,
              age_seconds: 42,
            },
          ],
        }),
      );
    if (path === '/cw/transmissions') return route.fulfill(json({ transmissions: [] }));
    if (path === '/contest/contests')
      return route.fulfill(
        json({
          active: 'cq-ww-cw',
          contests: [
            {
              id: 'cq-ww-cw',
              name: 'CQ WW DX CW',
              modes: ['CW', 'SSB'],
              bands: ['40m', '20m'],
              dupe: 'band',
              multipliers: [{ type: 'cq_zone', per: 'band' }],
              highlight: [],
              url: '',
              notes: '',
              assistance: 'A local skimmer counts as assistance.',
            },
          ],
        }),
      );
    if (path === '/contest/status')
      return route.fulfill(
        json({
          contest: {
            id: 'cq-ww-cw',
            name: 'CQ WW DX CW',
            modes: ['CW'],
            bands: [],
            dupe: 'band',
            multipliers: [],
            highlight: [],
            url: '',
            notes: '',
            assistance: '',
          },
          refdata: { entities: 346, scp_calls: 40000, most_wanted: 340, files: {} },
          worked: { qsos: 2, by_band: { '20m': 2 }, sources: ['import'] },
          n1mm: { enabled: false, listening: false, port: 12060, radios: [] },
          cluster: {
            enabled: true,
            listening: true,
            port: 7300,
            clients: [{ call: 'HB9XX', address: '192.168.1.5' }],
          },
        }),
      );
    if (path === '/skimmer/spots')
      return route.fulfill(
        json({
          spots: [
            {
              callsign: 'P5ABC',
              frequency: 14012300,
              khz: 14012.3,
              band: '20m',
              mode: 'CW',
              snr_db: 21,
              wpm: 28,
              type: 'CQ',
              skimmers: ['HB9XYZ-#'],
              skimmer_count: 1,
              first_seen: 0,
              last_seen: 0,
              age_seconds: 12,
              source: 'skimmer',
              country: 'DPR of Korea',
              continent: 'AS',
              cq_zone: 25,
              itu_zone: 44,
              wpx: 'P5',
              in_scp: true,
              portable: false,
              swiss: false,
              dupe: false,
              new_mults: [{ type: 'cq_zone', value: '25', label: 'CQ zone 25' }],
              rank: 1,
              rare: true,
              priority: 'high',
              in_contest: true,
            },
          ],
        }),
      );
    if (path === '/skimmer/start') {
      skimmerStarts.push(route.request().postDataJSON());
      return route.fulfill(json({ error: 'SDR device is busy — in use by cw' }, 409));
    }
    if (path === '/cw/start') {
      cwStarts.push(route.request().postDataJSON());
      return route.fulfill(json({ error: 'SDR device is busy — in use by capture' }, 409));
    }
    if (path === '/spectrum')
      return route.fulfill(json({ error: 'SDR device is busy — in use by vox' }, 409));
    return route.fulfill(json({}));
  });
  await page.route('https://tile.openstreetmap.org/**', (route) => route.fulfill({ status: 204 }));
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('radiomoni.apiKey', 'test-key'));
  await mockApi(page);
});

test('dashboard renders and escapes radio data', async ({ page }) => {
  let dialog = false;
  page.on('dialog', () => (dialog = true));
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible();
  await expect(page.getByText('<img src=x onerror=alert(1)>')).toBeVisible();
  expect(dialog).toBe(false);
  await expect(page.getByText('RTLSDR frei')).toBeVisible();
});

test('navigation and APRS start shows server error', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'APRS', exact: true }).click();
  await expect(page).toHaveURL(/#\/aprs/);
  await page.getByRole('button', { name: /APRS Europe/ }).click();
  await expect(page.getByLabel('Frequenz (MHz)')).toHaveValue('144.8');
  await page.getByRole('button', { name: 'Streaming starten' }).click();
  await expect(page.getByText('SDR device is busy')).toBeVisible();
});

test('settings dialog stores the API key', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Einstellungen' }).click();
  await page.getByLabel('API-Key').fill('new-key');
  await page.getByRole('button', { name: 'Speichern & testen' }).click();
  expect(await page.evaluate(() => localStorage.getItem('radiomoni.apiKey'))).toBe('new-key');
});

test('switches the interface to English and remembers it', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Sprache wechseln' }).click();
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible();
  await expect(page.getByText('RTLSDR free')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Recordings' })).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('lang', 'en');

  await page.reload();
  await page.getByRole('link', { name: 'Voice' }).click();
  await expect(page.getByRole('button', { name: 'Start recording' })).toBeVisible();
  await expect(page.getByLabel('Frequency (MHz)')).toBeVisible();
});

test('uses English for an English browser', async ({ browser }) => {
  const context = await browser.newContext({ locale: 'en-US' });
  const page = await context.newPage();
  await page.addInitScript(() => localStorage.setItem('radiomoni.apiKey', 'test-key'));
  await mockApi(page);
  await page.goto('/');
  await expect(page.getByRole('button', { name: 'Settings' })).toBeVisible();
  await context.close();
});

test('spectrum page: band shortcut and start error', async ({ page }) => {
  await page.goto('/#/spectrum');
  await expect(page.getByRole('heading', { name: 'Spektrum' })).toBeVisible();
  await page.getByRole('button', { name: '2 m', exact: true }).click();
  await expect(page.getByLabel('Mittenfrequenz (MHz)')).toHaveValue('145');
  await page.getByRole('button', { name: 'Wasserfall starten' }).click();
  await expect(page.getByText('SDR device is busy')).toBeVisible();
});

test('CW page: a click on an RBN spot starts the decoder on its frequency', async ({ page }) => {
  cwStarts.length = 0;
  await page.goto('/#/cw');
  await expect(page.getByRole('heading', { name: 'CW', exact: true })).toBeVisible();
  await expect(page.getByText('OH6BG')).toBeVisible();
  await page.getByText('OH6BG').click();
  await expect(page.getByText('SDR device is busy')).toBeVisible();
  expect(cwStarts.at(-1)?.frequency).toBe(14025500);
  await expect(page.getByLabel('Frequenz (MHz)')).toHaveValue('14.0255');
});

test('contest page: classified spots and skimmer start', async ({ page }) => {
  skimmerStarts.length = 0;
  await page.goto('/#/contest');
  await expect(page.getByRole('heading', { name: 'Contest-Skimmer' })).toBeVisible();
  await expect(page.getByText('P5ABC')).toBeVisible();
  await expect(page.getByText('MULT', { exact: true })).toBeVisible();
  await expect(page.getByText('RARE #1')).toBeVisible();
  await expect(page.getByText('A local skimmer counts as assistance.')).toBeVisible();
  await expect(page.getByText('HB9XX (192.168.1.5)')).toBeVisible();
  await page.getByRole('button', { name: '40 m', exact: true }).click();
  await page.getByRole('button', { name: 'Skimmer starten' }).click();
  await expect(page.getByText('SDR device is busy')).toBeVisible();
  expect(skimmerStarts.at(-1)).toMatchObject({
    band: '40m',
    mode: 'CW',
    contest: 'cq-ww-cw',
    max_decoders: 24,
  });
});

test('contest page: SSB start sends mode and language', async ({ page }) => {
  skimmerStarts.length = 0;
  await page.goto('/#/contest');
  await page.getByRole('button', { name: 'SSB', exact: true }).click();
  await expect(page.getByText('SSB ist experimentell')).toBeVisible();
  await page.getByLabel('Sprache (Whisper)').selectOption('de');
  await page.getByRole('button', { name: 'Skimmer starten' }).click();
  await expect(page.getByText('SDR device is busy')).toBeVisible();
  expect(skimmerStarts.at(-1)).toMatchObject({ mode: 'SSB', language: 'de', band: '20m', max_decoders: 16 });
});

test('two SDRs: the CW start runs on the chosen device', async ({ page }) => {
  cwStarts.length = 0;
  const device = (id: string, label: string, busy = false) => ({
    id,
    type: id.split(':')[0],
    label,
    busy,
    preemptible: false,
    holder: busy ? { owner: 'stream:x', kind: 'aprs', since: '', details: {} } : null,
    sessions: [],
  });
  await page.route('**/api/sdr/status', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        busy: true,
        preemptible: false,
        holder: { owner: 'stream:x', kind: 'aprs', since: '', details: {} },
        active_sessions: [],
        default_device: 'hackrf:abc',
        devices: [device('hackrf:abc', 'HackRF One', true), device('rtlsdr:0', 'RTL-SDR')],
      }),
    }),
  );
  await page.goto('/#/cw');
  await expect(page.getByText('2 SDRs, 1 belegt')).toBeVisible();
  const start = page.getByRole('button', { name: 'CW-Decoder starten' });
  await expect(start).toBeDisabled(); // the default SDR (HackRF) is busy
  await page.getByLabel('SDR', { exact: true }).selectOption('rtlsdr:0');
  await expect(start).toBeEnabled();
  await start.click();
  await expect(page.getByText('SDR device is busy')).toBeVisible();
  expect(cwStarts.at(-1)).toMatchObject({ device_id: 'rtlsdr:0', device_type: 'auto' });
});

test('OnAir page: mode sets the frequency, start sends the mode, messages are escaped', async ({ page }) => {
  const starts: Record<string, unknown>[] = [];
  await page.route('**/api/onair/**', async (route) => {
    const path = new URL(route.request().url()).pathname.replace(/^\/api/, '');
    const json = (body: unknown, status = 200) => ({
      status,
      contentType: 'application/json',
      body: JSON.stringify(body),
    });
    if (path === '/onair/status')
      return route.fulfill(
        json({
          enabled: true,
          reachable: true,
          version: '4.6.0',
          sessions: [],
          attribution: 'Based on OnAir by Kristijonas Adomaitis - https://on-air.dev',
          contributors: 'https://github.com/adswill/OnAir/blob/main/CONTRIBUTORS.md',
        }),
      );
    if (path === '/onair/modes')
      return route.fulfill(
        json({
          modes: [
            {
              id: 'acars',
              family: 18,
              sub: null,
              name: 'ACARS',
              default_frequency: 131500000,
              group: 'aviation',
            },
            {
              id: 'sonde',
              family: 15,
              sub: null,
              name: 'Radiosonde',
              default_frequency: 403000000,
              group: 'sondes',
            },
          ],
        }),
      );
    if (path === '/onair/search')
      return route.fulfill(
        json({
          count: 1,
          results: [
            {
              uuid: 'u1',
              '@timestamp': '2026-11-25T10:27:35Z',
              event_type: 'acars.message',
              family: 'acars',
              mode: 'ACARS',
              ident: 'MU0218',
              text: '<img src=x onerror=alert(1)> POS',
              fields: { flight: 'MU0218' },
              frequency: 131725000,
            },
          ],
        }),
      );
    if (path === '/onair/map') return route.fulfill(json({ type: 'FeatureCollection', features: [] }));
    if (path === '/onair/start') {
      starts.push(route.request().postDataJSON());
      return route.fulfill(json({ error: 'SDR device is busy — in use by aprs' }, 409));
    }
    return route.fulfill(json({}));
  });
  let dialog = false;
  page.on('dialog', () => (dialog = true));
  await page.goto('/#/onair');
  await expect(page.getByRole('heading', { name: 'OnAir' })).toBeVisible();
  await expect(page.getByText('<img src=x onerror=alert(1)> POS')).toBeVisible();
  expect(dialog).toBe(false);
  await page.getByLabel('Betriebsart').selectOption('sonde');
  await expect(page.getByLabel('Frequenz (MHz)')).toHaveValue('403');
  await page.getByRole('button', { name: 'Starten' }).click();
  await expect(page.getByText('SDR device is busy')).toBeVisible();
  expect(starts.at(-1)).toMatchObject({ mode: 'sonde', frequency: 403000000, gain: null, duration: 3600 });
  await expect(page.getByText('Based on OnAir by Kristijonas Adomaitis')).toBeVisible();
});

test('APRS: reception column and filter (over the air / internet)', async ({ page }) => {
  const searches: string[] = [];
  await page.route('**/api/aprs/**', async (route) => {
    const url = new URL(route.request().url());
    const json = (body: unknown) => ({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(body),
    });
    if (url.pathname.endsWith('/aprs/map'))
      return route.fulfill(json({ type: 'FeatureCollection', features: [] }));
    searches.push(url.searchParams.get('reception') ?? '');
    const all = [
      {
        uuid: 'a',
        source_callsign: 'N0RF-9',
        packet_type: 'position',
        message_text: 'funk',
        reception: 'rf',
      },
      {
        uuid: 'b',
        source_callsign: 'N0NET-9',
        packet_type: 'position',
        message_text: 'netz',
        reception: 'internet',
        reception_source: 'aprs_is',
        igate: 'N0GATE-10',
        gemeinde: 'Luzern',
        kanton: 'LU',
      },
      { uuid: 'c', source_callsign: 'N0OLD', packet_type: 'status', message_text: 'alt' },
    ];
    const r = url.searchParams.get('reception');
    const results = all.filter((p) => !r || (p.reception === 'internet' ? 'internet' : 'rf') === r);
    return route.fulfill(json({ results, count: results.length }));
  });
  await page.goto('/#/aprs');
  const rows = page.locator('table tbody tr');
  await expect(rows).toHaveCount(3);
  await expect(rows.nth(1)).toContainText('Internet');
  await expect(rows.nth(1)).toContainText('APRS-IS');
  await expect(rows.nth(1)).toContainText('Luzern (LU)');
  await expect(rows.nth(2)).toContainText('Funk'); // stored before 5.8.0: over the air
  await page.getByRole('button', { name: 'Internet', exact: true }).click();
  await expect(rows).toHaveCount(1);
  expect(searches.at(-1)).toBe('internet');
  await page.getByRole('button', { name: 'Funk', exact: true }).click();
  await expect(rows).toHaveCount(2);
});

test('APRS statistics page: tiles, trips, link', async ({ page }) => {
  await page.route('**/api/aprsstats/**', async (route) => {
    const path = new URL(route.request().url()).pathname.replace(/^\/api/, '');
    const json = (body: unknown) => ({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(body),
    });
    const s = (km: number) => ({
      km,
      points: 30,
      devices: 2,
      days: 1,
      by_source: { rf: 12, aprs_is: 18 },
      gemeinden: 7,
      gemeinden_total: 2110,
      kantone: 2,
      kantone_total: 26,
      last: null,
    });
    if (path === '/aprsstats/status')
      return route.fulfill(
        json({
          enabled: true,
          reachable: true,
          version: '0.6.0',
          feed_rf: true,
          collector: { state: 'connected' },
        }),
      );
    if (path === '/aprsstats/summary')
      return route.fulfill(json({ today: s(5), week: s(123.4), all: s(999) }));
    if (path === '/aprsstats/trips')
      return route.fulfill(
        json({
          trips: [
            {
              uuid: 't1',
              callsign: 'N0CALL-9',
              start: '2026-11-25T08:00:00Z',
              end: '2026-11-25T08:30:00Z',
              km: 21.5,
              seconds: 1800,
              avg_speed: 43,
              from: 'Zuhause',
              to: 'Luzern (LU)',
              round_trip: false,
            },
          ],
        }),
      );
    return route.fulfill(json({}));
  });
  await page.goto('/#/aprs-stats');
  await expect(page.getByRole('heading', { name: 'APRS-Statistik' })).toBeVisible();
  await expect(page.getByText('123.4').or(page.getByText('123,4'))).toBeVisible();
  await expect(page.getByText('12 · 18')).toBeVisible();
  await expect(page.getByText('Zuhause → Luzern (LU)')).toBeVisible();
  await page.getByRole('tab', { name: 'Heute' }).click();
  await expect(page.getByText('5', { exact: true })).toBeVisible();
});

test('ADS-B: AirSquitter aircraft with MLAT / FLARM and receiver filter', async ({ page }) => {
  await page.route('**/api/decoders**', async (route) => {
    const path = new URL(route.request().url()).pathname.replace(/^\/api/, '');
    const json = (body: unknown) => ({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(body),
    });
    if (path === '/decoders')
      return route.fulfill(
        json({
          decoders: [{ decoder: 'adsb', tool: 'readsb', installed: true, default_frequency: 1090000000 }],
        }),
      );
    if (path === '/decoders/airsquitter/status')
      return route.fulfill(
        json({ enabled: true, name: 'airsquitter', ok: true, aircraft: 2, by_source: { adsb: 1, mlat: 1 } }),
      );
    if (path === '/decoders/adsb/latest')
      return route.fulfill(
        json({
          results: [
            {
              icao: '44046E',
              flight: 'TST17',
              registration: 'OE-TST',
              aircraft_type: 'GLEX',
              origin: 'LSZH',
              destination: 'EGLL',
              altitude_ft: 27575,
              squawk: '7700',
              position_source: 'adsb',
              receiver: 'airsquitter',
              latitude: 46.0,
              longitude: 8.2,
              distance_km: 118,
            },
            {
              icao: '45B86F',
              registration: 'OY-TST',
              aircraft_type: 'J328',
              position_source: 'mlat',
              receiver: 'airsquitter',
              latitude: 47.7,
              longitude: 10.1,
              distance_km: 160,
            },
            { icao: 'ABCDEF', flight: 'OWN1', latitude: 47.0, longitude: 8.0, distance_km: 5 },
          ],
        }),
      );
    return route.fulfill(json({}));
  });
  await page.goto('/#/decoders');
  await expect(page.getByText('AirSquitter: 2 Flugzeuge')).toBeVisible();
  const rows = page.locator('table tbody tr');
  await expect(rows).toHaveCount(3);
  await expect(rows.first()).toContainText('OWN1'); // nearest first
  await expect(rows.first()).toContainText('eigener Empfänger');
  await expect(page.getByText('LSZH → EGLL')).toBeVisible();
  await expect(rows.nth(2)).toContainText('MLAT');
  await page.getByRole('button', { name: 'AirSquitter', exact: true }).click();
  await expect(rows).toHaveCount(2);
  await page.getByRole('button', { name: 'eigener Empfänger', exact: true }).click();
  await expect(rows).toHaveCount(1);
});

test('ADS-B: tag an aircraft, filter by tag, link from Kibana opens the dialog', async ({ page }) => {
  let tagged: { icao: string; tags: string[]; note?: string; registration?: string | null }[] = [
    { icao: '45B86F', tags: ['Swiss Air Force'], registration: 'OY-TST' },
  ];
  const saved: { path: string; body: unknown }[] = [];
  await page.route('**/api/decoders**', async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname.replace(/^\/api/, '');
    const json = (body: unknown) => ({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(body),
    });
    if (path === '/decoders/adsb/tags')
      return route.fulfill(
        json({
          aircraft: tagged,
          tags: [...new Set(tagged.flatMap((a) => a.tags))].map((tag, i) => ({
            tag,
            aircraft: tagged.filter((a) => a.tags.includes(tag)).length,
            color: ['orange', 'rot'][i] ?? 'gelb',
          })),
          colors: { rot: '#DC2626', orange: '#EA580C', gelb: '#CA8A04' },
        }),
      );
    if (req.method() === 'PUT' && path.startsWith('/decoders/adsb/tags/')) {
      const body = req.postDataJSON() as { tags: string[]; note: string; registration: string | null };
      saved.push({ path, body });
      const icao = path.split('/').pop()!;
      tagged = [...tagged.filter((a) => a.icao !== icao), { icao, ...body }];
      return route.fulfill(json({ status: 'success' }));
    }
    if (path === '/decoders/adsb/latest')
      return route.fulfill(
        json({
          results: [
            {
              icao: '4B1A2C',
              flight: 'REGA1',
              registration: 'HB-ZRC',
              latitude: 46.9,
              longitude: 7.4,
              distance_km: 3,
            },
            { icao: '45B86F', registration: 'OY-TST', latitude: 47.7, longitude: 10.1, distance_km: 160 },
          ],
        }),
      );
    if (path === '/decoders') return route.fulfill(json({ decoders: [] }));
    return route.fulfill(json({}));
  });
  await page.goto('/#/decoders');
  const rows = page.locator('table').first().locator('tbody tr');
  await expect(rows).toHaveCount(2);
  await expect(rows.nth(1)).toContainText('Swiss Air Force');

  // tag REGA1 through the pencil in its row
  await page.getByRole('button', { name: 'Tags von 4B1A2C bearbeiten' }).first().click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByLabel('ICAO')).toHaveValue('4B1A2C');
  await expect(dialog.getByLabel('Kennzeichen')).toHaveValue('HB-ZRC');
  await dialog.getByLabel('Tags').fill('REGA');
  await dialog.getByLabel('Tags').press('Enter');
  await dialog.getByRole('button', { name: 'Speichern' }).click();
  await expect(dialog).toBeHidden();
  expect(saved[0]).toEqual({
    path: '/decoders/adsb/tags/4B1A2C',
    body: { tags: ['REGA'], note: '', registration: 'HB-ZRC' },
  });
  await expect(rows.first()).toContainText('REGA');

  // filter by tag
  await page.getByRole('button', { name: 'Swiss Air Force', exact: true }).click();
  await expect(rows).toHaveCount(1);
  await expect(rows.first()).toContainText('45B86F');
  await page.getByRole('button', { name: 'nur getaggte' }).click();
  await expect(rows).toHaveCount(2);

  // the ICAO link in Kibana: the dialog opens with the current tags
  await page.goto('/#/decoders?icao=45b86f');
  await expect(page.getByRole('dialog').getByLabel('ICAO')).toHaveValue('45B86F');
  await expect(page.getByRole('dialog')).toContainText('Swiss Air Force');
});

test('ADS-B: pause holds list and map back, resume shows the held snapshot', async ({ page }) => {
  let snapshot: unknown[] = [];
  await page.route('**/api/events**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'text/event-stream',
      body: snapshot.length
        ? `data: ${JSON.stringify({ type: 'adsb_snapshot', time: '', data: { receiver: 'radiomoni', aircraft: snapshot } })}\n\n`
        : 'retry: 3000\n\n',
    }),
  );
  await page.route('**/api/decoders/adsb/latest**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        results: [{ icao: '4B1A2C', flight: 'REGA1', latitude: 46.9, longitude: 7.4 }],
      }),
    }),
  );
  await page.goto('/#/decoders');
  const rows = page.locator('table').first().locator('tbody tr');
  await expect(rows).toHaveCount(1);

  await page.getByRole('button', { name: 'Anhalten' }).click();
  snapshot = [
    { icao: '4B1A2C', flight: 'REGA1', latitude: 46.9, longitude: 7.4 },
    { icao: 'ABCDEF', flight: 'LIVE2', latitude: 47, longitude: 8 },
  ];
  // the stream reconnects every second and delivers the snapshot; the view stays as it was
  await expect(page.getByRole('status').filter({ hasText: 'Angehalten seit' })).toContainText(
    /[1-9]\d* Aktualisierungen/,
    { timeout: 10_000 },
  );
  await expect(rows).toHaveCount(1);

  await page.getByRole('button', { name: 'Fortsetzen' }).click();
  await expect(rows).toHaveCount(2);
  await expect(rows.nth(1)).toContainText('LIVE2');
});

test('ADS-B: a rule tags all aircraft of an ICAO range', async ({ page }) => {
  let rules: { id: string; from: string; to: string; tags: string[]; note?: string }[] = [];
  const saved: unknown[] = [];
  await page.route('**/api/decoders**', async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname.replace(/^\/api/, '');
    const json = (body: unknown) => ({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(body),
    });
    if (path === '/decoders/adsb/tags')
      return route.fulfill(
        json({
          aircraft: [{ icao: '4B7F20', tags: ['Patrouille Suisse'] }],
          rules,
          tags: [
            { tag: 'Patrouille Suisse', aircraft: 1, rules: 0, color: 'rot' },
            ...(rules.length ? [{ tag: 'Swiss Air Force', aircraft: 0, rules: 1, color: 'oliv' }] : []),
          ],
          colors: { rot: '#DC2626', oliv: '#6B8E23' },
        }),
      );
    if (req.method() === 'PUT' && path === '/decoders/adsb/tag-rules') {
      saved.push(req.postDataJSON());
      rules = [
        { id: '4B7F00-4B7FFF', from: '4B7F00', to: '4B7FFF', tags: ['Swiss Air Force'], note: 'Block' },
      ];
      return route.fulfill(json({ status: 'success' }));
    }
    if (path === '/decoders/adsb/latest')
      return route.fulfill(
        json({
          results: [
            { icao: '4B7FAC', registration: 'A-103', latitude: 46.9, longitude: 7.4, distance_km: 1 },
            { icao: '4B7F20', latitude: 46.8, longitude: 7.3, distance_km: 2 },
            { icao: '4B1A2C', registration: 'HB-ZRC', latitude: 47, longitude: 8, distance_km: 3 },
          ],
        }),
      );
    if (path === '/decoders') return route.fulfill(json({ decoders: [] }));
    return route.fulfill(json({}));
  });
  await page.goto('/#/decoders');
  const rows = page.locator('table').first().locator('tbody tr');
  await expect(rows).toHaveCount(3);
  await expect(rows.nth(0)).not.toContainText('Swiss Air Force');

  await page.getByLabel('ICAO-Bereich').fill('4b7f');
  await page.getByLabel('Tags der Regel').fill('Swiss Air Force');
  await page.getByRole('button', { name: 'Regel speichern' }).click();
  expect(saved).toEqual([{ range: '4b7f', tags: ['Swiss Air Force'], note: '' }]);
  await expect(page.getByRole('cell', { name: '4B7F00–4B7FFF' })).toBeVisible();
  // in the range: tagged by the rule; own tags take precedence; outside: untagged
  await expect(rows.nth(0)).toContainText('Swiss Air Force');
  await expect(rows.nth(1)).toContainText('Patrouille Suisse');
  await expect(rows.nth(1)).not.toContainText('Swiss Air Force');
  await expect(rows.nth(2)).not.toContainText('Swiss Air Force');
  await page.getByRole('button', { name: 'Swiss Air Force' }).first().click();
  await expect(rows).toHaveCount(1);
});
