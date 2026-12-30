// Modelde bulunmayan küçük parçalar: lövye, gaz kolu, pedal, ayna camı. Temel şekillerden kurulur, istenirse kumandayla oynar.
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "SimVisual.h"

namespace
{
	class FSimParts final : public FSimVisualPart
	{
	public:
		explicit FSimParts(const FSimVisualLoader& Loader)
		{
			Loader.Each(TEXT("parts"), [&](const FJsonObject& Item)
			{
				FGroup Group;
				Group.Pivot = SimJson::Vector(Item, TEXT("pivot_m")) * 100;
				SimJson::Each(Item, TEXT("drives"), [&](const FJsonObject& Drive)
				{
					FDrive& D = Group.Drives.AddDefaulted_GetRef();
					D.Signal = Loader.Signal(Drive);
					D.bRotate = Drive.HasField(TEXT("rotate"));
					D.Axis = SimJson::Vector(Drive, D.bRotate ? TEXT("rotate") : TEXT("move")).GetSafeNormal();
					D.Scale = SimJson::Number(Drive, TEXT("scale"), 1) * (D.bRotate ? 1 : 100);
					D.bShare = Drive.HasField(TEXT("from"));
				});
				auto* Root = NewObject<USceneComponent>(&Loader.Owner);
				Loader.Place(*Root, SimJson::Text(Item, TEXT("bone")), FTransform(Group.Pivot));
				Group.Root = Root;
				Group.Rest = Root->GetRelativeTransform();
				SimJson::Each(Item, TEXT("shapes"), [&](const FJsonObject& Shape)
				{
					const FString Name = SimJson::Text(Shape, TEXT("shape"));
					const FString Path = Name.StartsWith(TEXT("/")) ? Name : FString::Printf(TEXT("/Engine/BasicShapes/%s.%s"), *Name, *Name);
					auto* Mesh = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
					if (!Mesh) return Loader.Problem(FString::Printf(TEXT("'%s' şekli yok"), *Path));
					const FVector Turn = SimJson::Vector(Shape, TEXT("turn_deg"));  // x, y, z eksenleri çevresinde
					auto* Part = NewObject<UStaticMeshComponent>(&Loader.Owner);
					Part->SetStaticMesh(Mesh);
					if (!Name.StartsWith(TEXT("/")) || Shape.HasField(TEXT("material"))) Part->SetMaterial(0, Loader.Material(SimJson::Text(Shape, TEXT("material"), TEXT("/Game/AssetStore/Ana/MI_Pano"))));
					Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
					Part->SetCastShadow(Name.StartsWith(TEXT("/Game/")));  // modelin parçası gölge düşürür, küçük kumanda düşürmez
					if (const double Far = SimJson::Number(Shape, TEXT("far_m")); Far > 0) Part->LDMaxDrawDistance = Far * 100;  // iç donanım uzaktan çizilmez
					Part->SetupAttachment(Root);
					Part->SetRelativeTransform(FTransform(FRotator(Turn.Y, Turn.Z, Turn.X), SimJson::Vector(Shape, TEXT("at_m")) * 100 - Group.Pivot, SimJson::Vector(Shape, TEXT("size_m"), FVector(Name.StartsWith(TEXT("/Game/")) ? 1.0 : 0.05))));
					Part->RegisterComponent();
					Loader.Keep(Part);
				});
				if (!Group.Drives.IsEmpty()) Groups.Add(MoveTemp(Group));
			});
		}
		bool IsEmpty() const { return Groups.IsEmpty(); }

		virtual void Update(const FSimVisualContext& Context) override
		{
			for (const FGroup& Group : Groups)
			{
				FTransform Moved = FTransform::Identity;
				for (const FDrive& D : Group.Drives)
				{
					const double Value = (D.bShare ? D.Signal.Share(Context.State) : D.Signal.Raw(Context.State)) * D.Scale;
					if (D.bRotate) Moved.SetRotation(FQuat(D.Axis, Value) * Moved.GetRotation());
					else Moved.AddToTranslation(D.Axis * Value);
				}
				Group.Root->SetRelativeTransform(Moved * Group.Rest);
			}
		}

	private:
		struct FDrive
		{
			FSimSignal Signal;
			FVector Axis = FVector::ZAxisVector;
			double Scale = 1;
			bool bRotate = true, bShare = false;
		};
		struct FGroup
		{
			FVector Pivot = FVector::ZeroVector;
			TArray<FDrive> Drives;
			USceneComponent* Root = nullptr;
			FTransform Rest;
		};
		TArray<FGroup> Groups;
	};
}

TUniquePtr<FSimVisualPart> MakeSimParts(const FSimVisualLoader& Loader)
{
	auto Parts = MakeUnique<FSimParts>(Loader);
	if (Parts->IsEmpty()) return nullptr;
	return Parts;
}
