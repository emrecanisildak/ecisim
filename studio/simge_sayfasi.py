"""Unreal göstergesinin APP-6 simge sayfasını üretir: unreal/Data/app6.png ve app6.json.

Kaynak, haritayla aynıdır: sim-core/data/app6.json ve web/kitaplik/milsymbol.js. Eşleme değişince yeniden çalıştırılır.
Çizim için Chrome veya Edge gerekir. Kullanım: python studio/simge_sayfasi.py
"""
import json
import subprocess
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
HUCRE, SUTUN, TARAFLAR = 96, 12, ['mavi', 'kirmizi', 'tarafsiz']
TARAYICILAR = [r'C:\Program Files\Google\Chrome\Application\chrome.exe', r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe']

SAYFA = """<!doctype html><meta charset="utf-8"><style>html,body{{margin:0;background:transparent}}</style><canvas id="c" width="{en}" height="{boy}"></canvas>
<script>{kitaplik}</script><script>
ms.setStandard('APP6');
const g = document.getElementById('c').getContext('2d');
{simgeler}.forEach(([kod, x, y]) => {{
  const s = new ms.Symbol(kod, {{ size: 46, outlineWidth: 5, outlineColor: 'rgba(6, 10, 15, .8)' }}), a = s.getAnchor();
  g.drawImage(s.asCanvas(1), Math.round(x - a.x), Math.round(y - a.y));
}});
</script>"""


def kod(simge, taraf):
    return f"100{ {'mavi': 3, 'kirmizi': 6, 'tarafsiz': 4}[taraf]}{simge['set']}00{simge.get('amp', '00')}{simge['code']}{simge.get('m1', '00')}00"


def main():
    turler = json.loads((KOK / 'sim-core/data/app6.json').read_text('utf-8'))['types']
    yerler, simgeler, dizin = {}, [], {}
    for ad, simge in turler.items():
        dizin[ad] = {}
        for taraf in TARAFLAR:
            k = kod(simge, taraf)
            if k not in yerler:
                yerler[k] = len(yerler)
                simgeler.append([k, yerler[k] % SUTUN * HUCRE + HUCRE // 2, yerler[k] // SUTUN * HUCRE + HUCRE // 2])
            dizin[ad][taraf] = yerler[k]
    en, boy = SUTUN * HUCRE, -(-len(yerler) // SUTUN) * HUCRE
    tarayici = next(y for y in TARAYICILAR if Path(y).exists())
    hedef = KOK / 'unreal/Data/app6.png'
    with tempfile.TemporaryDirectory() as gecici:
        sayfa = Path(gecici) / 'sayfa.html'
        sayfa.write_text(SAYFA.format(en=en, boy=boy, kitaplik=(KOK / 'studio/web/kitaplik/milsymbol.js').read_text('utf-8'), simgeler=json.dumps(simgeler)), 'utf-8')
        subprocess.run([tarayici, '--headless=new', '--disable-gpu', f'--user-data-dir={gecici}/profil', '--default-background-color=00000000', '--hide-scrollbars',
                        '--force-device-scale-factor=1', f'--window-size={en},{boy}', f'--screenshot={hedef}', sayfa.as_uri()], check=True, timeout=60, capture_output=True)
    (KOK / 'unreal/Data/app6.json').write_text(json.dumps({'cell': HUCRE, 'columns': SUTUN, 'types': dizin}, indent=1), 'utf-8')
    print(f'{len(yerler)} simge, {en}x{boy}: {hedef}')


if __name__ == '__main__':
    main()
