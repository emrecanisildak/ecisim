# sim-core

Unreal'den bağımsız C++20 simülasyon kitaplığı. Tasarımı `Design.md` dosyasındadır.

```powershell
cmake --preset varsayilan
cmake --build --preset varsayilan
ctest --preset varsayilan -j 8               # yaklaşık 20 s
build\Release\tanim data                     # bütün veri dosyalarını denetler
build\Release\tanim data taksi               # birleşmiş tanım, değerlerin durumu ve kaynağı
```

- **Yeni tür:** `data/entities/<ad>.json`, `extends` ile atasından yalnızca farkını yazar.
- **Yeni davranış:** `src/motion` veya `src/subsystems` altında bir sınıf, `REGISTER_MOTION` ya da `REGISTER_SUBSYSTEM` satırı, `src/builtins.cpp` içinde bir satır ve `data/fields` altında alan listesi.
- **Yeni uçak:** yalnızca veri: `data/entities` (kütle, kumanda yüzeyleri, takma noktaları), `data/aero`, `data/jet_engine`, `data/gear`. Örnek `f16`.
- **Yeni helikopter:** yalnızca veri: `data/entities` (rotorlar, gövde, kumanda yolları, aktarma, SAS), `data/airfoil`, `data/turboshaft`, `data/gear`. Örnek `ah1p`. Motor sayısı ve rotorun dönüş yönü de veridir.
- **Uçağa komut:** `PilotApi` (`include/simcore/pilot_api.h`): lövye, gaz, takım, fren, hava freni, yük bırakma.
- **Helikoptere komut:** `HelicopterApi` (kolektif, saykılik, pedal, trim, motor kolu, SAS, yük bırakma). Üstündeki `HelicopterPilot` askı, seyir, yönlendirme, iniş ve motorsuz iniş yapar; yalnızca bu API'yi ve göstergeleri kullanır.
- **Yeni İHA, drone, kara aracı veya meslek:** yalnızca veri. Örnekler `anka`, `phantom3_adv`, `otobus`, `itfaiyeci`.
- **Kara aracına komut:** `DriverApi`; retarder, römork freni, römorku ayırma ve kapılar yalnızca donanımı olan araçta çalışır.
- **İHA'ya ve drona komut:** `UavOperatorApi`, `DroneOperatorApi`. Komutlar gecikmesi, menzili ve kesilmesi olan bir veri bağından geçer.
- **Kişiye komut:** `PersonApi`; üstündeki `PersonTasks` noktalara yürür, izler, araca biner. Oturan kişi aracı `Operate` ile, yalnızca koltuğunun sunduğu kumandalarla kullanır.
- **Çok sayıda entity:** `World::SetThreads(n)` adımı çekirdeklere dağıtır; sonuç iş parçacığı sayısına bağlı değildir.
- **Işıklar:** `lights` listesi hangi ışığın hangi komut veya değerle yandığını, yanıp sönmesini yazar; paket `light.<ad>` olarak verir. Yeni ışık yalnızca veridir.
- **Değerlerin durumu:** `measured` ve `published` kaynak ister, kaynağı yazılmayan değer `estimated` sayılır.

## Uçak modeli

Hareket denklemlerini, atmosferi ve tekerlek temasını [JSBSim](https://github.com/JSBSim-Team/jsbsim) 1.3.3 çözer. İlk derlemede internetten indirilir ve özetiyle doğrulanır. Başlıkları yalnızca `src/motion/jsbsim_*` içinde kullanılır. LGPL 2.1 lisanslıdır: ayrı `JSBSim.dll` olarak kalmalı, dağıtımda lisans metni de verilmelidir.

F-16'nın aerodinamiği, kütlesi ve motoru NASA TP-1538 (1979) raporundandır. Rapor yaklaşık Mach 0,6'ya kadar geçerlidir; üstünde tahmin kullanılır ve paketteki `data_valid` 0 olur. Hangi değerin tahmin olduğunu `tanim data f16` listeler.

`Design.md`'den ayrılan noktalar:

- **Kumanda yasası (Ek A.1):** Tarif edilen yasa bu veriyle hücum açısını tutamadı: 25° sınırda 69°'ye, 9 g sınırda 12 g'ye çıktı. Yerine G hatasını yunuslama hızına çeviren, hücum açısı ve yatış-yunuslama birleşimini de sınırlayan bir yasa yazıldı (`src/motion/control_law.cpp`).
- **Kütle, yakıt, motor ve kumanda yüzeyleri** JSBSim'in kendi bölümlerinde değil burada hesaplanır; böylece takılan ekipman ve motorlar öbür türlerdekiyle aynı yoldan geçer.
- **Cessna 172** ilk sırada atlanmıştı; sonradan kütüphaneyle eklendi.

Henüz yok: kuyruk kancası, yakıt akıtan harici tank, bırakılan yükün ayrı cisim olması, yer etkisi, N1/N2 göstergeleri, ana elektrik şalteri.

## Helikopter modeli

Ana rotor kendi modülümüzdür (`src/motion/rotor.*`): kuvvetler 12 pal açısında ve pal boyunca 12 parçada, profil tablosundan hesaplanır. Çırpma, gecikmeli aşağı akım, yer etkisi, vortex halkası ve tutunma kaybı vardır. Gövdenin hareketini ve yer temasını yine JSBSim çözer. `tanim data ah1p` hangi değerin yayımlanmış, hangisinin tahmin olduğunu listeler.

| Karşılaştırma | Sonuç |
| --- | --- |
| Güç, 39 ölçüm noktası (ADA025476, ADA067757) | Ortalama sapma %4,8, en büyük %10,9. Yer etkisi dışındaki askı ve düz uçuş noktaları ayarda kullanıldı, yer etkisindeki askı ve 1978 noktaları kullanılmadı |
| Motorsuz alçalma, AH-1G (AD0874210) | 1.850 ft/dk, ölçülen 1.815 |
| Denge kumandaları (NASA CR-3144) | Kolektif, yanal saykılik, kuyruk rotoru ve yatış yaklaşık 1° içinde. Askıda gövde açısı 2,5° farklı: raporun ağırlık merkezi belirsiz |
| Kumanda etkisi (ADA025476), 1 inç | Yatış ve yunuslama hızı ölçülenden yaklaşık %35, sapma yaklaşık %55 fazla |

`Design.md`'den ayrılan noktalar:

- **6. kabul ölçütü karşılanmıyor.** Tek taraftan 250 kg bırakılınca, SAS açık ve kumanda sabitken yatış 5° içinde kalmıyor: 1 saniyede yaklaşık 9°, 3 saniyede 22°. Yayımlanmış AH-1G SAS'ı yalnızca açısal hızı söndürür, yatışı tutmaz (SAS kapalıyken 3 saniyede 100°'yi geçer). Test bunun yerine manevra pilotu tutarken yatışın 5° içinde kaldığını sınar.
- **Motor kaybı:** 1 saniye gecikmeyle kolektif indirilince rotor devri en az %91'dir (sınır %91), inişten önce burun kaldırılırken kısa süre %106'ya çıkar (sınır %105). 120 knotta 2 saniye gecikmede %81'e düşer, yine de yumuşak inilir.
- **Rotor:** Pallerin 4 alt adımda tek tek ilerletilmesi yerine çırpmanın birinci harmoniği çözülür; 500 helikopterin 1 saniyesi yaklaşık 1 saniye sürer. JSBSim rotorlu ara iskelet adımı atlandı.
- **Gövdenin sürüklemesi** ölçülen güce uysun diye yayımlanmış AH-1G değerine 0,45 m² eklendi.
- **Kuyruk rotoru veteri** iki raporda çelişiyor (11,5 ve 8,41 inç); 11,5 kullanıldı.

Henüz yok: pal esnemesi, asılı yük, rotorun yere veya engele çarpması, bırakılan yükün ayrı cisim olması. Radar, kamera, taret ve lançer yalnızca kütlesi olan yer tutuculardır.

## Entity kütüphanesi

| Tür | Dosya | Ölçülen veya yayımlanan değerle karşılaştırma |
| --- | --- | --- |
| Otobüs | `otobus` | Dönüş dairesi 23,23 m (yayımlanan 22,97). 0-50 km/h boş 8,3 s, dolu 11,7 s |
| Çekici ve yarı römork | `tir` | Dönüş halkası dış 12,47 m, iç 5,37 m (12,5 ve 5,3 sınırına uyar). Devrilme eşiği 0,51 g (`Design.md` 0,46) |
| İHA | `odtu_iha` | Hücum açısı %5, pervane devri %10, salınım kipleri %10-15 içinde (ODTÜ tezi) |
| İHA ve SİHA | `anka`, donanımlar `anka_kesif`, `anka_siha` | 113 kt (117), 31,8 saat (30), tavan 29.800 ft (30.000). Uçuş verisi yok; yayımlanan bu değerlere ayarlandı |
| Savaş uçağı | `kaan` | 8,85 g, 235°/s, kalkış 492 m. En yüksek hız 11.000 m'de Mach 1,52 (yayımlanan 1,8) |
| Drone | `phantom3_adv` | NASA rüzgâr tüneli: taşıma %4,5, güç %3,8 içinde. Yavaş uçuşta 21,3 dakika (yayımlanan 23) |
| Kişiler | `asker`, `polis`, `itfaiyeci`, `savas_pilotu`, `sivil_pilot`, `sivil` | 30 m koşu 4,97 s (formülle aynı). Beş yükte beş hız değeri de `Design.md` 14.2 tablosunun %1-2'si içinde |

500 entity'nin bir saniyesi tek iş parçacığında: F-16 1,5 s, ANKA 1,1 s, Phantom 3 1,2 s, AH-1P 1,0 s, TIR 0,3 s. 1000 kişi 0,06 s. 1000 kişi ile 500 F-16 birlikte, 8 iş parçacığında 0,74 s.

`Design.md`'den ayrılan noktalar:

- **TIR:** Beşinci teker yay değil, örtük çözülen bir bağdır. Ayrılan römork aynı entity'nin ikinci gövdesi olarak kalır. Lastikler dikeyde yumuşak değildir; devrilme eşiğinin yüksek çıkması buna bağlanabilir. Katlanan dorse 118°'de kabine dayanır (`swing_max_deg`, geometriden tahmin); temasın hasarı hesaplanmaz.
- **Otobüs:** DIWA şanzımanın birinci vitesi tork çeviriciyle yaklaşık modellenir.
- **KAAN:** Aerodinamiği ve motoru F-16'dan ölçeklendi; boş kütle ve yakıt için güvenilir kaynak yok. Motor tablosu Mach 1,0'da bittiği için üst hız eksik kalır, sonucu tutturmak için ayar yapılmadı.
- **Drone:** 500 drone hedefi 0,6 s idi, 1,2 s sürer; bunun üçte ikisi JSBSim'in kendi adımıdır. DAx8 ayrı bir tür olarak yazılmadı; altı ve sekiz rotor, testte Phantom parçalarıyla sınanır. Altı ve daha çok rotorda duran motorun yükü öbürlerine dağıtılır.
- **Kişi:** `operate`, `pickUp` ve `putDown` yoktur, çünkü çekirdekte kapı ve nesne yoktur; ele alınan şey el noktasına takılır. Hareket herkes için 60 Hz'dir, 10 Hz ve 1 Hz seviyeleri yazılmadı. Eylem katmanında yol bulma yoktur, hedefe düz gidilir.
- **Basamaklı merdiven** kaynaktaki yavaş tırmanma hızını (0,71 m/s) rahat yürüyüşe karşılık sayar, öbür tempoları aynı oranda yavaşlatır. Dik el merdiveninin hızı, duruş geçiş süreleri ve ekipman takma süreleri tahmindir.

Kişiler için engeller `IObstacles`, dik merdivenler `World::SetLadders` ile verilir. Araçlar engellere henüz çarpmaz. Zemin sınıfı ile engel sınıfı, birden çok iş parçacığı kullanılıyorsa eşzamanlı okunabilmelidir.

## Kütüphane: 50 tür

Türler, ticari simülatör kütüphanesi VR-Forces'ta bulunan araçlardan seçildi; adlar [MAK ONE 2026 Model Catalog](https://docs.mak.com/support/MAK_ONE_2026_Model_Catalog.pdf) ile karşılaştırıldı. O kütüphaneden veri veya model alınmadı.

| Sınıf | Türler |
| --- | --- |
| Savaş ve eğitim uçağı | JAS 39 Gripen `gripen`, Eurofighter Typhoon `typhoon`, F-22 Raptor `f22`, F-35A Lightning II `f35a`, Su-35 `su35`, Mirage 2000 `mirage2000`, F/A-18F Super Hornet `fa18f`, A-10 Thunderbolt II `a10`, MiG-21bis `mig21`, T-6 Texan II `t6`, L-39 Albatros `l39` |
| Nakliye ve görev uçağı | C-130J Super Hercules `c130j`, C-17 Globemaster III `c17`, C-295 `c295`, A330 MRTT `a330_mrtt`, CL-415 `cl415`, U-28A Draco `u28a` |
| Sivil uçak | Airbus A320 `a320`, Boeing 737-800 `b737_800`, Boeing 777-300ER `b777_300er`, Boeing 747-400 `b747_400`, Airbus A380 `a380`, ATR 72-600 `atr72_600`, Cessna 172 `cessna172` |
| Helikopter | AH-64D Apache `ah64d`, UH-60M Black Hawk `uh60m`, CH-47F Chinook `ch47f`, EC-135 `ec135`, AS 550 Fennec `as550`, AW139 `aw139`, Ka-27 `ka27` |
| İHA ve drone | Bayraktar TB2 `tb2`, DJI Mavic 3 Pro `mavic3pro` |
| Paletli araç | M1A2 Abrams `m1a2`, Leopard 2A4 `leopard2a4`, M60T Sabra `m60t`, T-72A `t72`, T-90M `t90m`, M113 `m113`, M2A2 Bradley `m2a2`, BMP-2 `bmp2`, T-155 Fırtına `t155` |
| Tekerlekli askerî araç | BTR-80 `btr80`, M1126 Stryker `m1126`, HMMWV M1025 `m1025`, Cougar 6x6 MRAP `cougar`, M1083 MTV kamyon `m1083`, M142 HIMARS `m142` |
| Sivil kara aracı | Pikap, çift kabinli 4x4 `pikap`, Kapalı kasa kamyon `kutu_kamyon` |

Dosyaları `tools/veri/kutuphane` yazar; elle değiştirilmez. Bir değeri değiştirmek veya tür eklemek için oradaki tabloya yazılır:

```powershell
python tools\veri\kutuphane\uret.py             # 50 türün dosyaları
python tools\veri\kutuphane\uret.py --ayarla    # yayımlanan azami hızı veren sürüklemeyi yeniden arar
```

- **Yayımlanan:** boyut, kütle, motor gücü veya itkisi, rotor çapı, azami hız. Kaynak çoğunlukla Wikipedia'dır, yani ikinci eldir; her değerin kaynağı `tanim data <tür>` çıktısında yazar.
- **Tahmin:** geri kalan her şey. Sesüstü savaş uçaklarının aerodinamiği F-16'nın tablosundan ölçeklenir; öbür uçaklarınki geometriden ders kitabı bağıntılarıyla hesaplanır. Atalet, takım yayları, vites oranları, süspansiyon ve rotor profilleri sınıfa göre tahmindir.
- **Ayar:** Uçakta ve helikopterde sürükleme, yayımlanan azami hızı verecek şekilde ayarlandı. Azami hızın tutması bu yüzden doğrulama sayılmaz.
- **Sınama** (`tests/test_library.cpp`): Uçak kalkar, tırmanır, döner ve konar. Helikopter askıda durur, hızlanır ve iner. Kara aracı azami hızına çıkar, frenler, döner. TB2 yer istasyonundan uçar. Bunlar türün kullanılabilir olduğunu gösterir, gerçeğine ne kadar benzediğini göstermez.
- **Palet:** İki palet ayrı sürülür; dönüşte kayma ve yerinde dönüş hesaplanır. Taret ve top döndürülmez. Silah, radar ve ikaz sistemi yalnızca kütlesi olan yer tutucudur.
- **Tekerlekli helikopterlerin takımı** frenli kızak gibi davranır, yerde yürümez. CH-47 ve Ka-27'de iki rotor ayrı hesaplanır.
