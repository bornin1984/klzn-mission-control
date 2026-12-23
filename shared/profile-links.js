// Display names may be historical. Only a confirmed player ID can open a profile.
export function profileLink({id, name}, korean) {
  const el = document.createElement(id ? 'a' : 'span');
  el.textContent = name;
  if (id) {
    const url = new URL('../rankings/commander/', import.meta.url);
    url.searchParams.set('id', id);
    if (korean) url.hash = 'ko';
    el.href = url.pathname + url.search + url.hash;
    el.className = 'profile-link';
  }
  return el;
}

// Browsers may rebuild the source page instead of restoring it from memory.
// Save only view controls in this history entry, never scores or player records.
export function rememberProfileSource(readControls) {
  document.addEventListener('click', event => {
    if (!event.target.closest('a.profile-link') || event.defaultPrevented ||
        event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    history.replaceState({profileSource: {...readControls(), y: scrollY}}, '');
  });
  return history.state?.profileSource;
}
