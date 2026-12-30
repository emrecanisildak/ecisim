// FFT okyanus (Tessendorf): JONSWAP + yonlu yayilim spektrumu, 4 kademe (cascade), CPU'da ters FFT.
//
// Neden CPU: (1) gemi kaldirma kuvveti / alcak ucus icin yukseklik sorgusu goruntuyle AYNI alandan gelir
// (GetHeight), (2) hesap golgelendirici modulu / render is parcacigi kodu gerektirmez (tek modul, UE surumunden
// bagimsiz), (3) 4 x 256^2 icin 8 ters FFT is parcacigi havuzunda ~birkac ms, oyun is parcacigini tutmaz.
//
// Kademeler: yama boyu L (m) birbirinin kati degil (4096 / 613 / 97 / 17) -> ortak periyot yok, ufka kadar
// tekrar eden desen gorunmez. Her kademe yalniz kendi dalga sayisi bandini tasir (cift sayim yok):
//   [2pi/L_i ... 6 * 2pi/L_(i+1))  -> en kisa dalga ~6.7 doku pikseli (fazla orneklenmis, mip gerekmez).
// Cikti (kademe basina iki RGBA16F doku):
//   A (kose):  R = yatay kayma dogu (m, choppiness ile carpilmis), G = yatay kayma kuzey, B = yukseklik (m)
//   B (piksel): R = dh/d(dogu), G = dh/d(kuzey), B = yatay kaymanin iraksamasi (Jacobian ~ 1 + B), A = kalici kopuk
// Eksenler: x = dogu, y = kuzey (m), dunyaya sabit; doku UV = (x, y) / L.

#pragma once

#include "CoreMinimal.h"

struct FAISimSeaState
{
	float WindSpeed = 7.f;        // U10 (m/s)
	float WindToRad = 0.f;        // dalgalarin GITTIGI yon: dogudan kuzeye dogru aci (rad)
	float FetchM = 300000.f;      // ruzgarin estigi acik deniz mesafesi (m)
	float Choppiness = 1.0f;      // yatay kayma carpani (lambda)
	float SwellHeightM = 0.f;     // olu deniz (swell) belirgin yuksekligi (m), 0 = yok
	float SwellLengthM = 180.f;   // olu deniz dalga boyu (m)
	float SwellToRad = 0.f;
	int32 Seed = 1337;

	bool operator==(const FAISimSeaState& O) const
	{
		return WindSpeed == O.WindSpeed && WindToRad == O.WindToRad && FetchM == O.FetchM && Choppiness == O.Choppiness
			&& SwellHeightM == O.SwellHeightM && SwellLengthM == O.SwellLengthM && SwellToRad == O.SwellToRad && Seed == O.Seed;
	}
};

class FAISimOceanFFT
{
public:
	static constexpr int32 NumCascades = 4;
	static constexpr int32 N = 256;

	struct FFields            // bir kademenin anlik alanlari (N*N)
	{
		TArray<float> H, Dx, Dy;
	};
	struct FFrame             // bir benzetim adiminin sonucu
	{
		FFields Fields[NumCascades];
		uint8* TexA[NumCascades] = {};     // FMemory::Malloc, N*N*4 half; yuklenince sahiplik render komutuna gecer
		uint8* TexB[NumCascades] = {};
		float Time = 0.f;
	};

	FAISimOceanFFT();
	~FAISimOceanFFT();

	/** Is parcaciginda: State degistiyse spektrumu yeniden kurar, Time anindaki alanlari Out'a yazar. */
	void Simulate(const FAISimSeaState& State, float Time, float Dt, FFrame& Out);

	/** Oyun is parcacigi: verilen karenin alanlarindan (x dogu, y kuzey, m) su yuksekligi; yatay kayma geri cozulur. */
	static float SampleHeight(const FFrame& Frame, const float* PatchM, float Choppiness, double X, double Y);

	float PatchM[NumCascades] = {4096.f, 613.f, 97.f, 17.f};
	float MinWaveM[NumCascades] = {};      // kademenin tasidigi en kisa dalga boyu (m)
	float SlopeVar[NumCascades] = {};      // egim varyansi (dh/dx^2 + dh/dy^2 ortalamasi)
	float SignificantHeightM = 0.f;        // olculen 4 * sigma
	float PeakWavelengthM = 0.f;

private:
	struct FCascade
	{
		float L = 0.f, KMin = 0.f, KMax = 0.f;
		TArray<FVector2f> H0;      // h0(k)
		TArray<FVector2f> H0m;     // conj(h0(-k))
		TArray<float> Omega;
		TArray<float> Foam;        // kalici kopuk (0..1)
		float FoamBias = 0.3f;
		TArray<FVector2f> Work0, Work1;
	};
	void BuildSpectrum(const FAISimSeaState& State);
	void SimulateCascade(int32 Ci, float Time, float Dt, float Chop, FFrame& Out);
	void Ifft2D(TArray<FVector2f>& Data) const;
	void Fft1D(FVector2f* Data, int32 Stride) const;

	FCascade Cascades[NumCascades];
	FAISimSeaState Built;
	bool bBuilt = false;
	TArray<int32> BitRev;
	TArray<FVector2f> Twiddle;     // e^{+i 2 pi j / N}, j < N/2
};
