// Unreal içindeki denemeler: çekirdek burada da aynı sonucu veriyor mu, model paketi doğru izliyor mu?
// Fizik doğruluğu sim-core/tests içinde, Unreal olmadan sınanır.
#include "Camera/PlayerCameraManager.h"
#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#include "UObject/UObjectIterator.h"
#include "../SimDemo.h"
#include "SimEntity.h"
#include "SimSensor.h"
#include "SimWorldSubsystem.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
	constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter;

	// Boş oyun dünyası; harita ve çizim gerektirmez, saniyeler gerçek zamanı beklemez.
	struct FSimTestWorld
	{
		UWorld* World;
		USimWorldSubsystem* Sim;

		FSimTestWorld()
		{
			World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("SimTest"));
			GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
			World->InitializeActorsForPlay(FURL());
			World->BeginPlay();
			Sim = World->GetSubsystem<USimWorldSubsystem>();
		}
		~FSimTestWorld()
		{
			GEngine->DestroyWorldContext(World);
			World->DestroyWorld(false);
		}
		// Efektler ve kişiler yalnızca bakan biri varken canlanır; kamerayı bu aracın yanına koyar.
		void Watch(const ASimEntity& Entity, const FVector& From = FVector(-600, -600, 300)) const
		{
			auto* Player = World->GetFirstPlayerController();
			if (!Player) Player = World->SpawnActor<APlayerController>();
			FMinimalViewInfo View;
			View.Location = Entity.GetActorLocation() + From;
			Player->PlayerCameraManager->SetCameraCachePOV(View);
		}
		ASimEntity* Spawn(const FString& Type, double Speed = 0, double Heading = 0) const
		{
			FSimSpawn Start;
			Start.Type = Type;
			Start.Speed = Speed;
			Start.Heading = Heading;
			Start.bEngineOn = true;
			return Sim->SpawnEntity(Start);
		}
		ASimEntity* SpawnAircraft(double Height, double Speed, const FString& Fit = FString()) const
		{
			FSimSpawn Start;
			Start.Type = TEXT("f16");
			Start.Fit = Fit;
			Start.Location = FVector(0, 0, Height * 100);
			Start.Speed = Speed;
			Start.Fuel = 0.5;
			Start.bEngineOn = true;
			ASimEntity* Aircraft = Sim->SpawnEntity(Start);
			if (!Aircraft) return nullptr;
			Aircraft->SeatCrew(100);
			Run(1.0 / 60);
			if (Height > 0) Aircraft->Send(TEXT("throttle"), Aircraft->GetReadout(TEXT("trim_throttle")));
			return Aircraft;
		}
		void Run(double Seconds, double FrameRate = 60) const
		{
			for (int32 I = FMath::RoundToInt32(Seconds * FrameRate); I > 0; --I) World->Tick(LEVELTICK_All, 1.0 / FrameRate);
		}
	};

	// Kemiğin modelin çizildiği konumdan bu yana dönüşü, gövde eksenindeki bir kola uygulanır.
	FVector TurnedBone(const ASimEntity& Entity, const TCHAR* Name, const FVector& Arm)
	{
		const FReferenceSkeleton& Skeleton = Entity.GetMesh()->GetSkinnedAsset()->GetRefSkeleton();
		FQuat Rest = FQuat::Identity;
		for (int32 Bone = Skeleton.FindBoneIndex(Name); Bone != INDEX_NONE; Bone = Skeleton.GetParentIndex(Bone)) Rest = Skeleton.GetRefBonePose()[Bone].GetRotation() * Rest;
		return (Entity.GetMesh()->GetBoneTransformByName(Name, EBoneSpaces::ComponentSpace).GetRotation() * Rest.Inverse()).RotateVector(Arm);
	}

	// Görünen, malzemesi bu ana malzemeden türeyen parçalar.
	TArray<UStaticMeshComponent*> Shown(const ASimEntity& Entity, const TCHAR* Master)
	{
		TArray<UStaticMeshComponent*> Parts;
		Entity.GetComponents(Parts);
		return Parts.FilterByPredicate([Master](const UStaticMeshComponent* Part)
		{
			UMaterialInterface* Look = Part->GetMaterial(0);
			return Part->IsVisible() && Look && Look->GetBaseMaterial()->GetName() == Master;
		});
	}

	// Yanan art yakıcı sayısı. Alev hacmi motor sıcakken de görünür (arkadaki hava titrer); alevi "Ac" açar.
	int32 Flames(const ASimEntity& Entity)
	{
		int32 Lit = 0;
		for (const UStaticMeshComponent* Part : Shown(Entity, TEXT("M_ArtYakici")))
			if (float Open = 0; Part->GetMaterial(0)->GetScalarParameterValue(FName(TEXT("Ac")), Open) && Open > 0.01f) ++Lit;
		return Lit;
	}

	int32 Puffs(const ASimEntity& Entity)
	{
		TArray<UInstancedStaticMeshComponent*> Parts;
		Entity.GetComponents(Parts);
		int32 Count = 0;
		for (const UInstancedStaticMeshComponent* Part : Parts)
			if (Part->IsVisible()) Count += Part->GetInstanceCount();
		return Count;
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimEveryTypeTest, "EciSim.HerTurunModeliVeKemikleriTam", Flags)
bool FSimEveryTypeTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	const TArray<FString> Types = Test.Sim->GetEntityTypes();
	TestTrue(TEXT("en az bir tür var"), Types.Num() > 0);
	int32 Seen = 0;
	for (const FString& Type : Types)
	{
		ASimEntity* Entity = Test.Spawn(Type);
		if (!TestNotNull(*Type, Entity)) continue;
		TestTrue(*(Type + TEXT(" modeli var")), Entity->HasModel());
		for (const FString& Problem : Entity->GetVisualProblems()) AddError(Type + TEXT(": ") + Problem);
		Entity->Destroy();
		if (++Seen % 8 == 0) CollectGarbage(RF_NoFlags);  // modellerin hepsi birden belleğe sığmaz
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimTracksTest, "EciSim.PaletYolKadarAkar", Flags)
bool FSimTracksTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	ASimEntity* Tank = Test.Spawn(TEXT("m1a2"), 5);
	if (!TestNotNull(TEXT("m1a2"), Tank)) return false;
	Test.Run(1.0 / 60);
	UPoseableMeshComponent& Mesh = *Tank->GetMesh();
	if (!TestEqual(TEXT("iki palet"), Mesh.ActiveMorphTargets.Num(), 2)) return false;
	const auto Wheel = [&] { return Mesh.GetBoneTransformByName(TEXT("Wheel3_L"), EBoneSpaces::ComponentSpace).GetRotation(); };
	const FQuat Before = Wheel();
	double Flow = 0, Last = Mesh.MorphTargetWeights[0];
	const double From = Tank->GetReadout(TEXT("track.sol.travel"));
	for (int32 I = 0; I < 30; ++I)
	{
		Test.Run(1.0 / 60);
		const double Now = Mesh.MorphTargetWeights[0];
		TestTrue(TEXT("ağırlık 0 ile 1 arasında"), Now >= 0 && Now <= 1);
		Flow += Now - Last + (Now < Last - 0.3 ? 1 : 0);  // bir bakla dolunca başa döner
		Last = Now;
	}
	const double Way = Tank->GetReadout(TEXT("track.sol.travel")) - From;
	TestTrue(TEXT("tank ilerledi"), Way > 1);
	TestTrue(TEXT("geçen bakla sayısı alınan yola uyar"), Flow > 0 && Way / Flow > 0.12 && Way / Flow < 0.25);
	const FVector Top = (Wheel() * Before.Inverse()).RotateVector(FVector::RightVector);
	TestTrue(TEXT("tekerlek kendi ekseninde döner"), Top.Y > 0.99);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimShiftedBonesTest, "EciSim.KaydirilanPervaneYerindeDoner", Flags)
bool FSimShiftedBonesTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	ASimEntity* Plane = Test.Spawn(TEXT("c130j"));
	if (!TestNotNull(TEXT("c130j"), Plane)) return false;
	Test.Run(0.5);
	const auto At = [&](const TCHAR* Name) { return Plane->GetMesh()->GetBoneTransformByName(Name, EBoneSpaces::ComponentSpace).GetLocation(); };
	for (const auto& [Left, Right] : {TPair<const TCHAR*, const TCHAR*>(TEXT("Prop1_L"), TEXT("Prop1_R")), TPair<const TCHAR*, const TCHAR*>(TEXT("Prop2_L"), TEXT("Prop2_R"))})
	{
		const FVector L = At(Left), R = At(Right);
		TestTrue(TEXT("sol pervane solda"), L.Y < -300);
		TestTrue(TEXT("sağdakiyle bakışımlı"), FVector::Dist(L * FVector(1, -1, 1), R) < 5);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimCatalogueTest, "EciSim.TurListesiSahneyeKonmadanBilinir", Flags)
bool FSimCatalogueTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	const TArray<FSimTypeInfo> All = Test.Sim->GetCatalogue();
	TestEqual(TEXT("bütün türler listede"), All.Num(), Test.Sim->GetEntityTypes().Num());
	for (const FSimTypeInfo& Type : All)
	{
		TestTrue(*(Type.Id + TEXT(" için ad var")), !Type.Name.IsEmpty() && !Type.Name.Equals(Type.Id, ESearchCase::CaseSensitive));
		TestFalse(*(Type.Id + TEXT(" için hareket modeli var")), Type.Motion.IsEmpty());
	}
	TestEqual(TEXT("liste sahneye bir şey koymaz"), Test.Sim->GetEntities().Num(), 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimAxesTest, "EciSim.EksenlerVeTekerlekler", Flags)
bool FSimAxesTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	ASimEntity* Car = Test.Spawn(TEXT("otomobil"), 10);
	if (!TestNotNull(TEXT("otomobil"), Car)) return false;

	const auto Bone = [Car](const TCHAR* Name) { return Car->GetMesh()->GetBoneTransformByName(Name, EBoneSpaces::ComponentSpace); };
	const FVector WheelAtRest = Bone(TEXT("Wheel_FL")).GetLocation();
	const FQuat RearAtRest = Bone(TEXT("Wheel_RL")).GetRotation(), FrontAtRest = Bone(TEXT("Steer_FR")).GetRotation();
	const FQuat SteeringAtRest = Bone(TEXT("SteeringWheel")).GetRotation();
	TestTrue(TEXT("sol tekerlek -Y tarafında"), WheelAtRest.Y < -50);

	// Bir kare ileri: tekerlek öne yuvarlanmalı, üst noktası +X'e gitmeli.
	Test.Run(1.0 / 60);
	const FVector Top = (Bone(TEXT("Wheel_RL")).GetRotation() * RearAtRest.Inverse()).RotateVector(FVector::ZAxisVector);
	TestTrue(TEXT("tekerlek ileri yuvarlanır"), Top.X > 0.2);

	Car->Send(TEXT("steer"), 0.3);
	Car->Send(TEXT("throttle"), 0.1);
	Test.Run(2);
	const FVector Location = Car->GetActorLocation();
	TestTrue(TEXT("sağa dönünce +Y'ye (doğuya) gider"), Location.Y > 50);
	TestTrue(TEXT("ileri gider"), Location.X > 500);
	TestTrue(TEXT("Unreal yönü pusula yönüyle aynı"), FMath::Abs(FMath::FindDeltaAngleDegrees(Car->GetActorRotation().Yaw, Car->GetReadout(TEXT("heading")))) < 1);
	TestTrue(TEXT("gövde dışa, sola yatar"), Car->GetActorRotation().Roll < -0.2);
	const FVector Nose = (Bone(TEXT("Steer_FR")).GetRotation() * FrontAtRest.Inverse()).RotateVector(FVector::XAxisVector);
	const double Shown = FMath::Atan2(Nose.Y, Nose.X);
	const FVector WheelTop = (Bone(TEXT("SteeringWheel")).GetRotation() * SteeringAtRest.Inverse()).RotateVector(FVector::ZAxisVector);
	TestTrue(TEXT("direksiyon simidi sağa döner"), WheelTop.Y > 0.1);
	TestTrue(TEXT("ön tekerlek paketteki açıda"), FMath::Abs(Shown - Car->GetReadout(TEXT("wheel.on_sag.steer"))) < 0.01);
	TestTrue(TEXT("araç yerde"), FMath::Abs(Location.Z) < 10);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimFrameRateTest, "EciSim.SonucKareHizinaBagliDegil", Flags)
bool FSimFrameRateTest::RunTest(const FString&)
{
	const auto Drive = [this](double FrameRate, double& TimeTo60)
	{
		const FSimTestWorld Test;
		ASimEntity* Car = Test.Spawn(TEXT("otomobil"));
		Car->Seat(TEXT("surucu"), 100);
		Car->Send(TEXT("throttle"), 1);
		TimeTo60 = 0;
		while (Test.Sim->GetSimTime() < 8)
		{
			Test.Run(1 / FrameRate, FrameRate);
			if (TimeTo60 == 0 && Car->GetReadout(TEXT("speed")) >= 26.82) TimeTo60 = Test.Sim->GetSimTime();
		}
		return Car->GetReadout(TEXT("speed"));
	};
	double Slow = 0, Fast = 0;
	const double SpeedSlow = Drive(30, Slow), SpeedFast = Drive(120, Fast);
	AddInfo(FString::Printf(TEXT("0-60 mph: 30 karede %.2f s, 120 karede %.2f s"), Slow, Fast));
	TestTrue(TEXT("0-60 mph ölçümün %10 yakınında (6,7 s)"), FMath::Abs(Fast - 6.7) < 0.67);
	TestTrue(TEXT("0-60 süresi aynı"), FMath::Abs(Slow - Fast) < 0.05);
	TestTrue(TEXT("8 saniye sonraki hız aynı"), FMath::Abs(SpeedSlow - SpeedFast) < 0.05);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimEquipmentTest, "EciSim.EkipmanSokuluncaKumandasiGider", Flags)
bool FSimEquipmentTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	ASimEntity* Taxi = Test.Spawn(TEXT("taksi"));
	if (!TestNotNull(TEXT("taksi"), Taxi)) return false;
	TestEqual(TEXT("tabela takılı gelir"), Taxi->GetEquipment().Num(), 1);
	const FString Mount = Taxi->GetEquipment()[0].Mount;
	TestTrue(TEXT("tabelanın kumandası var"), Taxi->HasControl(Mount + TEXT(".power")));
	TestEqual(TEXT("sökülür"), Taxi->Detach(Mount), FString());
	TestFalse(TEXT("kumandası da gider"), Taxi->HasControl(Mount + TEXT(".power")));
	TestTrue(TEXT("olmayan ekipmana komut nedeniyle reddedilir"), !Taxi->Send(Mount + TEXT(".power"), 1).IsEmpty());
	TestEqual(TEXT("yeniden takılır"), Taxi->AttachDefaults(), FString());
	Test.Run(0.5);
	TestEqual(TEXT("takılı"), Taxi->GetEquipment().Num(), 1);
	Taxi->Destroy();
	Test.Run(0.1);
	TestEqual(TEXT("silinen varlık simülasyondan da çıkar"), Test.Sim->GetEntities().Num(), 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimAircraftAxesTest, "EciSim.UcakEksenleriVeYuzeyleri", Flags)
bool FSimAircraftAxesTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	ASimEntity* Jet = Test.SpawnAircraft(3000, 180);
	if (!TestNotNull(TEXT("f16"), Jet)) return false;
	const auto Turned = [&Jet](const TCHAR* Name, const FVector& Arm) { return TurnedBone(*Jet, Name, Arm); };
	const FVector Back(-1, 0, 0), Ahead(1, 0, 0);

	Test.Run(3);
	TestTrue(TEXT("dengede yatay kalır"), FMath::Abs(Jet->GetActorLocation().Z / 100 - 3000) < 5);
	TestTrue(TEXT("kuzeye, +X'e gider"), Jet->GetActorLocation().X > 50000 && FMath::Abs(Jet->GetActorLocation().Y) < 100);

	Jet->Send(TEXT("roll"), 0.3);
	Test.Run(0.15);
	TestTrue(TEXT("sağa yatarken sol kanatçık aşağı"), Turned(TEXT("Flap_L"), Back).Z < -0.01);
	TestTrue(TEXT("sağa yatarken sağ kanatçık yukarı"), Turned(TEXT("Flap_R"), Back).Z > 0.01);
	Test.Run(0.6);
	TestTrue(TEXT("sağa yatar"), Jet->GetActorRotation().Roll > 10);
	TestTrue(TEXT("Unreal yatışı paketle aynı"), FMath::Abs(Jet->GetActorRotation().Roll - Jet->GetReadout(TEXT("roll"))) < 3);
	Jet->Send(TEXT("roll"), 0);
	Test.Run(4);
	TestTrue(TEXT("sağa yatınca doğuya, +Y'ye döner"), Jet->GetActorLocation().Y > 500);
	TestTrue(TEXT("yönü artar"), Jet->GetReadout(TEXT("heading")) > 1 && Jet->GetReadout(TEXT("heading")) < 90);

	Jet = Test.SpawnAircraft(3000, 180);
	const double Level = Turned(TEXT("Stab_L"), Back).Z;
	Jet->Send(TEXT("pitch"), 0.5);
	double Highest = Level;
	for (int32 I = 0; I < 12; ++I) { Test.Run(1.0 / 60); Highest = FMath::Max(Highest, Turned(TEXT("Stab_L"), Back).Z); }
	TestTrue(TEXT("çekince yatay kuyruğun arkası kalkar"), Highest > Level + 0.01);
	Test.Run(0.8);
	TestTrue(TEXT("burun kalkar"), Jet->GetActorRotation().Pitch > 5);
	TestTrue(TEXT("hücum açısında hücum kenarı iner"), Jet->GetReadout(TEXT("surface.leading_edge_flap")) > 2 && Turned(TEXT("Slat_L"), Ahead).Z < -0.02);

	Jet = Test.SpawnAircraft(3000, 180);
	Jet->Send(TEXT("yaw"), 1);
	Test.Run(0.4);
	TestTrue(TEXT("sağ pedalda dümenin arkası sağa gider"), Turned(TEXT("Rudder"), Back).Y > 0.02);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimAircraftPartsTest, "EciSim.UcakTakimiAleviVeYukleri", Flags)
bool FSimAircraftPartsTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	ASimEntity* Jet = Test.SpawnAircraft(0, 0, TEXT("f16_iki_tank"));
	if (!TestNotNull(TEXT("f16"), Jet)) return false;
	const auto Bone = [&Jet](const TCHAR* Name) { return Jet->GetMesh()->GetBoneTransformByName(Name, EBoneSpaces::WorldSpace); };
	Jet->Send(TEXT("brake_left"), 1);
	Jet->Send(TEXT("brake_right"), 1);
	Test.Run(3);
	TestTrue(TEXT("frende durur"), FMath::Abs(Jet->GetReadout(TEXT("airspeed"))) < 0.2);
	// Tekerlek yarıçapları modelden: ana 33 cm, burun 23 cm. Lastik ezilmesi çizilmez.
	const double Main = Bone(TEXT("MainWheel_L")).GetLocation().Z - 33, Nose = Bone(TEXT("NoseWheel")).GetLocation().Z - 23;
	AddInfo(FString::Printf(TEXT("tekerlek altı: ana %.1f cm, burun %.1f cm"), Main, Nose));
	TestTrue(TEXT("tekerlekler yere değer"), FMath::Abs(Main) < 6 && FMath::Abs(Nose) < 6);
	TestTrue(TEXT("takım yerde toplanmaz, nedeni söylenir"), !Jet->Send(TEXT("gear"), 0).IsEmpty());
	TestTrue(TEXT("takılı tank görünür"), Bone(TEXT("StoreTank_L")).GetScale3D().X > 0.9);
	TestTrue(TEXT("boş nokta görünmez"), Bone(TEXT("StoreTip_L")).GetScale3D().X < 0.01);
	TestEqual(TEXT("yerde yük bırakılmaz"), Jet->Jettison(), 0);
	TestTrue(TEXT("tank paketi listede"), Jet->GetFits().Contains(TEXT("f16_iki_tank")));

	Jet->PlaceAt(FVector(0, 0, 300000), 90, 180);
	Test.Run(1.0 / 60);
	Jet->Send(TEXT("throttle"), 1);
	Test.Run(0.5);
	TestEqual(TEXT("motor hızlanmadan alev yok"), Flames(*Jet), 0);
	TestTrue(TEXT("90° yön doğudur"), Jet->GetActorLocation().Y > 5000 && FMath::Abs(Jet->GetActorLocation().X) < 500);
	Test.Run(6);
	TestTrue(TEXT("art yakıcıda alev var"), Flames(*Jet) == 1 && Jet->GetReadout(TEXT("afterburner")) != 0);

	TestEqual(TEXT("iki tank bırakılır"), Jet->Jettison(), 2);
	Test.Run(0.1);
	TestTrue(TEXT("bırakılan tank görünmez"), Bone(TEXT("StoreTank_L")).GetScale3D().X < 0.01);
	Jet->Send(TEXT("gear"), 1);
	Test.Run(12);
	TestEqual(TEXT("takım açılır"), Jet->GetReadout(TEXT("gear_position")), 1.0);
	const FTransform Body = Jet->GetActorTransform();
	// Kapaklar modelde açık, aşağı sarkar çizilmiştir; kapanınca yatay olurlar.
	const auto DoorsHang = [&Jet](double Least, double Most)
	{
		for (const TCHAR* Door : {TEXT("MainDoor_L"), TEXT("MainDoor_R"), TEXT("NoseDoor_L"), TEXT("NoseDoor_R")})
			if (const double Z = -TurnedBone(*Jet, Door, FVector(0, 0, -1)).Z; Z < Least || Z > Most) return false;
		return true;
	};
	TestTrue(TEXT("takım açıkken kapaklar açık"), DoorsHang(0.98, 1.01));
	const double Down = Body.InverseTransformPosition(Bone(TEXT("MainWheel_L")).GetLocation()).Z;
	Jet->Send(TEXT("gear"), 0);
	Test.Run(12);
	TestEqual(TEXT("takım toplanır"), Jet->GetReadout(TEXT("gear_position")), 0.0);
	const double Up = Jet->GetActorTransform().InverseTransformPosition(Bone(TEXT("MainWheel_L")).GetLocation()).Z;
	AddInfo(FString::Printf(TEXT("ana tekerlek gövdeye göre: açık %.0f cm, kapalı %.0f cm"), Down, Up));
	TestTrue(TEXT("takım kapalıyken kapaklar kapalı"), DoorsHang(-0.3, 0.3));
	TestTrue(TEXT("tekerlek gövdenin içine girer"), Up - Down > 100);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimHelicopterTest, "EciSim.HelikopterRotoruPilotuVeYukleri", Flags)
bool FSimHelicopterTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	const auto Spawn = [&Test](double Height, double Speed)
	{
		FSimSpawn Start;
		Start.Type = TEXT("ah1p");
		Start.Fit = TEXT("ah1p_iki_lancer");
		Start.Location = FVector(0, 0, Height * 100);
		Start.Speed = Speed;
		Start.Fuel = 0.4;
		Start.bEngineOn = true;
		ASimEntity* Entity = Test.Sim->SpawnEntity(Start);
		if (Entity) Entity->SeatCrew(90);
		return Entity;
	};
	ASimEntity* Craft = Spawn(0, 0);
	if (!TestNotNull(TEXT("ah1p"), Craft)) return false;
	TestTrue(TEXT("helikopterdir"), Craft->IsHelicopter());
	const auto Bone = [&Craft](const TCHAR* Name) { return Craft->GetMesh()->GetBoneTransformByName(Name, EBoneSpaces::WorldSpace); };
	const FVector Back(-1, 0, 0), Ahead(1, 0, 0), Right(0, 1, 0);

	Test.Run(3);
	// Kızaklı gövde: modelin en alçak yeri kızağın tabanıdır.
	const FBox Drawn = CastChecked<USkeletalMesh>(Craft->GetMesh()->GetSkinnedAsset())->GetImportedBounds().GetBox();
	const double Skid = Craft->GetMesh()->GetComponentTransform().TransformPosition(FVector(0, 0, Drawn.Min.Z)).Z;
	AddInfo(FString::Printf(TEXT("kızak altı: %.1f cm"), Skid));
	TestTrue(TEXT("model yerde kızağına oturur"), FMath::Abs(Skid) < 8);
	TestTrue(TEXT("kızakta pilotun gözü yatay durur"), FMath::Abs(Craft->GetDrawnBody().Rotator().Pitch) < 3);

	FSimSpawn Wheeled;
	Wheeled.Type = TEXT("ah64d");
	Wheeled.Location = FVector(0, 5000, 0);
	Wheeled.Fuel = 0.4;
	ASimEntity* Tricycle = Test.Sim->SpawnEntity(Wheeled);
	if (!TestNotNull(TEXT("ah64d"), Tricycle)) return false;
	Test.Run(3);
	const auto Under = [Tricycle](const TCHAR* Name, double Radius) { return Tricycle->GetMesh()->GetBoneTransformByName(Name, EBoneSpaces::WorldSpace).GetLocation().Z - Radius; };
	// Tekerlek yarıçapları modelden: ana 33 cm, kuyruk 20 cm.
	const double Main = Under(TEXT("MainWheel_L"), 33), Tail = Under(TEXT("TailWheel"), 20);
	AddInfo(FString::Printf(TEXT("tekerlek altı: ana %.1f cm, kuyruk %.1f cm"), Main, Tail));
	TestTrue(TEXT("model yerde üç tekerleğine oturur"), FMath::Abs(Main) < 8 && FMath::Abs(Tail) < 8);

	const FVector Blade = TurnedBone(*Craft, TEXT("Rotor"), Ahead);
	Test.Run(1.0 / 60);
	const FVector Next = TurnedBone(*Craft, TEXT("Rotor"), Ahead);
	TestTrue(TEXT("rotor yukarıdan bakınca saatin tersine döner"), Blade.X * Next.Y - Blade.Y * Next.X < -0.2);

	Craft->Guide(0, 0, 3, 0);
	Test.Run(15);
	Craft->Guide(0, 0, 0, 0);
	Test.Run(5);
	const double Height = Craft->GetReadout(TEXT("radar_altitude"));
	AddInfo(FString::Printf(TEXT("kalkıştan sonra %.1f m"), Height));
	TestTrue(TEXT("kalkar"), Height > 8);
	TestTrue(TEXT("havada model yataydır"), FMath::Abs(Craft->GetDrawnBody().Rotator().Pitch - Craft->GetActorRotation().Pitch) < 0.01);
	const double Before = Craft->GetActorLocation().Y;
	Craft->Guide(0, 1, 0, 0);
	Test.Run(1);
	TestTrue(TEXT("sağa giderken disk sağa eğik"), Craft->GetActorRotation().Roll > 1);
	Test.Run(4);
	TestTrue(TEXT("sağa, +Y'ye kayar"), Craft->GetActorLocation().Y > Before + 500);

	Craft = Spawn(300, 40);
	Test.Run(1.0 / 60);
	const double Fore = Craft->GetReadout(TEXT("rotor.main.aft"));
	Craft->Send(TEXT("cyclic_pitch"), -0.3);
	Craft->Send(TEXT("cyclic_roll"), 0.3);
	Test.Run(0.2);
	const double Aft = Craft->GetReadout(TEXT("rotor.main.aft")), Side = Craft->GetReadout(TEXT("rotor.main.right"));
	TestTrue(TEXT("çubuk itilince disk öne eğilir"), Aft < Fore - 0.5);
	TestTrue(TEXT("çizilen disk paketteki açıda: boyuna"), FMath::Abs(TurnedBone(*Craft, TEXT("RotorPitch"), Ahead).Z - FMath::Sin(FMath::DegreesToRadians(Aft))) < 0.005);
	TestTrue(TEXT("çizilen disk paketteki açıda: yanal"), FMath::Abs(TurnedBone(*Craft, TEXT("RotorRoll"), Right).Z + FMath::Sin(FMath::DegreesToRadians(Side))) < 0.01);
	const double Elevator = Craft->GetReadout(TEXT("surface.elevator"));
	TestTrue(TEXT("yatay kuyruk paketteki açıda"), FMath::Abs(TurnedBone(*Craft, TEXT("Stab_L"), Back).Z + FMath::Sin(FMath::DegreesToRadians(Elevator))) < 0.005);

	Craft = Spawn(300, 0);
	Test.Run(1.0 / 60);
	TestTrue(TEXT("takılı lançer görünür"), Bone(TEXT("StoreAT11_L")).GetScale3D().X > 0.9);
	TestTrue(TEXT("boş nokta görünmez"), Bone(TEXT("StoreIn_L")).GetScale3D().X < 0.01);
	TestEqual(TEXT("iki lançer bırakılır"), Craft->Jettison(), 2);
	Test.Run(0.1);
	TestTrue(TEXT("bırakılan lançer görünmez"), Bone(TEXT("StoreAT11_L")).GetScale3D().X < 0.01);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimTwinEngineTest, "EciSim.IkiMotorunAleviAyriAyri", Flags)
bool FSimTwinEngineTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	FSimSpawn Start;
	Start.Type = TEXT("kaan");
	Start.Location = FVector(0, 0, 300000);
	Start.Speed = 180;
	Start.Fuel = 0.5;
	Start.bEngineOn = true;
	ASimEntity* Jet = Test.Sim->SpawnEntity(Start);
	if (!TestNotNull(TEXT("kaan"), Jet)) return false;
	Jet->SeatCrew(100);
	Test.Run(1.0 / 60);
	TestTrue(TEXT("tek komut iki motora birden gider"), Jet->SendEngines(TEXT("throttle"), 1).IsEmpty());
	Test.Run(7);
	TestEqual(TEXT("iki lülede de alev var"), Flames(*Jet), 2);
	Jet->Send(TEXT("throttle_1"), 0.5);
	Test.Run(4);
	TestEqual(TEXT("gazı kesilen motorun alevi söner, öbürü yanar"), Flames(*Jet), 1);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimVaporTest, "EciSim.BuharYukAltindaKaskGostergesiGozdeCikar", Flags)
bool FSimVaporTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	FSimSpawn Start;
	Start.Type = TEXT("kaan");
	Start.Location = FVector(0, 0, 300000);
	Start.Speed = 230;
	Start.Fuel = 0.5;
	Start.bEngineOn = true;
	ASimEntity* Jet = Test.Sim->SpawnEntity(Start);
	if (!TestNotNull(TEXT("kaan"), Jet)) return false;
	Jet->SeatCrew(100);
	Test.Run(1);
	TestEqual(TEXT("düz uçarken buhar yok"), Shown(*Jet, TEXT("M_Buhar")).Num(), 0);
	Jet->Send(TEXT("pitch"), 1);
	double Load = 0;
	int32 Clouds = 0;
	for (int32 I = 0; I < 30; ++I)
	{
		Test.Run(0.1);
		Load = FMath::Max(Load, Jet->GetReadout(TEXT("load_factor")));
		Clouds = FMath::Max(Clouds, Shown(*Jet, TEXT("M_Buhar")).Num());
	}
	AddInfo(FString::Printf(TEXT("en çok %.1f g, %d buhar hacmi"), Load, Clouds));
	TestEqual(TEXT("çekişte iki kökün ve iki kanadın buharı çıkar"), Clouds, 4);

	TestEqual(TEXT("dışarıdan bakarken kask göstergesi yok"), Shown(*Jet, TEXT("M_Vizor")).Num(), 0);
	Jet->SetEyeView(true);
	Test.Run(0.1);
	TestEqual(TEXT("pilotun gözünde kask göstergesi var"), Shown(*Jet, TEXT("M_Vizor")).Num(), 1);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimDemoTest, "EciSim.DemoPilotuKalkarKameraCekimleriGezer", Flags)
bool FSimDemoTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	const TUniquePtr<FSimDemo> Demo = FSimDemo::Load(FPaths::ProjectDir() / TEXT("Data/demo_kaan.json"));
	if (!TestTrue(TEXT("senaryo okunur"), Demo.IsValid())) return false;
	ASimEntity* Jet = Test.Spawn(Demo->Type);
	if (!TestNotNull(TEXT("uçak"), Jet)) return false;
	Jet->SeatCrew(100);
	constexpr double Dt = 1.0 / 30;
	for (double T = -1; T < 26; T += Dt)
	{
		Demo->Fly(*Jet, T, Dt);
		Test.Run(Dt, 30);
	}
	const double Height = Jet->GetReadout(TEXT("radar_altitude"));
	AddInfo(FString::Printf(TEXT("26. saniyede yerden %.0f m, %.0f m/s"), Height, Jet->GetReadout(TEXT("airspeed"))));
	TestTrue(TEXT("pilot uçağı yalnız kumandayla kaldırır"), Height > 100);
	TestEqual(TEXT("takım toplanır"), Jet->GetReadout(TEXT("gear_position")), 0.0, 0.01);

	int32 Cuts = 0, InCockpit = 0, Outside = 0;
	bool bAboveGround = true;
	for (double T = 0; T < Demo->Length; T += 0.25)
	{
		FMinimalViewInfo View;
		bool bCut = false, bEye = false;
		Demo->See(*Jet, T, 0.25, View, bCut, bEye);
		Cuts += bCut;
		++(bEye ? InCockpit : Outside);
		bAboveGround &= View.Location.Z >= 39 && !View.Rotation.ContainsNaN() && View.FOV > 1;
	}
	AddInfo(FString::Printf(TEXT("%d çekim; dışarıdan %.0f s, kokpitten %.0f s"), Cuts, Outside * 0.25, InCockpit * 0.25));
	TestTrue(TEXT("birden çok çekim"), Cuts > 5);
	TestTrue(TEXT("hem dışarısı hem kokpit"), Outside > 0 && InCockpit > 0);
	TestTrue(TEXT("kamera yerin üstünde"), bAboveGround);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimEffectsTest, "EciSim.EfektlerPakettenDogar", Flags)
bool FSimEffectsTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	ASimEntity* Car = Test.Spawn(TEXT("otomobil"), 25);
	if (!TestNotNull(TEXT("otomobil"), Car)) return false;
	const auto Follow = [&](double Seconds)
	{
		for (double T = 0; T < Seconds; T += 0.1)
		{
			Test.Watch(*Car);
			Test.Run(0.1);
		}
	};
	Follow(2);
	const int32 Rolling = Puffs(*Car);
	Car->Send(TEXT("steer"), 1);
	Follow(1);
	const int32 Sliding = Puffs(*Car);
	AddInfo(FString::Printf(TEXT("duman: düz giderken %d, kayarken %d"), Rolling, Sliding));
	TestTrue(TEXT("lastik kayınca duman çıkar"), Sliding > Rolling + 10);

	ASimEntity* Drone = Test.Spawn(TEXT("phantom3_adv"));
	if (!TestNotNull(TEXT("drone"), Drone)) return false;
	Drone->Send(TEXT("motors"), 0);
	Test.Run(4);
	TestEqual(TEXT("duran pervanede bulanıklık yok"), Shown(*Drone, TEXT("M_Pervane")).Num(), 0);
	Drone->Send(TEXT("auto_takeoff"), 1);
	Test.Run(4);
	TestEqual(TEXT("dönen dört pervane bulanık"), Shown(*Drone, TEXT("M_Pervane")).Num(), 4);
	return true;
}

// Isı kamerasına giden liste, sahnede yanan her şeyin sayımıdır.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimDecoysTest, "EciSim.FisekPatlamaVeSicakIz", Flags)
bool FSimDecoysTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	ASimEntity* Jet = Test.SpawnAircraft(600, 180, TEXT("f16_iki_tank"));
	if (!TestNotNull(TEXT("f16"), Jet)) return false;
	const auto Follow = [&](double Seconds)
	{
		for (double T = 0; T < Seconds; T += 0.1)
		{
			Test.Watch(*Jet, FVector(-150000, 0, 5000));  // ileri bakar: arkasında kalan ateş ısı kamerasına verilmez
			Test.Run(0.1);
		}
	};
	const auto Heat = [&]
	{
		FSimSensorFrame Frame;
		Test.Sim->AddHeat(Frame);
		return Frame;
	};
	const auto Burning = [&] { return Heat().Fires.FilterByPredicate([](const FSimHeatFire& F) { return F.bGlare; }).Num(); };
	Follow(0.3);
	TestEqual(TEXT("atılmadan ateş yok"), Heat().Fires.Num(), 0);
	const double Left = Jet->GetReadout(TEXT("flare_left"));
	TestTrue(TEXT("fişek atılır"), Jet->Send(TEXT("flare"), 1).IsEmpty());
	Follow(1.8);
	const double Fired = Left - Jet->GetReadout(TEXT("flare_left"));
	AddInfo(FString::Printf(TEXT("atılan %.0f fişek, yanan %d"), Fired, Burning()));
	TestTrue(TEXT("atılan her fişek yanar"), Fired > 0 && Burning() == FMath::RoundToInt32(Fired));
	const FSimSensorFrame Flares = Heat();
	TestTrue(TEXT("fişek uçağın arkasında kalır"), Flares.Fires.Num() > 0 && Jet->GetActorTransform().InverseTransformPosition(Flares.Fires[0].From).X < 0);
	Follow(4);
	TestEqual(TEXT("fişek yanıp biter"), Burning(), 0);

	TestEqual(TEXT("iki tank bırakılır"), Jet->Jettison(), 2);
	int32 Hits = 0;
	for (double T = 0; T < 16 && Hits < 2; T += 0.1)
	{
		Follow(0.1);
		Hits = FMath::Max(Hits, Heat().Blasts.Num());
	}
	TestEqual(TEXT("iki tank yere çarpar"), Hits, 2);
	TestEqual(TEXT("çarpma sıcak iz bırakmaz"), Heat().Scars.Num(), 0);

	const FVector Place = Jet->GetActorLocation() / 100;
	GEngine->Exec(Test.World, *FString::Printf(TEXT("sim.patlat yakit 8 %.0f %.0f 0"), Place.X, Place.Y));
	Follow(0.5);
	const FSimSensorFrame Early = Heat();
	const auto Fuel = [](const FSimSensorFrame& Frame) { return Frame.Blasts.FindByPredicate([](const FSimHeatBlast& B) { return B.SootRise > 0; }); };
	if (!TestNotNull(TEXT("patlama görünür"), Fuel(Early))) return false;
	TestTrue(TEXT("ateş topu yanar"), Fuel(Early)->Fire > 0.5f && Fuel(Early)->SootRise > 100);
	TestEqual(TEXT("yerde sıcak iz kalır"), Early.Scars.Num(), 1);
	Follow(12);
	const FSimSensorFrame Late = Heat();
	if (!TestNotNull(TEXT("bulut durur"), Fuel(Late))) return false;
	TestTrue(TEXT("ateş söner, bulut soğur ve yükselir"), Fuel(Late)->Fire == 0 && Fuel(Late)->SootRise < 0.4f * Fuel(Early)->SootRise && Fuel(Late)->Top.Z > Fuel(Early)->Top.Z + 10);
	TestTrue(TEXT("iz yavaş soğur"), Late.Scars[0].Rise > 0.5f * Early.Scars[0].Rise && Late.Scars[0].Rise < Early.Scars[0].Rise);
	return true;
}

// Süren etkiler: görünen duman ile ısı kamerasına giden aynı listedir.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimSmokeTest, "EciSim.YanginDumaniVeSisPerdesi", Flags)
bool FSimSmokeTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	ASimEntity* Tank = Test.Spawn(TEXT("altay"));
	if (!TestNotNull(TEXT("altay"), Tank)) return false;
	const auto Follow = [&](double Seconds)
	{
		for (double T = 0; T < Seconds; T += 0.1)
		{
			Test.Watch(*Tank, FVector(-3000, 0, 600));
			Test.Run(0.1);
		}
	};
	const auto Heat = [&]
	{
		FSimSensorFrame Frame;
		Test.Sim->AddHeat(Frame);
		return Frame;
	};
	Follow(0.3);
	TestEqual(TEXT("başta duman yok"), Heat().Smokes.Num(), 0);
	TestTrue(TEXT("sis bombası yerde atılır"), Tank->Send(TEXT("smoke"), 1).IsEmpty());
	Follow(1);
	TestEqual(TEXT("bombalar inmeden perde yok"), Heat().Smokes.Num(), 0);
	Follow(4);
	const TArray<FSimHeatPlumeCloud> Screen = Heat().Smokes;
	if (!TestEqual(TEXT("bir dizi, bir perde"), Screen.Num(), 1)) return false;
	const FVector Ahead = Tank->GetActorTransform().InverseTransformPosition(Screen[0].Middle);
	AddInfo(FString::Printf(TEXT("perdenin ortası %s cm, yarısı %.0f x %.0f x %.0f m"), *Ahead.ToCompactString(), Screen[0].Half.X, Screen[0].Half.Y, Screen[0].Half.Z));
	TestTrue(TEXT("perde soğuktur ve namlunun önünü kapatır"), Screen[0].Rise < 5 && Screen[0].Half.Y > 25 && Ahead.X + Screen[0].Half.X * 100 > 3000);

	const FVector Place = Tank->GetActorLocation() / 100;
	GEngine->Exec(Test.World, *FString::Printf(TEXT("sim.etki yangin 3 %.0f %.0f 0 6"), Place.X + 60, Place.Y));
	Follow(5);
	const FSimSensorFrame Fire = Heat();
	const auto Hot = [](const FSimSensorFrame& Frame) { return Frame.Smokes.FindByPredicate([](const FSimHeatPlumeCloud& P) { return P.Rise > 100; }); };
	if (!TestNotNull(TEXT("yangın görünür"), Hot(Fire))) return false;
	TestEqual(TEXT("yanan yer ısınır"), Fire.Scars.Num(), 1);
	Follow(20);
	const FSimSensorFrame Out = Heat();
	if (!TestNotNull(TEXT("sönen yangının dumanı havada kalır"), Hot(Out))) return false;
	TestTrue(TEXT("duman yükselerek uzaklaşır"), Hot(Out)->Middle.Z - Hot(Out)->Half.Z * 100 > Place.Z * 100 + 300);
	GEngine->Exec(Test.World, TEXT("sim.etki sil"));
	Follow(0.2);
	TestEqual(TEXT("silince hiçbiri kalmaz"), Heat().Smokes.Num() + Heat().Scars.Num(), 0);
	return true;
}

// Alevin görünen hattı, yanık yer ve ısı kamerası aynı varış haritasını okur.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimFieldTest, "EciSim.AnizYangini", Flags)
bool FSimFieldTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	ASimEntity* Tank = Test.Spawn(TEXT("altay"));
	if (!TestNotNull(TEXT("altay"), Tank)) return false;
	const auto Follow = [&](double Seconds)
	{
		for (double T = 0; T < Seconds; T += 0.1)
		{
			Test.Watch(*Tank, FVector(-3000, 0, 600));
			Test.Run(0.1);
		}
	};
	const auto Heat = [&]
	{
		FSimSensorFrame Frame;
		Test.Sim->AddHeat(Frame);
		return Frame;
	};
	const FVector Place = Tank->GetActorLocation(), Lit = Place + FVector(4000, 0, 0);
	// Çizilen alev dilleri: kaç tane ve ateşin verildiği yerden en çok ne kadar uzakta, m.
	const auto Tongues = [&]
	{
		TPair<int32, double> Out(0, 0);
		for (TObjectIterator<UInstancedStaticMeshComponent> It; It; ++It)
		{
			if (It->GetWorld() != Test.World || !It->IsRegistered() || !It->IsVisible() || !It->GetMaterial(0) || It->GetMaterial(0)->GetBaseMaterial()->GetName() != TEXT("M_AnizAlevi")) continue;
			for (int32 I = 0; I < It->GetInstanceCount(); ++I)
			{
				FTransform At;
				It->GetInstanceTransform(I, At, true);
				if (At.GetScale3D().Y < 0.05) continue;  // boş yer ya da ısınma kartı
				++Out.Key;
				Out.Value = FMath::Max(Out.Value, FVector::Dist2D(At.GetLocation(), Lit) / 100);
			}
		}
		return Out;
	};
	const auto Burnt = [&]
	{
		int32 Count = 0;
		for (TObjectIterator<UDecalComponent> It; It; ++It)
			Count += It->GetWorld() == Test.World && It->IsRegistered() && It->IsVisible() && It->GetDecalMaterial() && It->GetDecalMaterial()->GetBaseMaterial()->GetName() == TEXT("M_Aniz");
		return Count;
	};
	const auto Burn = [&](double Wind, double Seconds)
	{
		GEngine->Exec(Test.World, TEXT("sim.etki sil"));
		GEngine->Exec(Test.World, *FString::Printf(TEXT("sim.ruzgar %.1f 0"), Wind));
		Follow(0.3);
		GEngine->Exec(Test.World, *FString::Printf(TEXT("sim.etki aniz 60 %.0f %.0f 0 %.0f 10"), Lit.X / 100, Lit.Y / 100, Seconds));
		Follow(20);
		return Tongues();
	};
	const auto Calm = Burn(1, 60), Windy = Burn(7, 30);
	AddInfo(FString::Printf(TEXT("20 s sonra: 1 m/s rüzgârda %d alev dili, en uzağı %.1f m; 7 m/s rüzgârda %d, %.1f m"), Calm.Key, Calm.Value, Windy.Key, Windy.Value));
	TestTrue(TEXT("hat boyunca alev vardır"), Calm.Key > 5 && Windy.Key > 5);
	TestTrue(TEXT("rüzgârda hızlı ilerler"), Windy.Value > 1.5 * Calm.Value);
	TestEqual(TEXT("yalnız bir tarla yanıktır"), Burnt(), 1);
	const FSimSensorFrame Early = Heat();
	TestTrue(TEXT("ısı kamerası yanan yeri ve dumanı görür"), Early.Field.Front > 100 && Early.Field.Ground > 10 && Early.Smokes.Num() == 1);
	Follow(20);
	TestEqual(TEXT("süre dolunca alev söner"), Tongues().Key, 0);
	TestEqual(TEXT("kararan yer kalır"), Burnt(), 1);
	TestTrue(TEXT("yanık yer bir süre ılık kalır"), Heat().Field.Ground > 10);
	GEngine->Exec(Test.World, TEXT("sim.etki sil"));
	Follow(0.2);
	TestTrue(TEXT("silince hiçbiri kalmaz"), Burnt() == 0 && Heat().Field.Ground == 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimCrewTest, "EciSim.SurucuYalnizOturuncaGorunur", Flags)
bool FSimCrewTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	ASimEntity* Car = Test.Spawn(TEXT("otomobil"));
	if (!TestNotNull(TEXT("otomobil"), Car)) return false;
	const auto People = [Car]
	{
		TArray<UPoseableMeshComponent*> Bodies;
		Car->GetComponents(Bodies);
		return Bodies.FilterByPredicate([Car](const UPoseableMeshComponent* Body) { return Body != Car->GetMesh() && Body->IsVisible(); });
	};
	Test.Run(0.1);
	TestEqual(TEXT("boş araçta kimse yok"), People().Num(), 0);
	TestTrue(TEXT("sürücü oturur"), Car->SeatCrew(80).IsEmpty());
	Test.Watch(*Car);
	Test.Run(0.1);
	const auto Seated = People();
	if (!TestEqual(TEXT("sürücü görünür"), Seated.Num(), 1)) return false;

	// Direksiyon dönünce sol el simidin üstünde döner.
	const auto Hand = [&] { return Car->GetActorTransform().InverseTransformPosition(Seated[0]->GetBoneTransformByName(TEXT("Bip01-L-Hand"), EBoneSpaces::WorldSpace).GetLocation()); };
	const FVector Before = Hand();
	Car->Send(TEXT("steer"), 0.5);
	Test.Run(1);
	AddInfo(FString::Printf(TEXT("sol el %s -> %s cm"), *Before.ToCompactString(), *Hand().ToCompactString()));
	TestTrue(TEXT("el direksiyonla gider"), FVector::Dist(Before, Hand()) > 5);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimTrailerTest, "EciSim.DorseKendiYerindeCizilir", Flags)
bool FSimTrailerTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	ASimEntity* Truck = Test.Spawn(TEXT("tir"), 8);
	if (!TestNotNull(TEXT("tir"), Truck)) return false;
	Test.Run(0.1);
	Truck->Send(TEXT("steer"), 0.6);
	Truck->Send(TEXT("throttle"), 0.3);
	Test.Run(5);
	const FVector Ahead = TurnedBone(*Truck, TEXT("Dorse"), FVector(1, 0, 0));
	const double Drawn = FMath::RadiansToDegrees(FMath::Atan2(Ahead.Y, Ahead.X)), Told = Truck->GetReadout(TEXT("trailer_angle"));
	AddInfo(FString::Printf(TEXT("dorse açısı: çizilen %.1f, paketteki %.1f derece"), Drawn, Told));
	TestTrue(TEXT("sağa dönen çekicinin dorsesi solda kalır"), Drawn < -5);
	TestTrue(TEXT("çizilen açı paketteki açı"), FMath::Abs(FMath::Abs(Drawn) - FMath::Abs(Told)) < 1.5);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimBusTest, "EciSim.OtobusKapilariVeTekerlekleri", Flags)
bool FSimBusTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	ASimEntity* Bus = Test.Spawn(TEXT("otobus"));
	if (!TestNotNull(TEXT("otobus"), Bus)) return false;
	Bus->Send(TEXT("brake"), 1);
	Test.Run(1);
	// Kapalı kanat gövdeye paraleldir: öndeki milinden geriye, arkadaki öne uzanır. Açılınca ikisi de içeri, sola bakar.
	const auto Leaf = [Bus](const TCHAR* Bone, double Along) { return TurnedBone(*Bus, Bone, FVector(Along, 0, 0)); };
	TestTrue(TEXT("kapı kapalı"), Leaf(TEXT("Door_orta_1"), -1).X < -0.99 && Leaf(TEXT("Door_orta_2"), 1).X > 0.99);
	Bus->Send(TEXT("door_orta"), 1);
	Test.Run(3);
	TestTrue(TEXT("iki kanat da içeri açılır"), Leaf(TEXT("Door_orta_1"), -1).Y < -0.95 && Leaf(TEXT("Door_orta_2"), 1).Y < -0.95);
	TestTrue(TEXT("öbür kapılar kapalı kalır"), Leaf(TEXT("Door_on_1"), -1).X < -0.99 && Leaf(TEXT("Door_arka_1"), -1).X < -0.99);

	Bus->Send(TEXT("door_orta"), 0);
	Bus->Send(TEXT("brake"), 0);
	Bus->Send(TEXT("throttle"), 0.5);
	Bus->Send(TEXT("steer"), 0.4);
	Test.Run(6);
	TestTrue(TEXT("kapı kapanınca gider"), Bus->GetReadout(TEXT("speed")) > 2);
	for (const TCHAR* Wheel : {TEXT("Wheel_FL"), TEXT("Wheel_FR"), TEXT("Wheel_RL"), TEXT("Wheel_RR")})
	{
		const double Under = Bus->GetMesh()->GetBoneTransformByName(Wheel, EBoneSpaces::WorldSpace).GetLocation().Z - 47.8;
		TestTrue(FString::Printf(TEXT("%s yerde, %.1f cm"), Wheel, Under), FMath::Abs(Under) < 6);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSimPersonTest, "EciSim.YuruyeninAyagiKaymaz", Flags)
bool FSimPersonTest::RunTest(const FString&)
{
	const FSimTestWorld Test;
	ASimEntity* Person = Test.Spawn(TEXT("asker"));
	if (!TestNotNull(TEXT("asker"), Person)) return false;
	Person->Send(TEXT("move_forward"), 1);
	Test.Run(3);
	const auto Foot = [Person](const TCHAR* Name) { return Person->GetMesh()->GetBoneTransformByName(Name, EBoneSpaces::WorldSpace).GetLocation(); };
	const TCHAR* Names[] = {TEXT("Bip01-L-Toe0"), TEXT("Bip01-R-Toe0")};
	FVector Last[] = {Foot(Names[0]), Foot(Names[1])};
	const double From = Person->GetActorLocation().X;
	double Slide = 0, Swing = 0;
	for (int32 I = 0; I < 120; ++I)
	{
		Test.Run(1.0 / 60);
		const FVector Now[] = {Foot(Names[0]), Foot(Names[1])};
		const int32 Planted = Now[0].Z < Now[1].Z ? 0 : 1;  // alttaki ayak basandır
		Slide += FVector::Dist2D(Now[Planted], Last[Planted]);
		Swing += FVector::Dist2D(Now[1 - Planted], Last[1 - Planted]);
		Last[0] = Now[0];
		Last[1] = Now[1];
	}
	const double Way = Person->GetActorLocation().X - From;
	AddInfo(FString::Printf(TEXT("%.0f cm yolda basan ayak %.0f cm, öbürü %.0f cm gitti"), Way, Slide, Swing));
	TestTrue(TEXT("yürür"), Way > 150);
	TestTrue(TEXT("basan ayak yerde kalır"), Slide < 0.35 * Way);
	TestTrue(TEXT("öbür ayak öne atılır"), Swing > 1.2 * Way);
	Person->Send(TEXT("move_forward"), 0);
	Person->Send(TEXT("posture"), 0, TEXT("yuzustu"));
	Test.Run(6);
	const double Head = Person->GetMesh()->GetBoneTransformByName(TEXT("Bip01-Head"), EBoneSpaces::WorldSpace).GetLocation().Z - Person->GetActorLocation().Z;
	AddInfo(FString::Printf(TEXT("yüzüstü baş yüksekliği %.0f cm"), Head));
	TestTrue(TEXT("yüzüstü yatınca baş yere iner"), Head < 70);
	return true;
}

#endif
