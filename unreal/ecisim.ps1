# Unreal projesinin komutları. Kullanım: .\ecisim.ps1 <derle|aktar|test|sur|resim|demo|konya|zemin|bitki|trafik|bina|cevre|duzenle>
param(
    [ValidateSet('derle', 'aktar', 'test', 'sur', 'resim', 'demo', 'konya', 'zemin', 'bitki', 'trafik', 'bina', 'cevre', 'klip', 'duzenle')][string]$Komut = 'sur',
    [string]$Arac = '',        # sur, resim: başlangıçtaki tür, örneğin taksi
    [string]$Dosya = '',       # resim: çıktı; demo: yazılırsa izletmek yerine bu .mp4 dosyasına kaydeder
    [double]$An = 3,           # resim: simülasyon saniyesi
    [int]$Kamera = 0,          # resim: 0 arkadan, 1 sürücü veya pilot gözü, 2 yandan
    [switch]$Hava,             # sur, resim: uçak havada başlar
    [string]$Donanim = '',     # sur, resim: sim-core\data\fits içindeki paket, örneğin f16_iki_tank
    [switch]$Saha,             # sur, resim, demo: Konya yerine sade deneme sahası; saniyeler içinde açılır, modele bakmak için
    [string]$Senaryo = '',     # konya: oynatılacak senaryo, örneğin ..\scenarios\konya_ornek.json; sur: çevrede sürsün
    [string]$Boyut = '1280x720', # konya, resim: çekimin çözünürlüğü
    [string]$Ek = '',          # konya, sur, resim: oyuna olduğu gibi eklenecek seçenekler, örneğin '-TRMaxFps=0 -TRTraffic=0'
    [string]$Liste = ''        # resim: tek açılışta çekilecek kareler, JSON; alanları Source\EciSim\SimShots.cpp okur
                               # demo: senaryo, JSON; boşsa Data\demo_kaan.json. Alanları Source\EciSim\SimDemo.cpp okur
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$proje = Join-Path $PSScriptRoot 'EciSim.uproject'
$cekirdek = Join-Path $PSScriptRoot '..\sim-core'
$unreal = (Get-ItemProperty 'HKLM:\SOFTWARE\EpicGames\Unreal Engine\5.8').InstalledDirectory
$ikili = Join-Path $unreal 'Engine\Binaries\Win64'
$konsol = Join-Path $ikili 'UnrealEditor-Cmd.exe'
$editor = Join-Path $ikili 'UnrealEditor.exe'

function Assert-Success([string]$Is) { if ($LASTEXITCODE -ne 0) { throw "$Is başarısız oldu ($LASTEXITCODE)" } }

# Konya içeriğini değiştiren betiği Unreal içinde çalıştırır; yalnızca betiğin kendi satırlarını ve hataları yazar.
function Invoke-WorldScript([string]$Betik) {
    & $konsol $proje -run=pythonscript "-script=$(Join-Path $PSScriptRoot "Araclar\$Betik")" -CustomConfig=Konya -unattended -nosplash -stdout -FullStdOutLogOutput -UTF8Output |
        Select-String 'LogPython: (ZEMIN|BITKI|AKTARILDI|Error)|Traceback|RuntimeError|line \d+' | ForEach-Object { $_.Line -replace '^\[.*?\]\[.*?\]', '' }
    Assert-Success $Betik
}

function Find-Blender {
    $blender = Get-ChildItem 'C:\Program Files\Blender Foundation\Blender *\blender.exe' | Sort-Object { [version]($_.Directory.Name -replace '[^\d.]') } | Select-Object -Last 1
    if (-not $blender) { throw 'Blender bulunamadı; malzemeler .blend dosyalarından okunur, demo videosunu da o sıkıştırır (5.3 veya yenisi)' }
    $blender
}

# Cesium dünyasını açan seçenekler. Döşemeler bölgenin proje içindeki kopyasından okunur (sim-host\tools\dunya.py).
# Haritanın kendi oyun kipi vardır; başkası adresle seçilir.
function Get-WorldArgs([string]$Kip) {
    $veri = if ($env:ECISIM_DUNYA) { $env:ECISIM_DUNYA } else { Join-Path $PSScriptRoot '..\sim-host\regions\konya\dunya' }
    $veri = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($veri)
    if (-not (Test-Path (Join-Path $veri 'tr'))) { throw "Dünya verisi yok: $veri (ECISIM_DUNYA ile yeri verilebilir)" }
    "`"$proje`" /Game/Turkiye/Turkiye$(if ($Kip) { "?game=/Script/EciSim.$Kip" }) -game -CustomConfig=Konya `"-TRDataRoot=$veri`" -TRQuality=2 -TRTime=10 -TRPhysics=roads+facades+airports+water $Ek"
}
$secim = "$(if ($Arac) { " -SimArac=$Arac" })$(if ($Hava) { ' -SimHava' })$(if ($Donanim) { " -SimDonanim=$Donanim" })"

switch ($Komut) {
    'derle' {
        Push-Location $cekirdek
        try {
            if (-not (Test-Path build\CMakeCache.txt)) { cmake --preset varsayilan; Assert-Success 'CMake' }
            cmake --build --preset varsayilan -- '-m' '-nr:false' '-v:m' '-nologo'; Assert-Success 'Çekirdek derlemesi'
        } finally { Pop-Location }
        # Cesium hazır derlenmiş gelir, kaynağının bağımlılıkları yoktur: yalnızca derleme sürerken kapatılır.
        # Sınıflarına çalışırken yansımayla erişildiği için derlemede gerekmez.
        $eski = [IO.File]::ReadAllBytes($proje)
        try {
            $metin = [Text.Encoding]::UTF8.GetString($eski)
            $kapali = $metin -replace '("Name": "CesiumForUnreal", "Enabled": )true', '${1}false'
            if ($kapali -eq $metin) { throw 'EciSim.uproject içinde CesiumForUnreal bulunamadı' }
            [IO.File]::WriteAllText($proje, $kapali, [Text.UTF8Encoding]::new($false))
            & (Join-Path $unreal 'Engine\Build\BatchFiles\Build.bat') EciSimEditor Win64 Development "-Project=$proje" -WaitMutex -NoHotReload -MaxParallelActions=8
            Assert-Success 'Unreal derlemesi'
        } finally { [IO.File]::WriteAllBytes($proje, $eski) }
    }
    'aktar' {
        # Blender önce malzeme değerlerini ve ortak dokuları yazar, Unreal sonra modelleri alır.
        $araclar = Join-Path $PSScriptRoot 'Araclar'
        $malzeme = Join-Path $PSScriptRoot 'Saved\Malzeme'
        $depo = Join-Path $PSScriptRoot '..\AssetStore'
        $blender = Find-Blender
        $dosyalar = 'visuals.json', 'visuals_kutuphane.json' | ForEach-Object { Get-Content (Join-Path $PSScriptRoot "Data\$_") -Raw -Encoding UTF8 | ConvertFrom-Json }
        $turler = @($dosyalar | ForEach-Object { $_.types.PSObject.Properties; $_.people.PSObject.Properties })
        $secilen = "$env:ECISIM_TUR".Split(' ', [StringSplitOptions]::RemoveEmptyEntries)  # boşsa hepsi
        $bloklar = @($turler | Where-Object { -not $secilen -or $secilen -contains $_.Name } | ForEach-Object Value | Where-Object source | ForEach-Object { $_.source; $_.extras | Where-Object { $_ } | ForEach-Object source } | ForEach-Object { $_ -replace '(.*)/FBX/SK_(.*)\.fbx$', '$1/$2.blend' -replace '(.*)/S[KM]_(.*)\.fbx$', '$1/$2.blend' } | Sort-Object -Unique | ForEach-Object { Join-Path $(if ($_ -like 'Uretilen/*') { Join-Path $PSScriptRoot 'Saved' } else { $depo }) $_ })
        if ($bloklar -like '*Otobus_01.blend') {  # kütüphanede otobüs yok, betik üretir
            & $blender.FullName -b --factory-startup --python "$araclar\otobus_uret.py" -- (Join-Path $PSScriptRoot 'Saved\Uretilen\Otobus_01') $depo (Join-Path $cekirdek 'data\entities\otobus.json') | Select-String 'URETILDI|Error'
        }
        $zirhli = @($turler | Where-Object { (-not $secilen -or $secilen -contains $_.Name) -and $_.Value.source -like 'Uretilen/*' -and $_.Value.source -notlike 'Uretilen/Govde/*' -and $_.Name -ne 'otobus' } | ForEach-Object Name)
        if ($zirhli) {  # zırhlı ve askerî araçları da betik üretir; değişmeyen atlanır
            $tsk = @($turler | Where-Object { $_.Value.source -like 'Uretilen/TSK_*' } | ForEach-Object Name)  # kütüphanedeki TSK modelleri yalnızca oyunun düzenine çevrilir
            $cevrilen, $cizilen = @($zirhli | Where-Object { $tsk -contains $_ }), @($zirhli | Where-Object { $tsk -notcontains $_ })
            if ($cevrilen) { & $blender.FullName -b --factory-startup --python "$araclar\tsk_uret.py" -- (Join-Path $PSScriptRoot 'Saved\Uretilen') $depo @cevrilen | Select-String 'URETILDI|Error|Traceback' }
            if ($cizilen) { & $blender.FullName -b --factory-startup --python "$araclar\zirhli_uret.py" -- (Join-Path $PSScriptRoot 'Saved\Uretilen') @cizilen | Select-String 'URETILDI|Error|Traceback' }
        }
        $govde = @($bloklar -like '*\Govde\*' -replace '.*[\\/](.*)\.blend$', '$1')
        if ($govde) {  # dışı gerçek ölçülerle çizilen helikopterler ve savaş uçakları; değişmeyen atlanır
            & $blender.FullName -b --factory-startup --python "$araclar\helikopter_uret.py" -- (Join-Path $PSScriptRoot 'Saved\Uretilen') (Join-Path $PSScriptRoot 'Kaynak') @govde | Select-String 'URETILDI|Error|Traceback'
            & $blender.FullName -b --factory-startup --python "$araclar\ucak_uret.py" -- (Join-Path $PSScriptRoot 'Saved\Uretilen') (Join-Path $PSScriptRoot 'Kaynak') @govde | Select-String 'URETILDI|Error|Traceback'
        }
        $kokpit = @($turler | Where-Object { (-not $secilen -or $secilen -contains $_.Name) -and $_.Value.trimmed } | ForEach-Object { $_.Value.trimmed -replace '.*/SK_(.*)\.fbx$', '$1' } | Sort-Object -Unique)
        if ($kokpit) {  # eski paneli sökülüp yeni kokpit takılan uçaklar
            & $blender.FullName -b --factory-startup --python "$araclar\kokpit_uret.py" -- (Join-Path $PSScriptRoot 'Saved\Uretilen') $depo @kokpit | Select-String 'URETILDI|Error|Traceback'
            & $blender.FullName -b --factory-startup --python "$araclar\kokpit_donat.py" -- (Join-Path $PSScriptRoot 'Saved\Uretilen') $depo @kokpit | Select-String 'URETILDI|Error|Traceback'
        }
        $boya = @($bloklar -like '*02_Hava_Araclari*' -replace '.*[\\/](.*)\.blend$', '$1')
        if ($boya) {  # depodaki uçakların boyası yaşlandırılır; değişmeyen atlanır
            $sabit = @('-b', '--factory-startup', '--python', "$araclar\ucak_boya.py", '--', (Join-Path $PSScriptRoot 'Saved\Uretilen'), $depo)
            $isler = 0..2 | ForEach-Object { $sira = $_; $pay = @(for ($i = $sira; $i -lt $boya.Count; $i += 3) { $boya[$i] }); if ($pay) { Start-Job { & $using:blender.FullName @using:sabit @using:pay } } }
            $isler | Receive-Job -Wait -AutoRemoveJob | Select-String 'URETILDI|Error|Traceback|BOYA'
        }
        & $blender.FullName -b --factory-startup --python "$araclar\doku_uret.py" -- $malzeme | Select-String 'DOKU|Error'
        & $blender.FullName -b --factory-startup --python "$araclar\malzeme_oku.py" -- $malzeme @bloklar | Select-String 'MALZEME|Error'
        $betik = Join-Path $araclar 'modelleri_aktar.py'
        & $konsol $proje -run=pythonscript "-script=$betik" -unattended -nosplash -stdout -FullStdOutLogOutput -UTF8Output |
            Select-String 'AKTARILDI|Error:|Traceback|RuntimeError|line \d+' | ForEach-Object { $_.Line -replace '^\[.*?\]\[.*?\]', '' }
        Assert-Success 'Model aktarımı'
    }
    'test' {
        Push-Location $cekirdek
        try { ctest --preset varsayilan -j 8; Assert-Success 'Çekirdek testleri' } finally { Pop-Location }
        & $konsol $proje -nullrhi -unattended -nosplash -nosound -stdout -UTF8Output '-ExecCmds=Automation RunTests EciSim; Quit' '-TestExit=Automation Test Queue Empty' |
            Select-String 'Test Completed|LogAutomationController: Error|0-60' | ForEach-Object { $_.Line -replace '^\[.*?\]\[.*?\]LogAutomationController: ', '' }
        Assert-Success 'Unreal testleri'
    }
    'sur' {
        # Uçuş Konya Havalimanı'nda, sürüş ve yürüyüş şehirde başlar (Data\baslangic.json).
        $dunya = if ($Saha) { "`"$proje`" -game" } else { Get-WorldArgs 'EciSimGameMode' }
        if ($Senaryo) { $dunya += " `"-SimSenaryo=$((Resolve-Path $Senaryo).Path)`"" }
        Start-Process $editor -ArgumentList "$dunya -windowed -ForceRes -ResX=1600 -ResY=900$secim"
    }
    'resim' {
        $en, $boy = $Boyut -split 'x'
        $ortak = '-RenderOffscreen -unattended -nosplash -nosound -windowed -ForceRes -ResX={0} -ResY={1}' -f $en, $boy
        # Sahada zaman kareyle ilerler; Konya'da döşemeler gerçek zamanda yüklendiği için saat de gerçektir.
        $ortak = if ($Saha) { "`"$proje`" -game $ortak -benchmark -fps=60 -ExecCmds=DisableAllScreenMessages $Ek" } else { "$(Get-WorldArgs 'EciSimGameMode') $ortak -TRNoFps" }
        if ($Liste) {
            $Liste = (Resolve-Path $Liste).Path
            $kareler = (Get-Content $Liste -Raw -Encoding UTF8 | ConvertFrom-Json).dosya
            $kareler | Where-Object { Test-Path $_ } | Remove-Item
            $p = Start-Process $editor -ArgumentList "$ortak -SimCekimler=`"$Liste`"" -PassThru -Wait
            $eksik = @($kareler | Where-Object { -not (Test-Path $_) })
            if ($p.ExitCode -ne 0 -or $eksik) { throw "Ekran görüntüleri alınamadı ($($p.ExitCode)): $eksik" }
            Write-Output $kareler
            Select-String -Path (Join-Path $PSScriptRoot 'Saved\Logs\EciSim.log') -Pattern 'ölçüm .*' -Encoding UTF8 | ForEach-Object { $_.Matches[0].Value }
            return
        }
        if (-not $Dosya) { $Dosya = Join-Path $PSScriptRoot 'Saved\resim.png' }
        $Dosya = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Dosya)
        $arg = "$ortak " +
            "-SimResim=`"$Dosya`" -SimResimAn=$($An.ToString([cultureinfo]::InvariantCulture)) -SimKamera=$Kamera$secim"
        $p = Start-Process $editor -ArgumentList $arg -PassThru -Wait
        if ($p.ExitCode -ne 0 -or -not (Test-Path $Dosya)) { throw "Ekran görüntüsü alınamadı ($($p.ExitCode))" }
        Write-Output $Dosya
    }
    'demo' {
        if (-not $Liste) { $Liste = Join-Path $PSScriptRoot 'Data\demo_kaan.json' }
        $dunya = if ($Saha) { "`"$proje`" -game -ExecCmds=DisableAllScreenMessages" } else { "$(Get-WorldArgs 'EciSimGameMode') -TRNoFps" }
        $Liste = (Resolve-Path $Liste).Path
        if (-not $Dosya) {
            Start-Process $editor -ArgumentList "$dunya -windowed -ForceRes -ResX=1600 -ResY=900 -SimDemo=`"$Liste`""
            return
        }
        # Kayıt gerçek zamanı beklemez: her kare tam çizilir, video her makinede akıcı olur. Kareler yaklaşık 2 GB tutar, sonra silinir.
        # ForceRes olmazsa görev çubuğuna sığmayan 1080 satırlık pencere küçülür.
        $Dosya = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Dosya)
        $blender = Find-Blender
        $kareler = Join-Path $PSScriptRoot 'Saved\Demo\kare'
        if (Test-Path $kareler) { Remove-Item "$kareler\*.jpg" } else { New-Item -ItemType Directory $kareler | Out-Null }
        $p = Start-Process $editor -ArgumentList "$dunya -RenderOffscreen -unattended -nosplash -nosound -windowed -ForceRes -ResX=1920 -ResY=1080 -benchmark -fps=60 -SimDemo=`"$Liste`" -SimKayit=`"$kareler`"" -PassThru -Wait
        if ($p.ExitCode -ne 0 -or -not (Test-Path "$kareler\*.jpg")) { throw "Demo kaydedilemedi ($($p.ExitCode))" }
        & $blender.FullName -b --factory-startup --python (Join-Path $PSScriptRoot 'Araclar\video_yap.py') -- $kareler $Dosya 60 | Select-String '^VIDEO|Error|Traceback'
        Assert-Success 'Video'
        Remove-Item "$kareler\*.jpg"
    }
    'konya' {
        # Cesium dünyasında gezinti veya senaryo. -Dosya verilirse gezmek yerine o klasöre görüntü çeker.
        $arg = Get-WorldArgs $(if ($Senaryo) { 'ScenarioMode' })
        $en, $boy = $Boyut -split 'x'
        if ($Senaryo) { $arg += " `"-SimSenaryo=$((Resolve-Path $Senaryo).Path)`"" }
        if (-not $Dosya) { Start-Process $editor -ArgumentList "$arg -windowed -ForceRes -ResX=1600 -ResY=900"; return }
        $Dosya = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Dosya)
        New-Item -ItemType Directory -Force $Dosya | Out-Null
        if ($Senaryo) {
            # Çekilecek anlar -Liste ile verilir; alanları Source\EciSim\ScenarioView.cpp okur.
            $kareler = @(Get-Content (Resolve-Path $Liste) -Raw -Encoding UTF8 | ConvertFrom-Json | ForEach-Object { $_ })
            foreach ($k in $kareler) {
                $k.dosya = Join-Path $Dosya $k.dosya
                if (Test-Path $k.dosya) { Remove-Item $k.dosya }
            }
            $tam = Join-Path $Dosya 'cekimler.json'
            [IO.File]::WriteAllText($tam, (ConvertTo-Json -InputObject $kareler -Depth 4), [Text.UTF8Encoding]::new($false))
            $p = Start-Process $editor -ArgumentList "$arg -RenderOffscreen -unattended -nosplash -nosound -TRNoFps -windowed -ForceRes -ResX=$en -ResY=$boy `"-SimSenaryoCekim=$tam`" `"-abslog=$Dosya\senaryo.log`"" -PassThru
            $null = $p.Handle  # çıkış kodu sonra da okunabilsin
            if (-not $p.WaitForExit(15 * 60000)) { $p.Kill(); throw "Çekim 15 dakikada bitmedi; günlük: $Dosya\senaryo.log" }
            $eksik = @($kareler | Where-Object { -not (Test-Path $_.dosya) })
            if ($p.ExitCode -ne 0 -or $eksik) { throw "Senaryo görüntüleri alınamadı ($($p.ExitCode)); günlük: $Dosya\senaryo.log" }
            $kareler | ForEach-Object dosya
            Select-String -Path "$Dosya\senaryo.log" -Pattern 'ölçüm .*' -Encoding UTF8 | ForEach-Object { $_.Matches[0].Value }
            return
        }
        $rapor = Join-Path $Dosya 'report.json'
        if (Test-Path $rapor) { Remove-Item $rapor }
        $bakis = 'konya_sehir:32.4930:37.8715:120:20:-15;konya_pist:32.5535:37.9610:40:18:-8;konya_tarla:32.65:38.03:60:45:-18'
        $p = Start-Process $editor -ArgumentList "$arg -RenderOffscreen -unattended -nosplash -nosound -windowed -ResX=1280 -ResY=720 `"-TRSmoke=$rapor`" -TRSmokeAt=$bakis `"-abslog=$Dosya\konya.log`"" -PassThru -Wait
        if ($p.ExitCode -ne 0 -or -not (Test-Path $rapor)) { throw "Konya görüntüleri alınamadı ($($p.ExitCode))" }
        Get-ChildItem $Dosya -Filter *.png | ForEach-Object FullName
    }
    'zemin' {
        # Zemin, havalimanı, elektrik teli, yol, sokak lambası ışığı ve hava bölgesi malzemesi. Dünya içeriği yeniden kopyalanırsa bir kez çalıştırılır; oyundaki ilk açılış gölgeleyiciyi derler.
        # Toprak ve ot dokuları taramalardan Blender'da hazırlanır; taramalar ya da betik değişmedikçe yeniden üretilmez.
        $taramalar, $dokular, $betik = (Join-Path $PSScriptRoot 'Kaynak\zemin'), (Join-Path $PSScriptRoot 'Saved\Uretilen\Zemin'), (Join-Path $PSScriptRoot 'Araclar\kir_dokusu.py')
        $son = Get-ChildItem $dokular -Filter 'kir_*.png' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -First 1
        $kaynakTarihi = (@(Get-ChildItem $taramalar -File -Recurse) + (Get-Item $betik) | Sort-Object LastWriteTime | Select-Object -Last 1).LastWriteTime
        if (-not $son -or $son.LastWriteTime -lt $kaynakTarihi) {
            & (Find-Blender).FullName -b --factory-startup --python $betik -- $taramalar $dokular | Select-String 'KIR|URETILDI|Error|Traceback'
        }
        'zemin_malzemesi.py', 'pist_malzemesi.py', 'tel_malzemesi.py', 'yol_malzemesi.py', 'lamba_malzemesi.py', 'karo_dokusu.py', 'hava_malzemesi.py', 'zemin_rengi.py' | ForEach-Object { Invoke-WorldScript $_ }
    }
    'bitki' {
        # Otlar, ekinler ve taşlar Blender'da üretilir; hazır ağaçlar Nanite'a alınır. ECISIM_BITKI: yalnızca bu modeller, örneğin 'misir_a misir_b'.
        $secilen = "$env:ECISIM_BITKI".Split(' ', [StringSplitOptions]::RemoveEmptyEntries)
        & (Find-Blender).FullName -b --factory-startup --python (Join-Path $PSScriptRoot 'Araclar\bitki_uret.py') -- (Join-Path $PSScriptRoot 'Saved\Uretilen\Bitki') @secilen | Select-String 'URETILDI|Error|Traceback'
        Assert-Success 'Bitki üretimi'
        'bitki_aktar.py', 'kaya_aktar.py', 'agac_ayarla.py' | ForEach-Object { Invoke-WorldScript $_ }
    }
    'trafik' {
        # AssetStore araçları ve kişileri trafiğe çevrilir (Data/filo.json, Data/yayalar.json); tablolar değişir, ardından 'derle' gerekir.
        # ECISIM_ARAC / ECISIM_YAYA: yalnızca bu adlar, örneğin 'taksi dolmus'. Olmayan bir ad o bölümü atlar.
        $blender, $depo = (Find-Blender).FullName, (Join-Path $PSScriptRoot '..\AssetStore')
        $uretilen, $kaynak = (Join-Path $PSScriptRoot 'Saved\Uretilen'), (Join-Path $PSScriptRoot 'Plugins\Turkiye\Source\AISim')
        $bolumler = @(
            @{ Betik = 'arac_uret.py'; Liste = 'filo.json'; Dizi = 'araclar'; Secim = $env:ECISIM_ARAC; Arguman = @($depo, $uretilen, "$uretilen\Arac"); Tablo = 'TRTrafficFleet.inl' }
            @{ Betik = 'yaya_uret.py'; Liste = 'yayalar.json'; Dizi = 'kisiler'; Secim = $env:ECISIM_YAYA; Arguman = @($depo, "$uretilen\Yaya"); Tablo = 'TRPeopleFleet.inl' })
        foreach ($b in $bolumler) {
            $liste = Join-Path $PSScriptRoot "Data\$($b.Liste)"
            $adlar = @((Get-Content $liste -Raw -Encoding UTF8 | ConvertFrom-Json).($b.Dizi).ad)
            if ($b.Secim) { $adlar = @($adlar | Where-Object { $b.Secim.Split(' ') -contains $_ }) }
            if (-not $adlar) { continue }
            $sabit = @('-b', '--factory-startup', '--python', (Join-Path $PSScriptRoot "Araclar\$($b.Betik)"), '--', $liste) + $b.Arguman
            $isler = 0..2 | ForEach-Object {
                $sira = $_
                $pay = @(for ($i = $sira; $i -lt $adlar.Count; $i += 3) { $adlar[$i] })
                if ($pay) { Start-Job { & $using:blender @using:sabit @using:pay } }
            }
            $isler | Receive-Job -Wait -AutoRemoveJob | Select-String 'URETILDI|Error|Traceback'
            & $blender @sabit tablo (Join-Path $kaynak $b.Tablo) | Select-String 'URETILDI|Error|Traceback'
            Assert-Success $b.Betik
        }
        # Araçlar yedişer yedişer aktarılır: hepsi tek açılışta belleği doldurur.
        $secim = $env:ECISIM_ARAC
        $araclar = @((Get-Content (Join-Path $PSScriptRoot 'Data\filo.json') -Raw -Encoding UTF8 | ConvertFrom-Json).araclar.ad | Where-Object { -not $secim -or $secim.Split(' ') -contains $_ })
        try {
            for ($i = 0; $i -lt $araclar.Count; $i += 7) {
                $env:ECISIM_ARAC = $araclar[$i..([math]::Min($i + 6, $araclar.Count - 1))] -join ' '
                Invoke-WorldScript 'arac_aktar.py'
            }
        } finally { $env:ECISIM_ARAC = $secim }
        Invoke-WorldScript 'yaya_aktar.py'
        # Kişiler Microsoft Rocketbox modelleridir (MIT): lisans metni modellerin yanında durur.
        Get-ChildItem $depo -Recurse -Depth 2 -Filter 'LISANS_Rocketbox.txt' | Select-Object -First 1 | Copy-Item -Destination (Join-Path $PSScriptRoot 'Content\Trafik\Yaya')
    }
    'klip' {
        # Çizilen uçakların kliplerini yeniler; model ve malzeme yeniden aktarılmaz. Klipler ucak_uret.py --klip ile yazılır.
        Invoke-WorldScript 'klip_aktar.py'
    }
    'cevre' {
        # AssetStore'un çevre parçaları (Data/cevre.json): sokak eşyası, levha, havalimanı donanımı, balya. ECISIM_CEVRE: yalnızca bu parçalar.
        # Levha ve donanımın yerlerini sim-host/tools/cevre.py seçer.
        $secilen = "$env:ECISIM_CEVRE".Split(' ', [StringSplitOptions]::RemoveEmptyEntries)
        & (Find-Blender).FullName -b --factory-startup --python-exit-code 1 --python (Join-Path $PSScriptRoot 'Araclar\cevre_uret.py') -- (Join-Path $PSScriptRoot 'Data\cevre.json') (Join-Path $PSScriptRoot '..\AssetStore') (Join-Path $PSScriptRoot 'Saved\Uretilen\Cevre') @secilen | Select-String 'URETILDI|Error|Traceback'
        Assert-Success 'Çevre parçaları'
        Invoke-WorldScript 'cevre_aktar.py'
    }
    'bina' {
        # AssetStore konutları şehir için tek malzemeli Nanite modellere çevrilir (Data/binalar.json). ECISIM_BINA: yalnızca bu binalar.
        # Şehirdeki yerlerini ardından sim-host/tools/bina_yerlestir.py seçer.
        $blender, $hedef, $liste = (Find-Blender).FullName, (Join-Path $PSScriptRoot 'Saved\Uretilen\Bina'), (Join-Path $PSScriptRoot 'Data\binalar.json')
        $ortak = @('-b', '--factory-startup', '--python', (Join-Path $PSScriptRoot 'Araclar\bina_uret.py'), '--')
        $yer = @((Join-Path $PSScriptRoot '..\AssetStore'), $liste, $hedef)
        $adlar = @((Get-Content $liste -Raw -Encoding UTF8 | ConvertFrom-Json).gruplar.modeller)
        if ($env:ECISIM_BINA) { $adlar = @($adlar | Where-Object { $env:ECISIM_BINA.Split(' ') -contains $_ }) }
        # Doku dizilerinin sırası malzeme.json'dadır: yalnızca birkaç bina seçildiyse diziler gibi o da olduğu gibi kalır.
        if (-not $env:ECISIM_BINA -or -not (Test-Path (Join-Path $hedef 'malzeme.json'))) {
            & $blender @ortak tara @yer | Select-String 'URETILDI|Error|Traceback'
            Assert-Success 'Bina malzemeleri'
        }
        $adimlar = @(if (-not $env:ECISIM_BINA) { 'renk', 'normal', 'orm' | ForEach-Object { , (@('doku') + $yer + $_) } })
        $adimlar += 0..2 | ForEach-Object { $sira = $_; $pay = @(for ($i = $sira; $i -lt $adlar.Count; $i += 3) { $adlar[$i] }); if ($pay) { , (@('uret') + $yer + $pay) } }
        $isler = $adimlar | ForEach-Object { $adim = $_; Start-Job { & $using:blender @using:ortak @using:adim } }
        $isler | Receive-Job -Wait -AutoRemoveJob | Select-String 'URETILDI|Error|Traceback'
        # Hepsi tek seferde 9-12 GB bellek ister: 16'şar model, her grup kendi Unreal'inde. Doku dizileri tam çalışmada ilk grupla yenilenir.
        if (-not $adlar) { Invoke-WorldScript 'bina_aktar.py'; break }      # ECISIM_BINA=malzeme: yalnızca malzeme
        $onceki = $env:ECISIM_BINA
        try {
            for ($i = 0; $i -lt $adlar.Count; $i += 16) {
                $env:ECISIM_BINA_DIZI = if (-not $onceki -and $i -eq 0) { '1' } else { '' }
                $env:ECISIM_BINA = $adlar[$i..([Math]::Min($i + 15, $adlar.Count - 1))] -join ' '
                Invoke-WorldScript 'bina_aktar.py'
            }
        } finally { $env:ECISIM_BINA, $env:ECISIM_BINA_DIZI = $onceki, '' }
    }
    'duzenle' { Start-Process $editor -ArgumentList "`"$proje`"" }
}
