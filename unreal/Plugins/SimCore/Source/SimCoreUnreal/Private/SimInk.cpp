#include "SimInk.h"

#include "CanvasItem.h"
#include "Engine/Font.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "UObject/StrongObjectPtr.h"

FSimInk::FSimInk(UCanvas& InCanvas, const FVector2D& Page, const FVector2D& Min, const FVector2D& Max)
	: Canvas(InCanvas), PageSize(Page), Origin(Min), Scale((Max - Min) / Page)
{
	Unclip();
}

void FSimInk::Layer()
{
	if (!Shapes.IsEmpty())
	{
		FCanvasTriangleItem Item(Shapes, GWhiteTexture);
		Canvas.DrawItem(Item);
		Shapes.Reset();
	}
	for (const FWords& Line : Words)
	{
		FCanvasTextItem Item(Line.At, Line.Text, Line.Font, Line.Color);
		Item.BlendMode = SE_BLEND_Translucent;
		Canvas.DrawItem(Item);
	}
	Words.Reset();
}

void FSimInk::Picture(const UTexture& Image, const FVector2D& Min, const FVector2D& Size, TFunctionRef<FVector2D(const FVector2D&)> Uv, const FLinearColor& Tint)
{
	if (!Image.GetResource()) return;
	Layer();
	const FVector2D Corner[] = {Min, Min + FVector2D(Size.X, 0), Min + Size, Min + FVector2D(0, Size.Y)};
	TArray<FCanvasUVTri> Faces;
	for (const TStaticArray<int32, 3>& Use : {TStaticArray<int32, 3>{0, 1, 2}, TStaticArray<int32, 3>{0, 2, 3}})
	{
		FCanvasUVTri& T = Faces.AddDefaulted_GetRef();
		T.V0_Pos = ToTexture(Corner[Use[0]]), T.V1_Pos = ToTexture(Corner[Use[1]]), T.V2_Pos = ToTexture(Corner[Use[2]]);
		T.V0_UV = Uv(Corner[Use[0]]), T.V1_UV = Uv(Corner[Use[1]]), T.V2_UV = Uv(Corner[Use[2]]);
		T.V0_Color = T.V1_Color = T.V2_Color = Tint;
	}
	FCanvasTriangleItem Item(Faces, Image.GetResource());
	Canvas.DrawItem(Item);
}

void FSimInk::Triangle(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FLinearColor& Color)
{
	FCanvasUVTri& T = Shapes.AddDefaulted_GetRef();
	T.V0_Pos = A;
	T.V1_Pos = B;
	T.V2_Pos = C;
	T.V0_Color = T.V1_Color = T.V2_Color = Color;
}

void FSimInk::Clip(const FVector2D& Min, const FVector2D& Max)
{
	ClipMin = Min;
	ClipMax = Max;
}

void FSimInk::Line(const FVector2D& A, const FVector2D& B, const FLinearColor& Color, double Width)
{
	// Liang-Barsky: parçanın dikdörtgen içinde kalan payı.
	double From = 0, To = 1;
	const FVector2D D = B - A;
	for (int32 I = 0; I < 2; ++I)
	{
		if (FMath::Abs(D[I]) < 1e-9)
		{
			if (A[I] < ClipMin[I] || A[I] > ClipMax[I]) return;
			continue;
		}
		double T0 = (ClipMin[I] - A[I]) / D[I], T1 = (ClipMax[I] - A[I]) / D[I];
		if (T0 > T1) Swap(T0, T1);
		From = FMath::Max(From, T0);
		To = FMath::Min(To, T1);
	}
	if (From >= To) return;
	const FVector2D P = ToTexture(A + D * From), Q = ToTexture(A + D * To), Along = (Q - P).GetSafeNormal();
	const FVector2D Side = FVector2D(-Along.Y, Along.X) * FMath::Max(1.0, Width * Scale.X) / 2;
	Triangle(P - Side, P + Side, Q + Side, Color);
	Triangle(P - Side, Q + Side, Q - Side, Color);
}

void FSimInk::Path(TConstArrayView<FVector2D> Points, const FLinearColor& Color, double Width)
{
	for (int32 I = 1; I < Points.Num(); ++I) Line(Points[I - 1], Points[I], Color, Width);
}

void FSimInk::Fill(TConstArrayView<FVector2D> Convex, const FLinearColor& Color)
{
	// Sutherland-Hodgman: çokgen dikdörtgenin dört kenarıyla sırayla kesilir.
	TArray<FVector2D> Points(Convex);
	for (int32 Side = 0; Side < 4 && Points.Num() > 2; ++Side)
	{
		const int32 Axis = Side / 2;
		const double Limit = Side % 2 ? ClipMax[Axis] : ClipMin[Axis], Sign = Side % 2 ? -1 : 1;
		TArray<FVector2D> Kept;
		for (int32 I = 0; I < Points.Num(); ++I)
		{
			const FVector2D &P = Points[I], &Q = Points[(I + 1) % Points.Num()];
			const double Dp = (P[Axis] - Limit) * Sign, Dq = (Q[Axis] - Limit) * Sign;
			if (Dp >= 0) Kept.Add(P);
			if ((Dp >= 0) != (Dq >= 0)) Kept.Add(FMath::Lerp(P, Q, Dp / (Dp - Dq)));
		}
		Points = MoveTemp(Kept);
	}
	for (int32 I = 2; I < Points.Num(); ++I)
		Triangle(ToTexture(Points[0]), ToTexture(Points[I - 1]), ToTexture(Points[I]), Color);
}

void FSimInk::Box(const FVector2D& Min, const FVector2D& Size, const FLinearColor& Color)
{
	Fill({Min, Min + FVector2D(Size.X, 0), Min + Size, Min + FVector2D(0, Size.Y)}, Color);
}

void FSimInk::Frame(const FVector2D& Min, const FVector2D& Size, const FLinearColor& Color, double Width)
{
	Path({Min, Min + FVector2D(Size.X, 0), Min + Size, Min + FVector2D(0, Size.Y), Min}, Color, Width);
}

void FSimInk::Arc(const FVector2D& Center, double Radius, double From, double To, const FLinearColor& Color, double Width)
{
	const int32 Count = FMath::Max(2, FMath::CeilToInt32(FMath::Abs(To - From) / 5));
	for (int32 I = 0; I < Count; ++I)
	{
		const double A = FMath::Lerp(From, To, static_cast<double>(I) / Count), B = FMath::Lerp(From, To, (I + 1.0) / Count);
		if (Width < 4) Line(Around(Center, Radius, A), Around(Center, Radius, B), Color, Width);
		else Fill({Around(Center, Radius - Width / 2, A), Around(Center, Radius + Width / 2, A), Around(Center, Radius + Width / 2, B), Around(Center, Radius - Width / 2, B)}, Color);
	}
}

void FSimInk::Disc(const FVector2D& Center, double Radius, const FLinearColor& Color)
{
	TArray<FVector2D> Points;
	for (int32 I = 0; I < 28; ++I) Points.Add(Around(Center, Radius, 360.0 * I / 28));
	Fill(Points, Color);
}

void FSimInk::Text(const FVector2D& At, const FString& Line, double Size, const FLinearColor& Color, double Align, bool bBold)
{
	if (Line.IsEmpty() || At.X < ClipMin.X || At.X > ClipMax.X || At.Y < ClipMin.Y || At.Y > ClipMax.Y) return;
	static const TStrongObjectPtr<UFont> Font(LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/Roboto.Roboto")));
	const FSlateFontInfo Info(Font.Get(), FMath::Max(4, FMath::RoundToInt32(Size * TextScale * Scale.Y)), bBold ? TEXT("Bold") : TEXT("Regular"));
	const FVector2D Extent(FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(Line, Info));
	Words.Add({ToTexture(At) - FVector2D(Extent.X * Align, Extent.Y * 0.5), FText::FromString(Line), Info, Color});
}

void FSimInk::Dial(const FVector2D& Center, double Radius, double Value, double Max, double Major, double Label, const FLinearColor& Color, double RedFrom)
{
	const FLinearColor Dim(0.10f, 0.12f, 0.15f), White(0.75f, 0.8f, 0.85f), Red(0.9f, 0.05f, 0.03f);
	const auto Angle = [Max](double V) { return -130 + 260 * FMath::Clamp(V / Max, 0.0, 1.0); };
	Arc(Center, Radius, -130, 130, Dim, Radius * 0.05);
	Arc(Center, Radius, -130, Angle(Value), Color, Radius * 0.05);
	if (RedFrom >= 0) Arc(Center, Radius * 1.06, Angle(RedFrom), 130, Red, Radius * 0.035);
	for (int32 I = 0; I <= FMath::RoundToInt32(Max / Major * 2); ++I)
	{
		const double At = Major * I / 2;
		if (At > Max + 1e-6) break;
		const bool bRed = RedFrom >= 0 && At >= RedFrom;
		Line(Around(Center, Radius * (I % 2 ? 0.9 : 0.85), Angle(At)), Around(Center, Radius * 0.95, Angle(At)), bRed ? Red : White, I % 2 ? 2 : 3);
		if (I % 2 == 0) Text(Around(Center, Radius * 0.71, Angle(At)), FString::FromInt(FMath::RoundToInt32(At / Label)), Radius * 0.095, bRed ? Red : White);
	}
	const double A = Angle(Value);
	const FVector2D Side = Around(FVector2D::ZeroVector, Radius * 0.035, A + 90);
	Fill({Center + Side, Around(Center, Radius * 0.88, A), Center - Side}, Red);
	Disc(Center, Radius * 0.09, FLinearColor(0.02f, 0.022f, 0.026f));
	Arc(Center, Radius * 0.09, 0, 360, White * 0.5f, 2);
}

void FSimInk::Tape(const FVector2D& Min, const FVector2D& Size, double Value, double PerUnit, double Step, double Label, const FLinearColor& Color, bool bLeft)
{
	const FVector2D OldMin = ClipMin, OldMax = ClipMax;
	Clip(Min, Min + Size);
	const double Middle = Min.Y + Size.Y / 2, Half = Size.Y / 2 / PerUnit, Edge = bLeft ? Min.X + Size.X : Min.X, Side = bLeft ? -1 : 1;
	for (double At = FMath::CeilToDouble((Value - Half) / Step) * Step; At <= Value + Half; At += Step)
	{
		const double Y = Middle - (At - Value) * PerUnit;
		const bool bLabel = FMath::IsNearlyZero(FMath::Fmod(FMath::Abs(At) + Step * 0.01, Label), Step * 0.05);
		Line({Edge, Y}, {Edge + Side * Size.X * (bLabel ? 0.28 : 0.16), Y}, Color, 2);
		if (bLabel) Text({Edge + Side * Size.X * 0.36, Y}, FString::FromInt(FMath::RoundToInt32(At)), Size.X * 0.2, Color, bLeft ? 1 : 0);
	}
	Clip(OldMin, OldMax);
}
