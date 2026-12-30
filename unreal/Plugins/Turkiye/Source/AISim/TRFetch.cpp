#include "TRFetch.h"

#include "Async/Async.h"
#include "HttpModule.h"
#include "IImageWrapperModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Misc/FileHelper.h"
#include "Modules/ModuleManager.h"

namespace
{
	void Deliver(FTRFetch::FDone Done, bool bOk, int32 W, int32 H, TArray<uint8>&& Raw)
	{
		AsyncTask(ENamedThreads::GameThread, [Done = MoveTemp(Done), bOk, W, H, Raw = MoveTemp(Raw)]() mutable
		{
			Done(bOk, W, H, MoveTemp(Raw));
		});
	}

	/** Is parcaciginda: PNG coz, teslim et. */
	void DecodeAndDeliver(IImageWrapperModule* Mod, TArray<uint8>&& Bytes, ERGBFormat Format, FTRFetch::FDone Done)
	{
		TArray<uint8> Raw;
		int32 W = 0, H = 0;
		bool bOk = false;
		TSharedPtr<IImageWrapper> Png = Mod ? Mod->CreateImageWrapper(EImageFormat::PNG) : nullptr;
		if (Png.IsValid() && Png->SetCompressed(Bytes.GetData(), Bytes.Num()) && Png->GetRaw(Format, 8, Raw))
		{
			W = (int32)Png->GetWidth();
			H = (int32)Png->GetHeight();
			bOk = true;
		}
		Deliver(MoveTemp(Done), bOk, W, H, MoveTemp(Raw));
	}
}

FString FTRFetch::FileUrlToPath(const FString& Url)
{
	FString P = Url.StartsWith(TEXT("file://")) ? Url.RightChop(7) : Url;
	// file:///C:/... -> /C:/... -> C:/...
	if (P.Len() > 3 && P[0] == TEXT('/') && P[2] == TEXT(':')) P.RightChopInline(1);
	return P.Replace(TEXT("%20"), TEXT(" "));
}

void FTRFetch::GetPng(const FString& Url, ERGBFormat Format, FDone Done)
{
	// modul oyun is parcaciginda yuklenir; is parcaciklarinda yalniz kullanilir
	IImageWrapperModule* Mod = &FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
	if (Url.StartsWith(TEXT("file://")))
	{
		const FString Path = FileUrlToPath(Url);
		Async(EAsyncExecution::ThreadPool, [Mod, Path, Format, Done = MoveTemp(Done)]() mutable
		{
			TArray<uint8> Bytes;
			if (!FFileHelper::LoadFileToArray(Bytes, *Path, FILEREAD_Silent))
			{
				Deliver(MoveTemp(Done), false, 0, 0, TArray<uint8>());
				return;
			}
			DecodeAndDeliver(Mod, MoveTemp(Bytes), Format, MoveTemp(Done));
		});
		return;
	}
	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = FHttpModule::Get().CreateRequest();
	Req->SetURL(Url);
	Req->SetVerb(TEXT("GET"));
	Req->OnProcessRequestComplete().BindLambda([Mod, Format, Done](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk) mutable
	{
		if (!bOk || !Resp.IsValid() || Resp->GetResponseCode() != 200)
		{
			Done(false, 0, 0, TArray<uint8>());
			return;
		}
		TArray<uint8> Bytes = Resp->GetContent();
		Async(EAsyncExecution::ThreadPool, [Mod, Bytes = MoveTemp(Bytes), Format, Done = MoveTemp(Done)]() mutable
		{
			DecodeAndDeliver(Mod, MoveTemp(Bytes), Format, MoveTemp(Done));
		});
	});
	Req->ProcessRequest();
}

void FTRFetch::GetBytes(const FString& Url, FBytesDone Done)
{
	if (Url.StartsWith(TEXT("file://")))
	{
		const FString Path = FileUrlToPath(Url);
		Async(EAsyncExecution::ThreadPool, [Path, Done = MoveTemp(Done)]() mutable
		{
			TArray<uint8> Bytes;
			const bool bOk = FFileHelper::LoadFileToArray(Bytes, *Path, FILEREAD_Silent);
			AsyncTask(ENamedThreads::GameThread, [Done = MoveTemp(Done), bOk, Bytes = MoveTemp(Bytes)]() mutable
			{
				Done(bOk, MoveTemp(Bytes));
			});
		});
		return;
	}
	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = FHttpModule::Get().CreateRequest();
	Req->SetURL(Url);
	Req->SetVerb(TEXT("GET"));
	Req->OnProcessRequestComplete().BindLambda([Done](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk) mutable
	{
		if (!bOk || !Resp.IsValid() || Resp->GetResponseCode() != 200)
		{
			Done(false, TArray<uint8>());
			return;
		}
		TArray<uint8> Bytes = Resp->GetContent();
		Done(true, MoveTemp(Bytes));
	});
	Req->ProcessRequest();
}
