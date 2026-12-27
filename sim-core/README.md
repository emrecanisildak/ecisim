# sim-core

Unreal'den bağımsız C++20 simülasyon kitaplığı. Tasarımı `Design.md` dosyasındadır.

```powershell
cmake --preset varsayilan
cmake --build --preset varsayilan
ctest --preset varsayilan                    # yaklaşık 9 s
build\Release\tanim data                     # bütün veri dosyalarını denetler
build\Release\tanim data taksi               # birleşmiş tanım, değerlerin durumu ve kaynağı
```

- **Yeni tür:** `data/entities/<ad>.json`, `extends` ile atasından yalnızca farkını yazar.
- **Yeni davranış:** `src/motion` veya `src/subsystems` altında bir sınıf, `REGISTER_MOTION` ya da `REGISTER_SUBSYSTEM` satırı, `src/builtins.cpp` içinde bir satır ve `data/fields` altında alan listesi.
- **Yeni uçak:** yalnızca veri: `data/entities` (kütle, kumanda yüzeyleri, takma noktaları), `data/aero`, `data/jet_engine`, `data/gear`. Örnek `f16`.
- **Yeni helikopter:** yalnızca veri: `data/entities` (rotorlar, gövde, kumanda yolları, aktarma, SAS), `data/airfoil`, `data/turboshaft`, `data/gear`. Örnek `ah1p`. Motor sayısı ve rotorun dönüş yönü de veridir.
- **Uçağa komut:** `PilotApi` (`include/simcore/pilot_api.h`): lövye, gaz, takım, fren, hava freni, yük bırakma.
- **Helikoptere komut:** `HelicopterApi` (kolektif, saykılik, pedal, trim, motor kolu, SAS, yük bırakma). Üstündeki `HelicopterPilot` askı, seyir, yönlendirme, iniş ve motorsuz iniş yapar; yalnızca bu API'yi ve göstergeleri kullanır.
- **Değerlerin durumu:** `measured` ve `published` kaynak ister, kaynağı yazılmayan değer `estimated` sayılır.

## Uçak modeli

Hareket denklemlerini, atmosferi ve tekerlek temasını [JSBSim](https://github.com/JSBSim-Team/jsbsim) 1.3.3 çözer. İlk derlemede internetten indirilir ve özetiyle doğrulanır. Başlıkları yalnızca `src/motion/jsbsim_*` içinde kullanılır. LGPL 2.1 lisanslıdır: ayrı `JSBSim.dll` olarak kalmalı, dağıtımda lisans metni de verilmelidir.

F-16'nın aerodinamiği, kütlesi ve motoru NASA TP-1538 (1979) raporundandır. Rapor yaklaşık Mach 0,6'ya kadar geçerlidir; üstünde tahmin kullanılır ve paketteki `data_valid` 0 olur. Hangi değerin tahmin olduğunu `tanim data f16` listeler.

`Design.md`'den ayrılan noktalar:

- **Kumanda yasası (Ek A.1):** Tarif edilen yasa bu veriyle hücum açısını tutamadı: 25° sınırda 69°'ye, 9 g sınırda 12 g'ye çıktı. Yerine G hatasını yunuslama hızına çeviren, hücum açısı ve yatış-yunuslama birleşimini de sınırlayan bir yasa yazıldı (`src/motion/control_law.cpp`).
- **Kütle, yakıt, motor ve kumanda yüzeyleri** JSBSim'in kendi bölümlerinde değil burada hesaplanır; böylece takılan ekipman ve motorlar öbür türlerdekiyle aynı yoldan geçer.
- **Cessna 172** atlandı.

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
