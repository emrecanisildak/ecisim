#include "SimSensor.h"

#include "GlobalShader.h"
#include "HAL/IConsoleManager.h"
#include "Interfaces/IPluginManager.h"
#include "Misc/CoreDelegates.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "PixelShaderUtils.h"
#include "PostProcess/PostProcessMaterialInputs.h"
#include "RenderGraphUtils.h"
#include "SceneRenderTargetParameters.h"
#include "SceneView.h"
#include "SceneViewExtension.h"
#include "ScreenPass.h"
#include "ShaderParameterStruct.h"
#include "SystemTextures.h"

DECLARE_GPU_STAT_NAMED(SimSensor, TEXT("SimSensor"));

namespace
{
	constexpr int32 Bins = 2048;
	TAutoConsoleVariable<int32> ModeSetting(TEXT("sim.sensor"), 0, TEXT("0 gündüz kamerası, 1 ısı kamerası sıcak beyaz, 2 sıcak siyah, 3 gece görüş yeşil, 4 gece görüş beyaz"), ECVF_Default);

	class FSimThermalBase : public FGlobalShader
	{
	public:
		BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
			SHADER_PARAMETER_STRUCT_REF(FViewUniformShaderParameters, View)
			SHADER_PARAMETER_STRUCT_INCLUDE(FSceneTextureShaderParameters, SceneTextures)
			SHADER_PARAMETER_RDG_TEXTURE_SRV(Texture2D, Color)
			SHADER_PARAMETER(FVector2f, ColorSize)
			SHADER_PARAMETER_RDG_TEXTURE(Texture2D, Held)
			SHADER_PARAMETER_SAMPLER(SamplerState, HeldSampler)
			SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float4>, Surfaces)
			SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float4>, Bodies)
			SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float4>, Sources)
			SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float4>, Plumes)
			SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float4>, Fires)
			SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float4>, Blasts)
			SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float4>, Smokes)
			SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float4>, Scars)
			SHADER_PARAMETER_TEXTURE(Texture3D, BlastNoise)
			SHADER_PARAMETER_SAMPLER(SamplerState, BlastSampler)
			SHADER_PARAMETER_TEXTURE(Texture2D, FieldMap)
			SHADER_PARAMETER_TEXTURE(Texture2D, FieldWide)
			SHADER_PARAMETER_SAMPLER(SamplerState, FieldSampler)
			SHADER_PARAMETER(FVector3f, FieldMiddle)
			SHADER_PARAMETER(FVector4f, FieldShape)
			SHADER_PARAMETER(FVector4f, FieldHeat)
			SHADER_PARAMETER(FVector3f, AirPlace)
			SHADER_PARAMETER(FVector3f, North)
			SHADER_PARAMETER(FVector3f, East)
			SHADER_PARAMETER(FVector3f, Up)
			SHADER_PARAMETER(FVector3f, ToSun)
			SHADER_PARAMETER(float, AirKelvin)
			SHADER_PARAMETER(float, AirWind)
			SHADER_PARAMETER(float, SunLux)
			SHADER_PARAMETER(float, SunBand)
			SHADER_PARAMETER(float, SkyDepth)
			SHADER_PARAMETER(float, Fade)
			SHADER_PARAMETER(float, Cloud)
			SHADER_PARAMETER(float, Wet)
			SHADER_PARAMETER(float, SnowCover)
			SHADER_PARAMETER(float, NightGlow)
			SHADER_PARAMETER(float, Time)
			SHADER_PARAMETER(float, CameraHeight)
			SHADER_PARAMETER(int32, SingleBodies)
			SHADER_PARAMETER(int32, SharedFrom)
			SHADER_PARAMETER(int32, SharedTo)
			SHADER_PARAMETER(int32, PlumeCount)
			SHADER_PARAMETER(int32, FireCount)
			SHADER_PARAMETER(int32, BlastCount)
			SHADER_PARAMETER(int32, SmokeCount)
			SHADER_PARAMETER(int32, ScarCount)
			SHADER_PARAMETER(int32, bNight)
			RENDER_TARGET_BINDING_SLOTS()
		END_SHADER_PARAMETER_STRUCT()

		static bool ShouldCompilePermutation(const FGlobalShaderPermutationParameters& Parameters) { return IsFeatureLevelSupported(Parameters.Platform, ERHIFeatureLevel::SM5); }
		FSimThermalBase() = default;
		FSimThermalBase(const ShaderMetaType::CompiledShaderInitializerType& Initializer) : FGlobalShader(Initializer) {}
	};

	class FSimThermalPS : public FSimThermalBase
	{
	public:
		DECLARE_GLOBAL_SHADER(FSimThermalPS);
		SHADER_USE_PARAMETER_STRUCT(FSimThermalPS, FSimThermalBase);
	};
	class FSimVeilPS : public FSimThermalBase
	{
	public:
		DECLARE_GLOBAL_SHADER(FSimVeilPS);
		SHADER_USE_PARAMETER_STRUCT(FSimVeilPS, FSimThermalBase);
	};
	IMPLEMENT_GLOBAL_SHADER(FSimThermalPS, "/SimSensor/SimThermal.usf", "ThermalPS", SF_Pixel);
	IMPLEMENT_GLOBAL_SHADER(FSimVeilPS, "/SimSensor/SimThermal.usf", "VeilPS", SF_Pixel);

	BEGIN_SHADER_PARAMETER_STRUCT(FSimSensorParameters, )
		SHADER_PARAMETER(float, AirKelvin)
		SHADER_PARAMETER(int32, bNight)
		SHADER_PARAMETER(int32, bBlackHot)
		SHADER_PARAMETER(int32, bWhiteTube)
		SHADER_PARAMETER(int32, bGoggles)
		SHADER_PARAMETER(int32, bReset)
		SHADER_PARAMETER(FIntPoint, DetectorSize)
		SHADER_PARAMETER(FIntPoint, SmallSize)
		SHADER_PARAMETER(FVector2f, Blur)
		SHADER_PARAMETER(FVector4f, InputRect)
		SHADER_PARAMETER(FVector2f, HalfAngle)
		SHADER_PARAMETER(FVector2f, OutputStart)
		SHADER_PARAMETER(FVector2f, OutputSize)
		SHADER_PARAMETER(float, Seconds)
		SHADER_PARAMETER(float, Soft)
		SHADER_PARAMETER(uint32, Frame)
		SHADER_PARAMETER_SAMPLER(SamplerState, Smooth)
		SHADER_PARAMETER_RDG_TEXTURE_SRV(Texture2D, Picture)
		SHADER_PARAMETER_RDG_TEXTURE(Texture2D<float2>, Small)
		SHADER_PARAMETER_RDG_TEXTURE(Texture2D<float>, Detector)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<float>, DetectorOut)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<float2>, SmallOut)
		SHADER_PARAMETER_RDG_BUFFER_UAV(RWStructuredBuffer<uint>, CountsOut)
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<uint>, Counts)
		SHADER_PARAMETER_RDG_BUFFER_UAV(RWStructuredBuffer<float>, CurveOut)
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float>, CurveBefore)
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float>, Curve)
	END_SHADER_PARAMETER_STRUCT()

	BEGIN_SHADER_PARAMETER_STRUCT(FSimShowParameters, )
		SHADER_PARAMETER_STRUCT_INCLUDE(FSimSensorParameters, Sensor)
		RENDER_TARGET_BINDING_SLOTS()
	END_SHADER_PARAMETER_STRUCT()

#define SIM_SENSOR_SHADER(Name, Entry, Kind, Type) \
	class Name : public FGlobalShader \
	{ \
	public: \
		DECLARE_GLOBAL_SHADER(Name); \
		using FParameters = Type; \
		SHADER_USE_PARAMETER_STRUCT(Name, FGlobalShader); \
		static bool ShouldCompilePermutation(const FGlobalShaderPermutationParameters& Parameters) { return IsFeatureLevelSupported(Parameters.Platform, ERHIFeatureLevel::SM5); } \
	}; \
	IMPLEMENT_GLOBAL_SHADER(Name, "/SimSensor/SimSensor.usf", Entry, Kind)

	SIM_SENSOR_SHADER(FSimDetectorCS, "DetectorCS", SF_Compute, FSimSensorParameters);
	SIM_SENSOR_SHADER(FSimSmallCS, "SmallCS", SF_Compute, FSimSensorParameters);
	SIM_SENSOR_SHADER(FSimBlurCS, "BlurCS", SF_Compute, FSimSensorParameters);
	SIM_SENSOR_SHADER(FSimCountCS, "CountCS", SF_Compute, FSimSensorParameters);
	SIM_SENSOR_SHADER(FSimCurveCS, "CurveCS", SF_Compute, FSimSensorParameters);
	SIM_SENSOR_SHADER(FSimShowPS, "ShowPS", SF_Pixel, FSimShowParameters);

	FRDGBufferSRVRef Upload(FRDGBuilder& Graph, const TCHAR* Name, TArray<FVector4f>& Data)
	{
		if (Data.IsEmpty()) Data.Add(FVector4f(0, 0, 0, 0));
		return Graph.CreateSRV(CreateStructuredBuffer(Graph, Name, sizeof(FVector4f), Data.Num(), Data.GetData(), Data.Num() * sizeof(FVector4f)));
	}

	class FSimSensorView final : public FSceneViewExtensionBase
	{
	public:
		FSimSensorView(const FAutoRegister& Register) : FSceneViewExtensionBase(Register) {}

		TSharedPtr<const FSimSensorFrame, ESPMode::ThreadSafe> Next;  // oyun iş parçacığı

		virtual void SetupViewFamily(FSceneViewFamily& Family) override
		{
			if (!Next || !SimSensor::IsThermal(Next->Mode)) return;
			// Isı kamerası yalnızca güneşin doğrudan ışığını ister: gölge payı ondan bulunur. Kalan ışık hesaplanmaz.
			FEngineShowFlags& Show = Family.EngineShowFlags;
			Show.SetFog(false);
			Show.SetVolumetricFog(false);
			Show.SetAtmosphere(false);
			Show.SetSkyLighting(false);
			Show.SetBloom(false);
			Show.SetMotionBlur(false);
			Show.SetDepthOfField(false);
			Show.SetScreenSpaceReflections(false);
			Show.SetLumenGlobalIllumination(false);
			Show.SetLumenReflections(false);
			Show.SetLightShafts(false);
		}

		virtual void SetupView(FSceneViewFamily& Family, FSceneView& View) override
		{
			if (!Next || View.bIsSceneCapture) return;
			FFinalPostProcessSettings& Look = View.FinalPostProcessSettings;
			const double Moment = FPlatformTime::Seconds();
			if (SimSensor::IsThermal(Next->Mode)) HeldAt = Moment;
			else if (Moment - HeldAt < 1.5) Look.AutoExposureSpeedUp = Look.AutoExposureSpeedDown = 40;  // sabit duran pozlama gece birkaç saniye kapkara bırakıyordu
			if (Next->Mode == ESimSensor::Day) return;
			Look.BloomIntensity = 0;
			Look.MotionBlurAmount = 0;
			if (!SimSensor::IsThermal(Next->Mode)) return;
			Look.DynamicGlobalIlluminationMethod = EDynamicGlobalIlluminationMethod::None;
			Look.ReflectionMethod = EReflectionMethod::None;
			// Pozlama sabit durur: kenar yumuşatma eski kareleri pozlama oranıyla çarpar, sıcaklık ise pozlamadan bağımsızdır.
			Look.AutoExposureMinBrightness = Look.AutoExposureMaxBrightness = 12;
			Look.AutoExposureBias = 0;
		}

		virtual void BeginRenderViewFamily(FSceneViewFamily& Family) override
		{
			ENQUEUE_RENDER_COMMAND(SimSensorFrame)([Self = StaticCastSharedRef<FSimSensorView>(AsShared()), Shared = Next](FRHICommandListImmediate&) { Self->Now = Shared; });
		}

		virtual void SubscribeToPostProcessingPass(EPostProcessingPass Pass, const FSceneView& View, FPostProcessingPassDelegateArray& Out, bool bEnabled) override
		{
			if (!Now || Now->Mode == ESimSensor::Day || View.bIsSceneCapture || View.bIsReflectionCapture || View.bIsPlanarReflection) return;
			if (Pass == EPostProcessingPass::BeforeDOF) Out.Add(FPostProcessingPassDelegate::CreateSP(this, &FSimSensorView::DrawHeat));
			else if (Pass == EPostProcessingPass::TranslucencyAfterDOF) Out.Add(FPostProcessingPassDelegate::CreateSP(this, &FSimSensorView::DrawVeil));
			else if (Pass == EPostProcessingPass::ReplacingTonemapper) Out.Add(FPostProcessingPassDelegate::CreateSP(this, &FSimSensorView::DrawSensor));
		}

	private:
		TSharedPtr<const FSimSensorFrame, ESPMode::ThreadSafe> Now;  // çizim iş parçacığı
		TRefCountPtr<FRDGPooledBuffer> Kept;                          // otomatik kazancın önceki eğrisi
		ESimSensor KeptMode = ESimSensor::Day;
		double KeptAt = 0;
		double HeldAt = -100;                                          // ısı kamerasının pozlamayı sabit tuttuğu son an (oyun iş parçacığı)
		FRDGTextureRef Heat = nullptr;                                 // bu karenin ısı görüntüsü, saydam katman onunla karışır
		const FRDGBuilder* HeatOf = nullptr;

		void Fill(FRDGBuilder& Graph, const FSceneView& View, const FPostProcessMaterialInputs& Inputs, FRDGTextureSRVRef Color, FRDGTextureRef Behind, FSimThermalBase::FParameters& Out) const
		{
			const FSimSensorFrame& F = *Now;
			const FVector Shift = View.ViewMatrices.GetPreViewTranslation();
			Out.View = View.ViewUniformBuffer;
			Out.SceneTextures = Inputs.SceneTextures;
			Out.Color = Color;
			Out.ColorSize = FVector2f(1) / FVector2f(Color->Desc.Texture->Desc.Extent);
			Out.Held = Behind ? Behind : FRDGTextureRef(Graph.RegisterExternalTexture(GSystemTextures.BlackDummy));
			Out.HeldSampler = TStaticSamplerState<SF_Bilinear, AM_Clamp, AM_Clamp, AM_Clamp>::GetRHI();
			TArray<FVector4f> Rows, Bodies, Sources, Plumes;
			for (const FSimSurfaceTable::FRow& R : F.Surfaces.Rows)
			{
				Rows.Emplace(R.Shade, R.Sky, R.Emit, R.Bright);
				// Son yarım saatin güneşi yön başına değil, tam karşıdan vuran ışık başına yazılır: yüzeyin eğimi noktada bilinir.
				const float Sun[] = {static_cast<float>(F.ToSun | F.Up), static_cast<float>(F.ToSun | F.North), static_cast<float>(F.ToSun | F.East), -static_cast<float>(F.ToSun | F.North), -static_cast<float>(F.ToSun | F.East)};
				int32 Best = 0;
				for (int32 I = 1; I < 5; ++I)
					if (Sun[I] > Sun[Best]) Best = I;
				Rows.Emplace(R.Fresh[Best] / FMath::Max(Sun[Best], 0.3f), R.Stored[0], R.Stored[1], R.Stored[2]);
				Rows.Emplace(R.Stored[3], R.Stored[4], 0, 0);
			}
			int32 Single = 0;
			while (Single < F.Bodies.Num() && F.Bodies[Single].Stencil <= SimStencil::LastBody) ++Single;
			for (const FSimHeatBody& B : F.Bodies)
			{
				FTransform Moved = B.World;
				Moved.AddToTranslation(Shift);
				const FMatrix44f M(Moved.ToMatrixWithScale().Inverse());
				for (int32 Axis = 0; Axis < 3; ++Axis) Bodies.Emplace(M.M[0][Axis], M.M[1][Axis], M.M[2][Axis], M.M[3][Axis]);
				Bodies.Emplace(B.Travel, static_cast<float>(B.Skin));
				Bodies.Emplace(B.Half, static_cast<float>(Sources.Num() / 2));
				Bodies.Emplace(static_cast<float>(B.Sources.Num()), static_cast<float>(B.Stencil), 0, 0);
				for (const FSimHeatSource& S : B.Sources)
				{
					Sources.Emplace(S.From, FMath::Max(S.Radius, 0.01f));
					Sources.Emplace(S.To, S.Rise);
				}
				for (const FSimHeatPlume& P : B.Plumes)
				{
					if (P.Rise < 8 || Plumes.Num() >= 24 * 3) continue;
					Plumes.Emplace(FVector3f(Moved.TransformPosition(FVector(P.Exit))), P.Radius * 100);
					Plumes.Emplace(FVector3f(Moved.TransformVectorNoScale(FVector(P.Way)).GetSafeNormal()), P.Length * 100);
					Plumes.Emplace(P.Rise, P.Speed, static_cast<float>(Plumes.Num() * 3.7), 0);
				}
			}
			TArray<FVector4f> Fires, Blasts, Smokes, Scars;
			for (const FSimHeatFire& B : F.Fires)
			{
				Fires.Emplace(FVector3f(B.From + Shift), B.FromRadius * 100);
				Fires.Emplace(FVector3f(B.To + Shift), B.ToRadius * 100);
				Fires.Emplace(B.FromRise, B.ToRise, B.FromCover, B.bGlare ? -1 - B.ToCover : B.ToCover);
			}
			if (F.Noise)
				for (const FSimHeatBlast& B : F.Blasts)
				{
					Blasts.Emplace(FVector3f(B.Middle + Shift), 0.f);
					for (const FVector4f& V : {B.Half, B.Spot, B.Top, B.State, B.Low, B.Stem, B.Skirt, B.Throw}) Blasts.Add(V);
					Blasts.Emplace(B.Soot, B.Dust, B.Fire, 0.f);
					Blasts.Emplace(B.SootRise, B.DustRise, 0.f, 0.f);
				}
			if (F.Noise)
				for (const FSimHeatPlumeCloud& B : F.Smokes)
				{
					Smokes.Emplace(FVector3f(B.Middle + Shift), 0.f);
					for (const FVector4f& V : {B.Half, B.Spot, B.K0, B.K1, B.K2, B.K3}) Smokes.Add(V);
					Smokes.Emplace(B.Rise, B.Veil, 0.f, 0.f);
				}
			for (const FSimHeatScar& B : F.Scars)
			{
				Scars.Emplace(FVector3f(B.At + Shift), B.Radius * 100);
				Scars.Emplace(B.Rise, B.Seed, 0.f, 0.f);
			}
			Out.FireCount = Fires.Num() / 3;
			Out.BlastCount = Blasts.Num() / 11;
			Out.SmokeCount = Smokes.Num() / 8;
			Out.ScarCount = Scars.Num() / 2;
			Out.Fires = Upload(Graph, TEXT("SimFires"), Fires);
			Out.Blasts = Upload(Graph, TEXT("SimBlasts"), Blasts);
			Out.Smokes = Upload(Graph, TEXT("SimSmokes"), Smokes);
			Out.Scars = Upload(Graph, TEXT("SimScars"), Scars);
			Out.BlastNoise = Out.BlastCount + Out.SmokeCount ? static_cast<FRHITexture*>(F.Noise.GetReference()) : GBlackVolumeTexture->TextureRHI.GetReference();
			Out.BlastSampler = TStaticSamplerState<SF_Trilinear, AM_Wrap, AM_Wrap, AM_Wrap>::GetRHI();
			const bool bField = F.Field.Map && F.Field.Wide;
			Out.FieldMap = bField ? static_cast<FRHITexture*>(F.Field.Map.GetReference()) : GBlackTexture->TextureRHI.GetReference();
			Out.FieldWide = bField ? static_cast<FRHITexture*>(F.Field.Wide.GetReference()) : GBlackTexture->TextureRHI.GetReference();
			Out.FieldSampler = TStaticSamplerState<SF_Bilinear, AM_Clamp, AM_Clamp, AM_Clamp>::GetRHI();
			Out.FieldMiddle = FVector3f(F.Field.Middle + Shift);
			Out.FieldShape = FVector4f(bField ? F.Field.Half : 0, F.Field.Age, F.Field.Burn, 0);
			Out.FieldHeat = FVector4f(F.Field.Front, F.Field.Ground, F.Field.Cooling, 0);
			Out.PlumeCount = Plumes.Num() / 3;
			Out.SingleBodies = Single;
			Out.SharedFrom = Single;
			Out.SharedTo = F.Bodies.Num();
			Out.Surfaces = Upload(Graph, TEXT("SimSurfaces"), Rows);
			Out.Bodies = Upload(Graph, TEXT("SimBodies"), Bodies);
			Out.Sources = Upload(Graph, TEXT("SimSources"), Sources);
			Out.Plumes = Upload(Graph, TEXT("SimPlumes"), Plumes);
			Out.AirPlace = FVector3f(F.Ground + Shift);
			Out.North = FVector3f(F.North);
			Out.East = FVector3f(F.East);
			Out.Up = FVector3f(F.Up);
			Out.ToSun = FVector3f(F.ToSun);
			Out.AirKelvin = F.Surfaces.Air;
			Out.AirWind = F.Wind;
			Out.SunLux = F.SunLux;
			Out.SunBand = F.Surfaces.SunBand;
			Out.SkyDepth = F.Surfaces.SkyDepth;
			Out.Fade = F.Fade;
			Out.Cloud = F.Cloud;
			Out.Wet = F.Wet;
			Out.SnowCover = F.SnowCover;
			Out.NightGlow = F.NightGlow;
			Out.Time = static_cast<float>(FMath::Fmod(F.Time, 300.0));
			Out.CameraHeight = static_cast<float>(((View.ViewMatrices.GetViewOrigin() - F.Ground) | F.Up) / 100);
			Out.bNight = SimSensor::IsNight(F.Mode);
		}

		template <typename ShaderType>
		FScreenPassTexture Repaint(FRDGBuilder& Graph, const FSceneView& View, const FPostProcessMaterialInputs& Inputs, FScreenPassTextureSlice Input, FRDGTextureRef Behind, FRDGEventName&& Name) const
		{
			RDG_EVENT_SCOPE_STAT(Graph, SimSensor, "SimSensor");
			RDG_GPU_STAT_SCOPE(Graph, SimSensor);
			const FRDGTextureDesc& Before = Input.TextureSRV->Desc.Texture->Desc;
			FRDGTextureRef Texture = Graph.CreateTexture(FRDGTextureDesc::Create2D(Before.Extent, PF_FloatRGBA, FClearValueBinding::Black, TexCreate_ShaderResource | TexCreate_RenderTargetable), TEXT("SimHeat"));
			auto* Parameters = Graph.AllocParameters<FSimThermalBase::FParameters>();
			Fill(Graph, View, Inputs, Input.TextureSRV, Behind, *Parameters);
			Parameters->RenderTargets[0] = FRenderTargetBinding(Texture, ERenderTargetLoadAction::EClear);
			FPixelShaderUtils::AddFullscreenPass(Graph, GetGlobalShaderMap(View.GetFeatureLevel()), MoveTemp(Name), TShaderMapRef<ShaderType>(GetGlobalShaderMap(View.GetFeatureLevel())), Parameters, Input.ViewRect);
			return FScreenPassTexture(Texture, Input.ViewRect);
		}

		FScreenPassTexture DrawHeat(FRDGBuilder& Graph, const FSceneView& View, const FPostProcessMaterialInputs& Inputs)
		{
			const FScreenPassTexture Out = Repaint<FSimThermalPS>(Graph, View, Inputs, Inputs.GetInput(EPostProcessMaterialInput::SceneColor), nullptr, RDG_EVENT_NAME("Isı"));
			Heat = Out.Texture;
			HeatOf = &Graph;
			return Out;
		}
		FScreenPassTexture DrawVeil(FRDGBuilder& Graph, const FSceneView& View, const FPostProcessMaterialInputs& Inputs)
		{
			return Repaint<FSimVeilPS>(Graph, View, Inputs, Inputs.GetInput(EPostProcessMaterialInput::SeparateTranslucency), HeatOf == &Graph ? Heat : nullptr, RDG_EVENT_NAME("Saydam"));
		}

		FScreenPassTexture DrawSensor(FRDGBuilder& Graph, const FSceneView& View, const FPostProcessMaterialInputs& Inputs)
		{
			RDG_EVENT_SCOPE_STAT(Graph, SimSensor, "SimSensor");
			RDG_GPU_STAT_SCOPE(Graph, SimSensor);
			const FSimSensorFrame& F = *Now;
			const FGlobalShaderMap* Shaders = GetGlobalShaderMap(View.GetFeatureLevel());
			const FScreenPassTextureSlice Input = Inputs.GetInput(EPostProcessMaterialInput::SceneColor);
			const FIntPoint Extent = Input.TextureSRV->Desc.Texture->Desc.Extent, Size = Input.ViewRect.Size();

			FScreenPassRenderTarget Output = Inputs.OverrideOutput;
			if (!Output.IsValid())
				Output = FScreenPassRenderTarget(Graph.CreateTexture(FRDGTextureDesc::Create2D(Extent, PF_A2B10G10R10, FClearValueBinding::Black, TexCreate_ShaderResource | TexCreate_RenderTargetable), TEXT("SimSensor")), Input.ViewRect, ERenderTargetLoadAction::EClear);

			// Dedektör 720 satırdır (gece görüş tüpü daha ince); küçük pencerede pencere kadar.
			const int32 Rows = FMath::Min(SimSensor::IsNight(F.Mode) ? 1080 : F.bPod ? 720 : 860, Size.Y);
			const FIntPoint Detector(FMath::Max(8, FMath::RoundToInt32(double(Rows) * Size.X / Size.Y)), Rows), Small(Detector.X / 4, Detector.Y / 4);

			FSimSensorParameters Common;
			Common.AirKelvin = F.Surfaces.Air;
			Common.bNight = SimSensor::IsNight(F.Mode);
			Common.bBlackHot = F.Mode == ESimSensor::BlackHot;
			Common.bWhiteTube = F.Mode == ESimSensor::NightWhite;
			Common.bGoggles = F.bGoggles;
			Common.DetectorSize = Detector;
			Common.SmallSize = Small;
			Common.InputRect = FVector4f(float(Input.ViewRect.Min.X) / Extent.X, float(Input.ViewRect.Min.Y) / Extent.Y, float(Size.X) / Extent.X, float(Size.Y) / Extent.Y);
			const FMatrix& Lens = View.ViewMatrices.GetProjectionMatrix();
			Common.HalfAngle = FVector2f(1 / Lens.M[0][0], 1 / Lens.M[1][1]);
			Common.OutputStart = FVector2f(Output.ViewRect.Min);
			Common.OutputSize = FVector2f(Output.ViewRect.Size());
			Common.Seconds = FMath::Clamp(F.Time - KeptAt, 0.0, 0.5);
			Common.Soft = 0.62f;
			Common.Frame = View.Family->FrameNumber;
			Common.Smooth = TStaticSamplerState<SF_Bilinear, AM_Clamp, AM_Clamp, AM_Clamp>::GetRHI();
			const bool bReset = !Kept || KeptMode != F.Mode || View.bCameraCut || F.Time < KeptAt || F.Time - KeptAt > 1;
			Common.bReset = bReset;

			const auto Texture = [&](FIntPoint Extent2, EPixelFormat Format, const TCHAR* Name) { return Graph.CreateTexture(FRDGTextureDesc::Create2D(Extent2, Format, FClearValueBinding::None, TexCreate_ShaderResource | TexCreate_UAV), Name); };
			const auto Run = [&]<typename ShaderType>(TShaderMapRef<ShaderType> Shader, FRDGEventName&& Name, FIntPoint Points, TFunctionRef<void(FSimSensorParameters&)> Set, int32 Group = 8)
			{
				auto* P = Graph.AllocParameters<FSimSensorParameters>();
				*P = Common;
				Set(*P);
				ClearUnusedGraphResources(Shader, P);
				FComputeShaderUtils::AddPass(Graph, MoveTemp(Name), Shader, P, FComputeShaderUtils::GetGroupCount(Points, Group));
			};

			FRDGTextureRef Cells = Texture(Detector, PF_R32_FLOAT, TEXT("SimDetector")), Low = Texture(Small, PF_G32R32F, TEXT("SimSmall")), Side = Texture(Small, PF_G32R32F, TEXT("SimSmallX")), Soft = Texture(Small, PF_G32R32F, TEXT("SimSmallXY"));
			Run(TShaderMapRef<FSimDetectorCS>(Shaders), RDG_EVENT_NAME("Dedektör"), Detector, [&](FSimSensorParameters& P) { P.Picture = Input.TextureSRV; P.DetectorOut = Graph.CreateUAV(Cells); });
			Run(TShaderMapRef<FSimSmallCS>(Shaders), RDG_EVENT_NAME("Küçült"), Small, [&](FSimSensorParameters& P) { P.Detector = Cells; P.SmallOut = Graph.CreateUAV(Low); });
			if (!Common.bNight)
			{
				Run(TShaderMapRef<FSimBlurCS>(Shaders), RDG_EVENT_NAME("Yatay"), Small, [&](FSimSensorParameters& P) { P.Small = Low; P.SmallOut = Graph.CreateUAV(Side); P.Blur = FVector2f(1, 0); });
				Run(TShaderMapRef<FSimBlurCS>(Shaders), RDG_EVENT_NAME("Dikey"), Small, [&](FSimSensorParameters& P) { P.Small = Side; P.SmallOut = Graph.CreateUAV(Soft); P.Blur = FVector2f(0, 1); });
			}
			else Soft = Low;

			FRDGBufferRef Counts = Graph.CreateBuffer(FRDGBufferDesc::CreateStructuredDesc(sizeof(uint32), Bins), TEXT("SimCounts"));
			FRDGBufferRef Curve = Graph.CreateBuffer(FRDGBufferDesc::CreateStructuredDesc(sizeof(float), Bins), TEXT("SimCurve"));
			FRDGBufferRef Before = nullptr;
			if (Kept) Before = Graph.RegisterExternalBuffer(Kept);
			else
			{
				Before = Graph.CreateBuffer(FRDGBufferDesc::CreateStructuredDesc(sizeof(float), Bins), TEXT("SimCurveFirst"));
				AddClearUAVFloatPass(Graph, Graph.CreateUAV(Before), 0);
			}
			AddClearUAVPass(Graph, Graph.CreateUAV(Counts), 0);
			Run(TShaderMapRef<FSimCountCS>(Shaders), RDG_EVENT_NAME("Say"), Detector / 2, [&](FSimSensorParameters& P) { P.Detector = Cells; P.CountsOut = Graph.CreateUAV(Counts); });
			Run(TShaderMapRef<FSimCurveCS>(Shaders), RDG_EVENT_NAME("Kazanç"), FIntPoint(1, 1), [&](FSimSensorParameters& P) { P.Counts = Graph.CreateSRV(Counts); P.CurveBefore = Graph.CreateSRV(Before); P.CurveOut = Graph.CreateUAV(Curve); }, 1);
			Graph.QueueBufferExtraction(Curve, &Kept);
			KeptMode = F.Mode;
			KeptAt = F.Time;

			auto* P = Graph.AllocParameters<FSimShowParameters>();
			P->Sensor = Common;
			P->Sensor.Detector = Cells;
			P->Sensor.Small = Soft;
			P->Sensor.Curve = Graph.CreateSRV(Curve);
			P->RenderTargets[0] = Output.GetRenderTargetBinding();
			TShaderMapRef<FSimShowPS> Show(Shaders);
			ClearUnusedGraphResources(Show, P);
			FPixelShaderUtils::AddFullscreenPass(Graph, Shaders, RDG_EVENT_NAME("Ekran"), Show, P, Output.ViewRect);
			return MoveTemp(Output);
		}
	};

	TSharedPtr<FSimSensorView, ESPMode::ThreadSafe> Extension;
}

void SimSensor::Submit(FSimSensorFrame&& Frame)
{
	if (Extension) Extension->Next = MakeShared<FSimSensorFrame, ESPMode::ThreadSafe>(MoveTemp(Frame));
}

ESimSensor SimSensor::GetMode()
{
	return static_cast<ESimSensor>(FMath::Clamp(ModeSetting.GetValueOnGameThread(), 0, static_cast<int32>(ESimSensor::Num) - 1));
}

void SimSensor::SetMode(ESimSensor Mode)
{
	ModeSetting->Set(static_cast<int32>(Mode), ECVF_SetByConsole);
}

class FSimSensorModule final : public IModuleInterface
{
	virtual void StartupModule() override
	{
		AddShaderSourceDirectoryMapping(TEXT("/SimSensor"), FPaths::Combine(IPluginManager::Get().FindPlugin(TEXT("SimSensor"))->GetBaseDir(), TEXT("Shaders")));
		FCoreDelegates::OnPostEngineInit.AddLambda([] { Extension = FSceneViewExtensions::NewExtension<FSimSensorView>(); });
		FCoreDelegates::OnEnginePreExit.AddLambda([] { Extension.Reset(); });
	}
};
IMPLEMENT_MODULE(FSimSensorModule, SimSensor)
