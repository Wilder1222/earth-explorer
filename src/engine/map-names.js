import {siteAt} from './geography.js';
import {separation} from './navigation.js';
import {showcases} from './world-sites.js';
import {markerLayer} from './map-markers.js';

const types = {mountain_peak: '山峰', place: '聚落', water_name: '水域', poi: '地标'};
const distances = {mountain_peak: 3800, place: 2850, water_name: 1850, poi: 670};
export function mapNames(renderer, container, visit, heritage) {
  const labels = markerLayer(container, (key) => {
    const el = document.createElement('button');
    el.className = 'slip local-ink';
    let angle = 0;
    for (const ch of key) angle = (angle * 31 + ch.codePointAt(0)) % 7;
    el.style.setProperty('--turn', [-3, 2, -2, 4, 1, -4, 3][angle] + 'deg');
    el.onclick = () => {
      const p = el.targetSite;
      visit(
        p.pose ? p : siteAt(p.lon, p.lat, p.name, types[p.key], distances[p.key], p.key === 'poi' ? 22 : 0),
      );
    };
    return el;
  });
  let lastKey = '',
    candidates = [],
    ordered = [];
  return (s, site, alpine, card, boxes) => {
    const d = s.d;
    const pages = renderer.regionPages();
    const key = [
      s.lat.toFixed(4),
      s.lon.toFixed(4),
      Math.round(Math.log(d) * 24),
      site.uid,
      alpine,
      ...pages.map((p) => p.id),
    ].join('/');
    if (lastKey !== key) {
      candidates = [];
      lastKey = key;
      function add(p) {
        const dist = separation(s, p) / d;
        if (dist > 1.8) return;
        if (
          (p.key === 'poi' && d > 4200) ||
          (p.key === 'place' && d < 680) ||
          (p.key === 'mountain_peak' && d < 1000)
        )
          return;
        const score = (p.priority || 0) + Math.min(5, p.rank || 0) * 0.13 + dist * 2.8;
        const id = p.id || [p.key, p.name, p.featureId || p.lon.toFixed(4) + ':' + p.lat.toFixed(4)].join(':');
        candidates.push({p, score, dist, id, labelScore: score - (labels.has(id) ? 0.45 : 0)});
      }
      if (!alpine)
        for (const p of heritage) if (Math.abs(s.lat - p.lat) < d * 0.000017 && p.uid !== site.uid) add(p);
      for (const p of showcases) add(p);
      for (const page of pages) for (const p of page.labels) add(p);
      // Prefer a label that is already legible over a close tie on a newly
      // arrived tile. Keep the true distance ranking for the location card.
      candidates.sort((a, b) => a.score - b.score);
      ordered = candidates.slice().sort((a,b) => a.labelScore - b.labelScore);
    }
    let n = 0;
    const used = new Set([site.name]);
    const small = innerWidth < 760;
    if (!alpine)
      for (const {p, dist, id} of ordered) {
        if (n >= (small ? 3 : d < 850 ? 3 : 6)) break;
        if (used.has(p.name) || p.name.length > 32 || dist < 0.12) continue;
        const q = renderer.project(p);
        if (!q || q.facing < 0.18) continue;
        const {x, y} = q;
        const text = p.name.length > 17 ? p.name.slice(0, 16) + '…' : p.name;
        const half = Math.min(80, 15 + text.length * (/[\u3000-\u9fff]/.test(text) ? 7.2 : 4));
        if (
          x < half + 22 ||
          x > innerWidth - half - 82 ||
          y < (small ? 151 : 127) ||
          y > innerHeight - 112 ||
          (x < card.right + half + 30 && y > card.top - 18 && y < card.bottom + 52) ||
          (Math.abs(x - innerWidth * 0.54) < innerWidth * 0.103 &&
            Math.abs(y - innerHeight * 0.48) < innerHeight * 0.205) ||
          boxes.some((b) => Math.abs(b.x - x) < half + (b.half || 72) + 27 && Math.abs(b.y - y) < 91)
        )
          continue;
        const el = labels.show(id);
        n++;
        if (el.targetSite !== p) {
          el.targetSite = p;
          el.textContent = text;
          el.title = p.name;
          el.dataset.kind = p.pose ? 'featured' : p.key;
        }
        el.style.transform =
          'translate(' +
          x.toFixed(1) +
          'px,' +
          y.toFixed(1) +
          'px) translate(-50%,-120%) rotate(var(--turn))';
        used.add(p.name);
        boxes.push({x, y, half});
      }
    labels.finish();
    return candidates.find((t) => t.dist < 0.54 && (t.p.key === 'place' || t.p.key === 'mountain_peak'))?.p;
  };
}
