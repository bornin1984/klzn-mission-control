// One score object per captured commander/day. Preserve input order for tied standings.
export const duelDays = ['Mon','Tue','Wed','Thu','Fri','Sat'];

export function duelDate(week, index) {
  return new Date(Date.parse(week) + index * 86400000).toISOString().slice(0, 10);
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
  const capturedDays = new Map();
  for (const week of weeks) {
    const captured = new Set();
    week.days.forEach((roster, index) => {
      if (!roster) return;
      captured.add(duelDays[index]);
      for (const score of roster.values()) score.sequence = recordedDays.length;
      recordedDays.push(roster);
    });
    capturedDays.set(week.week, captured);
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
  return {weeks, rows, ids, capturedDays, minimumStreaks};
}
