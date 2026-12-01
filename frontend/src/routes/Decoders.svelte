<script lang="ts">
  import { Download, Pause, Pencil, Play, Tag, Trash2 } from '@lucide/svelte';
  import { api, download } from '../lib/api';
  import AircraftTagDialog from '../lib/components/AircraftTagDialog.svelte';
  import DeviceSelect from '../lib/components/DeviceSelect.svelte';
  import EmptyState from '../lib/components/EmptyState.svelte';
  import FrequencyField from '../lib/components/FrequencyField.svelte';
  import MapView, { type MapPoint } from '../lib/components/MapView.svelte';
  import PageHeader from '../lib/components/PageHeader.svelte';
  import SessionCard from '../lib/components/SessionCard.svelte';
  import { packetTime, time } from '../lib/format';
  import { t } from '../lib/i18n.svelte';
  import { router } from '../lib/router.svelte';
  import { live, sdr, toasts } from '../lib/stores.svelte';
  import type { Aircraft, AircraftTagList, AirSquitterStatus } from '../lib/types';

  type Kind = 'adsb' | 'ais' | 'ism';
  interface DecoderInfo {
    decoder: Kind;
    tool: string;
    installed: boolean;
    default_frequency: number;
  }
  type Doc = Record<string, unknown> & { '@timestamp'?: string; timestamp?: string };

  const labels: Record<Kind, () => string> = {
    adsb: () => t('ADS-B (Flugzeuge)'),
    ais: () => t('AIS (Schiffe)'),
    ism: () => t('ISM-Sensoren'),
  };
  let kind = $state<Kind>('adsb');
  let info = $state<DecoderInfo[]>([]);
  let gain = $state<number | null>(null);
  let deviceId = $state(''); // '' = a suitable free SDR
  let ppm = $state(0);
  let hours = $state(1);
  let ismFrequency = $state(433_920_000);
  let sessionId = $state<string | null>(null);
  // ADS-B per receiver (own SDR session, network receivers such as the AirSquitter), merged for the view
  let byReceiver = $state<Record<string, Aircraft[]>>({});
  let receiverFilter = $state('');
  let airsquitter = $state<AirSquitterStatus | null>(null);
  // paused view: the list and map stay as they are, live snapshots are kept aside (the API keeps storing)
  let paused = $state(false);
  let pausedAt = $state<Date | null>(null);
  let held = $state<Record<string, Aircraft[]>>({});
  let heldCount = $state(0);
  function togglePause() {
    if (paused) {
      byReceiver = { ...byReceiver, ...held };
      held = {};
      heldCount = 0;
      pausedAt = null;
    } else pausedAt = new Date();
    paused = !paused;
  }
  const OWN = 'radiomoni';
  const receiverOf = (a: Aircraft) => a.receiver || OWN;
  // aircraft tags (REGA, Swiss Air Force …): the colour of the first tag on the map, also in Kibana
  let tagList = $state<AircraftTagList>({ aircraft: [], rules: [], tags: [], colors: {} });
  let tagFilter = $state(''); // '' all, '*' tagged only, else one tag
  let tagDialog = $state(false);
  let tagTarget = $state<{ icao: string; registration: string }>({ icao: '', registration: '' });
  const tagsByIcao = $derived(Object.fromEntries(tagList.aircraft.map((a) => [a.icao, a])));
  const tagColor = (tag: string) => {
    const name = tagList.tags.find((x) => x.tag.toLowerCase() === tag.toLowerCase())?.color;
    return (name && tagList.colors[name]) || '#DC2626';
  };
  // rules: narrowest range first, as in the API (radiomoni/aircraft_tags.py)
  const rulesByWidth = $derived(
    [...tagList.rules].sort(
      (a, b) => parseInt(a.to, 16) - parseInt(a.from, 16) - (parseInt(b.to, 16) - parseInt(b.from, 16)),
    ),
  );
  const tagsOf = (icao: string): string[] => {
    const code = icao.toUpperCase();
    const own = tagsByIcao[code]?.tags;
    if (own?.length) return own;
    const out: string[] = [];
    for (const r of rulesByWidth)
      if (r.from <= code && code <= r.to)
        for (const tag of r.tags) if (!out.some((x) => x.toLowerCase() === tag.toLowerCase())) out.push(tag);
    return out.slice(0, 5);
  };
  let ruleRange = $state('');
  let ruleTags = $state('');
  let ruleNote = $state('');
  async function saveRule(e: SubmitEvent) {
    e.preventDefault();
    try {
      await api.put('/decoders/adsb/tag-rules', {
        range: ruleRange,
        tags: ruleTags
          .split(',')
          .map((x) => x.trim())
          .filter(Boolean),
        note: ruleNote,
      });
      toasts.push(t('Regel für {range} gespeichert', { range: ruleRange.toUpperCase() }), 'success');
      ruleRange = ruleTags = ruleNote = '';
      await loadTags();
    } catch (err) {
      toasts.error(err);
    }
  }
  async function removeRule(id: string) {
    try {
      await api.del(`/decoders/adsb/tag-rules/${id}`);
      toasts.push(t('Regel {range} entfernt', { range: id }), 'success');
      await loadTags();
    } catch (err) {
      toasts.error(err);
    }
  }
  const aircraft = $derived.by(() => {
    const merged: Record<string, Aircraft> = {};
    for (const [receiver, list] of Object.entries(byReceiver)) {
      if (receiverFilter && receiver !== receiverFilter) continue;
      for (const a of list) {
        const prev = merged[a.icao];
        // the same aircraft from two receivers: keep the one with a position
        if (!prev || (prev.latitude == null && a.latitude != null)) merged[a.icao] = a;
      }
    }
    return Object.values(merged)
      .filter((a) => {
        if (!tagFilter) return true;
        const tags = tagsOf(a.icao);
        return tagFilter === '*'
          ? tags.length > 0
          : tags.some((x) => x.toLowerCase() === tagFilter.toLowerCase());
      })
      .sort((a, b) => (a.distance_km ?? 1e9) - (b.distance_km ?? 1e9));
  });

  async function loadTags() {
    try {
      const r = await api.get<Partial<AircraftTagList>>('/decoders/adsb/tags');
      tagList = {
        aircraft: r.aircraft ?? [],
        rules: r.rules ?? [],
        tags: r.tags ?? [],
        colors: r.colors ?? {},
      };
    } catch {
      /* the list stays as it is */
    }
  }

  function editTags(icao: string, registration = '') {
    tagTarget = { icao: icao.toUpperCase(), registration };
    tagDialog = true;
  }

  async function setTagColor(tag: string, color: string) {
    try {
      await api.put(`/decoders/adsb/tag-colors/${encodeURIComponent(tag)}`, { color });
      await loadTags();
    } catch (e) {
      toasts.error(e);
    }
  }

  async function removeTags(icao: string) {
    try {
      await api.del(`/decoders/adsb/tags/${icao}`);
      toasts.push(t('Tags von {icao} entfernt', { icao }), 'success');
      await loadTags();
    } catch (e) {
      toasts.error(e);
    }
  }

  $effect(() => {
    if (kind !== 'adsb') return;
    void loadTags();
  });

  // #/decoders?icao=4B1A2C (link from Kibana): open the tag dialog for this aircraft
  $effect(() => {
    const icao = router.params.get('icao');
    if (router.path === 'decoders' && icao && /^[0-9A-Fa-f]{6}$/.test(icao)) {
      kind = 'adsb';
      router.go('decoders');
      // the current tags first, so that the dialog does not start empty for a tagged aircraft
      void loadTags().then(() => editTags(icao));
    }
  });
  const SOURCE_COLORS: Record<string, string> = {
    adsb: '#3b82f6',
    mlat: '#a855f7',
    flarm: '#22c55e',
    tisb: '#f59e0b',
  };
  const SOURCE_LABELS: Record<string, string> = {
    adsb: 'ADS-B',
    mlat: 'MLAT',
    flarm: 'FLARM',
    tisb: 'TIS-B',
  };
  const sourceLabel = (s?: string | null) => (s ? (SOURCE_LABELS[s] ?? s) : '');
  const receiverLabel = (r: string) =>
    r === OWN ? t('eigener Empfänger') : r === 'airsquitter' ? 'AirSquitter' : r;
  let docs = $state<Doc[]>([]);
  let busy = $state(false);

  const current = $derived(info.find((d) => d.decoder === kind));

  $effect(() => {
    api
      .get<{ decoders: DecoderInfo[] }>('/decoders')
      .then((r) => (info = r.decoders))
      .catch(() => {});
  });

  async function loadAirSquitter() {
    try {
      airsquitter = await api.get<AirSquitterStatus>('/decoders/airsquitter/status');
    } catch {
      airsquitter = null;
    }
  }

  $effect(() => {
    if (kind !== 'adsb') return;
    void loadAirSquitter();
    const timer = setInterval(loadAirSquitter, 15_000);
    return () => clearInterval(timer);
  });

  async function loadLatest() {
    try {
      const r = await api.get<{ results: Doc[] }>(`/decoders/${kind}/latest`, { hours: 24, limit: 200 });
      docs = r.results;
      if (kind === 'adsb') {
        const grouped: Record<string, Aircraft[]> = {};
        for (const a of r.results as unknown as Aircraft[]) (grouped[receiverOf(a)] ??= []).push(a);
        byReceiver = grouped;
      }
    } catch (e) {
      toasts.error(e);
    }
  }

  $effect(() => {
    void kind;
    sessionId = sdr.status?.active_sessions.find((s) => s.mode === kind)?.session_id ?? null;
    void loadLatest();
    return live.on(['adsb_snapshot', 'ais', 'ism'], (e) => {
      if (e.type === 'adsb_snapshot' && kind === 'adsb') {
        const snap = e.data as { receiver?: string; aircraft: Aircraft[] };
        if (paused) {
          held = { ...held, [snap.receiver || OWN]: snap.aircraft };
          heldCount++;
        } else byReceiver = { ...byReceiver, [snap.receiver || OWN]: snap.aircraft };
      }
      if (e.type === kind && kind !== 'adsb') {
        const d = e.data as Doc;
        const key = kind === 'ais' ? 'mmsi' : 'sensor_id';
        docs = [d, ...docs.filter((x) => x[key] !== d[key])];
      }
    });
  });

  async function start() {
    busy = true;
    try {
      const r = await api.post<{ session_id: string }>('/decoders/start', {
        decoder: kind,
        gain,
        ppm,
        duration: Math.round(hours * 3600),
        frequency: kind === 'ism' ? ismFrequency : null,
        ...(deviceId ? { device_id: deviceId } : {}),
      });
      sessionId = r.session_id;
      toasts.push(t('{name} gestartet', { name: labels[kind]() }), 'success');
      void sdr.refresh();
    } catch (e) {
      toasts.error(e);
    } finally {
      busy = false;
    }
  }

  const points = $derived<MapPoint[]>(
    kind === 'adsb'
      ? aircraft
          .filter((a) => a.latitude != null && a.longitude != null)
          .map((a) => ({
            id: a.icao,
            lat: a.latitude!,
            lon: a.longitude!,
            label: a.flight || a.registration || a.icao,
            detail: [
              tagsOf(a.icao).join(', '),
              a.aircraft_type,
              a.registration,
              `${a.altitude_ft ?? '?'} ft · ${a.ground_speed_kt ?? '?'} kt`,
              sourceLabel(a.position_source),
              receiverLabel(receiverOf(a)),
            ]
              .filter(Boolean)
              .join(' · '),
            color: tagsOf(a.icao).length
              ? tagColor(tagsOf(a.icao)[0])
              : (SOURCE_COLORS[a.position_source ?? 'adsb'] ?? '#3b82f6'),
          }))
      : kind === 'ais'
        ? docs
            .filter((d) => d.latitude != null && d.longitude != null)
            .map((d) => ({
              id: String(d.mmsi),
              lat: Number(d.latitude),
              lon: Number(d.longitude),
              label: String(d.shipname || d.mmsi),
              detail: `${d.speed ?? '?'} kn`,
              color: '#3b82f6',
            }))
        : [],
  );

  const ismColumns = ['model', 'id', 'channel', 'temperature_C', 'humidity', 'battery_ok'];
</script>

<PageHeader
  title="ADS-B · AIS · ISM"
  description={t('Flugzeuge (RTL-SDR oder HackRF), Schiffe und Funksensoren (RTL-SDR)')}
>
  {#snippet actions()}
    <button
      class="btn-secondary"
      onclick={() => download(`/export/${kind}.csv?hours=24`, `${kind}.csv`).catch(toasts.error.bind(toasts))}
    >
      <Download size={14} /> CSV
    </button>
  {/snippet}
</PageHeader>

<div class="mb-4 flex gap-2" role="tablist">
  {#each ['adsb', 'ais', 'ism'] as k (k)}
    <button
      role="tab"
      aria-selected={kind === k}
      class="chip {kind === k ? '!border-accent-500 text-accent-600 dark:text-accent-400' : ''}"
      onclick={() => (kind = k as Kind)}
    >
      {labels[k as Kind]()}
    </button>
  {/each}
</div>

<form
  class="card space-y-4"
  onsubmit={(e) => {
    e.preventDefault();
    void start();
  }}
>
  {#if current && !current.installed}
    <p class="text-sm text-red-500">
      {t('{tool} ist im Container nicht installiert.', { tool: current.tool })}
    </p>
  {/if}
  <p class="text-sm text-slate-500">
    {t('Werkzeug')}: <code>{current?.tool ?? '…'}</code> ·
    {#if kind === 'adsb'}{t('RTL-SDR oder HackRF')} · 1090 MHz{:else if kind === 'ais'}{t(
        'benötigt einen RTL-SDR',
      )} · 161.975 / 162.025 MHz{:else}{t('benötigt einen RTL-SDR')}{/if}
  </p>
  <div class="grid grid-cols-1 gap-4 sm:grid-cols-4">
    {#if kind === 'ism'}<FrequencyField bind:value={ismFrequency} />{/if}
    <DeviceSelect bind:value={deviceId} />
    <div>
      <label class="label" for="dgain">{t('Verstärkung (dB)')}</label>
      <input
        id="dgain"
        class="input"
        type="number"
        min="0"
        max="50"
        bind:value={gain}
        placeholder={t('automatisch')}
      />
    </div>
    <div>
      <label class="label" for="ppm">{t('Frequenzkorrektur (ppm)')}</label>
      <input id="ppm" class="input" type="number" min="-200" max="200" bind:value={ppm} />
    </div>
    <div>
      <label class="label" for="dh">{t('Laufzeit (Stunden)')}</label>
      <input id="dh" class="input" type="number" min="0.5" max="24" step="0.5" bind:value={hours} />
    </div>
  </div>
  <button
    class="btn-primary"
    type="submit"
    disabled={busy || sdr.busyFor(deviceId) || current?.installed === false}
    ><Play size={16} /> {t('Starten')}</button
  >
</form>

{#if sessionId}<div class="mt-4"><SessionCard {sessionId} countLabel={t('Meldungen')} /></div>{/if}

{#if kind === 'adsb' && airsquitter?.enabled}
  <div class="card mt-4 flex flex-wrap items-center justify-between gap-3 text-sm">
    <span class={airsquitter.ok === false ? 'text-red-500' : ''}>
      {#if airsquitter.ok === false}
        {t('AirSquitter nicht erreichbar: {error}', { error: airsquitter.error ?? '?' })}
      {:else if airsquitter.ok}
        {t('AirSquitter: {n} Flugzeuge', { n: airsquitter.aircraft ?? 0 })}
        ({Object.entries(airsquitter.by_source ?? {})
          .map(([s, n]) => `${n} ${s === 'none' ? t('ohne Ortung') : sourceLabel(s)}`)
          .join(' · ')})
      {:else}
        {t('AirSquitter: noch keine Daten')}
      {/if}
    </span>
    <div class="flex gap-1" role="group" aria-label={t('Empfänger')}>
      {#each [['', t('Alle')], [airsquitter.name, 'AirSquitter'], [OWN, t('eigener Empfänger')]] as [value, label] (value)}
        <button
          type="button"
          class="chip {receiverFilter === value
            ? '!border-accent-500 text-accent-600 dark:text-accent-400'
            : ''}"
          aria-pressed={receiverFilter === value}
          onclick={() => (receiverFilter = value)}>{label}</button
        >
      {/each}
    </div>
  </div>
{/if}

{#if kind === 'adsb'}
  <div class="card mt-4 flex flex-wrap items-center gap-2 text-sm">
    <span class="flex items-center gap-1 text-slate-500"><Tag size={14} />{t('Tags')}:</span>
    <div class="flex flex-wrap gap-1" role="group" aria-label={t('Tags')}>
      {#each [['', t('Alle')], ['*', t('nur getaggte')], ...tagList.tags.map( (x) => [x.tag, x.tag] )] as [value, label] (value)}
        <button
          type="button"
          class="chip flex items-center gap-1 {tagFilter === value
            ? '!border-accent-500 text-accent-600 dark:text-accent-400'
            : ''}"
          aria-pressed={tagFilter === value}
          onclick={() => (tagFilter = value)}
          >{#if value && value !== '*'}<span
              class="inline-block h-2.5 w-2.5 rounded-full"
              style="background: {tagColor(value)}"
            ></span>{/if}{label}</button
        >
      {/each}
    </div>
    <div class="ml-auto flex flex-wrap items-center gap-2">
      {#if paused && pausedAt}
        <span class="text-xs text-amber-600 dark:text-amber-400" role="status"
          >{t('Angehalten seit {time} · {n} Aktualisierungen zurückgehalten, die Aufzeichnung läuft weiter', {
            time: pausedAt.toLocaleTimeString(),
            n: heldCount,
          })}</span
        >
      {/if}
      <button
        type="button"
        class={paused ? 'btn-primary' : 'btn-secondary'}
        aria-pressed={paused}
        onclick={togglePause}
        title={t('Liste und Karte anhalten; die Daten werden im Hintergrund weiter gespeichert')}
        >{#if paused}<Play size={14} /> {t('Fortsetzen')}{:else}<Pause size={14} />
          {t('Anhalten')}{/if}</button
      >
      <button type="button" class="btn-secondary" onclick={() => editTags('')}
        ><Tag size={14} /> {t('Flugzeug taggen')}</button
      >
    </div>
  </div>
{/if}

{#if kind !== 'ism'}
  <section class="card mt-6">
    <MapView {points} />
    {#if kind === 'adsb'}
      <p class="mt-2 flex flex-wrap gap-3 text-xs text-slate-500">
        {#each Object.entries(SOURCE_LABELS) as [key, label] (key)}
          <span class="flex items-center gap-1"
            ><span class="inline-block h-2.5 w-2.5 rounded-full" style="background: {SOURCE_COLORS[key]}"
            ></span>{label}</span
          >
        {/each}
        {#each tagList.tags as x (x.tag)}
          <span class="flex items-center gap-1"
            ><span
              class="inline-block h-2.5 w-2.5 rounded-full ring-2 ring-white dark:ring-slate-900"
              style="background: {tagColor(x.tag)}"
            ></span>{x.tag}</span
          >
        {/each}
      </p>
    {/if}
  </section>
{/if}

<section class="card mt-6 overflow-x-auto">
  {#if kind === 'adsb'}
    {#if aircraft.length}
      <table class="table">
        <thead
          ><tr
            ><th>ICAO</th><th>{t('Flug')}</th><th>{t('Kennzeichen')}</th><th>{t('Typ')}</th><th
              >{t('Route')}</th
            ><th>{t('Höhe (ft)')}</th><th>{t('Speed (kt)')}</th><th>{t('Kurs')}</th><th>Squawk</th><th
              >{t('Ortung')}</th
            ><th>{t('Empfänger')}</th><th>km</th><th>RSSI</th><th>{t('Tags')}</th></tr
          ></thead
        >
        <tbody>
          {#each aircraft as a (a.icao)}
            <tr
              ><td class="font-mono">{a.icao}</td><td class="font-mono">{a.flight ?? ''}</td><td
                class="font-mono">{a.registration ?? ''}</td
              ><td class="font-mono">{a.aircraft_type ?? ''}</td><td class="text-xs whitespace-nowrap"
                >{a.origin || a.destination ? `${a.origin ?? '?'} → ${a.destination ?? '?'}` : ''}</td
              ><td>{a.altitude_ft ?? ''}</td><td>{a.ground_speed_kt ?? ''}</td><td>{a.track ?? ''}</td><td
                class={a.squawk === '7700' || a.squawk === '7600' || a.squawk === '7500'
                  ? 'font-semibold text-red-500'
                  : ''}>{a.squawk ?? ''}</td
              ><td
                >{#if a.position_source}<span
                    class="rounded px-1.5 py-0.5 text-xs font-medium text-white"
                    style="background: {SOURCE_COLORS[a.position_source] ?? '#64748b'}"
                    >{sourceLabel(a.position_source)}</span
                  >{/if}</td
              ><td class="text-xs whitespace-nowrap">{receiverLabel(receiverOf(a))}</td><td
                >{a.distance_km != null ? Math.round(a.distance_km) : ''}</td
              ><td>{a.rssi ?? ''}</td><td class="whitespace-nowrap"
                >{#each tagsOf(a.icao) as tag (tag)}<span
                    class="mr-1 rounded px-1.5 py-0.5 text-xs font-medium text-white"
                    style="background: {tagColor(tag)}">{tag}</span
                  >{/each}<button
                  type="button"
                  class="text-slate-400 hover:text-accent-600"
                  title={t('Tags bearbeiten')}
                  aria-label={t('Tags von {icao} bearbeiten', { icao: a.icao })}
                  onclick={() => editTags(a.icao, a.registration ?? '')}><Pencil size={13} /></button
                ></td
              ></tr
            >
          {/each}
        </tbody>
      </table>
    {:else}<EmptyState text={t('Keine Flugzeuge empfangen.')} />{/if}
  {:else if kind === 'ais'}
    {#if docs.length}
      <table class="table">
        <thead
          ><tr
            ><th>{t('Zeit')}</th><th>MMSI</th><th>{t('Name')}</th><th>{t('Rufzeichen')}</th><th
              >{t('Speed')}</th
            ><th>{t('Kurs')}</th><th>{t('Ziel')}</th></tr
          ></thead
        >
        <tbody>
          {#each docs as d (d.mmsi)}
            <tr
              ><td class="text-xs">{time(packetTime(d))}</td><td class="font-mono">{d.mmsi}</td><td
                >{d.shipname ?? ''}</td
              ><td>{d.callsign ?? ''}</td><td>{d.speed ?? ''}</td><td>{d.course ?? ''}</td><td
                >{d.destination ?? ''}</td
              ></tr
            >
          {/each}
        </tbody>
      </table>
    {:else}<EmptyState text={t('Keine Schiffe empfangen.')} />{/if}
  {:else if docs.length}
    <table class="table">
      <thead
        ><tr
          ><th>{t('Zeit')}</th>{#each ismColumns as c (c)}<th>{c}</th>{/each}</tr
        ></thead
      >
      <tbody>
        {#each docs as d (d.sensor_id)}
          <tr
            ><td class="text-xs">{time(packetTime(d))}</td>{#each ismColumns as c (c)}<td>{d[c] ?? ''}</td
              >{/each}</tr
          >
        {/each}
      </tbody>
    </table>
  {:else}<EmptyState text={t('Keine Sensoren empfangen.')} />{/if}
</section>

{#if kind === 'adsb' && (tagList.aircraft.length || tagList.rules.length)}
  <section class="card mt-6 overflow-x-auto">
    <h2 class="mb-3 flex items-center gap-2 font-semibold"><Tag size={16} />{t('Getaggte Flugzeuge')}</h2>
    <div class="mb-4 flex flex-wrap gap-3 text-sm">
      {#each tagList.tags as x (x.tag)}
        <label class="flex items-center gap-1.5">
          <span class="inline-block h-3 w-3 rounded-full" style="background: {tagColor(x.tag)}"></span>
          <span
            >{x.tag} ({x.aircraft}{#if x.rules}, {t('{n} Regeln', { n: x.rules })}{/if})</span
          >
          <select
            class="input !w-auto !py-0.5 text-xs"
            aria-label={t('Farbe von {tag}', { tag: x.tag })}
            value={x.color}
            onchange={(e) => setTagColor(x.tag, e.currentTarget.value)}
          >
            {#each Object.keys(tagList.colors) as c (c)}<option value={c}>{c}</option>{/each}
          </select>
        </label>
      {/each}
    </div>
    <table class="table">
      <thead
        ><tr
          ><th>ICAO</th><th>{t('Kennzeichen')}</th><th>{t('Tags')}</th><th>{t('Notiz')}</th><th
            >{t('Geändert')}</th
          ><th></th></tr
        ></thead
      >
      <tbody>
        {#each tagList.aircraft as item (item.icao)}
          <tr
            ><td class="font-mono">{item.icao}</td><td class="font-mono">{item.registration ?? ''}</td><td
              >{#each item.tags as tag (tag)}<span
                  class="mr-1 rounded px-1.5 py-0.5 text-xs font-medium text-white"
                  style="background: {tagColor(tag)}">{tag}</span
                >{/each}</td
            ><td class="text-xs">{item.note ?? ''}</td><td class="text-xs whitespace-nowrap"
              >{item.updated_at ? time(item.updated_at) : ''}</td
            ><td class="whitespace-nowrap"
              ><button
                type="button"
                class="mr-2 text-slate-400 hover:text-accent-600"
                aria-label={t('Tags von {icao} bearbeiten', { icao: item.icao })}
                onclick={() => editTags(item.icao, item.registration ?? '')}><Pencil size={14} /></button
              ><button
                type="button"
                class="text-slate-400 hover:text-red-500"
                aria-label={t('Tags von {icao} entfernen', { icao: item.icao })}
                onclick={() => removeTags(item.icao)}><Trash2 size={14} /></button
              ></td
            ></tr
          >
        {/each}
      </tbody>
    </table>
  </section>
{/if}

{#if kind === 'adsb'}
  <section class="card mt-6 overflow-x-auto">
    <h2 class="mb-1 flex items-center gap-2 font-semibold"><Tag size={16} />{t('Regeln (ICAO-Bereich)')}</h2>
    <p class="hint mb-3">
      {t(
        'Ein Bereich von ICAO-Adressen bekommt Tags, auch für Flugzeuge, die noch nie empfangen wurden, z. B. 4B7F für den Block der Schweizer Luftwaffe. Eigene Tags eines Flugzeugs gehen vor; gilt auch rückwirkend.',
      )}
    </p>
    <form class="mb-4 grid gap-2 sm:grid-cols-[10rem_1fr_1fr_auto]" onsubmit={saveRule}>
      <input
        class="input font-mono uppercase"
        bind:value={ruleRange}
        maxlength="20"
        placeholder="4B7F / 4B7F00-4B7FFF"
        aria-label={t('ICAO-Bereich')}
        required
      />
      <input
        class="input"
        bind:value={ruleTags}
        list="rule-tag-suggestions"
        maxlength="160"
        placeholder={t('Tags, mit Komma getrennt')}
        aria-label={t('Tags der Regel')}
        required
      />
      <datalist id="rule-tag-suggestions">
        {#each tagList.tags as x (x.tag)}<option value={x.tag}></option>{/each}
      </datalist>
      <input
        class="input"
        bind:value={ruleNote}
        maxlength="200"
        placeholder={t('Notiz')}
        aria-label={t('Notiz')}
      />
      <button type="submit" class="btn-primary">{t('Regel speichern')}</button>
    </form>
    {#if tagList.rules.length}
      <table class="table">
        <thead
          ><tr
            ><th>{t('ICAO-Bereich')}</th><th>{t('Tags')}</th><th>{t('Notiz')}</th><th>{t('Geändert')}</th><th
            ></th></tr
          ></thead
        >
        <tbody>
          {#each tagList.rules as rule (rule.id)}
            <tr
              ><td class="font-mono">{rule.from}–{rule.to}</td><td
                >{#each rule.tags as tag (tag)}<span
                    class="mr-1 rounded px-1.5 py-0.5 text-xs font-medium text-white"
                    style="background: {tagColor(tag)}">{tag}</span
                  >{/each}</td
              ><td class="text-xs">{rule.note ?? ''}</td><td class="text-xs whitespace-nowrap"
                >{rule.updated_at ? time(rule.updated_at) : ''}</td
              ><td
                ><button
                  type="button"
                  class="text-slate-400 hover:text-red-500"
                  aria-label={t('Regel {range} entfernen', { range: rule.id })}
                  onclick={() => removeRule(rule.id)}><Trash2 size={14} /></button
                ></td
              ></tr
            >
          {/each}
        </tbody>
      </table>
    {/if}
  </section>
{/if}

<AircraftTagDialog
  bind:open={tagDialog}
  icao={tagTarget.icao}
  registration={tagTarget.registration}
  current={tagTarget.icao ? (tagsByIcao[tagTarget.icao] ?? null) : null}
  suggestions={tagList.tags.map((x) => x.tag)}
  onsaved={loadTags}
/>
