#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "Templates/PimplPtr.h"
#include "SimEntity.generated.h"

class FJsonObject;
class UPoseableMeshComponent;
struct FSimEntityState;
struct FSimHeatBody;
struct FSimWorldState;
namespace simcore { struct StartState; struct State; class HelicopterPilot; }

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
	double EyePitch = 0, EyeFov = 75;       // derece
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

	/** Her motorun kendi komutu varsa (throttle_1, throttle_2) hepsine, yoksa tek komuta gönderir. */
	UFUNCTION(BlueprintCallable, Category = "Sim") FString SendEngines(const FString& Control, double Value);
	/** Motorların ortalaması; tek motorlu türde değerin kendisi. */
	UFUNCTION(BlueprintPure, Category = "Sim") double GetEngines(const FString& Name) const;

	UFUNCTION(BlueprintCallable, Category = "Sim") FString Attach(const FString& Mount, const FString& Equipment);
	UFUNCTION(BlueprintCallable, Category = "Sim") FString Detach(const FString& Mount);
	/** Türün varsayılan donanımından eksik olanları takar. */
	UFUNCTION(BlueprintCallable, Category = "Sim") FString AttachDefaults();
	UFUNCTION(BlueprintPure, Category = "Sim") TArray<FSimEquipment> GetEquipment() const;
	/** Bu türe takılabilen donanım paketleri (sim-core/data/fits); ilki boş addır, varsayılan donanım. */
	UFUNCTION(BlueprintPure, Category = "Sim") TArray<FString> GetFits() const;
	/** Takılı olanı söküp paketi takar. Yalnızca yerde. */
	UFUNCTION(BlueprintCallable, Category = "Sim") FString AttachFit(const FString& Fit);
	/** Havada bırakılabilen bütün yükleri bırakır; bırakılan sayısı. Hava aracı değilse 0. */
	UFUNCTION(BlueprintCallable, Category = "Sim") int32 Jettison();

	UFUNCTION(BlueprintCallable, Category = "Sim") FString Seat(const FString& SeatName, double MassKg);
	/** Mürettebat koltuklarının boş olanlarına oturtur. */
	UFUNCTION(BlueprintCallable, Category = "Sim") FString SeatCrew(double MassKg);

	/** Başlangıç konumuna döner. Takılı ekipman ve oturanlar kalır. */
	UFUNCTION(BlueprintCallable, Category = "Sim") void ResetToStart();
	/** Verilen yerden, dengede ve motoru çalışır durumda başlatır. Hız m/s. */
	UFUNCTION(BlueprintCallable, Category = "Sim") void PlaceAt(const FVector& Location, double Heading, double Speed);
	/** Başlangıç konumunun HeightM kadar üstünden, bu hızla başlatır. */
	UFUNCTION(BlueprintCallable, Category = "Sim") void LaunchFromStart(double HeightM, double Speed);

	// --- Helikopterin manevra pilotu. Kumandaları pilot gibi oynatır; helikopter değilse bir şey yapmaz. ---
	UFUNCTION(BlueprintPure, Category = "Sim|Pilot") bool IsHelicopter() const;
	/** Yavaşlar, verilen yükseklikte (m, yerden) askıda kalır. */
	UFUNCTION(BlueprintCallable, Category = "Sim|Pilot") void Hover(double Height);
	/** Hız m/s, irtifa m, yön derece. */
	UFUNCTION(BlueprintCallable, Category = "Sim|Pilot") void Cruise(double Speed, double Altitude, double Heading);
	/** Klavye ve kol için; her kare çağrılır. Forward m/s, Climb m/s; Right ve Turn -1…+1. */
	UFUNCTION(BlueprintCallable, Category = "Sim|Pilot") void Guide(double Forward, double Right, double Climb, double Turn);
	UFUNCTION(BlueprintCallable, Category = "Sim|Pilot") void Land();
	/** Motorsuz alçalma ve iniş. */
	UFUNCTION(BlueprintCallable, Category = "Sim|Pilot") void Autorotate();
	/** Kumandaları bulunduğu yerde bırakır; bundan sonra Send ile uçulur. */
	UFUNCTION(BlueprintCallable, Category = "Sim|Pilot") void ReleasePilot();
	/** Kuvvet trimi: çubuğun ve pedalın şimdiki yeri yeni sıfır olur. */
	UFUNCTION(BlueprintCallable, Category = "Sim|Pilot") void HoldTrim();
	/** Etkin manevra: yok, askı, seyir, yönlendirme, iniş, motorsuz iniş. */
	UFUNCTION(BlueprintPure, Category = "Sim|Pilot") FString GetManoeuvre() const;

	UFUNCTION(BlueprintPure, Category = "Sim") FString GetTypeId() const;
	UFUNCTION(BlueprintPure, Category = "Sim") FString GetDisplayName() const;
	/** Türün kendisi, sonra türediği türler. */
	TArray<FString> GetTypeChain() const;
	// --- Senaryodan gelen varlığın kimliği; değilse boş ---
	FString GetMotion() const;  // hareket modeli: fixed_wing, helicopter, multirotor, ground, human
	FString GetScenarioId() const;
	FString GetCallSign() const;
	FString GetSide() const;  // mavi, kirmizi, tarafsiz
	FString GetTask() const;  // etkin görev
	virtual FVector GetVelocity() const override;  // cm/s
	UPoseableMeshComponent* GetMesh() const { return Mesh; }
	const FSimCamera& GetCamera() const { return Camera; }
	/** Kamera şu an sürücünün veya pilotun gözünde mi; kamerayı yöneten uygulama bildirir. */
	void SetEyeView(bool bIn) { bEyeView = bIn; }
	bool IsEyeView() const { return bEyeView; }
	/** Çizilen gövdenin yeri. Model gövdeye göre oynatılıyorsa (yerde burnu kalkık helikopter) aktörünkinden farklıdır. */
	FTransform GetDrawnBody() const;
	/** Isı kamerasında görünen sıcak yerleri; modeli yoksa nullptr. */
	const FSimHeatBody* GetHeat() const;
	/** Modeli olmayan tür (visuals.json: waiting_for_model) hareket eder ama çizilmez. */
	bool HasModel() const;
	/** visuals.json ile model veya paket arasındaki uyumsuzluklar; boş olmalıdır. */
	const TArray<FString>& GetVisualProblems() const { return VisualProblems; }

	void Bind(FSimWorldState& World, TPimplPtr<FSimEntityState>&& InState);
	void StepPilot(double Dt);         // adımdan önce
	void PushPacket();                 // adımdan sonra
	void ApplyVisual(double Alpha);    // çizimden önce; 0 = önceki adım, 1 = son adım
	void Keep(UObject* Object);        // görüntü bölümlerinin çalışırken ürettiği nesneler

protected:
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Destroyed() override;  // oyun başlamadan silinen aktörde EndPlay çağrılmaz

private:
	void Unbind();
	void StartFrom(const simcore::StartState& Start);
	simcore::HelicopterPilot* Pilot();
	void LoadVisual();
	void ApplyPose(double Alpha);
	FTransform PlaceBody(const simcore::State& A, const simcore::State& B, double Alpha);
	void UpdateMountedParts();
	void LoadClips(const FJsonObject& Visual, const FJsonObject& Rig);
	void VisualProblem(const FString& Text);

	UPROPERTY(VisibleAnywhere, Category = "Sim") TObjectPtr<USceneComponent> Body;
	UPROPERTY(VisibleAnywhere, Category = "Sim") TObjectPtr<UPoseableMeshComponent> Mesh;
	UPROPERTY() TArray<TObjectPtr<UObject>> Kept;
	TPimplPtr<FSimEntityState> State;
	TArray<FString> VisualProblems;
	FSimCamera Camera;
	bool bEyeView = false;
};
