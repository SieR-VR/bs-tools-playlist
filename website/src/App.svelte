<script>
  import JSZip from 'jszip'
  import { expand } from './expand.js'

  const maxStar = Number(import.meta.env.VITE_MAX_STAR || 16)
  const base = import.meta.env.DEV ? (import.meta.env.VITE_PLAYLIST_BASE_URL || '/ranked') : '/ranked'
  let realm = 'Main'
  let file
  let busy = false
  let message = ''

  function save(blob, name) {
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = name
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 30000)
  }

  async function run(local) {
    busy = true
    message = 'Collecting ' + realm + ' playlists…'
    try {
      const input = local && JSON.parse((await local.text()).replace(/^\uFEFF/, ''))
      const files = await Promise.all(Array.from({ length: maxStar + 1 }, async (_, star) => {
        const name = (realm === 'PPv3' ? 'ppv3_' : '') + 'ranked_star_' + String(star).padStart(2, '0') + '.bplist'
        const response = await fetch(base + '/' + name)
        if (response.status === 404) return null
        if (!response.ok) throw new Error('Could not load ' + name + '. Please retry.')
        const text = await response.text()
        const data = JSON.parse(text)
        if (!Array.isArray(data.songs)) throw new Error('Invalid playlist data.')
        return { name, text, data }
      }))
      const available = files.filter(Boolean)
      if (!available.length) throw new Error('No playlists available.')
      if (local) {
        const output = expand(input, available.map(f => f.data), realm)
        save(new Blob([JSON.stringify(output)], {type:'application/json'}), local.name.replace(/\.bplist$/i,'') + '_' + realm + '_alldiff.bplist')
        message = output.songs.length + ' ranked difficulties exported.'
      } else {
        const zip = new JSZip()
        for (const f of available) zip.file(f.name, f.text)
        save(await zip.generateAsync({type:'blob', compression:'DEFLATE'}), 'scoresaber-' + realm.toLowerCase() + '-ranked-playlists.zip')
        message = available.length + ' playlists ready.'
      }
    } catch (error) {
      message = error instanceof SyntaxError ? 'Invalid playlist JSON.' : error.message
    } finally {
      busy = false
    }
  }
</script>

<main class="relative grid min-h-screen place-items-center overflow-hidden px-6 py-12">
  <div class="ambient ambient-one"></div><div class="ambient ambient-two"></div>
  <section class="relative w-full max-w-lg">
    <p class="text-xs font-bold tracking-[.22em] uppercase">ScoreSaber / Beat Saber</p>
    <h1 class="mt-3 text-5xl font-black tracking-tight">Ranked playlists</h1>
    <fieldset class="mt-8 flex rounded-full bg-current/5 p-1" disabled={busy}>
      <legend class="sr-only">Realm</legend>
      {#each ['Main', 'PPv3'] as name}
        <label class="flex-1 cursor-pointer rounded-full py-3 text-center font-bold has-checked:bg-black has-checked:text-white dark:has-checked:bg-white dark:has-checked:text-black has-focus-visible:outline">
          <input class="sr-only" type="radio" bind:group={realm} value={name} onchange={() => message = ''} />{name}
        </label>
      {/each}
    </fieldset>
    <button class="download-button mt-5 w-full py-5 font-bold text-white" disabled={busy} onclick={() => run(null)}>Download {realm} playlists ↓ ZIP</button>
    <div class="mt-10 border-t border-current/20 pt-7">
      <h2 class="text-2xl font-bold">Expand a playlist</h2>
      <p class="mt-2 text-sm opacity-75">Get every ranked Standard difficulty for your songs, sorted by stars. Your file stays on this device.</p>
      <input type="file" aria-label="Beat Saber playlist" accept=".bplist,.json" class="my-5 w-full text-sm file:mr-3 file:cursor-pointer file:rounded-lg file:bg-current/10 file:px-4 file:py-3" disabled={busy} onchange={e => { file = e.currentTarget.files[0]; message = '' }} />
      <button class="w-full rounded-xl border py-3 font-semibold enabled:cursor-pointer disabled:opacity-40" disabled={!file || busy} onclick={() => run(file)}>Expand with {realm} ↓ .bplist</button>
    </div>
    <p role="status" class="mt-4 min-h-6 text-center text-sm">{message}</p>
  </section>
</main>
