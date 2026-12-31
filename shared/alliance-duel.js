// One score object per captured commander/day. Table ties use total points, then commander name.
export const duelDays = ['Mon','Tue','Wed','Thu','Fri','Sat'];

export function duelDate(week, index) {
  return new Date(Date.parse(week) + index * 86400000).toISOString().slice(0, 10);
}

// Compare calendar dates on the alliance's 9 PM Eastern reset, including DST.
const easternClock = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/New_York', year: 'numeric', month: 'numeric', day: 'numeric',
  hour: 'numeric', hourCycle: 'h23'
});
export function activeDuelDate(now = new Date()) {
  const t = Object.fromEntries(easternClock.formatToParts(now).map(p => [p.type, +p.value]));
  return new Date(Date.UTC(t.year, t.month - 1, t.day + (t.hour >= 21 ? 1 : 0))).toISOString().slice(0, 10);
}

// throughDate is the latest recorded game day across the whole alliance.
// A reset alone doesn't lose a weekday. A later capture or week close does.
export function duelWeekCalendar(week, capturedDays, throughDate, active = activeDuelDate()) {
  const lastDate = duelDate(week, duelDays.length - 1);
  const closed = throughDate >= lastDate || active > lastDate;
  const days = duelDays.map((day, index) => {
    const date = duelDate(week, index);
    let state;
    if (capturedDays.has(day)) state = 'recorded';
    else if (closed || date < throughDate) state = 'missing';
    else if (date < active) state = 'pending';
    else if (date === active) state = 'active';
    else state = 'upcoming';
    return {day, date, state};
  });
  const missingDays = days.filter(d => d.state === 'missing').map(d => d.day);
  const status = capturedDays.size === duelDays.length ? 'complete' : closed ? 'incomplete' : 'progress';
  return {days, missingDays, status};
}

// Count only the commander's recorded VS scores, including real zeros.
export function averageDailyVsPoints(total, recordedDays) {
  return recordedDays ? Math.round(total / recordedDays) : null;
}

export function summarizeDuelScores(scores) {
  let total = 0, missed = 0, zeros = 0;
  for (const score of scores) {
    total += score.points;
    if (score.status !== 'hit') missed++;
    if (score.status === 'zero') zeros++;
  }
  return {total, missed, zeros};
}

// JayD2 precedes dated members in Joined order without a fabricated date.
export const earliestAllianceMemberId = 'P015';

// Rank best first, then reverse the display within each roster group if requested.
// Searching happens afterwards so each commander keeps their standing.
export function rankDuelStandings(players, column = 'total', direction = -1) {
  const bestDirection = ['missed', 'zeros', 'rank', 'name', 'joined'].includes(column) ? 1 : -1;
  const unknownJoin = p => column === 'joined' && p.joined == null && p.id !== earliestAllianceMemberId;
  const byName = (a, b) => a.name.localeCompare(b.name, 'en', {sensitivity: 'base'});
  const sorted = players.filter(p => !unknownJoin(p)).sort((a, b) => {
    if (a.former !== b.former) return a.former ? 1 : -1;
    if (column === 'joined' && (a.joined == null || b.joined == null)) {
      return Number(b.joined == null) - Number(a.joined == null);
    }
    const primary = column === 'name' ? byName(a, b) :
      column === 'rank' ? b.total - a.total : a[column] - b[column];
    return primary * bestDirection || b.total - a.total || byName(a, b) || a.id.localeCompare(b.id);
  });
  const ranked = sorted.map((player, i) => ({...player, duelStanding: player.former ? null : i + 1}));
  if (direction !== bestDirection) ranked.reverse();
  const missing = players.filter(unknownJoin).map(p => ({...p, duelStanding: null}));
  return [false, true].flatMap(former => [...ranked, ...missing].filter(p => !!p.former === former));
}

export function allianceDuelHistory(index, files, directory) {
  const weeks = index.map(meta => ({...meta, days: Array(duelDays.length).fill(null)}));
  const byWeek = new Map(weeks.map(week => [week.week, week]));
  const rows = [];
  const ids = new Set();
  for (const file of files) {
    const week = byWeek.get(file.week);
    for (const [day, rank, name, points, playerId] of file.rows) {
      const id = directory.canonicalId(playerId);
      const dayIndex = duelDays.indexOf(day);
      const roster = week.days[dayIndex] ??= new Map();
      const score = {
        id, week: file.week, day, index: dayIndex, rank, name, points, min: week.min,
        date: duelDate(file.week, dayIndex),
        status: points === 0 ? 'zero' : points < week.min ? 'miss' : 'hit'
      };
      roster.set(id, score);
      rows.push(score);
      ids.add(id);
    }
  }

  // A missing capture has no position in the streak timeline. An observed
  // roster without a particular commander still occupies a position.
  const recordedDays = [];
  const daily = new Map();
  const capturedDays = new Map();
  for (const week of weeks) {
    const captured = new Set();
    week.days.forEach((roster, index) => {
      if (!roster) return;
      captured.add(duelDays[index]);
      const summary = summarizeDuelScores(roster.values());
      daily.set(week.week + '|' + duelDays[index], {
        ...summary, n: roster.size, hit: roster.size - summary.missed
      });
      for (const score of roster.values()) score.sequence = recordedDays.length;
      recordedDays.push(roster);
    });
    week.lastRecordedIndex = recordedDays.length - 1;
    capturedDays.set(week.week, captured);
  }
  // Attribute changes to the first capture that shows them, even across gaps.
  function allianceRosterChangesForWeek(period) {
    const week = byWeek.get(period);
    const first = week.lastRecordedIndex + 1 - capturedDays.get(period).size;
    const joined = new Set(), left = new Set(), names = new Map();
    for (let i = Math.max(0, first - 1); i <= week.lastRecordedIndex; i++) {
      const current = recordedDays[i], previous = recordedDays[i - 1];
      for (const [id, score] of current) names.set(id, score.name);
      if (i < first || !previous) continue;
      for (const id of current.keys()) if (!previous.has(id)) joined.add(id);
      for (const id of previous.keys()) if (!current.has(id)) left.add(id);
    }
    const labels = ids => [...ids].map(id => ({id, name: names.get(id)}));
    return {joined: labels(joined), left: labels(left)};
  }

  // Historical rankings stop at that week's last captured day.
  function minimumStreaks(id, through = recordedDays.length - 1) {
    const playerId = directory.canonicalId(id);
    let current = 0, best = 0;
    for (let i = 0; i <= through; i++) {
      const score = recordedDays[i].get(playerId);
      current = score?.status === 'hit' ? current + 1 : 0;
      best = Math.max(best, current);
    }
    return {current, best};
  }
  // Totals cover the selected period. Streaks always include earlier weeks.
  function commanderResults(id, period = 'all') {
    const playerId = directory.canonicalId(id);
    const selected = period === 'all' ? weeks : [byWeek.get(period)];
    const scores = [];
    const lastDay = selected.at(-1).lastRecordedIndex;
    for (const week of selected) {
      for (const roster of week.days) {
        if (!roster) continue;
        const score = roster.get(playerId);
        if (score) scores.push(score);
      }
    }
    return {
      id: playerId, scores, ...summarizeDuelScores(scores),
      ...minimumStreaks(playerId, lastDay)
    };
  }
  function commanderHistory(id) {
    const result = commanderResults(id);
    let dayRecord = null, weekRecord = null;
    const calendar = weeks.map(week => {
      const results = week.days.map(roster => roster?.get(result.id) ?? null);
      // Partial weeks still contribute daily records, but never a full-week best.
      if (results.every(Boolean)) {
        const points = summarizeDuelScores(results).total;
        if (!weekRecord || points > weekRecord.points) weekRecord = {date: week.week, points};
      }
      return {week: week.week, results, capturedDays: capturedDays.get(week.week)};
    });
    for (const score of result.scores) {
      if (!dayRecord || score.points > dayRecord.points) dayRecord = score;
    }
    const recent = calendar.slice(-8);
    const observations = recent.flatMap(week => week.results).filter(Boolean);
    const consistency = {
      weeks: recent, days: observations.length,
      hits: observations.length - summarizeDuelScores(observations).missed
    };
    return {...result, calendar, consistency, dayRecord, weekRecord};
  }

  // Select the window before grouping so both strategies cover the same weeks.
  function recentDailyDuelCounts(ranked, weekCount, strategyByWeek) {
    const recent = weeks.slice(-weekCount);
    const members = new Set(ranked.map(player => player.id));
    const groups = [];
    for (const strategy of ['save', 'win']) {
      let days = 0, hits = 0, zeros = 0;
      for (const week of recent) {
        if (strategyByWeek[week.week] !== strategy) continue;
        for (const roster of week.days) {
          if (!roster) continue;
          const scores = [...roster.values()].filter(score => members.has(score.id));
          if (!scores.length) continue;
          const summary = summarizeDuelScores(scores);
          hits += scores.length - summary.missed;
          zeros += summary.zeros;
          days++;
        }
      }
      if (days) groups.push({strategy, hits: hits / days, zeros: zeros / days});
    }
    return {weeks: recent.length, groups};
  }

  function duelStandings(period) {
    const all = period === 'all';
    const selected = all ? rows : rows.filter(score => score.week === period);
    const participants = new Set(selected.map(score => score.id));
    const irl = new Set(all ? [] : (byWeek.get(period).irl ?? []).map(directory.canonicalId));
    const frequencies = new Map();
    const list = Array.from(participants, id => {
      const {scores, total, missed, zeros, best, current} = commanderResults(id, period);
      const latest = scores.at(-1).name;
      const name = all ? directory.currentName(id) || latest : latest;
      const day = all ? undefined : Object.fromEntries(scores.map(score => [score.day, score.points]));
      const days = scores.length;
      frequencies.set(days, (frequencies.get(days) ?? 0) + 1);
      const former = all && !recordedDays.at(-1).has(id);
      return {id, name, day, days, former, total, avg: averageDailyVsPoints(total, days), missed, zeros, best, current, irl: irl.has(id)};
    });
    // The most common number of appearances defines full participation.
    // Use the higher day count when two counts occur equally often.
    const [full] = [...frequencies.keys()].sort((a, b) => frequencies.get(b) - frequencies.get(a) || b - a);
    for (const player of list) player.partial = player.days < full;
    const days = all ? daily : new Map([...daily].filter(([key]) => key.startsWith(period + '|')));
    const sequences = [...new Set(selected.map(score => score.sequence))].sort((a, b) => a - b);
    const first = selected.find(score => score.sequence === sequences[0]);
    const last = selected.find(score => score.sequence === sequences.at(-1));
    const standings = rankDuelStandings(list);
    const ranked = standings.filter(player => player.duelStanding !== null);
    return {list: standings, ranked, first, last, days, weeks: new Set(selected.map(score => score.week)).size};
  }

  const lastWeek = weeks.at(-1);
  const throughDate = duelDate(lastWeek.week, lastWeek.days.findLastIndex(Boolean));
  return {weeks, rows, ids, daily, capturedDays, allianceRosterChangesForWeek, duelStandings, recentDailyDuelCounts, commanderHistory, throughDate};
}
