# Unreal uygulaması

Unreal 5.8 projesi. Fizik burada değil, `sim-core` kitaplığındadır; Unreal komut gönderir ve durum paketini çizer.

```powershell
.\ecisim.ps1 derle           # çekirdek ve Unreal
.\ecisim.ps1 aktar           # modelleri AssetStore'dan alır (ilk kurulumda bir kez)
.\ecisim.ps1 test            # çekirdek testleri ve Unreal testleri, yaklaşık 1 dakika
.\ecisim.ps1 sur [-Arac f16 | ah1p] [-Hava] [-Donanim f16_iki_tank | ah1p_iki_lancer]
.\ecisim.ps1 resim -Arac f16 -Kamera 2 -An 5 -Dosya cikti.png
.\ecisim.ps1 duzenle         # Unreal Editor
```

| Klasör | İçerik |
| --- | --- |
| `Plugins/SimCore` | Kitaplığı bağlar. 120 Hz sabit adım, eksen çevrimi, kemiklerin oynatılması. Çekirdeğin başlıkları yalnızca burada kullanılır |
| `Source/EciSim` | Sade deneme sahası, pist ve helikopter alanı, sürüş, uçuş, kamera, gösterge, testler |
| `Data/visuals.json` | Hangi tür hangi modeli kullanır; paketteki hangi değer hangi kemiği, klibi veya alevi oynatır; kamera ölçüleri |
| `Content/AssetStore` | İçe aktarılan modeller, git'e girmez |

`otobus`, `tir`, `anka`, `odtu_iha`, `kaan`, `phantom3_adv` ve kişilerin fiziği hazırdır, modeli henüz bağlanmadı. `visuals.json` içindeki `waiting_for_model` listesinde dururlar ve sahneye konmazlar.

Yeni bir türün görüntüsü için `Data/visuals.json` dosyasına kayıt eklenir ve `aktar` çalıştırılır; kod değişmez.

Uçakta **aşağı ok / S** lövyeyi çeker, **R / F** gazı artırıp azaltır (%50'nin üstü art yakıcı), **H** 1500 m'de havada başlatır. Kalkış: tam gaz, 145 knotta çek, 10° burunla tırman, **G** ile takımı topla. Öbür tuşlar ekranın altında yazar.

Helikopterde tuşlar önce **yardımcı pilota** gider: **R / F** tırman ve alçal, **W / S** istenen hız, **A / D** yavaşken yana kay, hızlıyken yatarak dön, **Q / E** burnu çevir, **Boşluk** dur, **L** in. Motor kaybını denemek için havada **I** (motor kolu), ardından **O** (motorsuz iniş). **M** kumandaları size verir: oklar saykılik, **R / F** kolektif, **Boşluk** kuvvet trimi. Yapay zekâ ve Blueprint aynı manevraları `ASimEntity` üzerinden çağırır (`Hover`, `Cruise`, `Land`, `Autorotate`).

AssetStore'da Cobra yoktur; AH-1P, dört palli ve tekerlekli `Helikopter_03` modeliyle çizilir. Fizik iki palli, kızaklı Cobra'nındır.

Savas_01 modelinin tekerlek aralığı 3,03 m, gerçek F-16'nınki 4,0 m'dir. Fizik gerçek ölçüyü kullanır, model yalnızca görüntüdür.

**Henüz yok:** engebeli zemin (çekirdek düz zemin kabul eder), çarpışma, ses, paketlenmiş sürüm. Paketlemede `sim-core/data` ve `Data` klasörleri uygulamaya kopyalanmalıdır; `JSBSim.dll` kendiliğinden kopyalanır.
