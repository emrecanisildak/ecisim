// Çevrimdışı döşemeli harita (Web Mercator) ve üstündeki çizim. Ne çizileceğini ve tıklananı kullanan ekran bilir.
const SIZE = 256;

export class MapView {
  constructor(canvas) {
    this.canvas = canvas;
    this.g = canvas.getContext('2d');
    this.zoom = 11;
    this.center = { lat: 0, lon: 0 };
    this.tiles = new Map();
    this.ready = false;  // çizilecek veri gelene kadar bekler
    this.onDraw = () => {};
    this.onClick = () => {};
    this.onDouble = () => {};
    this.onHover = () => {};
    this.onGrab = () => null;  // noktayı tutacak bir şey varsa taşıma işlevini döndürür
    this.listen();
    new ResizeObserver(() => this.draw()).observe(canvas);
  }

  setRegion(region) {
    this.region = region;
    this.tiles.clear();
    this.center = { lat: region.origin.latitude, lon: region.origin.longitude };
    this.draw();
  }

  // Dünya pikseli: zoom düzeyindeki bütün haritanın sol üstünden.
  world(lat, lon, zoom = this.zoom) {
    const n = SIZE * 2 ** zoom, r = (lat * Math.PI) / 180;
    return [((lon + 180) / 360) * n, ((1 - Math.asinh(Math.tan(r)) / Math.PI) / 2) * n];
  }
  toScreen(lat, lon) {
    const [x, y] = this.world(lat, lon), [cx, cy] = this.world(this.center.lat, this.center.lon);
    return [x - cx + this.width / 2, y - cy + this.height / 2];
  }
  toGeo(sx, sy, zoom = this.zoom) {
    const [cx, cy] = this.world(this.center.lat, this.center.lon, zoom), n = SIZE * 2 ** zoom;
    const x = cx + sx - this.width / 2, y = cy + sy - this.height / 2;
    return { lat: (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / n))) * 180) / Math.PI, lon: (x / n) * 360 - 180 };
  }
  get width() { return this.canvas.clientWidth; }
  get height() { return this.canvas.clientHeight; }
  /** Ekrandaki bir piksel kaç metre. */
  get metersPerPixel() { return (156543.034 * Math.cos((this.center.lat * Math.PI) / 180)) / 2 ** this.zoom; }

  show(points) {
    if (!points.length) return;
    const lats = points.map((p) => p.lat), lons = points.map((p) => p.lon);
    this.center = { lat: (Math.min(...lats) + Math.max(...lats)) / 2, lon: (Math.min(...lons) + Math.max(...lons)) / 2 };
    for (this.zoom = 15; this.zoom > 8; this.zoom -= 0.25) {
      const all = points.map((p) => this.toScreen(p.lat, p.lon));
      if (all.every(([x, y]) => x > 90 && y > 90 && x < this.width - 90 && y < this.height - 90)) break;
    }
    this.draw();
  }

  zoomAt(sx, sy, change) {
    const at = this.toGeo(sx, sy);
    this.zoom = Math.min(17, Math.max(8, this.zoom + change));
    const [x, y] = this.world(at.lat, at.lon), n = SIZE * 2 ** this.zoom;
    const cx = x - sx + this.width / 2, cy = y - sy + this.height / 2;
    this.center = { lat: (Math.atan(Math.sinh(Math.PI * (1 - (2 * cy) / n))) * 180) / Math.PI, lon: (cx / n) * 360 - 180 };
    this.draw();
  }

  listen() {
    const c = this.canvas;
    let held = null;
    const at = (e) => { const r = c.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    c.addEventListener('pointerdown', (e) => {
      if (e.button !== 0) return;
      const [x, y] = at(e);
      held = { x, y, moved: false, center: this.world(this.center.lat, this.center.lon), grab: this.onGrab(x, y) };
      c.setPointerCapture(e.pointerId);
    });
    c.addEventListener('pointermove', (e) => {
      const [x, y] = at(e), geo = this.toGeo(x, y);
      if (!held) return this.onHover(x, y, geo);
      if (!held.moved && Math.hypot(x - held.x, y - held.y) < 4) return;
      held.moved = true;
      if (held.grab) held.grab.move(geo);
      else {
        c.classList.add('drag');
        const n = SIZE * 2 ** this.zoom, cx = held.center[0] - x + held.x, cy = held.center[1] - y + held.y;
        this.center = { lat: (Math.atan(Math.sinh(Math.PI * (1 - (2 * cy) / n))) * 180) / Math.PI, lon: (cx / n) * 360 - 180 };
      }
      this.draw();
    });
    c.addEventListener('pointerup', (e) => {
      if (!held) return;
      const [x, y] = at(e), was = held;
      held = null;
      c.classList.remove('drag');
      if (was.moved) was.grab?.end?.();
      else this.onClick(x, y, this.toGeo(x, y));
    });
    c.addEventListener('pointercancel', () => { held = null; c.classList.remove('drag'); });
    c.addEventListener('dblclick', () => this.onDouble());
    c.addEventListener('wheel', (e) => { e.preventDefault(); this.zoomAt(...at(e), -Math.sign(e.deltaY) * 0.5); }, { passive: false });
  }

  draw() {
    if (this.pending) return;
    this.pending = true;
    requestAnimationFrame(() => { this.pending = false; this.paint(); });
  }

  paint() {
    if (!this.region || !this.ready || !this.width) return;
    const { g, canvas } = this, ratio = window.devicePixelRatio || 1;
    if (canvas.width !== Math.round(this.width * ratio) || canvas.height !== Math.round(this.height * ratio)) {
      canvas.width = Math.round(this.width * ratio);
      canvas.height = Math.round(this.height * ratio);
    }
    g.setTransform(ratio, 0, 0, ratio, 0, 0);
    g.fillStyle = '#0b1016';
    g.fillRect(0, 0, this.width, this.height);
    const { min_zoom: low, max_zoom: high } = this.region.tiles;
    // Önce kaba döşeme çizilir; ayrıntılısı gelince üstünü örter.
    const fine = Math.min(high, Math.max(low, Math.round(this.zoom)));
    for (const z of new Set([Math.max(low, fine - 2), fine])) this.paintTiles(z);
    g.fillStyle = 'rgba(8, 13, 19, 0.28)';
    g.fillRect(0, 0, this.width, this.height);
    this.onDraw(g);
  }

  paintTiles(z) {
    const scale = 2 ** (this.zoom - z), side = SIZE * scale, [cx, cy] = this.world(this.center.lat, this.center.lon);
    const left = cx - this.width / 2, top = cy - this.height / 2;
    for (let x = Math.floor(left / side); x * side < left + this.width; ++x)
      for (let y = Math.floor(top / side); y * side < top + this.height; ++y) {
        const image = this.tile(z, x, y);
        if (image.ready) this.g.drawImage(image, x * side - left, y * side - top, side + 0.5, side + 0.5);
      }
  }

  tile(z, x, y) {
    const key = `${z}/${x}/${y}`;
    let image = this.tiles.get(key);
    if (!image) {
      image = new Image();
      image.onload = () => { image.ready = true; this.draw(); };
      image.src = `/bolge/${this.region.id}/tiles/${key}.jpg`;
      this.tiles.set(key, image);
    }
    return image;
  }
}

const EARTH = 6371000, RAD = Math.PI / 180;
export const distance = (a, b) => EARTH * Math.hypot((b.lat - a.lat) * RAD, (b.lon - a.lon) * RAD * Math.cos(((a.lat + b.lat) / 2) * RAD));
export const bearing = (a, b) => (Math.atan2((b.lon - a.lon) * Math.cos(((a.lat + b.lat) / 2) * RAD), b.lat - a.lat) / RAD + 360) % 360;
export const move = (a, course, meters) => ({ lat: a.lat + (meters * Math.cos(course * RAD)) / EARTH / RAD, lon: a.lon + (meters * Math.sin(course * RAD)) / EARTH / RAD / Math.cos(a.lat * RAD) });

/** Askerî ızgara: "36S WG 61440 03312". 80° güney ile 84° kuzey arası. */
export function mgrs(lat, lon) {
  const a = 6378137, f = 1 / 298.257223563, k0 = 0.9996, e2 = f * (2 - f), ep = e2 / (1 - e2);
  let zone = Math.floor((lon + 180) / 6) + 1;
  if (lat >= 56 && lat < 64 && lon >= 3 && lon < 12) zone = 32;
  if (lat >= 72 && lon >= 0 && lon < 42) zone = lon < 9 ? 31 : lon < 21 ? 33 : lon < 33 ? 35 : 37;
  const p = lat * RAD, s = Math.sin(p), c = Math.cos(p), t = Math.tan(p) ** 2, u = ep * c * c, A = c * (lon - (zone * 6 - 183)) * RAD, n = a / Math.sqrt(1 - e2 * s * s);
  const m = a * ((1 - e2 / 4 - (3 * e2 ** 2) / 64 - (5 * e2 ** 3) / 256) * p - ((3 * e2) / 8 + (3 * e2 ** 2) / 32 + (45 * e2 ** 3) / 1024) * Math.sin(2 * p) + ((15 * e2 ** 2) / 256 + (45 * e2 ** 3) / 1024) * Math.sin(4 * p) - ((35 * e2 ** 3) / 3072) * Math.sin(6 * p));
  const east = 500000 + k0 * n * (A + ((1 - t + u) * A ** 3) / 6 + ((5 - 18 * t + t * t + 72 * u - 58 * ep) * A ** 5) / 120);
  const north = (lat < 0 ? 1e7 : 0) + k0 * (m + n * Math.tan(p) * ((A * A) / 2 + ((5 - t + 9 * u + 4 * u * u) * A ** 4) / 24 + ((61 - 58 * t + t * t + 600 * u - 330 * ep) * A ** 6) / 720));
  const band = 'CDEFGHJKLMNPQRSTUVWXX'[Math.floor((lat + 80) / 8)];
  const column = ['ABCDEFGH', 'JKLMNPQR', 'STUVWXYZ'][(zone - 1) % 3][Math.floor(east / 1e5) - 1], row = 'ABCDEFGHJKLMNPQRSTUV'[(Math.floor(north / 1e5) + (zone % 2 ? 0 : 5)) % 20];
  const five = (v) => String(Math.floor(v % 1e5)).padStart(5, '0');
  return `${zone}${band} ${column}${row} ${five(east)} ${five(north)}`;
}

/** Yol ağı: kara aracının rotası yolları izlesin diye iki nokta arası en kısa yol. Yol verisinde kesişen yollar aynı noktayı paylaşır. */
export class Roads {
  constructor(data) {
    this.roads = data.roads;
    this.nodes = [];
    this.links = [];
    const seen = new Map();
    const node = ([lat, lon]) => {
      const key = lat + ',' + lon;
      let id = seen.get(key);
      if (id === undefined) { seen.set(key, (id = this.nodes.length)); this.nodes.push({ lat, lon }); this.links.push([]); }
      return id;
    };
    // Sıra: otoyoldan sokağa. Ara sokak biraz uzak sayılır, araç ana yolu seçer.
    for (const road of this.roads) {
      const cost = 1 + road.c * 0.12;
      for (let i = 1; i < road.p.length; ++i) {
        const a = node(road.p[i - 1]), b = node(road.p[i]), length = distance(this.nodes[a], this.nodes[b]) * cost;
        this.links[a].push([b, length]);
        if (!road.o) this.links[b].push([a, length]);
      }
    }
  }

  nearest(point, limit) {
    let best = -1, least = limit;
    for (let i = 0; i < this.nodes.length; ++i) {
      if (Math.abs(this.nodes[i].lat - point.lat) * 111000 > limit || !this.links[i].length) continue;
      const d = distance(this.nodes[i], point);
      if (d < least) { least = d; best = i; }
    }
    return best;
  }

  /** reach: noktaya en çok bu kadar uzaktaki yola tutunur, m. Yol bulunamazsa null. */
  route(from, to, reach = 400) {
    const a = this.nearest(from, Math.max(reach, 2000)), b = this.nearest(to, reach);
    if (a < 0 || b < 0) return null;
    const cost = new Map([[a, 0]]), before = new Map(), heap = [[0, a]];
    const push = (item) => {
      let i = heap.push(item) - 1;
      while (i > 0 && heap[(i - 1) >> 1][0] > heap[i][0]) { [heap[i], heap[(i - 1) >> 1]] = [heap[(i - 1) >> 1], heap[i]]; i = (i - 1) >> 1; }
    };
    const pop = () => {
      const top = heap[0], last = heap.pop();
      if (heap.length) {
        heap[0] = last;
        for (let i = 0; ;) {
          let c = 2 * i + 1;
          if (c + 1 < heap.length && heap[c + 1][0] < heap[c][0]) ++c;
          if (c >= heap.length || heap[c][0] >= heap[i][0]) break;
          [heap[i], heap[c]] = [heap[c], heap[i]];
          i = c;
        }
      }
      return top;
    };
    while (heap.length) {
      const [, n] = pop();
      if (n === b) {
        const path = [];
        for (let i = b; i !== undefined; i = before.get(i)) path.push(this.nodes[i]);
        return path.reverse();
      }
      for (const [next, length] of this.links[n]) {
        const total = cost.get(n) + length;
        if (total >= (cost.get(next) ?? Infinity)) continue;
        cost.set(next, total);
        before.set(next, n);
        push([total + distance(this.nodes[next], this.nodes[b]), next]);
      }
    }
    return null;
  }
}
