// The verified directory maps retired IDs directly to a current player ID.
// A historical display name is evidence, never an identity key.
export function commanderDirectory({players = {}, merged = {}}) {
  const canonicalId = id => Object.hasOwn(merged, id) ? merged[id] : id;
  return {
    canonicalId,
    currentName: id => players[canonicalId(id)]
  };
}

// Compose on demand. Pages needing only one dataset can use that source directly.
// Missing train history stays unavailable, distinct from an empty trip list.
export function getCommanderProfile(id, {directory, duel, trains, memberStats}) {
  const commanderId = directory.canonicalId(id);
  const name = directory.currentName(commanderId);
  const allianceDuel = duel.commanderHistory(commanderId);
  const trips = trains?.tripsForCommander(commanderId);
  const aliases = new Set(allianceDuel.scores.map(score => score.name));
  for (const trip of trips ?? []) aliases.add(trip.name);
  aliases.delete(name);
  return {commanderId, name, aliases, allianceDuel, trips, member: memberStats?.[commanderId], throughDate: duel.throughDate};
}
