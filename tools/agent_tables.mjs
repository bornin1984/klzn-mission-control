// Generate once during publication. No network calls or scripts in the resulting page.
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {commanderDirectory} from '../shared/commanders.js';
import {allianceDuelHistory, duelWeekCalendar, duelDays} from '../shared/alliance-duel.js';
import {duelReview} from '../shared/duel-review.js';
import {readTrainMail, allianceTrainHistory} from '../shared/alliance-trains.js';

const read = path => readFileSync(join(process.argv[2], path), 'utf8');
const json = path => JSON.parse(read(path));
const directory = commanderDirectory(json('data/players.json'));
const {weeks, strategyByWeek = {}} = json('rankings/data/index.json');
const duel = allianceDuelHistory(weeks, weeks.map(w => json('rankings/data/weeks/'+w.week+'.json')), directory);
const review = duelReview(duel, strategyByWeek);
const mail = readTrainMail(read('trains/data/alliance-trains.csv'));
const trains = allianceTrainHistory(mail, directory);
const stats = json('data/member-stats.json');
const {latestMembers} = json('data/alliance-roles.json');
const roles = latestMembers.roles;
const observations = JSON.parse(readFileSync(0, 'utf8')).sort((a,b) => b.week.localeCompare(a.week));
const killWeeks = [...new Set(observations.filter(o => o.source === 'Kills').map(o => o.week))];
const killTotals = new Map(observations.filter(o => o.source === 'Kills').map(o => [o.week+o.id,o.kills]));
const aliases = new Map();
function remember(id, name) {
  if (!id || name === directory.currentName(id)) return;
  if (!aliases.has(id)) aliases.set(id, new Set());
  aliases.get(id).add(name);
}
for (const row of [...observations, ...duel.rows]) remember(row.id,row.name);
for (const [,name,id] of mail) remember(directory.canonicalId(id), name);

const tables = {review: [], weeks: [], commanders: [], daily: [], weekly: [], observations,
  trains: mail.map(([arrival,name,id]) => ({arrival,id:directory.canonicalId(id)||null,name})), scores: []};
const standings = duel.duelStandings('all');
for (const p of standings.list) {
  const {id,name} = p;
  const profile = duel.commanderHistory(id);
  const trips = trains.tripsForCommander(id);
  const member = stats[id] ?? {};
  const latest = killTotals.get(killWeeks[0]+id), prior = killTotals.get(killWeeks[1]+id);
  const delta = latest != null && prior != null ? latest-prior : null;
  const attributes = {role:roles[id], hq:member.hqLevel, power:member.power, kills:member.kills?.total,
    killChange:delta, trains:trips.length, lastTrain:trips[0]?.date.slice(0,10)};
  if (!p.former) {
    const row = {id,name,...attributes};
    for (const key of ['win','save','all']) {
      const summary = review.summarize(id, profile.scores, key === 'all' ? null : key);
      row[key+'Days'] = summary.days;
      row[key+'Misses'] = summary.missed;
      row[key+'Zeros'] = summary.zeros;
      row[key+'Avg'] = summary.average;
    }
    tables.review.push(row);
  }
  tables.commanders.push({id,name,aliases:[...(aliases.get(id)??[])].join(' / '), vsRank:p.duelStanding,
    days:p.days, points:p.total, misses:p.missed, zeros:p.zeros, streak:p.current, bestStreak:p.best,
    bestDay:profile.dayRecord?.date, dayPoints:profile.dayRecord?.points,
    bestWeek:profile.weekRecord?.date, weekPoints:profile.weekRecord?.points, ...attributes,
    killAsOf:member.kills?.observedOn ?? (member.kills ? 'week '+member.kills.week : null),
    powerAsOf:member.power ? member.dates?.power ?? member.observedOn : null,
    hqAsOf:member.hqLevel ? member.dates?.hqLevel ?? member.observedOn : null,
    joinedDaysAgo:member.joined?.daysAgo, joinedAsOf:member.joined?.observedOn,
    joinedSource:member.joined?.source, approximateJoinDate:member.joined?.approximateJoinDate});
}
const ids = set => [...set].join(' ');
for (const {week,min} of [...duel.weeks].reverse()) {
  const period = review.periods.get(week);
  const calendar = duelWeekCalendar(week,duel.capturedDays.get(week),duel.throughDate);
  const {strategy,joined,left,standings} = period;
  tables.weeks.push({week,strategy,min,status:calendar.status,recorded:ids(duel.capturedDays.get(week)),
    missing:calendar.missingDays.join(' '), joined:ids(joined), left:ids(left), leave:ids(period.leave)});
  for (const p of standings) {
    tables.weekly.push({week,strategy,id:p.id,name:p.name,vsRank:p.duelStanding,days:p.days,points:p.total,
      misses:p.missed,zeros:p.zeros,eligible:review.eligible(p.id,week),
      ...Object.fromEntries(duelDays.map(d => [d,p.day[d]]))});
  }
  for (const {date,day,state} of calendar.days) {
    const summary = duel.daily.get(week+'|'+day);
    tables.daily.push({date,day,state,...summary});
  }
}
for (const [week,strategy] of Object.entries(strategyByWeek)) {
  if (!review.periods.has(week)) tables.weeks.push({week,strategy,status:'planned'});
}
tables.scores = duel.rows.map(({date,id,name,rank,points,status}) => ({date,id,name,rank,points,status}));
console.log(JSON.stringify({generatedAt:new Date().toISOString(), through:duel.throughDate, since:trains.since, lastTrain:mail.at(-1)[0],
  killWeeks, roleDate:latestMembers.observedOn, tables}));
