// Hazır başlangıçlar: bölgenin havalimanına göre kurulan, hemen oynatılabilen küçük senaryolar. Seçildikten sonra her şeyi değiştirilebilir.
import { bearing, move } from './harita.js';

const point = (p, more) => ({ latitude: +p.lat.toFixed(6), longitude: +p.lon.toFixed(6), ...more });

/** Şablonlara verilen yer bilgisi. at(yön, uzaklık): havalimanından o yöndeki nokta. */
export function site(region, roads) {
  const port = region.airports[0], [a, b] = port.runways[0].ends.map((e) => ({ lat: e.latitude, lon: e.longitude }));
  const home = { lat: port.latitude, lon: port.longitude }, heading = Math.round(bearing(a, b) * 10) / 10;
  return { at: (course, meters) => move(home, course, meters), runway: `${port.id}/${port.runways[0].ends[0].name}`, start: move(a, heading, 40), heading, roads };
}
const box = (s, course, meters, w, h) => {
  const c = s.at(course, meters);
  return [[-w, -h], [w, -h], [w, h], [-w, h]].map(([x, y]) => point(move(move(c, 90, x), 0, y)));
};

export const STARTS = [
  {
    id: 'kesif', name: 'Keşif uçuşu', about: 'İnsansız uçak pistten kalkar, bölgeyi şerit şerit tarar, geri iner.', needs: ['tb2'],
    make: (s) => ({
      duration_s: 1500,
      areas: [{ id: 'tarama', name: 'Tarama bölgesi', points: box(s, 330, 11000, 2600, 1800) }],
      entities: [{ id: 'goz1', name: 'Göz 1', type: 'tb2', side: 'mavi', ...point(s.start), heading_deg: s.heading, fuel: 0.8, tasks: [
        { type: 'kalkis', runway: s.runway, height_m: 300 }, { type: 'bolge', area: 'tarama', height_m: 900, spacing_m: 900 }, { type: 'inis', runway: s.runway }] }],
    }),
  },
  {
    id: 'onleme', name: 'Önleme ve eşlik', about: 'İki uçak devriyede; davetsiz uçak yaklaşınca yanına geçip izler.', needs: ['f16', 'mig21'],
    make: (s) => ({
      duration_s: 900,
      routes: [
        { id: 'devriye', name: 'Devriye hattı', loop: true, points: [[300, 12000], [340, 21000], [20, 19000], [20, 9000]].map(([c, d]) => point(s.at(c, d), { height_m: 2500 })) },
        { id: 'karsi', name: 'Davetsizin yolu', points: [[60, 14000], [330, 9000], [262, 27000]].map(([c, d]) => point(s.at(c, d), { height_m: 2700 })) }],
      formations: [{ id: 'kol1', name: 'Şahin kolu', shape: 'kama', spacing_m: 150, members: ['sahin1', 'sahin2'] }],
      entities: [
        { id: 'sahin1', name: 'Şahin 1', type: 'f16', side: 'mavi', ...point(s.at(290, 11000)), height_m: 2500, heading_deg: 330, speed_mps: 190, tasks: [{ type: 'rota', route: 'devriye' }],
          reactions: [{ when: { near: 'davetsiz', within_m: 9000 }, do: { type: 'kol', leader: 'davetsiz', shape: 'kademe_sag', spacing_m: 250, seconds: 240 } }] },
        { id: 'sahin2', name: 'Şahin 2', type: 'f16', side: 'mavi' },
        { id: 'davetsiz', name: 'Davetsiz', type: 'mig21', side: 'kirmizi', ...point(s.at(72, 27000)), height_m: 2700, heading_deg: 280, speed_mps: 190, tasks: [{ type: 'rota', route: 'karsi' }] }],
    }),
  },
  {
    id: 'konvoy', name: 'Konvoy koruması', about: 'Üç kamyon yoldan ilerler, helikopter yolun çevresini dolaşır.', needs: ['m1083', 'uh60m'], roads: true,
    make: (s) => {
      const way = s.roads.route(s.at(45, 6500), s.at(20, 15500), 4000), middle = way[way.length >> 1];
      return {
        duration_s: 900,
        routes: [{ id: 'yol', name: 'Konvoy yolu', points: way.map((p) => point(p)) }],
        areas: [{ id: 'cevre', name: 'Koruma çevresi', points: [[-1800, -2600], [1800, -2600], [1800, 2600], [-1800, 2600]].map(([x, y]) => point(move(move(middle, 90, x), 0, y))) }],
        formations: [{ id: 'konvoy', name: 'Konvoy', shape: 'kol', spacing_m: 30, members: ['kamyon1', 'kamyon2', 'kamyon3'] }],
        entities: [
          { id: 'kamyon1', name: 'Kamyon 1', type: 'm1083', side: 'mavi', ...point(way[0]), heading_deg: Math.round(bearing(way[0], way[1])), tasks: [{ type: 'rota', route: 'yol', speed_mps: 14 }] },
          { id: 'kamyon2', name: 'Kamyon 2', type: 'm1083', side: 'mavi' }, { id: 'kamyon3', name: 'Kamyon 3', type: 'm1083', side: 'mavi' },
          { id: 'kartal', name: 'Kartal', type: 'uh60m', side: 'mavi', ...point(s.at(40, 9000)), height_m: 150, heading_deg: 20, speed_mps: 40, tasks: [{ type: 'bolge', area: 'cevre', pattern: 'cevre', height_m: 150, speed_mps: 40 }] }],
      };
    },
  },
  {
    id: 'intikal', name: 'Helikopterle intikal', about: 'Helikopter kalkar, alçaktan gider, belirlenen yere iner, bekler ve döner.', needs: ['uh60m'],
    make: (s) => {
      const home = s.at(200, 900), far = s.at(150, 13000);
      return {
        duration_s: 1200,
        routes: [
          { id: 'gidis', name: 'Gidiş', points: [[185, 5000], [165, 9500]].map(([c, d]) => point(s.at(c, d), { height_m: 90 })) },
          { id: 'donus', name: 'Dönüş', points: [[130, 9000], [160, 4000]].map(([c, d]) => point(s.at(c, d), { height_m: 90 })) }],
        entities: [{ id: 'kartal', name: 'Kartal', type: 'uh60m', side: 'mavi', ...point(home), heading_deg: 180, tasks: [
          { type: 'dur', seconds: 10 }, { type: 'kalkis', height_m: 60 }, { type: 'rota', route: 'gidis' }, { type: 'inis', ...point(far) }, { type: 'dur', seconds: 40 },
          { type: 'kalkis', height_m: 60 }, { type: 'rota', route: 'donus' }, { type: 'inis', ...point(home) }] }],
      };
    },
  },
  {
    id: 'firtina', name: 'Fırtınayı dolaşma', about: 'Yol üstünde fırtına var; uçak bölgeye girince önceden çizilen sapmaya geçer.', needs: ['tb2'],
    make: (s) => ({
      duration_s: 900,
      areas: [{ id: 'firtina', name: 'Fırtına', points: box(s, 0, 15000, 5000, 3000) }],
      weather: { wind_from_deg: 300, wind_mps: 5, temperature_c: 24, cloud_cover: 0.35, cloud_base_m: 2500, visibility_m: 35000,
        zones: [{ name: 'Fırtına', area: 'firtina', edge_m: 2000, wind_from_deg: 290, wind_mps: 13, temperature_c: 18, cloud_cover: 0.95, cloud_base_m: 1300, visibility_m: 6000, rain: 0.7, thunder: true }] },
      routes: [
        { id: 'yol', name: 'Asıl yol', points: [[0, 9000], [0, 26000]].map(([c, d]) => point(s.at(c, d), { height_m: 1200 })) },
        { id: 'sapma', name: 'Sapma', points: [[330, 13000], [335, 20000], [0, 26000]].map(([c, d]) => point(s.at(c, d), { height_m: 1200 })) }],
      entities: [{ id: 'goz1', name: 'Göz 1', type: 'tb2', side: 'mavi', ...point(s.at(180, 1000)), height_m: 1200, heading_deg: 0, tasks: [{ type: 'rota', route: 'yol' }],
        reactions: [{ when: { inside: 'firtina' }, do: { type: 'rota', route: 'sapma' } }] }],
    }),
  },
];
