// Zaman çizelgesi: önizlemenin altında her varlığın görevleri, seçilenin yükseklik kesiti ve dikkat edilecek anlar.
import { h } from './ortak.js';
import { distance } from './harita.js';

const NS = 'http://www.w3.org/2000/svg';
const svg = (tag, props, ...children) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(props)) e.setAttribute(k, v); e.append(...children); return e; };
export const minutes = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

const inPolygon = (lat, lon, points) => {
  let inside = false;
  for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
    const a = points[i], b = points[j];
    if (a.latitude > lat !== b.latitude > lat && lon < ((b.longitude - a.longitude) * (lat - a.latitude)) / (b.latitude - a.latitude) + a.longitude) inside = !inside;
  }
  return inside;
};

/** Varlığın hava bölgelerinde geçirdiği süreler. */
export function stays(track, zones) {
  return zones.flatMap(({ name, points }) => {
    const out = [];
    let from = null;
    for (const p of track) {
      const inside = inPolygon(p[1], p[2], points);
      if (inside && from === null) from = p[0];
      if (!inside && from !== null) { out.push({ name, from, to: p[0] }); from = null; }
    }
    if (from !== null) out.push({ name, from, to: track.at(-1)[0] });
    return out;
  });
}

/** Plan yaparken bilinmesi gerekenler: yere yaklaşma, karşı tarafla en yakın geçiş, biten yakıt, yürümeyen görev. */
export function findings(answer, entities, flies, nameOf) {
  const out = [];
  const during = (id, time) => answer.phases[id].findLast((p) => p.t <= time)?.status ?? '';
  for (const e of entities) {
    const track = answer.tracks[e.id];
    if (!track?.length) continue;
    const trouble = answer.phases[e.id].find((p) => p.status.startsWith('sorun'));
    if (trouble) out.push({ bad: true, time: trouble.t, id: e.id, text: `${nameOf(e)}: ${trouble.status.slice(7)}` });
    if (flies(e)) {
      let low = null;
      for (const p of track) {
        const near = p[3] - p[6];
        // Yerde duran, kalkan ve inen uçak zaten alçaktadır.
        if (near < 3 || /kalkis|inis|dur|bitti|görevsiz/.test(during(e.id, p[0]))) continue;
        if (!low || near < low.near) low = { near, time: p[0] };
      }
      if (low && low.near < 45) out.push({ bad: low.near < 20, time: low.time, id: e.id, text: `${nameOf(e)} araziye ${Math.round(low.near)} m kadar yaklaşıyor` });
    }
    const fuel = answer.fuel?.[e.id];
    if (fuel && fuel[0] > 0 && fuel[1] < fuel[0] * 0.15) out.push({ bad: fuel[1] <= 0, time: answer.seconds, id: e.id, text: fuel[1] <= 0 ? `${nameOf(e)} yakıtını bitiriyor` : `${nameOf(e)} yakıtının sonuna geliyor (${Math.round(fuel[1])} kg)` });
  }
  const sides = (side) => entities.filter((e) => e.side === side && answer.tracks[e.id]?.length);
  let closest = null;
  for (const a of sides('mavi')) for (const b of sides('kirmizi')) {
    const other = answer.tracks[b.id];
    answer.tracks[a.id].forEach((p, i) => {
      const q = other[i];
      if (!q) return;
      const apart = Math.hypot(distance({ lat: p[1], lon: p[2] }, { lat: q[1], lon: q[2] }), p[3] - q[3]);
      if (!closest || apart < closest.apart) closest = { apart, time: p[0], id: a.id, text: `${nameOf(a)} ile ${nameOf(b)} arası en az ${apart < 950 ? Math.round(apart) + ' m' : (apart / 1000).toFixed(1) + ' km'}` };
    });
  }
  if (closest) out.push(closest);
  return out.sort((a, b) => a.time - b.time);
}

/** Üstteki imleç çizgisi her karede oynar; geri kalanı yalnızca veri veya seçim değişince kurulur. */
export function timeline({ answer, entities, zones, selected, flies, nameOf, badgeOf, labelOf, onSeek, onSelect }) {
  const total = answer.seconds, percent = (t) => `${(Math.min(t, total) / total) * 100}%`;
  const seek = (e, area) => { const r = area.getBoundingClientRect(); onSeek(Math.min(total, Math.max(0, ((e.clientX - r.left) / r.width) * total))); };
  const lane = (children, cls = '') => {
    const area = h('div', { class: 'lane ' + cls, onpointerdown: (e) => { area.setPointerCapture(e.pointerId); seek(e, area); }, onpointermove: (e) => { if (e.buttons & 1) seek(e, area); } }, children);
    return area;
  };
  const step = [10, 30, 60, 120, 300, 600, 900, 1800].find((s) => total / s <= 12) ?? 3600;
  const marks = [];
  for (let t = 0; t < total; t += step) marks.push(h('span', { style: `left:${percent(t)}` }, minutes(t)));

  const rows = entities.filter((e) => answer.tracks[e.id]?.length).map((e) => {
    const phases = answer.phases[e.id];
    const bars = phases.map((p, i) => {
      const end = phases[i + 1]?.t ?? total, kind = p.task < 0 ? 'kacin' : p.status.startsWith('sorun') ? 'sorun' : p.status;
      return h('div', { class: 'span is-' + kind, style: `left:${percent(p.t)};width:max(3px, calc(${percent(end - p.t)} - 1px))`, title: `${labelOf(p, e)}: ${minutes(p.t)} – ${minutes(end)}` }, end - p.t > total / 22 ? labelOf(p, e) : '');
    });
    const weather = stays(answer.tracks[e.id], zones).map((s) => h('div', { class: 'stay', style: `left:${percent(s.from)};width:${percent(s.to - s.from)}`, title: `${s.name}: ${minutes(s.from)} – ${minutes(s.to)}` }));
    return h('div', { class: 'line' + (selected === e.id ? ' on' : '') }, h('button', { class: 'who', title: nameOf(e), onclick: () => onSelect(e.id) }, badgeOf(e), h('span', {}, nameOf(e))), lane([...bars, ...weather]));
  });

  const chosen = entities.find((e) => e.id === selected && answer.tracks[e.id]?.length > 1);
  const list = findings(answer, entities, flies, nameOf);
  const head = h('div', { class: 'head' });
  const box = h('div', { class: 'timeline' },
    h('div', { class: 'line ruler' }, h('span', { class: 'who' }), lane(marks)),
    h('div', { class: 'rows' }, rows),
    chosen && flies(chosen) ? h('div', { class: 'line profile' }, h('span', { class: 'who' }, 'Yükseklik'), lane(profile(answer.tracks[chosen.id], total))) : null,
    head);
  return {
    box,
    findings: list.length ? h('div', { class: 'findings' }, list.map((f) => h('button', { class: f.bad ? 'bad' : '', onclick: () => { onSeek(f.time); onSelect(f.id); } }, h('b', {}, minutes(f.time)), f.text))) : null,
    move: (time) => { head.style.setProperty('--at', Math.min(1, time / total)); },
  };
}

/** Arazinin üstünden uçuş çizgisi. Deniz seviyesinden metre. */
function profile(track, total) {
  const W = 1000, H = 100, low = Math.min(...track.map((p) => p[6])), high = Math.max(...track.map((p) => p[3])), room = Math.max(60, high - low) * 1.12;
  const x = (p) => ((p[0] / total) * W).toFixed(1), y = (z) => (H - ((z - low + room * 0.06) / room) * H).toFixed(1);
  const ground = `M${x(track[0])},${H} ` + track.map((p) => `L${x(p)},${y(p[6])}`).join(' ') + ` L${x(track.at(-1))},${H}Z`;
  const flight = 'M' + track.map((p) => `${x(p)},${y(p[3])}`).join(' L');
  return [svg('svg', { viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: 'none', 'aria-hidden': 'true' }, svg('path', { d: ground, class: 'ground' }), svg('path', { d: flight, class: 'flight' })),
    h('span', { class: 'high' }, `${Math.round(high)} m`), h('span', { class: 'low' }, `${Math.round(low)} m`)];
}
