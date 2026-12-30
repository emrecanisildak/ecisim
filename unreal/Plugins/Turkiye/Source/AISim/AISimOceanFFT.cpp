#include "AISimOceanFFT.h"

#include "Async/ParallelFor.h"
#include "Math/Float16Color.h"
#include "Math/RandomStream.h"

#include <cmath>

namespace
{
constexpr float kGrav = 9.81f;
constexpr float kTwoPi = 6.28318530718f;

// JONSWAP (fetch sinirli), tam gelismis deniz sinirinda Pierson-Moskowitz tepe frekansina kenetli
struct FJonswap
{
	float Alpha = 0.0081f, Wp = 1.f, Gamma = 3.3f;
	void Set(float U, float Fetch)
	{
		U = FMath::Max(U, 0.3f);
		Fetch = FMath::Max(Fetch, 1000.f);
		Wp = 22.f * FMath::Pow(kGrav * kGrav / (U * Fetch), 1.f / 3.f);
		Wp = FMath::Max(Wp, 0.877f * kGrav / U);                    // tam gelismis deniz
		Alpha = 0.076f * FMath::Pow(U * U / (Fetch * kGrav), 0.22f);
		Alpha = FMath::Max(Alpha, 0.0081f);
		// tam gelismis denize yaklastikca tepe sivrilmesi kalkar (gamma 3.3 -> 1: Pierson-Moskowitz); yoksa Hs ~%35 fazla
		const float WpPm = 0.877f * kGrav / U;
		Gamma = FMath::Lerp(1.f, 3.3f, FMath::Clamp((Wp / WpPm - 1.f) * 2.f, 0.f, 1.f));
	}
	float S(float W) const
	{
		if (W < 1e-4f) return 0.f;
		const float Sig = W <= Wp ? 0.07f : 0.09f;
		const float R = FMath::Exp(-FMath::Square(W - Wp) / (2.f * Sig * Sig * Wp * Wp));
		return Alpha * kGrav * kGrav / FMath::Pow(W, 5.f) * FMath::Exp(-1.25f * FMath::Pow(Wp / W, 4.f)) * FMath::Pow(Gamma, R);
	}
};

// cos^2s yonlu yayilim (Mitsuyasu / Hasselmann bicimi): tepe frekansinda dar, uzaklastikca genis
float Spread(float W, float Wp, float DTheta)
{
	const float X = W / Wp;
	float S = X <= 1.f ? 16.f * FMath::Pow(X, 5.f) : 16.f * FMath::Pow(X, -2.5f);
	S = FMath::Clamp(S, 1.f, 16.f);
	const float C = FMath::Abs(FMath::Cos(0.5f * DTheta));
	if (C < 1e-4f) return 0.f;
	// normalizasyon: Gamma(s+1) / (2 sqrt(pi) Gamma(s+1/2))
	const float Norm = (float)std::exp(std::lgamma((double)S + 1.0) - std::lgamma((double)S + 0.5)) / (2.f * 1.7724539f);
	return Norm * FMath::Pow(C, 2.f * S);
}
}

FAISimOceanFFT::FAISimOceanFFT()
{
	int32 Bits = 0;
	while ((1 << Bits) < N) ++Bits;
	BitRev.SetNumUninitialized(N);
	for (int32 i = 0; i < N; ++i)
	{
		int32 R = 0;
		for (int32 b = 0; b < Bits; ++b) if (i & (1 << b)) R |= 1 << (Bits - 1 - b);
		BitRev[i] = R;
	}
	Twiddle.SetNumUninitialized(N / 2);
	for (int32 j = 0; j < N / 2; ++j)
	{
		const float A = kTwoPi * j / N;
		Twiddle[j] = FVector2f(FMath::Cos(A), FMath::Sin(A));
	}
	for (int32 c = 0; c < NumCascades; ++c)
	{
		FCascade& C = Cascades[c];
		C.L = PatchM[c];
		C.KMin = c == 0 ? 0.f : 6.f * kTwoPi / PatchM[c];
		C.KMax = c + 1 < NumCascades ? 6.f * kTwoPi / PatchM[c + 1] : 0.5f * PI * N / PatchM[c];
		MinWaveM[c] = kTwoPi / C.KMax;
	}
}

FAISimOceanFFT::~FAISimOceanFFT() {}

void FAISimOceanFFT::BuildSpectrum(const FAISimSeaState& State)
{
	FJonswap J;
	J.Set(State.WindSpeed, State.FetchM);
	PeakWavelengthM = kTwoPi * kGrav / (J.Wp * J.Wp);
	// kilcal / cok kisa dalgalari bastir (ruzgar hizina bagli alt sinir)
	const float SmallL = FMath::Max(0.02f, PeakWavelengthM * 0.0005f);
	// olu deniz: dar bantli Gauss (dalga sayisinda) + dar yon
	const float SwellK = kTwoPi / FMath::Max(State.SwellLengthM, 20.f);
	const float SwellSigK = SwellK * 0.12f;
	const float SwellVar = FMath::Square(State.SwellHeightM / 4.f);
	double Var = 0.0;
	for (int32 c = 0; c < NumCascades; ++c)
	{
		FCascade& C = Cascades[c];
		C.H0.SetNumZeroed(N * N);
		C.H0m.SetNumZeroed(N * N);
		C.Omega.SetNumZeroed(N * N);
		if (C.Foam.Num() != N * N) C.Foam.SetNumZeroed(N * N);
		const float Dk = kTwoPi / C.L;
		FRandomStream Rnd(State.Seed + 7919 * c);
		double DivVar = 0.0;
		for (int32 j = 0; j < N; ++j)
		{
			const int32 Ny = j < N / 2 ? j : j - N;
			for (int32 i = 0; i < N; ++i)
			{
				const int32 Nx = i < N / 2 ? i : i - N;
				// rastgele sayilar her hucrede cekilir (bant degisse de desen ayni kalsin)
				const float U1 = FMath::Max(Rnd.GetFraction(), 1e-7f), U2 = Rnd.GetFraction();
				const float Mag = FMath::Sqrt(-2.f * FMath::Loge(U1));
				const float Gr = Mag * FMath::Cos(kTwoPi * U2), Gi = Mag * FMath::Sin(kTwoPi * U2);
				if (Nx == -N / 2 || Ny == -N / 2) continue;                 // Nyquist satiri: Hermit simetrisi icin bos
				const float Kx = Nx * Dk, Ky = Ny * Dk;
				const float K = FMath::Sqrt(Kx * Kx + Ky * Ky);
				const int32 Idx = j * N + i;
				if (K < 1e-6f) continue;
				const float W = FMath::Sqrt(kGrav * K);
				C.Omega[Idx] = W;
				if (K < C.KMin || K >= C.KMax) continue;
				const float Th = FMath::Atan2(Ky, Kx);
				// Psi(k) = S(w) D(theta) (dw/dk) / k,  dw/dk = g / (2 w)
				float Psi = J.S(W) * Spread(W, J.Wp, Th - State.WindToRad) * (kGrav / (2.f * W)) / K;
				Psi *= FMath::Exp(-K * K * SmallL * SmallL);
				if (SwellVar > 0.f)
				{
					const float Dth = FMath::FindDeltaAngleRadians(State.SwellToRad, Th);
					const float G = FMath::Exp(-0.5f * FMath::Square((K - SwellK) / SwellSigK)) / (SwellSigK * 2.5066283f);
					const float Dd = FMath::Exp(-0.5f * FMath::Square(Dth / 0.18f)) / (0.18f * 2.5066283f);
					Psi += SwellVar * G * Dd / K;
				}
				const float A = FMath::Sqrt(FMath::Max(Psi, 0.f) * Dk * Dk * 0.5f) * 0.70710678f;
				C.H0[Idx] = FVector2f(Gr * A, Gi * A);
				Var += 2.0 * (double)(Psi * Dk * Dk * 0.5f);
				DivVar += 2.0 * (double)(Psi * Dk * Dk * 0.5f) * K * K;
			}
		}
		for (int32 j = 0; j < N; ++j)
		{
			for (int32 i = 0; i < N; ++i)
			{
				const FVector2f M = C.H0[((N - j) % N) * N + ((N - i) % N)];
				C.H0m[j * N + i] = FVector2f(M.X, -M.Y);
			}
		}
		SlopeVar[c] = (float)DivVar;
		// kalici kopuk esigi: kademenin iraksama olcegine gore (kirilma ~ -div > esik)
		// mutlak esik: sakin denizde kademe iraksamasi buraya hic ulasmaz (kopuk yok), firtinada sik ulasir
		C.FoamBias = 0.17f;
	}
	SignificantHeightM = 4.f * FMath::Sqrt((float)Var);
	Built = State;
	bBuilt = true;
}

void FAISimOceanFFT::Fft1D(FVector2f* Data, int32 Stride) const
{
	for (int32 i = 0; i < N; ++i)
	{
		const int32 r = BitRev[i];
		if (r > i) Swap(Data[i * Stride], Data[r * Stride]);
	}
	for (int32 Len = 2; Len <= N; Len <<= 1)
	{
		const int32 Half = Len >> 1, Step = N / Len;
		for (int32 s = 0; s < N; s += Len)
		{
			for (int32 k = 0; k < Half; ++k)
			{
				const FVector2f W = Twiddle[k * Step];
				FVector2f& A = Data[(s + k) * Stride];
				FVector2f& B = Data[(s + k + Half) * Stride];
				const FVector2f T(B.X * W.X - B.Y * W.Y, B.X * W.Y + B.Y * W.X);
				B = A - T;
				A = A + T;
			}
		}
	}
}

void FAISimOceanFFT::Ifft2D(TArray<FVector2f>& Data) const
{
	FVector2f* D = Data.GetData();
	for (int32 j = 0; j < N; ++j) Fft1D(D + j * N, 1);
	for (int32 i = 0; i < N; ++i) Fft1D(D + i, N);
}

void FAISimOceanFFT::SimulateCascade(int32 Ci, float Time, float Dt, float Chop, FFrame& Out)
{
	FCascade& C = Cascades[Ci];
	const float Dk = kTwoPi / C.L;
	C.Work0.SetNumUninitialized(N * N);
	C.Work1.SetNumUninitialized(N * N);
	for (int32 j = 0; j < N; ++j)
	{
		const int32 Ny = j < N / 2 ? j : j - N;
		for (int32 i = 0; i < N; ++i)
		{
			const int32 Nx = i < N / 2 ? i : i - N;
			const int32 Idx = j * N + i;
			const FVector2f A = C.H0[Idx], B = C.H0m[Idx];
			if (A.X == 0.f && A.Y == 0.f && B.X == 0.f && B.Y == 0.f)
			{
				C.Work0[Idx] = FVector2f::ZeroVector;
				C.Work1[Idx] = FVector2f::ZeroVector;
				continue;
			}
			float Sn, Cs;
			FMath::SinCos(&Sn, &Cs, FMath::Fmod(C.Omega[Idx] * Time, kTwoPi));
			// h(k,t) = h0(k) e^{-iwt} + conj(h0(-k)) e^{+iwt}
			const FVector2f H(A.X * Cs + A.Y * Sn + B.X * Cs - B.Y * Sn, A.Y * Cs - A.X * Sn + B.Y * Cs + B.X * Sn);
			const float Kx = Nx * Dk, Ky = Ny * Dk;
			const float Ik = FMath::InvSqrt(Kx * Kx + Ky * Ky);
			// yatay kayma D^ = i (k/|k|) h^  (tepeler sivrilir). Work0 = h^ + i Dx^ = h^ (1 - kx/k) -> gercel h, sanal Dx
			C.Work0[Idx] = H * (1.f - Kx * Ik);
			C.Work1[Idx] = FVector2f(-H.Y, H.X) * (Ky * Ik);                 // Dy^ -> gercel Dy
		}
	}
	Ifft2D(C.Work0);
	Ifft2D(C.Work1);
	FFields& F = Out.Fields[Ci];
	F.H.SetNumUninitialized(N * N);
	F.Dx.SetNumUninitialized(N * N);
	F.Dy.SetNumUninitialized(N * N);
	for (int32 k = 0; k < N * N; ++k)
	{
		F.H[k] = C.Work0[k].X;
		F.Dx[k] = C.Work0[k].Y;
		F.Dy[k] = C.Work1[k].X;
	}
	FFloat16Color* TA = (FFloat16Color*)FMemory::Malloc(N * N * sizeof(FFloat16Color));
	FFloat16Color* TB = (FFloat16Color*)FMemory::Malloc(N * N * sizeof(FFloat16Color));
	const float Inv2d = 0.5f * N / C.L;                                    // merkezi fark: 1 / (2 dx)
	const float Decay = FMath::Exp(-Dt / (1.5f + 0.004f * C.L));          // buyuk dalganin kopugu daha uzun yasar
	const float Bias = C.FoamBias;
	for (int32 j = 0; j < N; ++j)
	{
		const int32 jm = ((j + N - 1) % N) * N, jp = ((j + 1) % N) * N, j0 = j * N;
		for (int32 i = 0; i < N; ++i)
		{
			const int32 im = (i + N - 1) % N, ip = (i + 1) % N;
			const int32 Idx = j0 + i;
			const float Sx = (F.H[j0 + ip] - F.H[j0 + im]) * Inv2d;
			const float Sy = (F.H[jp + i] - F.H[jm + i]) * Inv2d;
			const float Div = Chop * ((F.Dx[j0 + ip] - F.Dx[j0 + im]) + (F.Dy[jp + i] - F.Dy[jm + i])) * Inv2d;
			const float Turb = FMath::Clamp((-Div - Bias) / FMath::Max(Bias, 0.05f), 0.f, 1.f);
			const float Fm = FMath::Max(C.Foam[Idx] * Decay, Turb);
			C.Foam[Idx] = Fm;
			TA[Idx] = FFloat16Color(FLinearColor(Chop * F.Dx[Idx], Chop * F.Dy[Idx], F.H[Idx], 0.f));
			TB[Idx] = FFloat16Color(FLinearColor(Sx, Sy, Div, Fm));
		}
	}
	Out.TexA[Ci] = (uint8*)TA;
	Out.TexB[Ci] = (uint8*)TB;
}

void FAISimOceanFFT::Simulate(const FAISimSeaState& State, float Time, float Dt, FFrame& Out)
{
	if (!bBuilt || !(State == Built)) BuildSpectrum(State);
	const float Chop = State.Choppiness;
	ParallelFor(NumCascades, [this, Time, Dt, Chop, &Out](int32 c) { SimulateCascade(c, Time, Dt, Chop, Out); });
	Out.Time = Time;
}

float FAISimOceanFFT::SampleHeight(const FFrame& Frame, const float* Patch, float Chop, double X, double Y)
{
	// kademe 0..2 (17 m'lik kademe gemi olceginde onemsiz). Ciftdogrusal ornekleme, sarmali.
	auto Sample = [&Frame, Patch](const TArray<float> FFields::* Field, double Px, double Py) -> float
	{
		float Sum = 0.f;
		for (int32 c = 0; c < 3; ++c)
		{
			const TArray<float>& A = Frame.Fields[c].*Field;
			if (A.Num() != N * N) continue;
			const double U = Px / Patch[c] * N, V = Py / Patch[c] * N;
			const double Fu = FMath::FloorToDouble(U), Fv = FMath::FloorToDouble(V);
			const float Tu = (float)(U - Fu), Tv = (float)(V - Fv);
			const int32 I0 = (int32)(((int64)Fu % N + N) % N), J0 = (int32)(((int64)Fv % N + N) % N);
			const int32 I1 = (I0 + 1) % N, J1 = (J0 + 1) % N;
			Sum += FMath::Lerp(FMath::Lerp(A[J0 * N + I0], A[J0 * N + I1], Tu), FMath::Lerp(A[J1 * N + I0], A[J1 * N + I1], Tu), Tv);
		}
		return Sum;
	};
	double X0 = X, Y0 = Y;
	for (int32 It = 0; It < 3; ++It)                                       // x = x0 + chop * D(x0) -> x0
	{
		X0 = X - Chop * Sample(&FFields::Dx, X0, Y0);
		Y0 = Y - Chop * Sample(&FFields::Dy, X0, Y0);
	}
	return Sample(&FFields::H, X0, Y0);
}
