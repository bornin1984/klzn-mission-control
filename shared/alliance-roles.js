// Role observations come from the R1–R5 badges, independent of kill placement.
export async function loadAllianceRoles(directory) {
  const url = new URL('../data/alliance-roles.json', import.meta.url);
  url.search = new URL(import.meta.url).search;
  const response = await fetch(url);
  if (!response.ok) throw Error('Alliance roles unavailable');
  const {latestMembers, ...history} = await response.json();
  const latestWeek = Object.keys(history).sort().at(-1);
  const weeks = new Map();
  for (const [week, records] of Object.entries(history)) {
    const roles = new Map();
    for (const [id, role] of Object.entries(records)) {
      roles.set(directory.canonicalId(id), role);
    }
    weeks.set(week, roles);
  }
  const current = new Map(Object.entries(latestMembers?.roles ?? {}).map(
    ([id, role]) => [directory.canonicalId(id), role]));
  return (id, week) => {
    if (week === undefined && latestMembers) {
      const role = current.get(directory.canonicalId(id));
      return role ? {role, observedOn: latestMembers.observedOn} : null;
    }
    week ??= latestWeek;
    const role = weeks.get(week)?.get(directory.canonicalId(id));
    return role ? {role, week} : null;
  };
}

export function allianceRoleBadge({role, week, observedOn}, korean) {
  const badge = document.createElement('span');
  badge.className = 'alliance-role';
  badge.dataset.role = role;
  badge.title = observedOn ? (korean ? '연맹 직급 ' : 'Alliance role ') + role + ' · ' + observedOn :
    korean ? '연맹 직급 ' + role + ' · ' + week + ' 주간' :
    'Alliance role ' + role + ' · Week of ' + week;
  badge.setAttribute('role', 'img');
  badge.setAttribute('aria-label', badge.title);
  return badge;
}
