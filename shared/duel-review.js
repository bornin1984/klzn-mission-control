// Review filters apply only to analysis, never to the published VS standings.
import {averageDailyVsPoints, summarizeDuelScores} from './alliance-duel.js';

export function duelReview(duel, strategyByWeek) {
  const periods = new Map(duel.weeks.map(({week}) => {
    const {joined, left} = duel.allianceRosterChangesForWeek(week);
    const standings = duel.duelStandings(week);
    return [week, {
      joined: new Set(joined.map(p => p.id)), left: new Set(left.map(p => p.id)),
      leave: new Set(standings.list.filter(p => p.irl).map(p => p.id)),
      standings: standings.list, strategy: strategyByWeek[week] ?? null
    }];
  }));
  function eligible(id, week) {
    const period = periods.get(week);
    return !period.joined.has(id) && !period.leave.has(id);
  }
  function summarize(id, scores, strategy) {
    const selected = scores.filter(s => eligible(id, s.week) &&
      (!strategy || periods.get(s.week).strategy === strategy));
    const counts = summarizeDuelScores(selected);
    return {...counts, days: selected.length,
      average: averageDailyVsPoints(counts.total, selected.length)};
  }
  return {periods, eligible, summarize};
}
