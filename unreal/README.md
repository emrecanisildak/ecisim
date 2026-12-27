# Unreal uygulaması

Unreal 5.8 projesi. Fizik burada değil, `sim-core` kitaplığındadır; Unreal komut gönderir ve durum paketini çizer.

```powershell
.\ecisim.ps1 derle           # çekirdek ve Unreal
.\ecisim.ps1 aktar           # modelleri AssetStore'dan alır (ilk kurulumda bir kez)
.\ecisim.ps1 test            # çekirdek testleri ve Unreal testleri, yaklaşık 1 dakika
.\ecisim.ps1 sur [-Arac f16 | ah1p] [-Hava] [-Donanim f16_iki_tank | ah1p_iki_lancer]
.\ecisim.ps1 resim -Arac f16 -Kamera 2 -An 5 -Dosya cikti.png
.\ecisim.ps1 demo            # gösteri uçuşunu izletir; -Dosya ucus.mp4 yazılırsa videoya kaydeder
.\ecisim.ps1 duzenle         # Unreal Editor
```

| Klasör | İçerik |
| --- | --- |
| `Plugins/SimCore` | Kitaplığı bağlar. 120 Hz sabit adım, eksen çevrimi, kemikler, ışıklar, göstergeler, efektler, kişiler. Çekirdeğin başlıkları yalnızca burada kullanılır |
| `Source/EciSim` | Sade deneme sahası, pist ve helikopter alanı, sürüş, uçuş, kamera, gösterge, testler |
| `Data/visuals.json` | Hangi tür hangi modeli kullanır; paketteki hangi değer neyi oynatır, yakar veya çıkarır; kamera ölçüleri |
| `Data/visuals_kutuphane.json` | Kütüphanedeki 50 türün aynı bilgileri. `Araclar/gorsel_uret.py` yazar, elle değiştirilmez |
| `Data/materials.json` | Blender'dan okunan malzemelere düzeltmeler ve lambaların ışıma gücü |
| `Araclar` | `aktar` komutunun betikleri: malzemeler, duman ve leke dokuları, far ışık dağılımı; otobüs, zırhlı ve askerî araç modelleri |
| `Content/AssetStore` | İçe aktarılan modeller, git'e girmez |

Bütün türlerin modeli bağlıdır. Yeni bir türün görüntüsü için `Data/visuals.json` dosyasına kayıt eklenir ve `aktar` çalıştırılır; kod değişmez. Modeli hazır olmayan tür `waiting_for_model` listesine yazılır ve sahneye konmaz.

## Gösteri uçuşu

`Data/demo_kaan.json`: pistten kalkış, dışarıdan ve kokpitten manevralar, alçak geçiş. Uçağı çekirdeğin fiziği uçurur; `SimDemo.cpp` içindeki pilot yalnızca lövyeye, gaza, frene ve takıma basar, konum yazmaz. Kod tür adı bilmez, başka bir uçak için yeni bir JSON yeter.

- `ucus`: `an` saniyesinden sonra geçerli kumandalar. `gaz`, `fren`, `takim`, `hava_freni`, `pedal` doğrudan; `cek` ve `yatir` lövye (−1…+1); `burun`, `yatis` (derece), `irtifa` (m) ve `hedef_kuzey`/`hedef_dogu` (m) pilotun tutturduğu değerler.
- `cekimler`: `yer` duran kamera, `gecis` uçağın `ileri_s` saniye önünde duran kamera, `govde` gövdeye bağlı, `takip` arkadan gelen (`duz` ufku düz tutar), `kokpit` pilotun gözü (`bas`: çekimin saniyesi, başın sağa ve yukarı dönüşü).
- Canlı izlerken Esc demoyu keser; bitince uçak izleyene kalır.

## Görüntü

Animasyon, ışık ve efektlerin hepsi durum paketinden sürülür; çekirdeğe geri bir şey yazmaz. Her bölüm `visuals.json` içinde bir listedir, anlamları dosyanın başındaki notlardadır:

| Liste | Dosya | Ne yapar |
| --- | --- | --- |
| `bones`, `bodies`, `clips` | `SimEntityVisual.cpp` | Tekerlek, takım, kumanda yüzeyi, rotor, kapı, dorse |
| `lamps`, `beams` | `SimLamps.cpp` | Far, sinyal, fren, seyir, çarpışma, iniş ışığı, kabin lambası |
| `displays`, `mirrors`, `parts` | `SimDisplays.cpp`, `SimMirrors.cpp`, `SimParts.cpp` | Canlı göstergeler (`SimPages.cpp`), aynalar, eklenen kumanda kolları |
| `vapors` | `SimVapors.cpp` | Yük altında kök uzantısının ve kanadın üstünde yoğuşan buhar; hacim olarak çizilir |
| `tracks` | `SimTracks.cpp` | Dönen palet: baklalar aracın aldığı yol kadar kayar |
| `burners` | `SimBurners.cpp` | Art yakıcı alevi, şok halkaları, ışığı ve sıcak hava titremesi |
| `effects`, `blurs` | `SimEffects.cpp`, `SimBlurs.cpp` | Lastik ve egzoz dumanı, konma dumanı, uç ve egzoz izi, rotor tozu; dönen palin bulanıklığı |
| `person`, `crew` | `SimPeople.cpp`, `SimCrew.cpp` | Yürüyüş, duruş ve işaretler; koltukta oturan, elleri kumandada kişi |

Efektlerin süresi, boyu ve koyuluğu ile lambaların gücü görsel tahmindir, ölçüm değildir.

### Geniş ekranlı kokpit (KAAN, F-35A)

`Araclar/kokpit_uret.py` uçağın FBX'ini `Saved/Uretilen` altına kopyalar, eski ön paneli söker ve yerine tek geniş ekranlı yeni bir panel, siperlik, yan paneller ve ayna gövdeleri kurar; `aktar` bunu kendisi çalıştırır, AssetStore'daki asıl dosya değişmez. Yerleşim görsel tahmindir, gerçek uçağın yayımlanmış ölçüsü değildir. Göstergeler `SimPages.cpp` sayfalarıdır: `panorama` (harita, durum ve pusula, motor ve sistem), `kask` (kaska yansıyan uçuş bilgisi, yalnızca pilotun gözünde), `takim`. Radar ve silah sayfası yoktur, çünkü tasarımda bu donanımların işlevi yazılmaz.

Yeni bir uçağa kurmak için `kokpit_uret.py` içindeki `MODELS` ve `gorsel_uret.py` içindeki `WIDE` tablolarına ekranın yeri, ölçeği ve göz konumu yazılır.

### Deneme sahasının ortamı

Kıyı, deniz, tarlalar ve çimen tek malzemededir (`malzemeler.py`, `terrain`); kokpitteki harita resmi aynı hesaptan çizilir (`doku_uret.py`, `T_Harita`), ikisi birlikte değiştirilmelidir. Yüzey meydandan dışa büyüyen karolardır, 200 km'lik tek düzlemde yakın çimen ışık almaz. Bulutlar motorun hacimsel bulutudur. Göz uyumu gündüz kokpitin karanlık içini saymaz, gece sayar (`TestCourse.cpp`, `SetSun`).

### Kütüphanedeki 50 türün modelleri

- **Uçak, helikopter, İHA, pikap ve kamyon** AssetStore'daki benzer modellerle çizilir (`gorsel_uret.py` başındaki tablolar). Bunlar o tipin birebir kopyası değildir; boyları ve ayrıntıları farklı olabilir. Fizik gerçek ölçüleri kullanır.
- **15 askerî kara aracı** kütüphanede yoktur; `Araclar/zirhli_uret.py` yayımlanan boyutlarda, işaretsiz ve sade modeller üretir. Menteşe ve palet kemikleri vardır; taret ve top sabittir.
- `gorsel_olc.py` modellerdeki menteşe, lamba, koltuk ve egzoz yerlerini ölçer (`gorsel_olcu.json`); `gorsel_uret.py` bağlamaları bu ölçülerden yazar.

```powershell
$env:ECISIM_TUR = 'typhoon m1a2'; .\ecisim.ps1 aktar    # yalnızca bu türlerin modelleri
python Araclar\gorsel_uret.py                           # görsel tanımları yeniden yazar
```

**AssetStore'da düzeltilen model:** `Yolcu_08` (747) kokpitinde ön bölme gözün üstüne çıkıp camı kapatıyordu; `Araclar/depo_duzelt.py` bölmeyi panelin arkasına indirir. Kütüphane git'te olmadığı için yeni kopyada betik bir kez çalıştırılmalıdır (`blender -b --factory-startup --python Araclar\depo_duzelt.py -- ..\AssetStore`). Dosyaların aslı `AssetStore/_Yedek` altında kalır.

Hepsi birden belleğe sığmadığı için sahada en çok üç araç durur; yenisi gelince en eskisi kalkar.

**Yerine kullanılan modeller:** ANKA `TB2`, ODTÜ İHA'sı `IHA_01`, AH-1P `Helikopter_03` modeliyle çizilir. Kütüphanede otobüs yoktur; `Araclar/otobus_uret.py` genel bir 12 metrelik otobüs üretir. Uçak modellerinin kokpiti gerçeğinden küçük olduğu için pilotlar 0,8-0,95 ölçekle çizilir. F-16 ve KAAN modelinde yan kumanda kolunun yanında orta lövye de durur.

Kişiler Microsoft Rocketbox karakterlerinden türetilmiştir (MIT); dağıtımda `AssetStore/07_Karakterler` içindeki `LISANS_Rocketbox.txt` de verilmelidir. `Turk_*` ve havayolu boyalı modeller marka içerir.

## Kullanım

Karada **WASD** sürer, **L** far, **Z / X** sinyal, **V** dörtlü, **K** iç lamba, **O** otobüsün kapıları. **C** kamera (sürücü veya pilot gözü dahil), **U** gündüz, akşam, gece, **Tab** sonraki araç, **Shift+Tab** önceki, **Enter** tür listesi (oklarla seç, **Enter** al, **Esc** kapat). Kişide **Shift** koşar, **1-5** duruş, **G** el işareti. Öbür tuşlar ekranın altında yazar.

Uçakta **aşağı ok / S** lövyeyi çeker, **R / F** gazı artırıp azaltır (%50'nin üstü art yakıcı), **V** flap (olan uçakta), **H** 1500 m'de havada başlatır. Kalkış: tam gaz, 145 knotta çek, 10° burunla tırman, **G** ile takımı topla. Öbür tuşlar ekranın altında yazar.

Helikopterde tuşlar önce **yardımcı pilota** gider: **R / F** tırman ve alçal, **W / S** istenen hız, **A / D** yavaşken yana kay, hızlıyken yatarak dön, **Q / E** burnu çevir, **Boşluk** dur, **L** in. Motor kaybını denemek için havada **I** (motor kolu), ardından **O** (motorsuz iniş). **M** kumandaları size verir: oklar saykılik, **R / F** kolektif, **Boşluk** kuvvet trimi. Yapay zekâ ve Blueprint aynı manevraları `ASimEntity` üzerinden çağırır (`Hover`, `Cruise`, `Land`, `Autorotate`).

AssetStore'da Cobra yoktur; AH-1P, dört palli ve tekerlekli `Helikopter_03` modeliyle çizilir. Fizik iki palli, kızaklı Cobra'nındır.

Savas_01 modelinin tekerlek aralığı 3,03 m, gerçek F-16'nınki 4,0 m'dir. Fizik gerçek ölçüyü kullanır, model yalnızca görüntüdür.

**Henüz yok:** engebeli zemin (çekirdek düz zemin kabul eder), çarpışma, ses, paketlenmiş sürüm. Paketlemede `sim-core/data` ve `Data` klasörleri uygulamaya kopyalanmalıdır; `JSBSim.dll` kendiliğinden kopyalanır.
