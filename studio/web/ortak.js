// İki ekranın ortak parçaları: öğe kurma, sunucuya istek, bildirim.

/** h('div', {class: 'x', onclick: f}, 'metin', başkaÖğe). Metin her zaman düz metindir, HTML sayılmaz. */
export function h(tag, props = {}, ...children) {
  const e = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith('on')) e.addEventListener(key.slice(2), value);
    else if (key in e && key !== 'list') e[key === 'class' ? 'className' : key] = value;
    else e.setAttribute(key, value === true ? '' : value);
  }
  if (props.class) e.className = props.class;
  e.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  return e;
}

export async function api(name, query = {}, body) {
  const url = '/api/' + name + '?' + new URLSearchParams(query);
  const answer = await fetch(url, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await answer.json().catch(() => ({ error: 'sunucudan anlaşılmayan yanıt geldi' }));
  if (!answer.ok) throw new Error(data.error || 'sunucu hatası ' + answer.status);
  return data;
}

let hiding = 0;
export function toast(text, bad = false) {
  const box = document.getElementById('toast');
  box.textContent = text;
  box.className = 'on' + (bad ? ' bad' : '');
  clearTimeout(hiding);
  hiding = setTimeout(() => (box.className = bad ? 'bad' : ''), bad ? 7000 : 2600);
}

const letters = { ç: 'c', ğ: 'g', ı: 'i', ö: 'o', ş: 's', ü: 'u' };
/** Görünen addan dosya ve kimlik adı: "Şahin 1" -> "sahin_1". */
export const slug = (text) => text.toLocaleLowerCase('tr').replace(/[çğıöşü]/g, (c) => letters[c]).replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');

export function field(label, control) {
  return h('label', { class: 'field' }, h('span', {}, label), control);
}

/** Boş bırakılınca undefined verir; sınırların dışını sınıra çeker. */
export function number(value, change, { unit = '', min = -Infinity, max = Infinity, step = 'any', hint = '' } = {}) {
  const input = h('input', {
    type: 'number', step, placeholder: hint, value: value ?? '',
    onchange: () => {
      if (input.value === '') return change(undefined);
      const n = Math.min(max, Math.max(min, Number(input.value)));
      input.value = n;
      change(n);
    },
  });
  return h('span', { class: 'unit' }, input, unit && h('i', {}, unit));
}

export function text(value, change, props = {}) {
  const input = h('input', { type: 'text', value: value ?? '', onchange: () => change(input.value.trim()), ...props });
  return input;
}

export function select(value, options, change) {
  const box = h('select', { onchange: () => change(box.value) }, options.map(([id, label]) => h('option', { value: id, selected: id === value }, label)));
  return box;
}

export function segments(value, options, change) {
  return h('div', { class: 'seg' }, options.map(([id, label]) => h('button', { type: 'button', class: id === value ? 'on' : '', onclick: () => change(id) }, label)));
}

export const FAMILIES = { fixed_wing: 'Uçak', helicopter: 'Helikopter', multirotor: 'Çok rotorlu', ground: 'Kara aracı', human: 'İnsan' };
export const familyOf = (t) => (t.family === 'fixed_wing' && t.unmanned ? 'İnsansız uçak' : FAMILIES[t.family] || 'Okunamayan');
