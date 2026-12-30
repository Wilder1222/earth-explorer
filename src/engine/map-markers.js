// The renderer already interpolates the camera. Commit its screen coordinates
// directly, and keep each interactive element attached to a single feature.
export function placePin(button, {x, y}) {
  button.style.transform = 'translate(' + x.toFixed(2) + 'px,' + y.toFixed(2) + 'px)';
  // Avoid flipping the caption on every frame near the side boundary.
  const threshold = button.classList.contains('west') ? 0.61 : 0.74;
  button.classList.toggle('west', x > innerWidth * threshold);
}

export function markerLayer(container, create) {
  const cache = new Map();
  let visible = new Set();
  let next = new Set();
  function show(key) {
    let button = cache.get(key);
    if (button) cache.delete(key);
    else button = create(key);
    cache.set(key, button);
    if (!visible.has(key)) container.append(button);
    next.add(key);
    return button;
  }
  function finish() {
    for (const key of visible) if (!next.has(key)) cache.get(key).remove();
    visible = next;
    next = new Set();
    // Keep a small detached cache for reversing a zoom, independent of how
    // many vector tiles have been visited. Visible nodes are always newest.
    while (cache.size > Math.max(96, visible.size)) cache.delete(cache.keys().next().value);
  }
  return {show, finish, has: (key) => visible.has(key)};
}
