#include "SimMeter.h"

#include "DynamicResolutionState.h"
#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RenderTimer.h"

bool FSimMeter::Step(UWorld& World, double Seconds, const FString& Name)
{
	if (Seconds <= 0) return true;
	const double Real = FPlatformTime::Seconds();
	if (From == 0) From = Real + 1.5;  // dosyanın yazılması ve ilk kareler sayılmaz
	if (Real < From) return false;
	if (bProfiled) return Real >= From + Seconds && Finish(Name);
	FrameMs.Add(FApp::GetDeltaTime() * 1000);
	GameMs.Add(FPlatformTime::ToMilliseconds(GGameThreadTime));
	RenderMs.Add(FPlatformTime::ToMilliseconds(GRenderThreadTime));
	GpuMs.Add(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
	FDynamicResolutionStateInfos Info;
	GEngine->GetDynamicResolutionCurrentStateInfos(Info);
	Detail.Add(Info.Status == EDynamicResolutionStatus::Enabled ? Info.ResolutionFractionApproximations[GDynamicPrimaryResolutionFraction] * 100 : 100);
	if (Real < From + Seconds) return false;
	// Geçişlerin dökümü kareyi uzattığı için ölçümden sonra alınır; ai_sim\Tools\smoke_gpu.py okur.
	static const bool bProfile = FParse::Param(FCommandLine::Get(), TEXT("SimProfil"));
	if (bProfile && !bProfiled)
	{
		bProfiled = true;
		UE_LOG(LogTemp, Display, TEXT("TRSMOKE profilegpu %s"), *Name);
		GEngine->Exec(&World, TEXT("ProfileGPU"));
		From += 1.5;
		return false;
	}
	return Finish(Name);
}

bool FSimMeter::Finish(const FString& Name)
{
	bProfiled = false;
	const auto Mean = [](const TArray<float>& Of) { double Sum = 0; for (const float V : Of) Sum += V; return Sum / FMath::Max(1, Of.Num()); };
	const double Frame = Mean(FrameMs);
	FrameMs.Sort();
	const auto Rank = [this](double Share) { return FrameMs[FMath::Min(FrameMs.Num() - 1, FMath::FloorToInt32(Share * FrameMs.Num()))]; };
	UE_LOG(LogTemp, Display, TEXT("ölçüm %s: %.1f kare/sn, kare %.1f ms (%%95 %.1f, %%99 %.1f, en uzun %.1f); oyun %.1f, çizim %.1f, ekran kartı %.1f ms; iç çözünürlük %%%.0f"), *Name,
		1000 / Frame, Frame, Rank(0.95), Rank(0.99), FrameMs.Last(), Mean(GameMs), Mean(RenderMs), Mean(GpuMs), Mean(Detail));
	for (TArray<float>* Of : {&FrameMs, &GameMs, &RenderMs, &GpuMs, &Detail}) Of->Reset();
	From = 0;
	return true;
}
