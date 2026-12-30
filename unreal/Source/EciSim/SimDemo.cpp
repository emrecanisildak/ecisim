#include "SimDemo.h"

#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "SimEntity.h"

namespace
{
	FVector ReadPoint(const FJsonObject& Object, const TCHAR* Name, const FVector& Default)
	{
		const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
		if (!Object.TryGetArrayField(Name, Values) || Values->Num() != 3) return Default;
		return FVector((*Values)[0]->AsNumber(), (*Values)[1]->AsNumber(), (*Values)[2]->AsNumber());
	}

	// Elde tutulan kameranın hafif oynaması, derece.
	double Sway(double T, double Seed) { return FMath::PerlinNoise1D(static_cast<float>(T * 0.7 + Seed)) + 0.4 * FMath::PerlinNoise1D(static_cast<float>(T * 2.9 + Seed * 3)); }
}

TUniquePtr<FSimDemo> FSimDemo::Load(const FString& File)
{
	FString Text;
	TSharedPtr<FJsonObject> Root;
	if (!FFileHelper::LoadFileToString(Text, *File) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root)
	{
		UE_LOG(LogTemp, Error, TEXT("demo okunamadı: %s"), *File);
		return nullptr;
	}
	auto Demo = MakeUnique<FSimDemo>();
	Root->TryGetStringField(TEXT("arac"), Demo->Type);
	Root->TryGetStringField(TEXT("donanim"), Demo->Fit);
	Root->TryGetNumberField(TEXT("gunes"), Demo->Sun);
	Root->TryGetNumberField(TEXT("sure"), Demo->Length);
	const TSharedPtr<FJsonObject>* Commands = nullptr;
	if (Root->TryGetObjectField(TEXT("komutlar"), Commands))
		for (const auto& Pair : (*Commands)->Values) Demo->Commands.Emplace(FString(Pair.Key), Pair.Value->AsString());

	const TArray<TSharedPtr<FJsonValue>>* Items = nullptr;
	if (Root->TryGetArrayField(TEXT("ucus"), Items))
		for (const TSharedPtr<FJsonValue>& Value : *Items)
		{
			FStep& Step = Demo->Steps.AddDefaulted_GetRef();
			for (const auto& Pair : Value->AsObject()->Values)
			{
				double Number = 0;
				if (!Pair.Value->TryGetNumber(Number)) continue;  // not
				if (FString(Pair.Key) == TEXT("an")) Step.At = Number;
				else Step.Values.Add(FString(Pair.Key), Number);
			}
		}
	if (Root->TryGetArrayField(TEXT("cekimler"), Items))
		for (const TSharedPtr<FJsonValue>& Value : *Items)
		{
			const FJsonObject& Item = *Value->AsObject();
			FView& View = Demo->Views.AddDefaulted_GetRef();
			Item.TryGetNumberField(TEXT("an"), View.At);
			Item.TryGetStringField(TEXT("tur"), View.Kind);
			View.Eye = ReadPoint(Item, TEXT("goz"), FVector::ZeroVector);
			View.EyeEnd = ReadPoint(Item, TEXT("goz_son"), View.Eye);
			View.Target = ReadPoint(Item, TEXT("bakis"), FVector::ZeroVector);
			View.TargetEnd = ReadPoint(Item, TEXT("bakis_son"), View.Target);
			Item.TryGetNumberField(TEXT("aci"), View.Fov);
			View.FovEnd = View.Fov;
			Item.TryGetNumberField(TEXT("aci_son"), View.FovEnd);
			Item.TryGetNumberField(TEXT("kadraj_m"), View.Frame);
			Item.TryGetNumberField(TEXT("ileri_s"), View.Ahead);
			Item.TryGetNumberField(TEXT("gecikme"), View.Lag);
			Item.TryGetBoolField(TEXT("duz"), View.bLevel);
			const TArray<TSharedPtr<FJsonValue>>* Head = nullptr;
			if (Item.TryGetArrayField(TEXT("bas"), Head))
				for (const TSharedPtr<FJsonValue>& Point : *Head)
					if (const auto& P = Point->AsArray(); P.Num() == 3) View.Head.Add(FVector(P[0]->AsNumber(), P[1]->AsNumber(), P[2]->AsNumber()));
		}
	if (Demo->Views.IsEmpty() || Demo->Type.IsEmpty())
	{
		UE_LOG(LogTemp, Error, TEXT("demo: 'arac' ve en az bir çekim gerekir: %s"), *File);
		return nullptr;
	}
	return Demo;
}

void FSimDemo::Fly(ASimEntity& Aircraft, double T, double Dt)
{
	// Bir adımda yazılan değer yenisi yazılana kadar geçerlidir. Aynı ekseni kullananlardan son yazılan geçer.
	static const TArray<FString> Axes[] = {{TEXT("cek"), TEXT("burun"), TEXT("irtifa")}, {TEXT("yatir"), TEXT("yatis"), TEXT("hedef_kuzey")}};
	TMap<FString, double> Now;
	for (const FStep& Step : Steps)
	{
		if (Step.At > T) break;
		for (const TArray<FString>& Axis : Axes)
			if (Axis.ContainsByPredicate([&](const FString& Key) { return Step.Values.Contains(Key); }))
				for (const FString& Key : Axis) Now.Remove(Key);
		Now.Append(Step.Values);
	}
	const FVector At = Course.InverseTransformPosition(Aircraft.GetActorLocation()) / 100, Velocity = Course.InverseTransformVector(Aircraft.GetVelocity()) / 100;
	const double Speed = FMath::Max(Velocity.Size(), 1.0), Pitch = Aircraft.GetReadout(TEXT("pitch"));
	double WantedPull = Now.FindRef(TEXT("cek")), WantedRoll = Now.FindRef(TEXT("yatir"));
	if (const double* Nose = Now.Find(TEXT("burun")))
	{
		// Yerdeyken lövye kuyruğa bağlıdır, havada G ister; aynı fark için yerde daha çok çekilir.
		const bool bGround = Aircraft.GetReadout(TEXT("radar_altitude")) < 0.3;
		WantedPull = FMath::Clamp((bGround ? 0.05 : 0.022) * (*Nose - Pitch) - (bGround ? 0.025 : 0.02) * Aircraft.GetReadout(TEXT("pitch_rate")), -0.18, 0.6);
	}
	if (const double* Height = Now.Find(TEXT("irtifa")))
	{
		const double Path = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(Velocity.Z / Speed, -1.0, 1.0)));
		const double Wanted = FMath::Clamp(FMath::RadiansToDegrees((*Height - At.Z) / (4 * Speed)), -16.0, 10.0);
		WantedPull = FMath::Clamp(0.0002 * Speed * (Wanted - Path), -0.18, 0.6);  // hızlı uçağın yolu aynı G ile daha yavaş eğrilir
	}
	const double* Bank = Now.Find(TEXT("yatis"));
	double Toward = 0;
	if (const double* North = Now.Find(TEXT("hedef_kuzey")))
	{
		const double Track = FMath::RadiansToDegrees(FMath::Atan2(Velocity.Y, Velocity.X)), Bearing = FMath::RadiansToDegrees(FMath::Atan2(Now.FindRef(TEXT("hedef_dogu")) - At.Y, *North - At.X));
		Toward = FMath::Clamp(2 * FRotator::NormalizeAxis(Bearing - Track), -62.0, 62.0);
		Bank = &Toward;
	}
	if (Bank)
	{
		WantedRoll = FMath::Clamp(0.011 * FRotator::NormalizeAxis(*Bank - Aircraft.GetReadout(TEXT("roll"))) - 0.0012 * Aircraft.GetReadout(TEXT("roll_rate")), -0.7, 0.7);
		if (FMath::Abs(WantedRoll) < 0.02) WantedRoll = 0;  // küçük fark uçuş bilgisayarının işi
	}
	Pull += FMath::Clamp(WantedPull - Pull, -2.5 * Dt, 2.5 * Dt);
	Roll += FMath::Clamp(WantedRoll - Roll, -4 * Dt, 4 * Dt);
	// hiz (m/s): uçak bundan yavaşsa gaz, yazılan değerin üstüne açılır; Konya meydanı yüksek ve sıcaktır, motor orada daha az iter. Deneme sahasında kullanılmaz.
	const double* Fast = Course.Equals(FTransform::Identity) ? nullptr : Now.Find(TEXT("hiz"));
	const double Power = FMath::Min(1.0, Now.FindRef(TEXT("gaz")) + (Fast ? FMath::Max(0.0, 0.05 * (*Fast - Speed)) : 0.0));
	Throttle += FMath::Clamp(Power - Throttle, -0.6 * Dt, 0.6 * Dt);
	Aircraft.Send(TEXT("pitch"), Pull);
	Aircraft.Send(TEXT("roll"), Roll);
	// Yan rüzgâr yerde burnu çevirir: uçak tekerleklerinin üstündeyken pedal onu kalkış çizgisinde tutar.
	double Pedal = Now.FindRef(TEXT("pedal"));
	if (T > 0 && Seen != INDEX_NONE && Aircraft.GetReadout(TEXT("radar_altitude")) < 0.3) Pedal = FMath::Clamp(-0.03 * (At.Y - Start.Y / 100) - 0.07 * Velocity.Y, -0.5, 0.5);
	Aircraft.Send(TEXT("yaw"), Pedal);
	Aircraft.SendEngines(TEXT("throttle"), Throttle);
	const double* Brake = Now.Find(TEXT("fren"));
	for (const TCHAR* Side : {TEXT("brake_left"), TEXT("brake_right")}) Aircraft.Send(Side, Brake ? *Brake : T < 0 ? 1 : 0);
	for (const auto& [Key, Control, Readout] : {TTuple<const TCHAR*, const TCHAR*, const TCHAR*>(TEXT("takim"), TEXT("gear"), TEXT("gear_down")), TTuple<const TCHAR*, const TCHAR*, const TCHAR*>(TEXT("hava_freni"), TEXT("speedbrake"), TEXT("speedbrake"))})
		if (const double* Wanted = Now.Find(Key); Wanted && (Aircraft.GetReadout(Readout) != 0) != (*Wanted != 0)) Aircraft.Send(Control, *Wanted);
}

void FSimDemo::See(const ASimEntity& Aircraft, double T, double Dt, FMinimalViewInfo& Out, bool& bOutCut, bool& bOutEye)
{
	int32 Index = 0;
	while (Views.IsValidIndex(Index + 1) && Views[Index + 1].At <= T) ++Index;
	const FView& View = Views[Index];
	const double Into = FMath::Max(0.0, T - View.At), Lasts = (Views.IsValidIndex(Index + 1) ? Views[Index + 1].At : Length) - View.At;
	const double Share = FMath::Clamp(Into / FMath::Max(Lasts, 0.1), 0.0, 1.0);
	const FVector Eye = FMath::Lerp(View.Eye, View.EyeEnd, FMath::SmoothStep(0.0, 1.0, Share)) * 100, Target = FMath::Lerp(View.Target, View.TargetEnd, FMath::SmoothStep(0.0, 1.0, Share)) * 100;

	const FTransform Body = Aircraft.GetDrawnBody();
	const FVector Middle = Body.TransformPosition(Aircraft.GetCamera().Focus);
	bOutCut = Seen != Index;
	bOutEye = View.Kind == TEXT("kokpit");
	// Gösteri başlamadan çevre yüklenir ve zemin oturur; başlangıç yeri o ana kadar yenilenir.
	if (Seen == INDEX_NONE || T < 0) Start = Course.InverseTransformPosition(Body.GetLocation()) * FVector(1, 1, 0);
	const FQuat Behind = View.bLevel ? FRotationMatrix::MakeFromXZ(Body.GetUnitAxis(EAxis::X), FVector::UpVector).ToQuat() : Body.GetRotation();
	if (bOutCut || T < 0)
	{
		Trailing = Behind;
		const FVector Velocity = Aircraft.GetVelocity(), Ahead = Velocity.GetSafeNormal2D(UE_SMALL_NUMBER, Body.GetUnitAxis(EAxis::X));
		Fixed = View.Kind == TEXT("gecis") ? Middle + Velocity * View.Ahead + FVector(-Ahead.Y, Ahead.X, 0) * View.Eye.Y * 100 + FVector(0, 0, View.Eye.Z * 100) : Course.TransformPosition(Start);
	}
	Seen = Index;

	Out.FOV = FMath::Lerp(View.Fov, View.FovEnd, Share);
	Out.PostProcessSettings = FPostProcessSettings();
	Out.PostProcessBlendWeight = 1;
	Out.PostProcessSettings.bOverride_MotionBlurAmount = Out.PostProcessSettings.bOverride_MotionBlurMax = true;
	Out.PostProcessSettings.MotionBlurAmount = bOutEye ? 0 : 0.35f;
	Out.PostProcessSettings.MotionBlurMax = 3;
	Out.PostProcessSettings.bOverride_AutoExposureBias = true;
	Out.PostProcessSettings.AutoExposureBias = 0.5f;
	if (bOutEye)
	{
		FVector2D Look = FVector2D::ZeroVector;
		for (int32 I = 0; I < View.Head.Num(); ++I)
		{
			const FVector& A = View.Head[I];
			if (Into < A.X) break;
			const FVector& B = View.Head.IsValidIndex(I + 1) ? View.Head[I + 1] : A;
			const double Part = B.X > A.X ? FMath::SmoothStep(A.X, B.X, Into) : 1.0;
			Look = FMath::Lerp(FVector2D(A.Y, A.Z), FVector2D(B.Y, B.Z), Part);
		}
		// Yük başı biraz bastırır ve titretir (görsel tahmin).
		const double Load = Aircraft.GetReadout(TEXT("load_factor"), 1) - 1, Shake = 0.004 * FMath::Max(0.0, FMath::Abs(Load) - 2);
		const FRotator Head(Aircraft.GetCamera().EyePitch + Look.Y + Shake * 14 * FMath::PerlinNoise1D(static_cast<float>(T * 19)), Look.X, Shake * 9 * FMath::PerlinNoise1D(static_cast<float>(T * 16 + 50)));
		Out.FOV = Aircraft.GetCamera().EyeFov;
		Out.Location = Body.TransformPosition(Aircraft.GetCamera().Eye + FVector(0, 0, -0.18 * FMath::Clamp(Load, -2.0, 8.0)));
		Out.Rotation = (Body.GetRotation() * Head.Quaternion()).Rotator();
		Out.PostProcessSettings.bOverride_LumenFrontLayerTranslucencyReflections = true;  // pilotun kendi kaskı camda görünmesin
		Out.PostProcessSettings.LumenFrontLayerTranslucencyReflections = false;
		// Dışarısı parlakken göz tablayı da seçer.
		Out.PostProcessSettings.bOverride_LocalExposureShadowContrastScale = true;
		Out.PostProcessSettings.LocalExposureShadowContrastScale = 0.55f;
		return;
	}
	if (View.Kind == TEXT("govde") || View.Kind == TEXT("takip"))
	{
		Trailing = View.Kind == TEXT("govde") ? Body.GetRotation() : FQuat::Slerp(Trailing, Behind, 1 - FMath::Exp(-View.Lag * Dt)).GetNormalized();
		Out.Location = Body.GetLocation() + Trailing.RotateVector(Eye);
		Out.Rotation = FRotationMatrix::MakeFromXZ(Body.TransformPosition(Target) - Out.Location, Trailing.GetUpVector()).Rotator();
	}
	else
	{
		Out.Location = View.Kind == TEXT("gecis") ? Fixed : Fixed + Course.TransformVector(Eye);
		Out.Location.Z = FMath::Max(Out.Location.Z, Floor(Out.Location) + 40);
		const FVector Toward = Middle + Body.TransformVector(Target) - Out.Location;
		if (View.Frame > 0) Out.FOV = FMath::Clamp(2 * FMath::RadiansToDegrees(FMath::Atan2(View.Frame * 50, Toward.Size())), 1.2, View.Fov);
		const double Hand = 0.006 * Out.FOV;
		Out.Rotation = Toward.Rotation() + FRotator(Hand * Sway(T, 3), Hand * Sway(T, 11), 0);
	}
	Out.Location.Z = FMath::Max(Out.Location.Z, Floor(Out.Location) + 40);
}

double FSimDemo::Shade(double T) const
{
	return 1 - FMath::Clamp(T / 1.2, 0.0, 1.0) * FMath::Clamp((Length - T) / 1.5, 0.0, 1.0);
}
