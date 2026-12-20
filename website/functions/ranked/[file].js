export async function onRequestGet({ params, env }) {
  if (!/^(ppv3_)?ranked_star_\d{2}\.bplist$/.test(params.file)) {
    return new Response(null, { status: 404 })
  }
  const base = env.VITE_PLAYLIST_BASE_URL || 'https://bs-tools.sier-vr.dev/playlists'
  return fetch(base.replace(/\/$/, '') + '/' + params.file)
}
