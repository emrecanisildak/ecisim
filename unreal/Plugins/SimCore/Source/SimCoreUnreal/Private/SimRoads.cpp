#include "SimRoads.h"

TArray<const FSimRoads::FPiece*> FSimRoads::Around(const FVector2D& Here, double Radius) const
{
	TArray<const FPiece*> Found;
	TSet<int32> Seen;
	const FIntPoint Low(FMath::FloorToInt32((Here.X - Radius) / Cell), FMath::FloorToInt32((Here.Y - Radius) / Cell)), High(FMath::FloorToInt32((Here.X + Radius) / Cell), FMath::FloorToInt32((Here.Y + Radius) / Cell));
	for (int32 X = Low.X; X <= High.X; ++X)
		for (int32 Y = Low.Y; Y <= High.Y; ++Y)
			if (const TArray<int32>* In = Cells.Find({X, Y}))
				for (const int32 I : *In)
					if (bool bBefore = false; Seen.Add(I, &bBefore), !bBefore) Found.Add(&Pieces[I]);
	Found.StableSort([](const FPiece& A, const FPiece& B) { return A.Class > B.Class; });
	return Found;
}

FString FSimRoads::NameAt(const FVector2D& Here) const
{
	double Best = 25;
	const FPiece* Nearest = nullptr;
	for (const FPiece* Piece : Around(Here, Best))
		if (const double Far = FMath::Sqrt(FMath::PointDistToSegmentSquared(FVector(Here, 0), FVector(FVector2D(Piece->A), 0), FVector(FVector2D(Piece->B), 0))); Piece->Name != INDEX_NONE && Far < Best) Best = Far, Nearest = Piece;
	return Nearest ? Names[Nearest->Name] : FString();
}
