#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "Templates/PimplPtr.h"
#include "SimEntity.generated.h"

class FJsonObject;
class UPoseableMeshComponent;
struct FSimEntityState;
struct FSimWorldState;
namespace simcore { struct StartState; }

USTRUCT(BlueprintType)
struct FSimEquipment
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Sim") FString Mount;
	UPROPERTY(BlueprintReadOnly, Category = "Sim") FString Equipment;
	UPROPERTY(BlueprintReadOnly, Category = "Sim") FString State;
};

/** Takip kamerasının ölçüleri, cm; visuals.json içindeki "camera". */
struct FSimCamera
{
	double Distance = 620, Height = 170, Side = 520;
	FVector Focus = FVector(-140, 0, 100);  // gövdeye göre bakılan nokta
	FVector Eye = FVector::ZeroVector;      // gövdeye göre sürücünün veya pilotun gözü
	double EyePitch = 0;                    // derece
};

/**
 * Çekirdekteki bir varlığın Unreal'daki karşılığı. Fizik hesaplamaz: komutu çekirdeğe iletir, durum paketini okur.
 * Tür adı bilmez; model ve hareketli parçalar unreal/Data/visuals.json dosyasından gelir.
 */
UCLASS()
class SIMCOREUNREAL_API ASimEntity : public APawn
{
	GENERATED_BODY()

public:
	ASimEntity();

	/** Kullanıcı ve yapay zekâ aynı komutu gönderir. Kabul edilirse boş, reddedilirse neden döner. */
	UFUNCTION(BlueprintCallable, Category = "Sim") FString Send(const FString& Control, double Value, const FString& Text = TEXT(""));
	UFUNCTION(BlueprintPure, Category = "Sim") bool HasControl(const FString& Control) const;

	/** Durum paketindeki değer; türde yoksa Default. */
	UFUNCTION(BlueprintPure, Category = "Sim") double GetReadout(const FString& Name, double Default = 0) const;
	UFUNCTION(BlueprintPure, Category = "Sim") FString GetReadoutText(const FString& Name) const;
	UFUNCTION(BlueprintPure, Category = "Sim") bool HasReadout(const FString& Name) const;

	UFUNCTION(BlueprintCallable, Category = "Sim") FString Attach(const FString& Mount, const FString& Equipment);
	UFUNCTION(BlueprintCallable, Category = "Sim") FString Detach(const FString& Mount);
	/** Türün varsayılan donanımından eksik olanları takar. */
	UFUNCTION(BlueprintCallable, Category = "Sim") FString AttachDefaults();
	UFUNCTION(BlueprintPure, Category = "Sim") TArray<FSimEquipment> GetEquipment() const;
	/** Bu türe takılabilen donanım paketleri (sim-core/data/fits); ilki boş addır, varsayılan donanım. */
	UFUNCTION(BlueprintPure, Category = "Sim") TArray<FString> GetFits() const;
	/** Takılı olanı söküp paketi takar. Yalnızca yerde. */
	UFUNCTION(BlueprintCallable, Category = "Sim") FString AttachFit(const FString& Fit);
	/** Havada bırakılabilen bütün yükleri bırakır; bırakılan sayısı. Uçak değilse 0. */
	UFUNCTION(BlueprintCallable, Category = "Sim") int32 Jettison();

	UFUNCTION(BlueprintCallable, Category = "Sim") FString Seat(const FString& SeatName, double MassKg);
	/** Mürettebat koltuğuna oturtur. */
	UFUNCTION(BlueprintCallable, Category = "Sim") FString SeatCrew(double MassKg);

	/** Başlangıç konumuna döner. Takılı ekipman ve oturanlar kalır. */
	UFUNCTION(BlueprintCallable, Category = "Sim") void ResetToStart();
	/** Verilen yerden, dengede ve motoru çalışır durumda başlatır. Hız m/s. */
	UFUNCTION(BlueprintCallable, Category = "Sim") void PlaceAt(const FVector& Location, double Heading, double Speed);

	UFUNCTION(BlueprintPure, Category = "Sim") FString GetTypeId() const;
	UFUNCTION(BlueprintPure, Category = "Sim") FString GetDisplayName() const;
	UPoseableMeshComponent* GetMesh() const { return Mesh; }
	const FSimCamera& GetCamera() const { return Camera; }
	/** visuals.json ile model veya paket arasındaki uyumsuzluklar; boş olmalıdır. */
	const TArray<FString>& GetVisualProblems() const { return VisualProblems; }

	void Bind(FSimWorldState& World, TPimplPtr<FSimEntityState>&& InState);
	void PushPacket();                 // adımdan sonra
	void ApplyVisual(double Alpha);    // çizimden önce; 0 = önceki adım, 1 = son adım

protected:
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Destroyed() override;  // oyun başlamadan silinen aktörde EndPlay çağrılmaz

private:
	void Unbind();
	void StartFrom(const simcore::StartState& Start);
	void LoadVisual();
	void UpdateMountedParts();
	void LoadClips(const FJsonObject& Visual, const FJsonObject& Rig);
	void LoadAttachments(const FJsonObject& Visual);
	void VisualProblem(const FString& Text);

	UPROPERTY(VisibleAnywhere, Category = "Sim") TObjectPtr<USceneComponent> Body;
	UPROPERTY(VisibleAnywhere, Category = "Sim") TObjectPtr<UPoseableMeshComponent> Mesh;
	TPimplPtr<FSimEntityState> State;
	TArray<FString> VisualProblems;
	FSimCamera Camera;
};
