// The verified directory maps retired IDs directly to a current player ID.
// A historical display name is evidence, never an identity key.
export function commanderDirectory({players = {}, merged = {}}) {
  const canonicalId = id => Object.hasOwn(merged, id) ? merged[id] : id;
  return {
    canonicalId,
    currentName: id => players[canonicalId(id)]
  };
}
