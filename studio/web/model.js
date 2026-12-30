// Model düzenleyici: hazır bir türü birkaç ayarla değiştirip yeni tür kaydeder. Bütün ayrıntı temel türde kalır.
import { api, familyOf, field, h, slug, text, toast } from './ortak.js';

const M = { types: [], id: '', data: null, recipe: null, dirty: false, measured: {}, busy: false, search: '' };
const $ = (id) => document.getElementById(id);
const format = (v) => (v >= 1000 ? Math.round(v) : v >= 100 ? Math.round(v * 10) / 10 : Math.round(v * 100) / 100).toLocaleString('tr-TR');

const change = (k) => (Math.abs(k) < 0.005 ? 'aynı' : `${k > 0 ? '+' : '−'}%${Math.round(Math.abs(k) * 100)}`);

async function pick(id) {
  if (M.dirty && !confirm('Kaydedilmemiş değişiklikler var. Vazgeçilsin mi?')) return;
  try {
    M.data = await api('model', { ad: id });
  } catch (e) { return toast(e.message, true); }
  Object.assign(M, { id, dirty: false, recipe: M.data.recipe && structuredClone(M.data.recipe), saved: !!M.data.recipe });
  render();
}
function derive() {
  let n = 2;
  const name = M.data.baseName;
  while (M.types.some((t) => t.id === `${M.data.base}_${n}`)) ++n;
  M.recipe = { id: `${M.data.base}_${n}`, base: M.data.base, name: `${name} ${n}`, scale: {} };
  M.saved = false;
  M.dirty = true;
  render();
}
async function save() {
  const r = M.recipe;
  if (!M.saved) r.id = slug(r.name);
  M.busy = 'Kaydediliyor…';
  render();
  try {
    await api('model', {}, r);
    delete M.measured[r.id];
    M.types = await api('turler');
    M.busy = false;
    M.dirty = false;
    await pick(r.id);
    toast('Kaydedildi; senaryoda kullanılabilir');
    return true;
  } catch (e) {
    M.busy = false;
    render();
    toast(e.message, true);
    return false;
  }
}
async function measure() {
  if (M.dirty && !(await save())) return;
  const ids = [M.recipe ? M.recipe.id : M.id, M.data.base];
  M.busy = 'Ölçülüyor…';
  render();
  try {
    await Promise.all([...new Set(ids)].map(async (id) => { M.measured[id] ??= await api('olc', { ad: id }); }));
  } catch (e) { toast(e.message, true); }
  M.busy = false;
  render();
}
async function remove() {
  if (!confirm(`"${M.recipe.name}" silinsin mi?`)) return;
  try {
    await api('model_sil', { ad: M.recipe.id }, {});
    M.types = await api('turler');
    M.dirty = false;
    pick(M.recipe.base);
  } catch (e) { toast(e.message, true); }
}

function setting(s) {
  const k = M.recipe?.scale[s.key] ?? 1, percent = h('em'), slider = h('input', { type: 'range', min: s.min, max: s.max, step: 0.01, value: k, disabled: !M.recipe, 'aria-label': s.label });
  const plain = !s.unit;  // değeri olmayan ayar yüzdeyle yazılır
  const exact = h('input', { type: 'number', step: 'any', disabled: !M.recipe, 'aria-label': `${s.label}, ${s.unit || '%'}` });
  const show = (v) => { slider.value = v; exact.value = plain ? Math.round(v * 100) : +(s.base * v).toFixed(s.base * v < 10 ? 2 : 0); percent.textContent = plain ? '' : `%${Math.round(v * 100)}`; };
  const put = (v) => {
    v = Math.min(s.max, Math.max(s.min, v));
    if (Math.abs(v - 1) < 0.005) delete M.recipe.scale[s.key]; else M.recipe.scale[s.key] = +v.toFixed(4);
    show(v);
    if (!M.dirty) { M.dirty = true; renderBar(); }
  };
  slider.addEventListener('input', () => put(+slider.value));
  slider.addEventListener('dblclick', () => put(1));
  exact.addEventListener('change', () => put(exact.value === '' ? 1 : plain ? exact.value / 100 : exact.value / s.base));
  show(k);
  return h('div', { class: 'setting' }, h('div', {}, s.label, h('small', {}, s.doc)), slider, h('div', { class: 'value' }, exact, h('i', {}, s.unit || '%'), percent));
}

function results() {
  const base = M.measured[M.data.base], own = M.recipe && !M.dirty ? M.measured[M.recipe.id] : null;
  if (!base) return h('div', { class: 'note' }, 'Ölçüm, türü çekirdekte gerçekten uçurur veya sürer; birkaç saniye alır.');
  if (!base.length) return h('div', { class: 'note' }, 'Bu tür için ölçüm yok.');
  return h('table', {}, h('thead', {}, h('tr', {}, h('th', {}, 'Ölçüm'), h('th', {}, M.data.baseName), own ? [h('th', {}, M.recipe.name), h('th', {}, 'Fark')] : null)),
    h('tbody', {}, base.map((b) => {
      const o = own?.find((x) => x.name === b.name);
      return h('tr', {}, h('td', {}, b.name), h('td', {}, `${format(b.value)} ${b.unit}`), own ? [h('td', {}, o ? `${format(o.value)} ${o.unit}` : '–'), h('td', {}, o && b.value ? change(o.value / b.value - 1) : '')] : null);
    })));
}

function renderBar() {
  if ($('models').hidden) return;
  $('bar').replaceChildren(...(!M.data ? [] : [
    h('button', { onclick: measure, disabled: !!M.busy }, M.busy || (M.dirty ? 'Kaydet ve ölç' : 'Başarımı ölç')),
    M.recipe ? h('button', { class: 'main', onclick: save, disabled: !!M.busy || !M.dirty }, 'Kaydet') : h('button', { class: 'main', onclick: derive }, 'Bundan yeni model türet')]));
}
function render() {
  renderBar();
  const words = M.search.toLocaleLowerCase('tr').split(/\s+/).filter(Boolean), groups = new Map(), top = $('types').scrollTop;
  for (const t of M.types) {
    if (!words.every((w) => `${t.name || ''} ${t.id} ${familyOf(t)}`.toLocaleLowerCase('tr').includes(w))) continue;
    const g = t.own ? 'Kendi modellerim' : familyOf(t);
    groups.set(g, [...(groups.get(g) || []), t]);
  }
  const rows = ['Kendi modellerim', 'Uçak', 'İnsansız uçak', 'Helikopter', 'Çok rotorlu', 'Kara aracı', 'İnsan', 'Okunamayan'].filter((g) => groups.has(g)).flatMap((g) => [h('h2', {}, g),
    ...groups.get(g).map((t) => h('div', { class: 'row' + (t.id === M.id ? ' on' : '') + (t.error ? ' bad' : ''), title: t.error || '', tabindex: 0, role: 'button', onkeydown: (e) => { if (e.key === 'Enter') pick(t.id); }, onclick: () => !t.error && pick(t.id) }, h('span', { class: 'grow' }, t.name || t.id)))]);
  const box = $('types').querySelector('input') || h('input', { type: 'search', placeholder: 'Tür ara', oninput: (e) => { M.search = e.target.value; render(); } });
  $('types').replaceChildren(box, ...rows);
  if (document.activeElement === document.body && M.search) box.focus();
  $('types').scrollTop = top;

  const d = M.data;
  if (!d) return $('model').replaceChildren(h('div', { class: 'note' }, 'Soldan bir tür seçin.'));
  $('model').replaceChildren(h('div', {},
    h('h1', {}, M.recipe ? M.recipe.name : d.baseName),
    h('div', { class: 'note' }, M.recipe ? `${d.baseName} temel alınarak. Görünümü ve öbür bütün özellikleri ondan gelir.` : 'Hazır tür; değiştirilemez, ondan yeni model türetilebilir.'),
    M.recipe ? field('Ad', text(M.recipe.name, (v) => { M.recipe.name = v; M.dirty = true; render(); }, { style: 'max-width:320px' })) : null,
    d.settings.length ? [h('h2', {}, 'Ayarlar'), d.settings.map(setting), M.recipe ? h('div', { class: 'note' }, 'Çubuğa çift tıklamak temel değere döndürür.') : null] : h('div', { class: 'note' }, 'Bu türde ayar yok; yalnızca adı değiştirilebilir.'),
    h('h2', {}, 'Başarım'), results(),
    M.recipe && M.saved ? h('div', { class: 'acts', style: 'margin-top:26px' }, h('button', { onclick: remove }, 'Modeli sil')) : null));
}

export const refresh = () => render();
export const unsaved = () => M.dirty;
export async function start() {
  M.types = await api('turler');
  render();
  if (!M.id) pick((M.types.find((t) => t.own) || M.types.find((t) => t.id === 'f16') || M.types[0]).id);
}
