import {rankDuelStandings} from './alliance-duel.js';

export async function loadMemberStats() {
  const url = new URL('../data/member-stats.json', import.meta.url);
  url.search = new URL(import.meta.url).search;
  const response = await fetch(url);
  if (!response.ok) throw Error('Member stats unavailable');
  return response.json();
}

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

function commanderPower(value) {
  if (!value) return null;
  return value.endsWith('M') ? Math.round(parseFloat(value) * 1e6) : Number(value.replaceAll(',', ''));
}

// Compare the latest known readings within the current VS roster only.
export function commanderAllianceStandings(id, duel, memberStats) {
  const {ranked} = duel.duelStandings('all');
  const commander = ranked.find(p => p.id === id);
  if (!commander) return null;
  const members = ranked.map(p => {
    const stats = memberStats?.[p.id];
    return {...p, power: commanderPower(stats?.power), kills: stats?.kills?.total};
  });
  function standing(metric) {
    const eligible = members.filter(p => Number.isFinite(p[metric]));
    const player = rankDuelStandings(eligible, metric).find(p => p.id === id);
    return player ? {position: player.duelStanding, count: eligible.length, value: player[metric]} : null;
  }
  return {
    power: standing('power'), kills: standing('kills'),
    total: {position: commander.duelStanding, count: ranked.length, value: commander.total},
    avg: standing('avg')
  };
}
