// APP-6 simgeleri. Türün kodu sunucudan gelir (sim-core/data/app6.json), çizimi milsymbol yapar.
const { ms } = window;  // kitaplik/milsymbol.js, index.html yükler
ms.setStandard('APP6');

const IDENTITY = { mavi: '3', kirmizi: '6', tarafsiz: '4' };
// Uydu görüntüsü üstünde yazı okunsun diye standardın açık renkleri.
export const COLORS = { mavi: '#80e0ff', kirmizi: '#ff8080', tarafsiz: '#aaffaa' };

export const sidc = (symbol, side) => `100${IDENTITY[side] ?? IDENTITY.tarafsiz}${symbol.set}00${symbol.amp ?? '00'}${symbol.code}${symbol.m1 ?? '00'}00`;
export const WAYPOINT = '10032500001318000000';
// Olaylar: standardın olay simgeleri, bilinmeyen kimliğin sarısıyla. Toz hortumu doğa olayıdır (NAT); aydınlatma fişeğinin karşılığı yoktur, boş çerçevesine adı yazılır.
export const EVENTS = { patlama: '10014000001106000000', yangin: '10014000001400000000', aniz_yangini: '10014000001408000000', isaret_dumani: '10014000001402000000', sis_perdesi: '10014000001402000000', aydinlatma: '10014000001300000000', toz_hortumu: '10014000001700000000' };

const drawn = new Map();
/** Hazır simge: {canvas, x, y}; x ve y varlığın yerine denk gelen nokta. Aynı simge bir kez çizilir. */
export function symbol(code, options = {}) {
  const key = code + JSON.stringify(options);
  let made = drawn.get(key);
  if (!made) {
    if (drawn.size > 3000) drawn.clear();
    const drawing = new ms.Symbol(code, { size: 24, outlineWidth: 3, outlineColor: 'rgba(6, 10, 15, .75)', infoSize: 54, infoOutlineWidth: 6, infoOutlineColor: 'rgba(6, 10, 15, .85)', fontfamily: '"Segoe UI", Arial, sans-serif', ...options });
    const scale = window.devicePixelRatio || 1, at = drawing.getAnchor(), size = drawing.getSize();
    drawn.set(key, (made = { canvas: drawing.asCanvas(scale), x: at.x, y: at.y, width: size.width, height: size.height }));
  }
  return made;
}
export function put(g, code, x, y, options) {
  const made = symbol(code, options);
  g.drawImage(made.canvas, x - made.x, y - made.y, made.width, made.height);
}
/** Liste ve başlık için küçük simge. */
export function badge(code) {
  const image = document.createElement('img');
  image.className = 'badge';
  image.alt = '';
  image.src = new ms.Symbol(code, { size: 15, outlineWidth: 0 }).toDataURL();
  return image;
}
