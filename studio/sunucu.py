"""Senaryo planlama ve model düzenleme ekranlarının yerel sunucusu. Çalıştırma: python studio/sunucu.py

Yalnızca bu bilgisayardan erişilir (127.0.0.1). Ekranlar düz HTML/JS'dir; hesap çekirdeğin araçlarında yapılır:
senaryo.exe senaryoyu denetler ve önizlemesini koşar, model.exe türleri denetler ve ölçer.
"""
import argparse
import json
import re
import subprocess
import tempfile
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import tarif as tarifler

KOK = Path(__file__).resolve().parent.parent
WEB = Path(__file__).resolve().parent / 'web'
BOLGELER = KOK / 'sim-host/regions'
SENARYOLAR = KOK / 'scenarios'
VERI = KOK / 'sim-core/data'
MODELLER = KOK / 'models'
SIMGELER = KOK / 'sim-core/data/app6.json'
ARAC = KOK / 'sim-core/build/Release'
TURLER = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
          '.json': 'application/json; charset=utf-8', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml'}
DOSYA_ADI = re.compile(r'^[a-z0-9][a-z0-9_-]{0,60}$')
kilit = threading.Lock()  # tanım dosyaları yazılırken başka istek okumasın


class Istek(Exception):
    def __init__(self, metin, kod=HTTPStatus.BAD_REQUEST):
        super().__init__(metin)
        self.kod = kod


def kokler():
    return ';'.join(str(p) for p in (VERI, MODELLER) if p.exists())


def calistir(arac, *arg, sure=180):
    yol = ARAC / f'{arac}.exe'
    if not yol.exists():
        raise Istek(f'{yol} yok; önce çekirdek derlenmeli (unreal\\ecisim.ps1 derle)', HTTPStatus.INTERNAL_SERVER_ERROR)
    try:
        return subprocess.run([str(yol), *map(str, arg)], capture_output=True, encoding='utf-8', errors='replace', timeout=sure)
    except subprocess.TimeoutExpired:
        raise Istek('hesap çok uzun sürdü, durduruldu', HTTPStatus.GATEWAY_TIMEOUT)


def model_araci(*arg):
    s = calistir('model', kokler(), *arg)
    if s.returncode != 0:
        raise Istek(s.stderr.strip() or f'model.exe {s.returncode} ile bitti')
    return json.loads(s.stdout)


def dosya_adi(ad):
    if not DOSYA_ADI.match(ad or ''):
        raise Istek('Dosya adı küçük harf, rakam, - ve _ içerebilir')
    return ad


def yaz(yol, veri):
    """Yarım dosya kalmasın: önce yanına yazılır, sonra yerine geçer."""
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix('.yeni')
    gecici.write_bytes((json.dumps(veri, ensure_ascii=False, indent=1) + '\n').encode('utf-8'))
    gecici.replace(yol)


# --- Senaryo ---

def senaryolar(_):
    liste = []
    for yol in sorted(SENARYOLAR.glob('*.json')):
        try:
            liste.append({'file': yol.stem, 'name': json.loads(yol.read_text('utf-8')).get('name', yol.stem)})
        except (ValueError, AttributeError):
            liste.append({'file': yol.stem, 'name': f'{yol.stem} (okunamadı)'})
    return liste


def senaryo_oku(s):
    yol = SENARYOLAR / f"{dosya_adi(s.get('ad'))}.json"
    if not yol.exists():
        raise Istek('senaryo bulunamadı', HTTPStatus.NOT_FOUND)
    return json.loads(yol.read_text('utf-8'))


def senaryo_kaydet(s, govde):
    yaz(SENARYOLAR / f"{dosya_adi(s.get('ad'))}.json", govde)
    return {'ok': True}


def senaryo_dene(_, govde):
    """Verilen süreyi görüntüsüz koşar; hata varsa çekirdeğin iletisi döner."""
    saniye = max(0, min(float(govde.get('seconds', 0)), 3600))
    bolge = dosya_adi(govde['scenario'].get('region'))
    with tempfile.TemporaryDirectory() as gecici:
        dosya, iz = Path(gecici) / 'senaryo.json', Path(gecici) / 'iz.json'
        dosya.write_text(json.dumps(govde['scenario'], ensure_ascii=False), 'utf-8')
        s = calistir('senaryo', kokler(), BOLGELER / bolge, dosya, saniye, iz, sure=300)
        if s.returncode not in (0, 3) or not iz.exists():
            return {'error': s.stderr.strip() or f'senaryo.exe {s.returncode} ile bitti'}
        return json.loads(iz.read_text('utf-8'))


def oynat(s, _):
    yol = SENARYOLAR / f"{dosya_adi(s.get('ad'))}.json"
    if not yol.exists():
        raise Istek('önce kaydedin', HTTPStatus.NOT_FOUND)
    subprocess.Popen(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(KOK / 'unreal/ecisim.ps1'), 'konya', '-Senaryo', str(yol)])
    return {'ok': True}


def bolgeler(_):
    return [{'id': y.parent.name, **json.loads(y.read_text('utf-8'))} for y in sorted(BOLGELER.glob('*/region.json'))]


# --- Model ---

def turler(_):
    benim = {y.stem for y in (MODELLER / 'tarif').glob('*.json')}
    liste = model_araci('katalog')
    simgeler = json.loads(SIMGELER.read_text('utf-8'))['types']
    for t in liste:
        t['own'] = t['id'] in benim
        t['symbol'] = next(simgeler[ad] for ad in reversed(t['lineage']) if ad in simgeler)
    return liste


def model_oku(s):
    """Tür kullanıcınınsa tarifi, değilse ondan başlanacak boş tarif; ayarlar temel türün değerleriyle."""
    ad = s.get('ad', '')
    yol = MODELLER / 'tarif' / f'{ad}.json'
    tarif = json.loads(yol.read_text('utf-8')) if tarifler.AD.match(ad) and yol.exists() else None
    tanim = model_araci('tanim', tarif['base'] if tarif else ad)
    return {'recipe': tarif, 'base': tanim['id'], 'baseName': tanim['data']['display_name'], 'family': tanim['family'], 'settings': tarifler.degerler(tanim)}


def dosyalari(ad):
    """Tariften üretilmiş dosyalar: hepsinin adı türün adıyla başlar ve üretildiği içinde yazar."""
    return [y for y in MODELLER.glob('*/*.json') if y.parent.name != 'tarif' and re.fullmatch(rf'{ad}(_motor(_\d+)?)?', y.stem)]


def model_kaydet(_, tarif):
    ad = str(tarif.get('id', ''))
    with kilit:
        katalog = {t['id'] for t in model_araci('katalog')}
        eski_tarif = MODELLER / 'tarif' / f'{ad}.json'
        benim = tarifler.AD.match(ad) and eski_tarif.exists()
        if ad in katalog and not benim or (VERI / 'entities' / f'{ad}.json').exists():
            raise Istek(f"'{ad}' hazır bir türün adı; başka bir kısa ad seçin")
        if tarif.get('base') == ad:
            raise Istek('tür kendinden türeyemez')
        tarif = {'id': ad, 'base': str(tarif.get('base', '')), 'name': str(tarif.get('name', '')), 'scale': dict(tarif.get('scale', {}))}
        yeni = tarifler.Uretici(model_araci('tanim', tarif['base'])).uret(tarif)
        once = {y: y.read_bytes() for y in dosyalari(ad)}
        try:
            for y in once:
                y.unlink()
            for goreli, veri in yeni.items():
                yaz(MODELLER / goreli, veri)
            model_araci('tanim', ad)  # çekirdek kabul etmezse eskisi geri gelir
        except Exception:
            for y in dosyalari(ad):
                y.unlink()
            for y, icerik in once.items():
                y.write_bytes(icerik)
            raise
        yaz(eski_tarif, tarif)
    return {'ok': True}


def model_sil(s, _):
    ad = s.get('ad', '')
    yol = MODELLER / 'tarif' / f'{ad}.json'
    if not tarifler.AD.match(ad) or not yol.exists():
        raise Istek('yalnızca kendi modelleriniz silinebilir')
    with kilit:
        turev = [y.stem for y in (MODELLER / 'tarif').glob('*.json') if json.loads(y.read_text('utf-8')).get('base') == ad]
        if turev:
            raise Istek(f"bu modelden türeyenler var: {', '.join(turev)}")
        kullanan = [y.stem for y in SENARYOLAR.glob('*.json') if f'"{ad}"' in y.read_text('utf-8')]
        if kullanan:
            raise Istek(f"model şu senaryolarda geçiyor: {', '.join(kullanan)}")
        for y in dosyalari(ad) + [yol]:
            y.unlink()
    return {'ok': True}


def model_olc(s):
    return model_araci('olc', s.get('ad', ''))


OKU = {'bolgeler': bolgeler, 'senaryolar': senaryolar, 'senaryo': senaryo_oku, 'turler': turler, 'model': model_oku, 'olc': model_olc}
YAZ = {'senaryo': senaryo_kaydet, 'dene': senaryo_dene, 'oynat': oynat, 'model': model_kaydet, 'model_sil': model_sil}


class Karsila(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def yanit(self, kod, govde, tur='application/json; charset=utf-8', sakla=False):
        self.send_response(kod)
        self.send_header('Content-Type', tur)
        self.send_header('Content-Length', str(len(govde)))
        self.send_header('Cache-Control', 'max-age=86400' if sakla else 'no-cache')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(govde)

    def json(self, kod, veri):
        self.yanit(kod, json.dumps(veri, ensure_ascii=False).encode('utf-8'))

    def yerel(self):
        """Başka bir site tarayıcı üzerinden bu sunucuya iş yaptıramasın."""
        beklenen = {f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'}
        kaynak = self.headers.get('Origin')
        return self.headers.get('Host') in beklenen and (not kaynak or urlsplit(kaynak).netloc in beklenen)

    def isle(self, tablo, *ek):
        parca = urlsplit(self.path)
        if not self.yerel():
            return self.json(HTTPStatus.FORBIDDEN, {'error': 'yalnızca bu bilgisayardan'})
        is_adi = parca.path[len('/api/'):]
        if is_adi not in tablo:
            return self.json(HTTPStatus.NOT_FOUND, {'error': 'böyle bir işlem yok'})
        try:
            self.json(HTTPStatus.OK, tablo[is_adi]({a: v[0] for a, v in parse_qs(parca.query).items()}, *ek))
        except Istek as h:
            self.json(h.kod, {'error': str(h)})
        except tarifler.Hata as h:
            self.json(HTTPStatus.BAD_REQUEST, {'error': str(h)})
        except (KeyError, TypeError, ValueError, OSError) as h:
            self.json(HTTPStatus.INTERNAL_SERVER_ERROR, {'error': f'{type(h).__name__}: {h}'})

    def do_GET(self):
        yol = unquote(urlsplit(self.path).path)
        if yol.startswith('/api/'):
            return self.isle(OKU)
        kok, goreli = (BOLGELER, yol[len('/bolge/'):]) if yol.startswith('/bolge/') else (WEB, yol.lstrip('/') or 'index.html')
        dosya = (kok / goreli).resolve()
        if kok.resolve() not in dosya.parents or not dosya.is_file() or dosya.suffix not in TURLER:
            return self.yanit(HTTPStatus.NOT_FOUND, b'yok', 'text/plain; charset=utf-8')
        self.yanit(HTTPStatus.OK, dosya.read_bytes(), TURLER[dosya.suffix], sakla=dosya.suffix == '.jpg')

    def do_POST(self):
        boy = int(self.headers.get('Content-Length') or 0)
        if boy > 20_000_000 or not (self.headers.get('Content-Type') or '').startswith('application/json'):
            self.close_connection = True
            return self.json(HTTPStatus.BAD_REQUEST, {'error': 'JSON bekleniyordu'})
        try:
            govde = json.loads(self.rfile.read(boy) or b'{}')
        except ValueError:
            return self.json(HTTPStatus.BAD_REQUEST, {'error': 'JSON okunamadı'})
        self.isle(YAZ, govde)

    def log_message(self, *_):
        pass


if __name__ == '__main__':
    a = argparse.ArgumentParser(description='ecisim planlama ekranı')
    a.add_argument('--port', type=int, default=8790)
    a.add_argument('--acma', action='store_true', help='tarayıcıyı açma')
    a = a.parse_args()
    adres = f'http://127.0.0.1:{a.port}/'
    sunucu = ThreadingHTTPServer(('127.0.0.1', a.port), Karsila)
    print(f'ecisim: {adres}  (durdurmak için Ctrl+C)', flush=True)
    if not a.acma:
        threading.Timer(0.5, webbrowser.open, [adres]).start()
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        pass
