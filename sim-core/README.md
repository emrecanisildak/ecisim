# sim-core

Unreal'den bağımsız C++20 simülasyon kitaplığı. Tasarımı `Design.md` dosyasındadır.

```powershell
cmake --preset varsayilan
cmake --build --preset varsayilan
ctest --preset varsayilan                    # yaklaşık 7 s
build\Release\tanim data                     # bütün veri dosyalarını denetler
build\Release\tanim data taksi               # birleşmiş tanım, değerlerin durumu ve kaynağı
```

- **Yeni tür:** `data/entities/<ad>.json`, `extends` ile atasından yalnızca farkını yazar.
- **Yeni davranış:** `src/motion` veya `src/subsystems` altında bir sınıf, `REGISTER_MOTION` ya da `REGISTER_SUBSYSTEM` satırı, `src/builtins.cpp` içinde bir satır ve `data/fields` altında alan listesi.
- **Yeni uçak:** yalnızca veri: `data/entities` (kütle, kumanda yüzeyleri, takma noktaları), `data/aero`, `data/jet_engine`, `data/gear`. Örnek `f16`.
- **Uçağa komut:** `PilotApi` (`include/simcore/pilot_api.h`): lövye, gaz, takım, fren, hava freni, yük bırakma.
- **Değerlerin durumu:** `measured` ve `published` kaynak ister, kaynağı yazılmayan değer `estimated` sayılır.

## Uçak modeli

Hareket denklemlerini, atmosferi ve tekerlek temasını [JSBSim](https://github.com/JSBSim-Team/jsbsim) 1.3.3 çözer. İlk derlemede internetten indirilir ve özetiyle doğrulanır. Başlıkları yalnızca `src/motion/jsbsim_*` içinde kullanılır. LGPL 2.1 lisanslıdır: ayrı `JSBSim.dll` olarak kalmalı, dağıtımda lisans metni de verilmelidir.

F-16'nın aerodinamiği, kütlesi ve motoru NASA TP-1538 (1979) raporundandır. Rapor yaklaşık Mach 0,6'ya kadar geçerlidir; üstünde tahmin kullanılır ve paketteki `data_valid` 0 olur. Hangi değerin tahmin olduğunu `tanim data f16` listeler.

`Design.md`'den ayrılan noktalar:

- **Kumanda yasası (Ek A.1):** Tarif edilen yasa bu veriyle hücum açısını tutamadı: 25° sınırda 69°'ye, 9 g sınırda 12 g'ye çıktı. Yerine G hatasını yunuslama hızına çeviren, hücum açısı ve yatış-yunuslama birleşimini de sınırlayan bir yasa yazıldı (`src/motion/control_law.cpp`).
- **Kütle, yakıt, motor ve kumanda yüzeyleri** JSBSim'in kendi bölümlerinde değil burada hesaplanır; böylece takılan ekipman ve motorlar öbür türlerdekiyle aynı yoldan geçer.
- **Cessna 172** atlandı.

Henüz yok: kuyruk kancası, yakıt akıtan harici tank, bırakılan yükün ayrı cisim olması, yer etkisi, N1/N2 göstergeleri, ana elektrik şalteri.
