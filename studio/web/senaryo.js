// Senaryo planlayıcı. Senaryo dosyasının kendisi (S.doc) tek doğru kaynaktır; ekran ondan çizilir, her değişiklik onu değiştirir.
import { api, familyOf, field, h, number, segments, select, slug, text, toast } from './ortak.js';
import { minutes, timeline } from './cizelge.js';
import { bearing, distance, MapView, mgrs, move, Roads } from './harita.js';
import { site, STARTS } from './sablon.js';
import { badge, COLORS, EVENTS, put, sidc, WAYPOINT } from './simge.js';

const $ = (id) => document.getElementById(id);
const S = { file: '', doc: null, dirty: false, region: null, roads: null, types: new Map(), files: [], sel: null, draw: null, track: null, problem: '', undo: [], redo: [], open: false, rate: 0 };
let map;

const SIDES = [['mavi', 'Mavi'], ['kirmizi', 'Kırmızı'], ['tarafsiz', 'Tarafsız']];
const SHAPES = [['kama', 'Kama'], ['kol', 'Arka arkaya'], ['hat', 'Yan yana'], ['kademe_sag', 'Sağ kademe'], ['kademe_sol', 'Sol kademe']];
const TASKS = { rota: 'Rotayı izle', bolge: 'Bölgede çalış', bekle: 'Bekle', kol: 'Birini izle', kacin: 'Kaçın', kalkis: 'Kalk', inis: 'İn', dur: 'Dur' };
// Olay türleri. size ve lasts: çekirdeğin (scenario.cpp) olağan boyu ile süresi; sınırlar da oradakilerdir.
const HAPPENINGS = {
  yangin: { name: 'Yangın', about: 'Alev ve rüzgârla yatan kara duman', size: [3, 0.5, 20], lasts: 600 },
  aniz_yangini: { name: 'Anız yangını', about: 'Rüzgârla yürüyen alev hattı, kararan tarla', size: [150, 30, 400], lasts: 600 },
  patlama: { name: 'Patlama', about: 'Ateş topu, toz ve çukur', size: [8, 0.5, 60] },
  isaret_dumani: { name: 'İşaret dumanı', about: 'Yer gösteren renkli duman', lasts: 75 },
  sis_perdesi: { name: 'Sis perdesi', about: 'Arkasını gizleyen beyaz duvar', size: [32, 15, 80], lasts: 60 },
  aydinlatma: { name: 'Aydınlatma fişeği', about: 'Paraşütle inen gece ışığı', lasts: 55 },
  toz_hortumu: { name: 'Toz hortumu', about: 'Ovada gezinen toz sütunu', size: [4, 1, 15], lasts: 180 },
};
const SMOKES = [['turuncu', 'Turuncu'], ['kirmizi', 'Kırmızı'], ['yesil', 'Yeşil'], ['sari', 'Sarı'], ['mor', 'Mor'], ['beyaz', 'Beyaz']];
const BLASTS = [['patlayici', 'Patlayıcı'], ['yakit', 'Yakıt'], ['carpma', 'Çarpma']];
const SKIES = {
  'Açık': { cloud_cover: 0, visibility_m: 45000 },
  'Parçalı': { cloud_cover: 0.4, cloud_base_m: 2200, visibility_m: 35000 },
  'Kapalı': { cloud_cover: 0.95, cloud_base_m: 1500, visibility_m: 15000 },
  'Yağmur': { cloud_cover: 1, cloud_base_m: 1100, visibility_m: 7000, rain: 0.5 },
  'Fırtına': { cloud_cover: 1, cloud_base_m: 900, visibility_m: 5000, rain: 0.8, thunder: true },
  'Kar': { cloud_cover: 1, cloud_base_m: 900, visibility_m: 3000, snowfall: 0.5 },
  'Sis': { cloud_cover: 0.6, cloud_base_m: 200, visibility_m: 400 },
  'Tozlu': { cloud_cover: 0.2, cloud_base_m: 3000, visibility_m: 5000, dust: 0.35 },
  'Kum fırtınası': { cloud_cover: 0.3, cloud_base_m: 3000, visibility_m: 400, dust: 1 },
};
const SKY_FIELDS = ['cloud_cover', 'cloud_base_m', 'visibility_m', 'rain', 'snowfall', 'snow_cover', 'thunder', 'dust'];

// --- Senaryonun okunması ve değiştirilmesi ---

const list = (kind) => (S.doc[kind] ??= []);
const find = (kind, id) => list(kind).find((x) => x.id === id);
const typeOf = (e) => S.types.get(e.type) || { family: 'ground', name: e.type, lineage: [] };
const flies = (e) => ['fixed_wing', 'helicopter', 'multirotor'].includes(typeOf(e).family);
const nameOf = (x) => x?.name || x?.id || '?';
const newId = (kind, base) => { for (let i = 1; ; ++i) if (!find(kind, base + i)) return base + i; };
const formationOf = (id) => list('formations').find((f) => f.members.includes(id));
const options = (kind, except) => list(kind).filter((x) => x.id !== except).map((x) => [x.id, nameOf(x)]);

/** Bütün değişiklikler buradan geçer: geri alınabilir ve arkasından senaryo denetlenir. */
function change(edit) {
  S.undo.push(JSON.stringify(S.doc));
  if (S.undo.length > 100) S.undo.shift();
  S.redo = [];
  edit();
  touched();
}
function touched() {
  S.dirty = true;
  S.track = null;
  if (!list('entities').length) S.open = false;
  render();
  clearTimeout(touched.timer);
  touched.timer = setTimeout(check, 500);
}
/** from ve to: S.undo ile S.redo; yinelemede yer değiştirirler. */
function undo(from = S.undo, to = S.redo) {
  if (!from.length) return;
  to.push(JSON.stringify(S.doc));
  S.doc = JSON.parse(from.pop());
  if (S.sel && S.sel.id && !find(S.sel.kind, S.sel.id)) S.sel = null;
  touched();
}
/** undefined verilen alan dosyadan kalkar; çekirdek o alanın olağan değerini kullanır. */
const set = (object, key, value) => { if (value === undefined || value === '') delete object[key]; else object[key] = value; };
const setter = (object, key, scale = 1) => (value) => change(() => set(object, key, value === undefined || scale === 1 ? value : value / scale));

function remove(kind, id) {
  change(() => {
    S.doc[kind] = list(kind).filter((x) => x.id !== id);
    const uses = (t) => (kind === 'routes' && t.route === id) || (kind === 'areas' && t.area === id) || (kind === 'entities' && (t.leader === id || t.from === id));
    for (const e of list('entities')) {
      if (e.tasks) e.tasks = e.tasks.filter((t) => !uses(t));
      if (e.reactions) e.reactions = e.reactions.filter((r) => !uses(r.do) && r.when.near !== id && r.when.inside !== id);
    }
    if (kind === 'entities') S.doc.formations = list('formations').map((f) => ({ ...f, members: f.members.filter((m) => m !== id) })).filter((f) => f.members.length > 1);
    if (kind === 'areas' && S.doc.weather?.zones) S.doc.weather.zones = S.doc.weather.zones.filter((z) => z.area !== id);
    S.sel = null;
  });
}

let checking = 0;
async function check() {
  const turn = ++checking;
  if (!S.doc.entities?.length) { S.problem = ''; return renderBar(); }
  try {
    const answer = await api('dene', {}, { scenario: S.doc, seconds: 0 });
    if (turn !== checking) return;
    S.problem = answer.error || '';
  } catch (e) { if (turn === checking) S.problem = e.message; }
  renderBar();
  renderLeft();
  if (S.open && !S.track) { if (S.problem) renderPreview(); else run(); }
}

/** Çekirdeğin iletisindeki yer, okunur ada çevrilir: "entities[2].tasks[0].route" -> o varlık. */
function culprit() {
  const m = /^(entities|routes|areas|formations|events)\[(\d+)\]/.exec(S.problem);
  return m && list(m[1])[m[2]] ? { kind: m[1], id: list(m[1])[m[2]].id } : null;
}

// --- Dosya ---

const empty = () => ({
  version: 1, name: 'Yeni senaryo', region: S.region.id, time: '2026-06-21T12:00', duration_s: 900,
  weather: { wind_from_deg: 330, wind_mps: 3, temperature_c: 22, ...SKIES['Açık'] }, routes: [], areas: [], formations: [], entities: [],
});
const mayLeave = () => !S.dirty || confirm('Kaydedilmemiş değişiklikler var. Vazgeçilsin mi?');

async function open(file) {
  try {
    S.doc = file ? await api('senaryo', { ad: file }) : empty();
  } catch (e) { return toast(e.message, true); }
  for (const x of list('events')) x.id ??= newId('events', 'olay');  // elle yazılan dosyada olmayabilir; seçmek için gerekir
  map.ready = true;
  Object.assign(S, { file, dirty: false, sel: null, draw: null, track: null, open: false, problem: '', undo: [], redo: [] });
  render();
  map.show(list('entities').concat(list('routes').flatMap((r) => r.points)).filter((p) => p.latitude !== undefined).map((p) => ({ lat: p.latitude, lon: p.longitude })));
  check();
}
/** Şablon, açık olan boş senaryonun içini doldurur. */
function begin(start) {
  const made = start.make(site(S.region, S.roads));
  change(() => Object.assign(S.doc, { name: start.name, ...made }));
  map.show(list('entities').concat(list('routes').flatMap((r) => r.points), list('areas').flatMap((a) => a.points)).filter((p) => p.latitude !== undefined).map(geo));
}
async function save() {
  const file = S.file || slug(S.doc.name);
  if (!file) { toast('Senaryoya bir ad verin', true); return false; }
  if (!S.file && S.files.some((f) => f.file === file) && !confirm(`"${S.doc.name}" adlı senaryo var. Üstüne yazılsın mı?`)) return false;
  try {
    await api('senaryo', { ad: file }, S.doc);
    S.file = file;
    S.dirty = false;
    S.files = await api('senaryolar');
    renderBar();
    toast('Kaydedildi');
    return true;
  } catch (e) { toast(e.message, true); return false; }
}
async function play() {
  if (S.dirty && !(await save())) return;
  try {
    await api('oynat', { ad: S.file }, {});
    toast('Unreal açılıyor; dünya yüklenene kadar bir iki dakika sürebilir');
  } catch (e) { toast(e.message, true); }
}

// --- Haritadan ekleme ---

const inside = (p) => {
  const b = S.region.bounds;
  if (p.lat > b.south && p.lat < b.north && p.lon > b.west && p.lon < b.east) return true;
  toast('Burası bölgenin dışında', true);
  return false;
};
const point = (p) => ({ latitude: +p.lat.toFixed(6), longitude: +p.lon.toFixed(6) });
const geo = (p) => ({ lat: p.latitude, lon: p.longitude });
/** Türün rotada olağan yüksekliği, m. */
const usual = (e) => (!e ? 1000 : { fixed_wing: typeOf(e).unmanned ? 1000 : 2000, helicopter: 150, multirotor: 60 }[typeOf(e).family] ?? 0);

/** what: 'entity' | 'route' | 'area' | 'point' | 'measure'. done, eklenen noktalarla çağrılır. */
function startDraw(what, label, done, extra = {}) {
  S.draw = { what, label, done, points: [], ...extra };
  render();
  map.canvas.focus();
}
function endDraw(finish) {
  const d = S.draw, least = { route: 1, area: 3 }[d.what] ?? 1;
  if (finish && d.points.length < least) return toast(d.what === 'area' ? 'Bölge için en az üç köşe gerekir' : 'En az bir nokta gerekir', true);
  S.draw = null;
  if (finish) d.done(d.points); else render();
}

function addEntity(type) {
  startDraw('entity', `${S.types.get(type).name}: haritada yerine tıklayın`, ([p]) => change(() => {
    const t = S.types.get(type), id = newId('entities', type + '_');
    const e = { id, name: `${t.name} ${id.split('_').pop()}`, type, side: 'mavi', ...point(p), heading_deg: 0 };
    if (t.family === 'fixed_wing') e.height_m = usual(e);
    list('entities').push(e);
    S.sel = { kind: 'entities', id };
  }));
}

function addRoute(entity) {
  const ground = entity && !flies(entity);
  const from = entity ? geo(entity) : null;
  startDraw('route', 'Rota noktalarına tıklayın', (points) => change(() => {
    const id = newId('routes', 'rota'), height = usual(entity);
    list('routes').push({ id, name: entity ? `${nameOf(entity)} rotası` : `Rota ${id.slice(4)}`, points: points.map((p) => ({ ...point(p), ...(height ? { height_m: height } : {}) })) });
    if (entity) (find('entities', entity.id).tasks ??= []).push({ type: 'rota', route: id });
    S.sel = { kind: 'routes', id };
  }), { from, roads: !!(ground && typeOf(entity).family === 'ground'), canRoad: !entity || ground });
}
function addArea(then) {
  startDraw('area', 'Bölgenin köşelerine tıklayın', (points) => change(() => {
    const id = newId('areas', 'bolge');
    list('areas').push({ id, name: `Bölge ${id.slice(5)}`, points: points.map(point) });
    if (then) then(id); else S.sel = { kind: 'areas', id };
  }));
}
function addEvent(type) {
  startDraw('point', `${HAPPENINGS[type].name}: haritada yerine tıklayın`, ([p]) => change(() => {
    const id = newId('events', 'olay');
    list('events').push({ id, name: HAPPENINGS[type].name, type, at_s: 30, ...point(p) });
    S.sel = { kind: 'events', id };
  }));
}
function addFormation() {
  const free = list('entities').filter((e) => !formationOf(e.id));
  if (free.length < 2) return toast('Kol için kolda olmayan en az iki varlık gerekir', true);
  const first = S.sel?.kind === 'entities' && free.find((e) => e.id === S.sel.id) || free[0];
  const like = free.filter((e) => e !== first && e.side === first.side && typeOf(e).family === typeOf(first).family);
  change(() => {
    const id = newId('formations', 'kol'), wing = typeOf(first).family === 'fixed_wing';
    list('formations').push({ id, name: `Kol ${id.slice(3)}`, shape: typeOf(first).family === 'ground' ? 'kol' : 'kama', spacing_m: wing ? 150 : flies(first) ? 60 : 30,
      members: [first, like[0] || free.find((e) => e !== first)].map((e) => e.id) });
    S.sel = { kind: 'formations', id };
  });
}

function clicked(x, y, p) {
  const d = S.draw;
  if (!d) {
    const hit = pick(x, y);
    S.sel = hit ? { kind: hit.kind, id: hit.id } : null;
    return render();
  }
  if (d.what !== 'measure' && !inside(p)) return;
  const last = d.points[d.points.length - 1] || d.from;
  if (d.roads && last) {
    const way = S.roads?.route(last, p, Math.max(400, 30 * map.metersPerPixel));
    if (!way) return toast('Buraya yoldan ulaşılamıyor; "Yolu izle" kapatılabilir', true);
    d.points.push(...way);
  } else {
    if (d.points.length && Math.hypot(...map.toScreen(last.lat, last.lon).map((v, i) => v - [x, y][i])) < 3) return;  // çift tıklamanın ikincisi
    d.points.push(p);
  }
  if (d.what === 'entity' || d.what === 'point') return endDraw(true);
  renderHint();
  map.draw();
}

// --- Haritada seçme ve taşıma ---

/** Kolda yeri hesaplanan varlık, kolun önündekine göre durur; çekirdek de aynı kuralla yerleştirir. */
function placeOf(e) {
  const f = formationOf(e.id), slot = f && f.place !== false ? f.members.indexOf(e.id) : 0;
  const lead = slot > 0 && find('entities', f.members[0]);
  if (!lead || lead.latitude === undefined) return { at: geo(e), heading: e.heading_deg || 0, fixed: false };
  const rank = Math.floor((slot + 1) / 2), side = slot % 2 ? 1 : -1;
  const [ahead, right] = { kol: [-slot, 0], hat: [0, side * rank], kama: [-rank, side * rank], kademe_sag: [-slot, slot], kademe_sol: [-slot, -slot] }[f.shape || 'kama'];
  const heading = lead.heading_deg || 0;
  return { at: move(move(geo(lead), heading, ahead * f.spacing_m), heading + 90, right * f.spacing_m), heading, fixed: true };
}
function pick(x, y) {
  const near = (p, r) => { const [a, b] = map.toScreen(p.lat, p.lon); return Math.hypot(a - x, b - y) < r; };
  if (S.sel?.kind === 'routes' || S.sel?.kind === 'areas') {
    const i = find(S.sel.kind, S.sel.id)?.points.findIndex((p) => near(geo(p), 8)) ?? -1;
    if (i >= 0) return { ...S.sel, index: i };
  }
  for (const e of [...list('entities')].reverse()) {
    const { at, fixed } = placeOf(e);
    if (at.lat !== undefined && near(at, 18)) return { kind: 'entities', id: e.id, fixed };
  }
  for (const x of [...list('events')].reverse()) if (near(geo(x), 14)) return { kind: 'events', id: x.id };
  for (const kind of ['routes', 'areas'])
    for (const item of list(kind)) {
      const p = item.points.map((q) => map.toScreen(q.latitude, q.longitude));
      if (kind === 'areas' || item.loop) p.push(p[0]);
      for (let i = 1; i < p.length; ++i) {
        const [ax, ay] = p[i - 1], [bx, by] = p[i], l = (bx - ax) ** 2 + (by - ay) ** 2;
        const t = l ? Math.max(0, Math.min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / l)) : 0;
        if (Math.hypot(ax + t * (bx - ax) - x, ay + t * (by - ay) - y) < 6) return { kind, id: item.id };
      }
      if (kind === 'routes' && near(geo(item.points[0]), 8)) return { kind, id: item.id };
    }
  return null;
}
function grab(x, y) {
  if (S.draw) return null;
  const hit = pick(x, y);
  if (!hit || hit.fixed || (!['entities', 'events'].includes(hit.kind) && hit.index === undefined)) return null;
  const before = JSON.stringify(S.doc), item = find(hit.kind, hit.id), target = hit.index === undefined ? item : item.points[hit.index];
  const from = point(geo(target));
  return {
    move: (p) => { S.track = null; Object.assign(target, point(p)); },
    end: () => {
      S.sel = { kind: hit.kind, id: hit.id };
      if (!inside(geo(target))) { Object.assign(target, from); return render(); }
      S.undo.push(before);
      S.redo = [];
      touched();
    },
  };
}

// --- Haritaya çizim ---

function paint(g) {
  const line = (points, close) => {
    g.beginPath();
    points.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](...map.toScreen(p.lat, p.lon)));
    if (close) g.closePath();
  };
  const label = (words, x, y, color = '#fff') => {
    g.font = '600 12px "Segoe UI", sans-serif';
    g.lineWidth = 3;
    g.strokeStyle = 'rgba(6, 10, 15, .85)';
    g.strokeText(words, x, y);
    g.fillStyle = color;
    g.fillText(words, x, y);
  };
  g.lineJoin = g.lineCap = 'round';
  paintRoads(g);
  const b = S.region.bounds;
  g.setLineDash([6, 6]);
  g.lineWidth = 1;
  g.strokeStyle = 'rgba(255, 255, 255, .4)';
  line([{ lat: b.south, lon: b.west }, { lat: b.north, lon: b.west }, { lat: b.north, lon: b.east }, { lat: b.south, lon: b.east }], true);
  g.stroke();
  g.setLineDash([]);
  for (const airport of S.region.airports)
    for (const strip of airport.runways) {
      line(strip.ends.map(geo));
      g.lineWidth = Math.max(3, strip.width_m / map.metersPerPixel);
      g.strokeStyle = '#f3f6fa';
      g.stroke();
      if (map.zoom > 12.5) for (const e of strip.ends) label(e.name, ...map.toScreen(e.latitude, e.longitude).map((v, i) => v + [8, 4][i]), '#d6e2ef');
    }

  for (const a of list('areas')) {
    const on = S.sel?.id === a.id;
    line(a.points.map(geo), true);
    g.fillStyle = zoned(a) ? 'rgba(150, 175, 210, .28)' : 'rgba(128, 224, 255, .1)';
    g.fill();
    g.lineWidth = on ? 3 : 1.6;
    g.strokeStyle = zoned(a) ? '#b9cbe2' : CONTROL;
    if (zoned(a)) g.setLineDash([8, 6]);
    g.stroke();
    g.setLineDash([]);
    const middle = map.toScreen(a.points.reduce((s, p) => s + p.latitude, 0) / a.points.length, a.points.reduce((s, p) => s + p.longitude, 0) / a.points.length);
    label(zoned(a) ? nameOf(a) : `AO ${nameOf(a)}`, middle[0] - 20, middle[1], zoned(a) ? '#d5e2f3' : CONTROL);
    if (on) a.points.forEach((p) => dot(g, p, '#fff', 5));
  }
  for (const r of list('routes')) {
    const on = S.sel?.id === r.id;
    line(r.points.map(geo), r.loop);
    g.lineWidth = on ? 3.5 : 2;
    g.strokeStyle = on ? '#fff' : CONTROL;
    g.stroke();
    // Yolu izleyen rotanın noktaları dönemeçlerdir, geçiş noktası değil.
    if (r.points.length < 12) r.points.forEach((p) => put(g, WAYPOINT, ...map.toScreen(p.latitude, p.longitude), { size: on ? 20 : 15, monoColor: on ? '#fff' : CONTROL }));
    else if (on) r.points.forEach((p) => dot(g, p, CONTROL, 4));
    if (on || map.zoom > 11) label(`ROUTE ${nameOf(r)}`, ...map.toScreen(r.points[0].latitude, r.points[0].longitude).map((v, i) => v + [12, -12][i]), CONTROL);
  }
  for (const x of list('events')) happening(g, x, label);
  if (S.track) paintTracks(g, line);
  for (const e of list('entities')) {
    if (S.track?.now?.[e.id]) continue;
    const { at, heading } = placeOf(e);
    if (at.lat !== undefined) entity(g, e, at, heading);
  }
  if (S.draw?.what === 'measure') paintMeasure(g, line, label);
  else if (S.draw) {
    const points = S.draw.from ? [S.draw.from, ...S.draw.points] : [...S.draw.points];
    if (S.draw.mouse && !S.draw.roads && ['route', 'area'].includes(S.draw.what)) points.push(S.draw.mouse);
    line(points, S.draw.what === 'area');
    g.lineWidth = 2.5;
    g.strokeStyle = '#fff';
    g.setLineDash([7, 5]);
    g.stroke();
    g.setLineDash([]);
    S.draw.points.slice(-400).forEach((p) => dot(g, point(p), '#fff', 3));
  }
}
/** Ölçü: her ayağın uzunluğu ve yönü kendi üstünde yazar. */
function paintMeasure(g, line, label) {
  const points = [...S.draw.points, ...(S.draw.mouse && S.draw.points.length ? [S.draw.mouse] : [])];
  line(points);
  g.lineWidth = 2;
  g.strokeStyle = '#ffd166';
  g.stroke();
  points.forEach((p, i) => {
    dot(g, point(p), '#ffd166', 3);
    if (!i) return;
    const a = map.toScreen(points[i - 1].lat, points[i - 1].lon), b = map.toScreen(p.lat, p.lon), length = distance(points[i - 1], p);
    if (Math.hypot(b[0] - a[0], b[1] - a[1]) > 40) label(`${length < 1000 ? Math.round(length) + ' m' : (length / 1000).toFixed(2) + ' km'}  ${String(Math.round(bearing(points[i - 1], p)) % 360).padStart(3, '0')}°`, (a[0] + b[0]) / 2 + 8, (a[1] + b[1]) / 2 - 6, '#ffd166');
  });
}
// APP-6: kendi tarafının denetim çizgileri mavidir.
const CONTROL = '#80e0ff';
const zoned = (a) => (S.doc.weather?.zones || []).some((z) => z.area === a.id);
function dot(g, p, color, r) {
  g.beginPath();
  g.arc(...map.toScreen(p.latitude, p.longitude), r, 0, 7);
  g.fillStyle = color;
  g.fill();
  g.lineWidth = 1.5;
  g.strokeStyle = '#0a0f14';
  g.stroke();
}
function paintRoads(g) {
  if (!S.roads || map.zoom < 9.5) return;
  const most = map.zoom < 11 ? 1 : map.zoom < 12.5 ? 3 : map.zoom < 14 ? 5 : 6;
  const low = map.toGeo(0, map.height), high = map.toGeo(map.width, 0);
  g.strokeStyle = 'rgba(255, 240, 205, .5)';
  for (let c = most; c >= 0; --c) {
    g.beginPath();
    for (const road of S.roads.roads) {
      if (road.c !== c || road.box[0] > high.lat || road.box[2] < low.lat || road.box[1] > high.lon || road.box[3] < low.lon) continue;
      road.p.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](...map.toScreen(p[0], p[1])));
    }
    g.lineWidth = c < 2 ? 2.2 : c < 4 ? 1.4 : 0.8;
    g.stroke();
  }
}
// Simge dönmez; gidiş yönünü altındaki ok, adı ve değerleri standarttaki yerleri gösterir.
function entity(g, e, at, heading, values) {
  const [x, y] = map.toScreen(at.lat, at.lon), on = S.sel?.id === e.id, f = formationOf(e.id);
  if (on) {
    g.beginPath();
    g.arc(x, y, 24, 0, 7);
    g.fillStyle = 'rgba(255, 255, 255, .28)';
    g.fill();
  }
  const named = on || map.zoom > 12.5 || !f || f.members[0] === e.id;
  put(g, codeOf(e), x, y, { direction: (Math.round(heading / 5) * 5 + 360) % 360, ...(named ? { uniqueDesignation: nameOf(e), infoColor: COLORS[e.side] ?? COLORS.tarafsiz } : {}), ...(on ? values : {}) });
}
const codeOf = (e) => sidc(typeOf(e).symbol, e.side);
/** Önizleme oynarken yalnızca o anda süren olay canlı durur. */
function happening(g, x, label) {
  const [px, py] = map.toScreen(x.latitude, x.longitude), on = S.sel?.id === x.id, kind = HAPPENINGS[x.type];
  const since = S.track && (S.track.time - x.at_s) % (x.every_s || Infinity);
  g.globalAlpha = !S.track || (S.track.time >= x.at_s && since < (x.duration_s ?? kind?.lasts ?? 12)) || on ? 1 : 0.4;
  if (x.type === 'sis_perdesi') {
    const r = (x.size_m ?? 32) / map.metersPerPixel, way = ((x.heading_deg || 0) - 90) * Math.PI / 180;
    g.beginPath();
    g.arc(px, py, Math.max(r, 16), way - 0.95, way + 0.95);
    g.lineWidth = Math.max(3, 14 / map.metersPerPixel);
    g.strokeStyle = 'rgba(255, 255, 255, .75)';
    g.stroke();
  }
  if (x.type === 'aniz_yangini') {
    // Yakılan çizgi rüzgâra diktir; alev rüzgârın gittiği yana ilerler.
    const long = (x.size_m ?? 150) / map.metersPerPixel, half = (x.width_m ?? 40) / 2 / map.metersPerPixel;
    g.save();
    g.translate(px, py);
    g.rotate(((S.doc.weather?.wind_from_deg ?? 0) + 180) * Math.PI / 180);
    g.beginPath();
    g.moveTo(-half, 0);
    g.quadraticCurveTo(-half - long * 0.32, -long * 0.7, 0, -long);
    g.quadraticCurveTo(half + long * 0.32, -long * 0.7, half, 0);
    g.closePath();
    g.fillStyle = 'rgba(20, 16, 14, .45)';
    g.fill();
    g.lineWidth = 2;
    g.strokeStyle = 'rgba(255, 130, 40, .9)';
    g.stroke();
    g.restore();
  }
  put(g, EVENTS[x.type] ?? EVENTS.toz_hortumu, px, py, { size: on ? 28 : 21 });
  if (on || map.zoom > 12 || x.type === 'aydinlatma') label(`${nameOf(x)} ${minutes(x.at_s)}`, px + (on ? 25 : 19), py + 4, '#ffff80');
  g.globalAlpha = 1;
}

// --- Önizleme ---

function preview() {
  S.open = !S.open;
  if (S.open) run(true);
  else { S.track = null; render(); }
}
/** Çekirdek senaryoyu baştan sona koşar. Önizleme açıkken yapılan değişiklikten sonra kendiliğinden yinelenir, zaman yerinde kalır. */
async function run(play = false) {
  if (S.running) { S.again = true; return; }
  S.running = true;
  const doc = JSON.stringify(S.doc);
  renderBar();
  renderPreview();
  try {
    const answer = await api('dene', {}, { scenario: S.doc, seconds: S.doc.duration_s || 600 });
    if (answer.error) { S.problem = answer.error; toast(answer.error, true); }
    else if (S.open && doc === JSON.stringify(S.doc)) S.track = { ...answer, time: Math.min(S.time || 0, answer.seconds), playing: play };
  } catch (e) { toast(e.message, true); S.open = false; }
  S.running = false;
  const again = S.again && S.open && !S.track && !S.problem;
  S.again = false;
  if (again) return run(play);
  render();
  if (S.track?.playing) requestAnimationFrame(advance);
}
let lastFrame = 0, chart = null;
function seek(time) {
  S.track.time = S.time = time;
  chart?.move(time);
  const clock = $('preview').querySelector('output b');
  if (clock) clock.textContent = minutes(time);
  map.draw();
}
function advance(now) {
  const t = S.track;
  if (!t || !t.playing) { lastFrame = 0; return; }
  const time = t.time + (lastFrame ? ((now - lastFrame) / 1000) * (S.rate || Math.max(1, t.seconds / 45)) : 0);
  lastFrame = now;
  seek(Math.min(time, t.seconds));
  if (time >= t.seconds) { t.playing = false; renderPreview(); }
  requestAnimationFrame(advance);
}
function paintTracks(g, line) {
  const t = S.track;
  t.now = {};
  for (const e of list('entities')) {
    const points = t.tracks[e.id];
    if (!points?.length) continue;
    const i = Math.max(1, points.findIndex((p) => p[0] >= t.time)) || 1, a = points[i - 1], b = points[Math.min(i, points.length - 1)];
    const k = b[0] > a[0] ? Math.min(1, Math.max(0, (t.time - a[0]) / (b[0] - a[0]))) : 1, mix = (n) => a[n] + (b[n] - a[n]) * k;
    const at = { lat: mix(1), lon: mix(2) };
    const past = points.filter((p) => p[0] < t.time).map((p) => ({ lat: p[1], lon: p[2] }));
    line([...past, at]);
    g.lineWidth = 2;
    g.strokeStyle = COLORS[e.side] || COLORS.tarafsiz;
    g.stroke();
    t.now[e.id] = at;
    const turn = ((b[4] - a[4] + 540) % 360) - 180;
    entity(g, e, at, a[4] + turn * k, { speed: `${Math.round(mix(5) * 3.6)} km/sa`, altitudeDepth: `${Math.round(mix(3))} m` });
  }
}

// --- Ekran ---

function render() {
  if (!S.doc) return;
  renderBar();
  renderLeft();
  renderRight();
  renderTools();
  renderHint();
  renderPreview();
  map.canvas.classList.toggle('draw', !!S.draw);
  map.draw();
}

function renderBar() {
  if ($('scenario').hidden) return;
  const has = S.doc.entities?.length > 0;
  $('bar').replaceChildren(
    select(S.file, [['', S.file ? 'Yeni senaryo…' : nameOf(S.doc)], ...S.files.map((f) => [f.file, f.name])], (file) => { if (mayLeave()) open(file); else renderBar(); }),
    h('button', { onclick: () => undo(), disabled: !S.undo.length, title: 'Ctrl+Z' }, 'Geri al'),
    h('button', { onclick: () => undo(S.redo, S.undo), disabled: !S.redo.length, title: 'Ctrl+Y' }, 'Yinele'),
    h('button', { onclick: save, disabled: !S.dirty && !!S.file, title: 'Ctrl+S' }, S.dirty ? 'Kaydet •' : 'Kaydet'),
    h('button', { onclick: preview, disabled: !has || (!!S.problem && !S.open) || S.running }, S.running ? 'Hesaplanıyor…' : S.open ? 'Önizlemeyi kapat' : 'Önizle'),
    h('button', { class: 'main', onclick: play, disabled: !has || !!S.problem }, "Unreal'de oynat"));
}

function renderTools() {
  const d = S.draw?.what;
  $('tools').replaceChildren(
    h('button', { class: d === 'entity' ? 'on' : '', onclick: () => { S.draw = null; S.sel = { kind: 'catalog' }; render(); } }, '+ Varlık'),
    h('button', { class: d === 'route' ? 'on' : '', onclick: () => addRoute(null) }, '+ Rota'),
    h('button', { class: d === 'area' ? 'on' : '', onclick: () => addArea() }, '+ Bölge'),
    h('button', { onclick: addFormation }, '+ Kol'),
    h('button', { class: S.sel?.kind === 'happenings' ? 'on' : '', onclick: () => { S.draw = null; S.sel = { kind: 'happenings' }; render(); } }, '+ Olay'),
    h('button', { class: d === 'measure' ? 'on' : '', title: 'Uzaklık ve yön', onclick: () => (d === 'measure' ? endDraw(false) : startDraw('measure', 'Ölçülecek noktalara tıklayın', () => {})) }, 'Ölç'));
}
function renderHint() {
  const d = S.draw;
  if (!d) return $('hint').replaceChildren();
  const many = d.what === 'route' || d.what === 'area';
  const length = d.points.slice(1).reduce((sum, p, i) => sum + distance(d.points[i], p), 0);
  $('hint').replaceChildren(d.label + (length > 0 ? ` (${(length / 1000).toFixed(1)} km)` : ''),
    d.canRoad && S.roads ? h('label', { class: 'unit' }, h('input', { type: 'checkbox', checked: d.roads, onchange: (e) => { d.roads = e.target.checked; map.canvas.focus(); } }), 'Yolu izle') : null,
    many ? h('button', { class: 'main', onclick: () => endDraw(true) }, 'Bitir') : null, h('button', { onclick: () => endDraw(false) }, d.what === 'measure' ? 'Kapat' : 'Vazgeç'));
}
function toggle() {
  const t = S.track;
  if (!t) return;
  if (t.time >= t.seconds) t.time = 0;
  t.playing = !t.playing;
  renderPreview();
  if (t.playing) requestAnimationFrame(advance);
}
function renderPreview() {
  const t = S.track, box = $('preview');
  if (!S.open) { chart = null; return box.replaceChildren(); }
  // Yeniden hesaplanırken eski çizelge soluk durur; ekran zıplamasın.
  if (!t) {
    if (!box.childElementCount) box.append(h('div', { class: 'play' }, h('span', { class: 'note' }, 'Senaryo baştan sona hesaplanıyor…')));
    else { box.classList.toggle('stale', true); const clock = box.querySelector('output'); if (clock) clock.textContent = S.problem ? 'Senaryoda sorun var' : 'Yenileniyor…'; }
    return;
  }
  box.classList.toggle('stale', false);
  const zones = (S.doc.weather?.zones || []).map((z) => ({ name: z.name || 'Hava bölgesi', points: find('areas', z.area)?.points || [] }));
  const labelOf = (p, e) => {
    if (p.task < 0) return `Tepki: ${TASKS[p.status.slice(7)] ?? p.status.slice(7)}`;
    const task = e.tasks?.[p.task], target = task?.route ? find('routes', task.route) : task?.area ? find('areas', task.area) : null;
    return target ? nameOf(target) : { bitti: 'Bitti', 'görevsiz': 'Görevsiz' }[p.status] ?? TASKS[p.status] ?? p.status;
  };
  chart = timeline({ answer: t, entities: list('entities'), zones, selected: S.sel?.kind === 'entities' ? S.sel.id : null, flies, nameOf, badgeOf: (e) => badge(codeOf(e)), labelOf,
    onSeek: (time) => { if (t.playing) toggle(); seek(time); }, onSelect: (id) => { S.sel = { kind: 'entities', id }; render(); } });
  const top = box.querySelector('.rows')?.scrollTop ?? 0;
  box.replaceChildren(h('div', { class: 'play' }, h('button', { class: 'main', onclick: toggle, title: 'Boşluk tuşu' }, t.playing ? 'Durdur' : 'Oynat'),
    h('output', {}, h('b', {}, minutes(t.time)), ` / ${minutes(t.seconds)}`), h('select', { 'aria-label': 'Oynatma hızı', onchange: (e) => { S.rate = +e.target.value; } }, [[0, 'Hızlı'], [1, '1×'], [5, '5×'], [20, '20×'], [60, '60×']].map(([v, l]) => h('option', { value: v, selected: v === S.rate }, l))),
    h('span', { class: 'grow' }), h('button', { class: 'quiet', onclick: preview }, 'Kapat')), chart.box, chart.findings ?? '');
  box.querySelector('.rows').scrollTop = top;
  chart.move(t.time);
}

function renderLeft() {
  const bad = culprit();
  const row = (kind, x, mark, side) => h('div', { class: 'row' + (S.sel?.id === x.id ? ' on' : '') + (bad?.id === x.id ? ' bad' : ''), tabindex: 0, role: 'button',
    onkeydown: (e) => { if (e.key === 'Enter') e.currentTarget.click(); },
    ondblclick: () => { const p = kind === 'entities' ? [placeOf(x).at] : kind === 'formations' ? x.members.map((m) => placeOf(find('entities', m)).at) : kind === 'events' ? [geo(x)] : x.points.map(geo); map.show(p); },
    onclick: () => { S.sel = { kind, id: x.id }; render(); } }, mark, h('span', { class: 'grow' }, nameOf(x)), h('small', {}, side));
  const section = (title, kind, add, hint, mark, side) => [h('h2', {}, title, h('button', { class: 'quiet', onclick: add, 'aria-label': title + ' ekle' }, '+ Ekle')),
    list(kind).length ? list(kind).map((x) => row(kind, x, mark(x), side(x))) : h('div', { class: 'note' }, hint)];
  const box = (color) => h('span', { class: 'dot', style: `background:${color}` });
  const D = S.doc, top = $('left').scrollTop;
  $('left').replaceChildren(
    ...[S.problem ? h('div', { class: 'problem', onclick: () => { if (bad) { S.sel = bad; render(); } } }, S.problem) : null].filter(Boolean),
    h('h2', {}, 'Senaryo'),
    field('Ad', text(D.name, (v) => change(() => { D.name = v || 'Adsız'; }))),
    field('Başlangıç', h('input', { type: 'datetime-local', value: D.time, onchange: (e) => e.target.value && change(() => { D.time = e.target.value.slice(0, 16); }) })),
    field('Süre', number(D.duration_s ? D.duration_s / 60 : undefined, (v) => change(() => set(D, 'duration_s', v && v * 60)), { unit: 'dk', min: 1, max: 60, hint: 'süresiz' })),
    h('div', { class: 'row' + (S.sel?.kind === 'weather' ? ' on' : ''), tabindex: 0, role: 'button', onclick: () => { S.sel = { kind: 'weather' }; render(); } }, h('span', { class: 'grow' }, 'Hava'), h('small', {}, skyName(D.weather || {}) + (D.weather?.zones?.length ? ` + ${D.weather.zones.length} bölge` : ''))),
    ...section('Varlıklar', 'entities', () => { S.sel = { kind: 'catalog' }; render(); }, 'Uçak, araç veya kişi ekleyin.', (e) => badge(codeOf(e)), (e) => typeOf(e).name).flat(),
    ...section('Rotalar', 'routes', () => addRoute(null), 'Varlığı seçip "Rota çiz" demek de olur.', () => box(CONTROL), (r) => `${r.points.length} nokta`).flat(),
    ...section('Bölgeler', 'areas', () => addArea(), 'Görev veya hava bölgesi.', (a) => box(zoned(a) ? '#b9cbe2' : CONTROL), () => '').flat(),
    ...section('Kollar', 'formations', addFormation, 'Birlikte giden varlıklar.', () => box('#c9a4ff'), (f) => `${f.members.length} varlık`).flat(),
    ...section('Olaylar', 'events', () => { S.sel = { kind: 'happenings' }; render(); }, 'Yangın, duman, sis perdesi, patlama.', (x) => badge(EVENTS[x.type] ?? EVENTS.toz_hortumu), (x) => minutes(x.at_s)).flat());
  $('left').scrollTop = top;
}

const PANELS = { entities: entityPanel, routes: routePanel, areas: areaPanel, formations: formationPanel, events: eventPanel, happenings: happeningsPanel, weather: weatherPanel, catalog: catalogPanel };
function renderRight() {
  const sel = S.sel, item = sel?.id ? find(sel.kind, sel.id) : null, top = renderRight.for === JSON.stringify(sel) ? $('right').scrollTop : 0;
  if (sel?.id && !item) S.sel = null;
  renderRight.for = JSON.stringify(sel);
  $('right').replaceChildren(...(S.sel ? PANELS[sel.kind](item) : !list('entities').length ? startPanel() : [h('div', { class: 'note' }, 'Haritadan veya soldaki listeden bir şey seçin.'), h('div', { class: 'note' }, 'Fare: tutup kaydırın, tekerlekle yaklaşın. Listede çift tıklamak haritayı oraya götürür.')]).flat(Infinity).filter(Boolean));
  $('right').scrollTop = top;
}
const removeButton = (kind, item, label = 'Sil') => h('button', { onclick: () => remove(kind, item.id), title: 'Delete' }, label);

function startPanel() {
  const ready = STARTS.filter((x) => x.needs.every((id) => S.types.has(id)));
  return [h('h2', {}, 'Hazır başlangıçlar'), h('div', { class: 'note' }, 'Birini seçip değiştirin ya da "+ Varlık" ile sıfırdan kurun.'),
    ready.map((x) => h('button', { class: 'start', disabled: x.roads && !S.roads, onclick: () => begin(x) }, h('b', {}, x.name), h('small', {}, x.about)))];
}
function catalogPanel() {
  const box = h('div');
  const input = h('input', { type: 'search', placeholder: 'Tür ara: F-16, kamyon, asker…', oninput: fill });
  function fill() {
    const words = input.value.toLocaleLowerCase('tr').split(/\s+/).filter(Boolean), groups = new Map();
    for (const t of S.types.values()) {
      if (t.error || !words.every((w) => `${t.name} ${t.id} ${familyOf(t)}`.toLocaleLowerCase('tr').includes(w))) continue;
      const g = t.own ? 'Kendi modellerim' : familyOf(t);
      groups.set(g, [...(groups.get(g) || []), t]);
    }
    const order = ['Kendi modellerim', 'Uçak', 'İnsansız uçak', 'Helikopter', 'Çok rotorlu', 'Kara aracı', 'İnsan'];
    box.replaceChildren(...order.filter((g) => groups.has(g)).flatMap((g) => [h('h2', {}, g), ...groups.get(g).map((t) => h('div', { class: 'row', tabindex: 0, role: 'button', onkeydown: (e) => { if (e.key === 'Enter') addEntity(t.id); }, onclick: () => addEntity(t.id) }, badge(sidc(t.symbol, 'mavi')), h('span', { class: 'grow' }, t.name)))]));
    if (!groups.size) box.replaceChildren(h('div', { class: 'note' }, 'Eşleşen tür yok.'));
  }
  fill();
  setTimeout(() => input.focus());
  return [h('h2', {}, 'Varlık ekle'), input, box];
}

function entityPanel(e) {
  const t = typeOf(e), f = formationOf(e.id), slot = f ? f.members.indexOf(e.id) : 0, follows = slot > 0 && f.place !== false;
  const up = e.height_m ?? (e.altitude_m !== undefined ? e.altitude_m : 0), air = up > 0;
  const strips = S.region.airports.flatMap((a) => a.runways.flatMap((r) => r.ends.map((end, i) => ({ name: `${a.id}/${end.name}`, at: geo(end), heading: bearing(geo(end), geo(r.ends[1 - i])) }))));
  const start = follows ? [h('div', { class: 'note' }, `Başlangıcı "${nameOf(f)}" kolundaki yerinden gelir.`)] : [
    flies(e) ? field('Durumu', segments(air ? 'air' : 'ground', [['ground', 'Yerde'], ['air', 'Havada']], (v) => change(() => { delete e.altitude_m; set(e, 'height_m', v === 'air' ? usual(e) : undefined); if (v === 'ground') delete e.speed_mps; }))) : null,
    flies(e) && air ? field(e.altitude_m !== undefined ? 'Denizden' : 'Yerden', number(up, (v) => change(() => { delete e.altitude_m; e.height_m = v || usual(e); }), { unit: 'm', min: 5, max: 15000 })) : null,
    field('Yön', number(e.heading_deg ?? 0, setter(e, 'heading_deg'), { unit: '°', min: 0, max: 360 })),
    flies(e) && air ? field('Hız', number(e.speed_mps && Math.round(e.speed_mps * 3.6), setter(e, 'speed_mps', 3.6), { unit: 'km/sa', min: 0, max: 2500, hint: 'olağan' })) : null,
    t.family === 'human' ? null : field('Yakıt', number(Math.round((e.fuel ?? 0.7) * 100), setter(e, 'fuel', 100), { unit: '%', min: 0, max: 100 })),
    t.family === 'fixed_wing' ? field('Pistte başlat', select('', [['', 'pist seçin'], ...strips.map((s) => [s.name, s.name])], (name) => {
      const s = strips.find((x) => x.name === name);
      if (!s) return;
      change(() => {
        // Eşiğin biraz içinden: burun pist doğrultusunda.
        Object.assign(e, point(move(s.at, s.heading, 40)), { heading_deg: Math.round(s.heading * 10) / 10 });
        for (const k of ['height_m', 'altitude_m', 'speed_mps']) delete e[k];
        if (e.tasks?.[0]?.type !== 'kalkis') (e.tasks ??= []).unshift({ type: 'kalkis', runway: name, height_m: 300 });
        else e.tasks[0].runway = name;
      });
    })) : null];
  return [
    h('h2', {}, t.name),
    field('Ad', text(e.name, (v) => change(() => set(e, 'name', v)))),
    field('Tür', select(e.type, [...S.types.values()].filter((x) => x.family === t.family && !x.error).map((x) => [x.id, x.name]), (v) => change(() => { e.type = v; delete e.fit; }))),
    h('div', { style: 'margin:8px 0' }, segments(e.side || 'tarafsiz', SIDES, (v) => change(() => { e.side = v; }))),
    h('h2', {}, 'Başlangıç'), start,
    h('h2', {}, 'Görevler'),
    (e.tasks || []).map((task, i) => taskCard(e, task, { index: i, of: e.tasks })),
    !e.tasks?.length ? h('div', { class: 'note' }, slot > 0 ? 'Görev verilmezse kolun önündekini izler.' : 'Görev verilmezse olduğu yerde bekler; uçak daire çizer.') : null,
    h('div', { class: 'acts' }, h('button', { onclick: () => addRoute(e) }, 'Rota çiz'), addMenu('+ Görev', taskChoices(e), (type) => change(() => (e.tasks ??= []).push(newTask(type, e))))),
    h('h2', {}, 'Tepkiler'),
    (e.reactions || []).map((r, i) => reactionCard(e, r, i)),
    !e.reactions?.length ? h('div', { class: 'note' }, 'Bir şey olunca görevi keser, bitince kaldığı yerden sürdürür.') : null,
    h('div', { class: 'acts' }, h('button', { onclick: () => {
      const other = list('entities').find((x) => x.id !== e.id && x.side !== e.side) || list('entities').find((x) => x.id !== e.id);
      change(() => (e.reactions ??= []).push(other ? { when: { near: other.id, within_m: flies(e) ? 6000 : 500 }, do: { type: 'kacin', from: other.id } } : { when: { after_s: 60 }, do: { type: 'kacin' } }));
    } }, '+ Tepki')),
    h('h2', {}), h('div', { class: 'acts' }, h('button', { onclick: () => change(() => {
      const id = newId('entities', e.type + '_'), copy = { ...structuredClone(e), id, name: `${t.name} ${id.split('_').pop()}`, ...point(move(placeOf(e).at, placeOf(e).heading + 90, Math.max(60, 40 * map.metersPerPixel))) };
      list('entities').push(copy);
      S.sel = { kind: 'entities', id };
    }) }, 'Çoğalt'), removeButton('entities', e)),
  ];
}
function addMenu(label, choices, add) {
  return h('select', { style: 'width:auto', 'aria-label': label, onchange: (ev) => { const v = ev.target.value; ev.target.value = ''; if (v) add(v); } }, h('option', { value: '' }, label), choices.map(([v, l]) => h('option', { value: v }, l)));
}
function taskChoices(e) {
  const not = [flies(e) ? null : 'kalkis', flies(e) ? null : 'inis', list('routes').length ? null : 'rota', list('areas').length ? null : 'bolge', list('entities').length > 1 ? null : 'kol'];
  return Object.entries(TASKS).filter(([k]) => !not.includes(k));
}
function newTask(type, e) {
  return {
    rota: () => ({ type, route: list('routes')[0].id }), bolge: () => ({ type, area: list('areas')[0].id, ...(flies(e) ? { height_m: Math.min(usual(e), 800) } : { height_m: 0 }) }), bekle: () => ({ type, seconds: 60 }),
    kol: () => ({ type, leader: list('entities').find((x) => x.id !== e.id).id, shape: 'kama', spacing_m: flies(e) ? 150 : 30 }), kacin: () => ({ type, manoeuvre: 'sert_donus', seconds: 12 }),
    kalkis: () => ({ type, height_m: typeOf(e).family === 'fixed_wing' ? 300 : 40 }), inis: () => ({ type }), dur: () => ({ type, seconds: 30 }),
  }[type]();
}

function taskFields(e, t) {
  const seconds = (hint) => field('Süre', number(t.seconds, setter(t, 'seconds'), { unit: 's', min: 1, max: 100000, hint }));
  const speed = () => field('Hız', number(t.speed_mps && Math.round(t.speed_mps * 3.6), setter(t, 'speed_mps', 3.6), { unit: 'km/sa', min: 1, max: 2500, hint: 'olağan' }));
  const strip = () => typeOf(e).family === 'fixed_wing' ? field('Pist', select(t.runway || '', [['', 'en yakın'], ...S.region.airports.flatMap((a) => a.runways.flatMap((r) => r.ends.map((x) => [`${a.id}/${x.name}`, `${a.id}/${x.name}`])))], setter(t, 'runway'))) : null;
  const place = (label, none) => field(label, h('button', { onclick: () => startDraw('point', 'Yerine tıklayın', ([p]) => change(() => Object.assign(t, point(p), t.type === 'bekle' && flies(e) ? { height_m: t.height_m ?? usual(e) } : {}))) }, t.latitude === undefined ? none : `${t.latitude.toFixed(4)}, ${t.longitude.toFixed(4)}`));
  return {
    rota: () => [field('Rota', select(t.route, options('routes'), setter(t, 'route'))), speed(),
      flies(e) ? field('Araziden en az', number(t.clearance_m, setter(t, 'clearance_m'), { unit: 'm', min: 5, max: 5000, hint: 'güvenli' })) : null],
    bolge: () => [field('Bölge', select(t.area, options('areas'), setter(t, 'area'))), field('Nasıl', select(t.pattern || 'tarama', [['tarama', 'Şerit şerit tara'], ['cevre', 'Çevresini dolaş']], setter(t, 'pattern'))),
      flies(e) ? field('Yerden', number(t.height_m ?? 300, setter(t, 'height_m'), { unit: 'm', min: 5, max: 15000 })) : null,
      (t.pattern || 'tarama') === 'tarama' ? field('Şerit aralığı', number(t.spacing_m, setter(t, 'spacing_m'), { unit: 'm', min: 5, max: 20000, hint: 'kendiliğinden' })) : null, seconds('bitene kadar'), speed()],
    bekle: () => [place('Yer', 'Bulunduğu yer'), flies(e) && t.latitude !== undefined ? field('Yerden', number(t.height_m, setter(t, 'height_m'), { unit: 'm', min: 5, max: 15000 })) : null, seconds('sürekli')],
    kol: () => [field('Kimi', select(t.leader, options('entities', e.id), setter(t, 'leader'))), field('Biçim', select(t.shape || 'kama', SHAPES, setter(t, 'shape'))), field('Aralık', number(t.spacing_m ?? 50, setter(t, 'spacing_m'), { unit: 'm', min: 2, max: 5000 })), field('Sırası', number(t.slot ?? 1, setter(t, 'slot'), { min: 1, max: 200, step: 1 })), seconds('sürekli')],
    kacin: () => [field('Manevra', select(t.manoeuvre || 'sert_donus', [['sert_donus', 'Sert dönüş'], ['zikzak', 'Zikzak'], ['dalis', 'Dalış'], ['uzaklas', 'Uzaklaş']], setter(t, 'manoeuvre'))), field('Kimden', select(t.from || '', [['', 'yönsüz'], ...options('entities', e.id)], setter(t, 'from'))), seconds('12'),
      flies(e) ? field('Fişek ve folyo at', h('input', { type: 'checkbox', checked: t.decoys !== false, onchange: (ev) => change(() => set(t, 'decoys', ev.target.checked ? undefined : false)) })) : null],
    kalkis: () => [strip(), field('Yerden', number(t.height_m ?? 300, setter(t, 'height_m'), { unit: 'm', min: 3, max: 5000 }))],
    inis: () => [strip(), typeOf(e).family === 'fixed_wing' ? null : place('Yer', 'Bulunduğu yer')],
    dur: () => [seconds('30')],
  }[t.type]().filter(Boolean);
}
function taskCard(e, t, { index, of }) {
  const swap = (by) => change(() => { [of[index], of[index + by]] = [of[index + by], of[index]]; });
  return h('div', { class: 'card' }, h('header', {}, h('b', {}, `${index + 1}. ${TASKS[t.type]}`),
    h('button', { class: 'quiet', title: 'Öne al', 'aria-label': 'Öne al', disabled: index === 0, onclick: () => swap(-1) }, '↑'), h('button', { class: 'quiet', title: 'Sonraya al', 'aria-label': 'Sonraya al', disabled: index === of.length - 1, onclick: () => swap(1) }, '↓'),
    h('button', { class: 'quiet', title: 'Kaldır', 'aria-label': 'Kaldır', onclick: () => change(() => of.splice(index, 1)) }, '✕')), taskFields(e, t));
}
function reactionCard(e, r, i) {
  const w = r.when, kind = w.near ? 'near' : w.inside ? 'inside' : 'after_s';
  const choices = [list('entities').length > 1 ? ['near', 'Biri yaklaşınca'] : null, list('areas').length ? ['inside', 'Bölgeye girince'] : null, ['after_s', 'Süre geçince']].filter(Boolean);
  return h('div', { class: 'card' }, h('header', {}, h('b', {}, 'Tepki'), h('button', { class: 'quiet', title: 'Kaldır', 'aria-label': 'Kaldır', onclick: () => change(() => e.reactions.splice(i, 1)) }, '✕')),
    field('Ne zaman', select(kind, choices, (v) => change(() => { r.when = { near: () => ({ near: options('entities', e.id)[0][0], within_m: 5000 }), inside: () => ({ inside: list('areas')[0].id }), after_s: () => ({ after_s: 60 }) }[v](); }))),
    kind === 'near' ? [field('Kim', select(w.near, options('entities', e.id), setter(w, 'near'))), field('Uzaklık', number(w.within_m, (v) => change(() => { w.within_m = v || 1000; }), { unit: 'm', min: 1, max: 200000 }))]
      : kind === 'inside' ? field('Bölge', select(w.inside, options('areas'), setter(w, 'inside'))) : field('Süre', number(w.after_s, (v) => change(() => { w.after_s = v || 0; }), { unit: 's', min: 0, max: 100000 })),
    field('Ne yapsın', select(r.do.type, taskChoices(e), (v) => change(() => { r.do = newTask(v, e); }))), taskFields(e, r.do),
    field('Yinelensin', h('input', { type: 'checkbox', checked: r.once === false, onchange: (ev) => change(() => set(r, 'once', ev.target.checked ? false : undefined)) })));
}

function routePanel(r) {
  const length = r.points.slice(1).reduce((sum, p, i) => sum + distance(geo(r.points[i]), geo(p)), 0), same = (key) => (r.points.every((p) => p[key] === r.points[0][key]) ? r.points[0][key] : undefined);
  const all = (key, scale = 1) => (v) => change(() => r.points.forEach((p) => { if (key === 'height_m') delete p.altitude_m; set(p, key, v === undefined ? undefined : v / scale); }));
  const users = list('entities').filter((e) => e.tasks?.some((t) => t.route === r.id));
  const few = r.points.length <= 40;
  return [
    h('h2', {}, 'Rota'), field('Ad', text(r.name, (v) => change(() => set(r, 'name', v)))),
    field('Döngü', h('input', { type: 'checkbox', checked: !!r.loop, onchange: (e) => change(() => set(r, 'loop', e.target.checked || undefined)) })),
    h('div', { class: 'note' }, `${(length / 1000).toFixed(1)} km. ${users.length ? 'İzleyen: ' + users.map(nameOf).join(', ') : 'Henüz kimse izlemiyor.'}`),
    h('h2', {}, 'Bütün noktalar'),
    field('Yerden', number(same('height_m'), all('height_m'), { unit: 'm', min: 0, max: 15000, hint: r.points.some((p) => p.height_m) ? 'farklı' : 'yerde' })),
    field('Hız', number(same('speed_mps') && Math.round(same('speed_mps') * 3.6), all('speed_mps', 3.6), { unit: 'km/sa', min: 1, max: 2500, hint: r.points.some((p) => p.speed_mps) ? 'farklı' : 'olağan' })),
    few ? [h('h2', {}, 'Noktalar'), r.points.map((p, i) => h('div', { class: 'field', style: 'grid-template-columns:22px 1fr 1fr 28px' }, h('span', {}, i + 1),
      number(p.height_m, (v) => change(() => { delete p.altitude_m; set(p, 'height_m', v); }), { unit: 'm', min: 0, max: 15000, hint: 'yerde' }), number(p.speed_mps && Math.round(p.speed_mps * 3.6), setter(p, 'speed_mps', 3.6), { unit: 'km/sa', min: 1, max: 2500, hint: 'olağan' }),
      h('button', { class: 'quiet', title: 'Noktayı kaldır', 'aria-label': 'Noktayı kaldır', disabled: r.points.length < 2, onclick: () => change(() => r.points.splice(i, 1)) }, '✕')))] : h('div', { class: 'note' }, 'Noktalar haritada tutulup taşınabilir.'),
    h('div', { class: 'acts' }, h('button', { onclick: () => startDraw('route', 'Eklenecek noktalara tıklayın', (points) => change(() => r.points.push(...points.map((p) => ({ ...point(p), ...(r.points.at(-1).height_m ? { height_m: r.points.at(-1).height_m } : {}) })))), { from: geo(r.points.at(-1)), canRoad: true, roads: false }) }, 'Uzat'), removeButton('routes', r)),
  ];
}
function areaPanel(a) {
  const zone = S.doc.weather?.zones?.find((z) => z.area === a.id);
  return [h('h2', {}, 'Bölge'), field('Ad', text(a.name, (v) => change(() => set(a, 'name', v)))), h('div', { class: 'note' }, `${a.points.length} köşe; haritada tutulup taşınabilir.`),
    zone ? [h('h2', {}, 'Bu bölgenin havası'), skyPanel(zone, true)] : null,
    h('div', { class: 'acts' }, zone ? h('button', { onclick: () => change(() => { S.doc.weather.zones = S.doc.weather.zones.filter((z) => z !== zone); }) }, 'Havasını kaldır')
      : h('button', { onclick: () => change(() => { ((S.doc.weather ??= {}).zones ??= []).push({ name: nameOf(a), area: a.id, edge_m: 2000, wind_from_deg: S.doc.weather.wind_from_deg ?? 0, wind_mps: 10, ...SKIES['Yağmur'] }); }) }, 'Buraya ayrı hava ver'), removeButton('areas', a))];
}
function formationPanel(f) {
  const free = list('entities').filter((e) => !formationOf(e.id));
  return [h('h2', {}, 'Kol'), field('Ad', text(f.name, (v) => change(() => set(f, 'name', v)))), field('Biçim', select(f.shape || 'kama', SHAPES, setter(f, 'shape'))),
    field('Aralık', number(f.spacing_m, (v) => change(() => { f.spacing_m = v || 50; }), { unit: 'm', min: 2, max: 5000 })),
    h('h2', {}, 'Sıra'), h('div', { class: 'note' }, 'İlki önde gider, görevi o alır. Öbürleri görevleri yoksa onu izler.'),
    f.members.map((id, i) => h('div', { class: 'row', onclick: () => { S.sel = { kind: 'entities', id }; render(); } }, h('small', {}, i ? i + 1 : 'önde'), h('span', { class: 'grow' }, nameOf(find('entities', id))),
      h('button', { class: 'quiet', disabled: i === 0, title: 'Öne al', 'aria-label': 'Öne al', onclick: (e) => { e.stopPropagation(); change(() => { f.members.splice(i - 1, 0, ...f.members.splice(i, 1)); }); } }, '↑'),
      h('button', { class: 'quiet', disabled: f.members.length < 3, title: 'Koldan çıkar', 'aria-label': 'Koldan çıkar', onclick: (e) => { e.stopPropagation(); change(() => f.members.splice(i, 1)); } }, '✕'))),
    h('div', { class: 'acts' }, free.length ? addMenu('+ Üye', free.map((e) => [e.id, nameOf(e)]), (id) => change(() => f.members.push(id))) : null, removeButton('formations', f, 'Kolu dağıt'))];
}

function happeningsPanel() {
  return [h('h2', {}, 'Olay ekle'), Object.entries(HAPPENINGS).map(([type, x]) => h('button', { class: 'start', onclick: () => addEvent(type) }, h('b', {}, x.name), h('small', {}, x.about)))];
}
function eventPanel(x) {
  const kind = HAPPENINGS[x.type], high = x.type === 'aydinlatma' ? '450' : '0';
  if (!kind) return [h('h2', {}, 'Olay'), h('div', { class: 'note' }, `Bilinmeyen tür: ${x.type}`), h('div', { class: 'acts' }, removeButton('events', x))];
  return [h('h2', {}, kind.name), field('Ad', text(x.name, (v) => change(() => set(x, 'name', v)))),
    field('Başlar', number(x.at_s, (v) => change(() => { x.at_s = v ?? 0; }), { unit: 's', min: 0, max: 36000 })),
    kind.lasts ? field('Sürer', number(x.duration_s, setter(x, 'duration_s'), { unit: 's', min: 1, max: 36000, hint: String(kind.lasts) })) : null,
    field('Yinelenir', number(x.every_s, setter(x, 'every_s'), { unit: 's', min: 0, max: 36000, hint: 'bir kez' })),
    x.type === 'patlama' ? field('Türü', select(x.kind || 'patlayici', BLASTS, setter(x, 'kind'))) : null,
    x.type === 'isaret_dumani' ? field('Renk', select(x.color || 'turuncu', SMOKES, setter(x, 'color'))) : null,
    kind.size ? field(x.type === 'aniz_yangini' ? 'İlerler' : 'Boy', number(x.size_m, setter(x, 'size_m'), { unit: 'm', min: kind.size[1], max: kind.size[2], hint: String(kind.size[0]) })) : null,
    x.type === 'aniz_yangini' ? field('Yakılan çizgi', number(x.width_m, setter(x, 'width_m'), { unit: 'm', min: 0, max: 200, hint: '40' })) : null,
    x.type === 'aniz_yangini' ? field('Hızı', number(x.speed_mps, setter(x, 'speed_mps'), { unit: 'm/s', min: 0, max: 5, hint: 'rüzgâra göre' })) : null,
    x.type === 'sis_perdesi' ? field('Baktığı yön', number(x.heading_deg ?? 0, setter(x, 'heading_deg'), { unit: '°', min: 0, max: 360 })) : null,
    ['aydinlatma', 'patlama'].includes(x.type) ? field('Yerden', number(x.height_m, setter(x, 'height_m'), { unit: 'm', min: 0, max: 5000, hint: high })) : null,
    h('div', { class: 'note' }, 'Yeri haritada tutulup taşınır; duman rüzgârla gider.'), h('div', { class: 'acts' }, removeButton('events', x))];
}
function skyName(w) {
  if (w.thunder && w.rain) return 'Fırtına';
  if (w.rain) return 'Yağmur';
  if (w.dust) return w.dust > 0.6 ? 'Kum fırtınası' : 'Tozlu';
  if (w.snowfall) return 'Kar';
  if ((w.visibility_m ?? 40000) < 1500) return 'Sis';
  return (w.cloud_cover ?? 0) > 0.7 ? 'Kapalı' : (w.cloud_cover ?? 0) > 0.1 ? 'Parçalı' : 'Açık';
}
function skyPanel(w, zone) {
  const percent = (key) => number(Math.round((w[key] ?? 0) * 100), setter(w, key, 100), { unit: '%', min: 0, max: 100 });
  return [h('div', { class: 'chips' }, Object.entries(SKIES).map(([name, sky]) => h('button', { class: skyName(w) === name ? 'on' : '', onclick: () => change(() => { for (const k of SKY_FIELDS) delete w[k]; Object.assign(w, sky); }) }, name))),
    field('Rüzgâr', number(Math.round((w.wind_mps ?? 0) * 3.6), setter(w, 'wind_mps', 3.6), { unit: 'km/sa', min: 0, max: 280 })), field('Estiği yön', number(w.wind_from_deg ?? 0, setter(w, 'wind_from_deg'), { unit: '°', min: 0, max: 360 })),
    field('Sıcaklık', number(w.temperature_c, setter(w, 'temperature_c'), { unit: '°C', min: -50, max: 55, hint: 'standart' })), field('Bulut', percent('cloud_cover')),
    field('Bulut tabanı', number(w.cloud_base_m, setter(w, 'cloud_base_m'), { unit: 'm', min: 0, max: 15000, hint: '1500' })), field('Görüş', number(w.visibility_m && w.visibility_m / 1000, setter(w, 'visibility_m', 0.001), { unit: 'km', min: 0.05, max: 100, hint: '40' })),
    field('Yağmur', percent('rain')), field('Kar yağışı', percent('snowfall')), field('Buzlanma', percent('icing')), field('Toz', percent('dust')),
    zone ? field('Geçiş payı', number(w.edge_m ?? 2000, setter(w, 'edge_m'), { unit: 'm', min: 1, max: 50000 })) : null,
    zone ? field('İlerleme hızı', number(Math.round((w.moves_mps ?? 0) * 3.6), setter(w, 'moves_mps', 3.6), { unit: 'km/sa', min: 0, max: 200, hint: 'duruyor' })) : null,
    zone && w.moves_mps ? field('İlerlediği yön', number(w.moves_to_deg ?? 0, setter(w, 'moves_to_deg'), { unit: '°', min: 0, max: 360 })) : null];
}
function weatherPanel() {
  const w = (S.doc.weather ??= {});
  return [h('h2', {}, 'Genel hava'), skyPanel(w, false), h('h2', {}, 'Bölgesel hava'),
    (w.zones || []).map((z) => h('div', { class: 'row', onclick: () => { if (z.area) { S.sel = { kind: 'areas', id: z.area }; render(); } } }, h('span', { class: 'grow' }, nameOf(find('areas', z.area) || z)), h('small', {}, skyName(z)))),
    h('div', { class: 'note' }, 'Bölgenin içinde rüzgâr, görüş ve yer tutuşu değişir; varlıklar bunu hisseder.'),
    h('div', { class: 'acts' }, h('button', { onclick: () => addArea((id) => { (w.zones ??= []).push({ name: find('areas', id).name, area: id, edge_m: 2000, wind_from_deg: w.wind_from_deg ?? 0, wind_mps: 12, ...SKIES['Fırtına'] }); S.sel = { kind: 'areas', id }; }) }, 'Hava bölgesi çiz'))];
}

// --- Başlangıç ---

function keys(e) {
  if ($('scenario').hidden) return;
  const typing = /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName) && e.target.type !== 'checkbox' && e.target.type !== 'range';
  if ((e.ctrlKey || e.metaKey) && e.key === 's') { e.preventDefault(); document.activeElement?.blur(); return save(); }
  if (typing) return;
  if ((e.ctrlKey || e.metaKey) && e.key === 'z') { e.preventDefault(); if (e.shiftKey) undo(S.redo, S.undo); else undo(); }
  else if ((e.ctrlKey || e.metaKey) && e.key === 'y') { e.preventDefault(); undo(S.redo, S.undo); }
  else if (e.key === ' ' && S.track && e.target.tagName !== 'BUTTON') { e.preventDefault(); toggle(); }
  else if (e.key === 'Escape') { if (S.draw) endDraw(false); else { S.sel = null; render(); } }
  else if (e.key === 'Enter' && S.draw && e.target === map.canvas) endDraw(true);
  else if (e.key === 'Backspace' && S.draw?.points.length) { S.draw.points.pop(); map.draw(); renderHint(); }
  else if (e.key === 'Delete' && S.sel?.id && !S.draw) remove(S.sel.kind, S.sel.id);
}

export async function loadTypes() { S.types = new Map((await api('turler')).map((t) => [t.id, t])); }
export const refresh = () => render();
export const unsaved = () => S.dirty;

export async function start() {
  map = new MapView($('map'));
  map.onDraw = paint;
  map.onClick = clicked;
  map.onDouble = () => { if (S.draw && ['route', 'area'].includes(S.draw.what)) endDraw(true); };
  map.onGrab = grab;
  map.onHover = (x, y, p) => {
    $('coords').textContent = `${mgrs(p.lat, p.lon)}\n${p.lat.toFixed(5)}  ${p.lon.toFixed(5)}`;
    if (S.draw) { S.draw.mouse = p; map.draw(); } else map.canvas.classList.toggle('over', !!S.doc && !!pick(x, y));
  };
  document.addEventListener('keydown', keys);
  const [regions, files] = await Promise.all([api('bolgeler'), api('senaryolar'), loadTypes()]);
  S.region = regions[0];
  S.files = files;
  map.setRegion(S.region);
  await open(files[0]?.file || '');
  // Yollar büyüktür; ekran onları beklemez.
  const roads = new Roads(await (await fetch(`/bolge/${S.region.id}/roads.json`)).json());
  for (const r of roads.roads) r.box = [Math.min(...r.p.map((p) => p[0])), Math.min(...r.p.map((p) => p[1])), Math.max(...r.p.map((p) => p[0])), Math.max(...r.p.map((p) => p[1]))];
  S.roads = roads;
  render();
}
