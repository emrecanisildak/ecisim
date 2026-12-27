// Gösterge sayfalarının çizim takımı: sayfa kendi sanal ölçüsünde çizer, kalem onu dokudaki yerine taşır.
// Tuval, çizgiden yazıya her geçişte ayrı bir çizim yapar; bu yüzden şekiller ve yazılar biriktirilip katman katman verilir.
#pragma once

#include "CoreMinimal.h"
#include "Engine/Canvas.h"
#include "Fonts/SlateFontInfo.h"

class FSimInk
{
public:
	/** Sayfanın sanal boyu Page, dokudaki yeri Min-Max (piksel). */
	FSimInk(UCanvas& InCanvas, const FVector2D& Page, const FVector2D& Min, const FVector2D& Max);
	~FSimInk() { Layer(); }
	UE_NONCOPYABLE(FSimInk);

	/** Bir katmanda yazılar şekillerin üstündedir. Yazının üstüne şekil gelecekse önce yeni katman açılır. */
	void Layer();

	/** Bundan sonra çizilenler bu dikdörtgenin dışına taşmaz; yazı ortası dışarıdaysa çizilmez. */
	void Clip(const FVector2D& Min, const FVector2D& Max);
	void Unclip() { Clip(FVector2D::ZeroVector, PageSize); }

	void Line(const FVector2D& A, const FVector2D& B, const FLinearColor& Color, double Width = 2);
	void Path(TConstArrayView<FVector2D> Points, const FLinearColor& Color, double Width = 2);
	void Fill(TConstArrayView<FVector2D> Convex, const FLinearColor& Color);
	void Box(const FVector2D& Min, const FVector2D& Size, const FLinearColor& Color);
	void Frame(const FVector2D& Min, const FVector2D& Size, const FLinearColor& Color, double Width = 2);
	/** Açılar derece: 0 yukarı, artı saat yönü. */
	void Arc(const FVector2D& Center, double Radius, double From, double To, const FLinearColor& Color, double Width = 2);
	void Disc(const FVector2D& Center, double Radius, const FLinearColor& Color);
	/** Align 0 sola, 0.5 ortaya, 1 sağa dayar; Y yazının ortasıdır. Size büyük harf yüksekliğine yakındır. */
	void Text(const FVector2D& At, const FString& Line, double Size, const FLinearColor& Color, double Align = 0.5, bool bBold = false);
	/** Dikdörtgeni resimle doldurur; Uv sayfadaki yeri resimdeki yere (0-1) çevirir ve düzgün (doğrusal) olmalıdır. */
	void Picture(const UTexture& Image, const FVector2D& Min, const FVector2D& Size, TFunctionRef<FVector2D(const FVector2D&)> Uv, const FLinearColor& Tint);
	/** Yuvarlak gösterge: çizgiler, sayılar, ibre. Alan -130°...+130°. */
	void Dial(const FVector2D& Center, double Radius, double Value, double Max, double Major, double Label, const FLinearColor& Color, double RedFrom = -1);
	/** Dikey şerit: Value ortadadır, Step aralıkla çizgi, Label aralıkla sayı. */
	void Tape(const FVector2D& Min, const FVector2D& Size, double Value, double PerUnit, double Step, double Label, const FLinearColor& Color, bool bLeft);

	double TextScale = 1;  // sayfanın bütün yazıları bu oranda büyür

	static FVector2D Around(const FVector2D& Center, double Radius, double Degrees)
	{
		const double A = FMath::DegreesToRadians(Degrees);
		return Center + FVector2D(FMath::Sin(A), -FMath::Cos(A)) * Radius;
	}

private:
	struct FWords
	{
		FVector2D At;
		FText Text;
		FSlateFontInfo Font;
		FLinearColor Color;
	};
	FVector2D ToTexture(const FVector2D& P) const { return Origin + P * Scale; }
	void Triangle(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FLinearColor& Color);  // doku konumunda

	UCanvas& Canvas;
	TArray<FCanvasUVTri> Shapes;
	TArray<FWords> Words;
	FVector2D PageSize, Origin, Scale, ClipMin, ClipMax;
};
