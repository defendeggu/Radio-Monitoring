<script lang="ts">
  import { Tag, X } from '@lucide/svelte';
  import { api } from '../api';
  import { t } from '../i18n.svelte';
  import { toasts } from '../stores.svelte';
  import type { AircraftTag } from '../types';

  let {
    open = $bindable(false),
    icao = '',
    registration = '',
    current = null,
    suggestions = [],
    onsaved,
  }: {
    open?: boolean;
    /** ICAO address; empty: entered in the dialog */
    icao?: string;
    registration?: string;
    current?: AircraftTag | null;
    /** tags already in use */
    suggestions?: string[];
    onsaved?: () => void;
  } = $props();

  let dialog: HTMLDialogElement;
  let address = $state('');
  let tags = $state<string[]>([]);
  let input = $state('');
  let note = $state('');
  let reg = $state('');
  let busy = $state(false);

  $effect(() => {
    if (open && !dialog.open) {
      address = icao.toUpperCase();
      tags = [...(current?.tags ?? [])];
      note = current?.note ?? '';
      reg = current?.registration ?? registration ?? '';
      input = '';
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  });

  const icaoValid = $derived(/^[0-9A-Fa-f]{6}$/.test(address.trim()));
  const free = $derived(suggestions.filter((s) => !tags.some((x) => x.toLowerCase() === s.toLowerCase())));

  function add(value: string) {
    const v = value.trim().replace(/\s+/g, ' ').slice(0, 30);
    if (v && tags.length < 5 && !tags.some((x) => x.toLowerCase() === v.toLowerCase())) tags = [...tags, v];
    input = '';
  }

  async function save(remove = false) {
    busy = true;
    try {
      const code = address.trim().toUpperCase();
      if (remove) await api.del(`/decoders/adsb/tags/${code}`);
      else {
        const all = input.trim() ? [...tags, input.trim()] : tags;
        await api.put(`/decoders/adsb/tags/${code}`, { tags: all, note, registration: reg.trim() || null });
      }
      toasts.push(
        remove
          ? t('Tags von {icao} entfernt', { icao: code })
          : t('Tags von {icao} gespeichert', { icao: code }),
        'success',
      );
      open = false;
      onsaved?.();
    } catch (e) {
      toasts.error(e);
    } finally {
      busy = false;
    }
  }
</script>

<dialog
  bind:this={dialog}
  onclose={() => (open = false)}
  class="m-auto w-full max-w-md rounded-xl border border-slate-200 bg-white p-0 text-slate-900 shadow-2xl backdrop:bg-slate-950/60 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100"
  aria-labelledby="tag-title"
>
  <form
    method="dialog"
    class="space-y-4 p-6"
    onsubmit={(e) => {
      e.preventDefault();
      void save();
    }}
  >
    <div class="flex items-center justify-between">
      <h2 id="tag-title" class="flex items-center gap-2 text-lg font-semibold">
        <Tag size={18} />{t('Flugzeug taggen')}
      </h2>
      <button
        type="button"
        class="text-slate-400 hover:text-slate-600"
        onclick={() => (open = false)}
        aria-label={t('Schliessen')}><X size={18} /></button
      >
    </div>

    <div class="grid grid-cols-2 gap-4">
      <div>
        <label class="label" for="tag-icao">ICAO</label>
        <input
          id="tag-icao"
          class="input font-mono uppercase"
          bind:value={address}
          readonly={!!icao}
          maxlength="6"
          placeholder="4B1A2C"
          aria-invalid={!icaoValid}
        />
      </div>
      <div>
        <label class="label" for="tag-reg">{t('Kennzeichen')}</label>
        <input
          id="tag-reg"
          class="input font-mono uppercase"
          bind:value={reg}
          maxlength="12"
          placeholder="HB-ZRC"
        />
      </div>
    </div>

    <div>
      <label class="label" for="tag-input">{t('Tags')}</label>
      <div class="mb-2 flex min-h-7 flex-wrap gap-1">
        {#each tags as tag (tag)}
          <span class="chip flex items-center gap-1"
            >{tag}<button
              type="button"
              class="text-slate-400 hover:text-red-500"
              aria-label={t('{tag} entfernen', { tag })}
              onclick={() => (tags = tags.filter((x) => x !== tag))}><X size={12} /></button
            ></span
          >
        {:else}
          <span class="text-xs text-slate-500">{t('Noch keine Tags')}</span>
        {/each}
      </div>
      <input
        id="tag-input"
        class="input"
        list="tag-suggestions"
        bind:value={input}
        maxlength="30"
        disabled={tags.length >= 5}
        placeholder={t('z. B. REGA, Swiss Air Force – Enter fügt hinzu')}
        onkeydown={(e) => {
          if (e.key === 'Enter' || e.key === ',') {
            e.preventDefault();
            add(input);
          }
        }}
      />
      <datalist id="tag-suggestions">
        {#each free as s (s)}<option value={s}></option>{/each}
      </datalist>
      {#if free.length}
        <div class="mt-2 flex flex-wrap gap-1">
          {#each free.slice(0, 12) as s (s)}
            <button type="button" class="chip text-xs" onclick={() => add(s)} disabled={tags.length >= 5}
              >+ {s}</button
            >
          {/each}
        </div>
      {/if}
    </div>

    <div>
      <label class="label" for="tag-note">{t('Notiz')}</label>
      <input id="tag-note" class="input" bind:value={note} maxlength="200" />
    </div>

    <p class="hint">
      {t('Gilt auch für die bereits gespeicherten Meldungen und Tracks dieses Flugzeugs (Kibana).')}
    </p>

    <div class="flex justify-between gap-2">
      <div>
        {#if current}
          <button type="button" class="btn-secondary" disabled={busy} onclick={() => save(true)}
            >{t('Alle Tags entfernen')}</button
          >
        {/if}
      </div>
      <div class="flex gap-2">
        <button type="button" class="btn-secondary" onclick={() => (open = false)}>{t('Abbrechen')}</button>
        <button
          type="submit"
          class="btn-primary"
          disabled={busy || !icaoValid || (!tags.length && !input.trim())}>{t('Speichern')}</button
        >
      </div>
    </div>
  </form>
</dialog>
