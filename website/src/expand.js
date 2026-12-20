export function expand(input, playlists, realm) {
  if (!Array.isArray(input?.songs)) throw new Error('Choose a valid .bplist file.')
  const hashes = new Set(input.songs.map(s => s?.hash?.toUpperCase()).filter(Boolean))
  const songs = playlists.flatMap(p => p.songs).filter(s =>
    hashes.has(s.hash.toUpperCase()) && s.difficulties[0]?.characteristic === 'Standard')
  if (!songs.length) throw new Error('No ranked songs matched this playlist.')
  const customData = { ...input.customData }
  delete customData.syncURL
  const output = { ...input, customData, songs,
    playlistTitle: (input.playlistTitle || 'Playlist') + ' · ' + realm + ' All Difficulties' }
  delete output.syncURL
  return output
}
