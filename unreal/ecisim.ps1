# Unreal projesinin komutları. Kullanım: .\ecisim.ps1 <derle|aktar|test|sur|resim|demo|duzenle>
param(
    [ValidateSet('derle', 'aktar', 'test', 'sur', 'resim', 'demo', 'duzenle')][string]$Komut = 'sur',
    [string]$Arac = '',        # sur, resim: başlangıçtaki tür, örneğin taksi
    [string]$Dosya = '',       # resim: çıktı; demo: yazılırsa izletmek yerine bu .mp4 dosyasına kaydeder
    [double]$An = 3,           # resim: simülasyon saniyesi
    [int]$Kamera = 0,          # resim: 0 arkadan, 1 sürücü veya pilot gözü, 2 yandan
    [switch]$Hava,             # sur, resim: uçak havada başlar
    [string]$Donanim = '',     # sur, resim: sim-core\data\fits içindeki paket, örneğin f16_iki_tank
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

function Find-Blender {
    $blender = Get-ChildItem 'C:\Program Files\Blender Foundation\Blender *\blender.exe' | Sort-Object { [version]($_.Directory.Name -replace '[^\d.]') } | Select-Object -Last 1
    if (-not $blender) { throw 'Blender bulunamadı; malzemeler .blend dosyalarından okunur, demo videosunu da o sıkıştırır (5.3 veya yenisi)' }
    $blender
}

switch ($Komut) {
    'derle' {
        Push-Location $cekirdek
        try {
            if (-not (Test-Path build\CMakeCache.txt)) { cmake --preset varsayilan; Assert-Success 'CMake' }
            cmake --build --preset varsayilan -- '-m' '-v:m' '-nologo'; Assert-Success 'Çekirdek derlemesi'
        } finally { Pop-Location }
        & (Join-Path $unreal 'Engine\Build\BatchFiles\Build.bat') EciSimEditor Win64 Development "-Project=$proje" -WaitMutex -NoHotReload
        Assert-Success 'Unreal derlemesi'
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
        $zirhli = @($turler | Where-Object { (-not $secilen -or $secilen -contains $_.Name) -and $_.Value.source -like 'Uretilen/*' -and $_.Name -ne 'otobus' } | ForEach-Object Name)
        if ($zirhli) {  # zırhlı ve askerî araçları da betik üretir; değişmeyen atlanır
            & $blender.FullName -b --factory-startup --python "$araclar\zirhli_uret.py" -- (Join-Path $PSScriptRoot 'Saved\Uretilen') @zirhli | Select-String 'URETILDI|Error|Traceback'
        }
        $kokpit = @($turler | Where-Object { (-not $secilen -or $secilen -contains $_.Name) -and $_.Value.trimmed } | ForEach-Object { $_.Value.trimmed -replace '.*/SK_(.*)\.fbx$', '$1' } | Sort-Object -Unique)
        if ($kokpit) {  # eski paneli sökülüp yeni kokpit takılan uçaklar
            & $blender.FullName -b --factory-startup --python "$araclar\kokpit_uret.py" -- (Join-Path $PSScriptRoot 'Saved\Uretilen') $depo @kokpit | Select-String 'URETILDI|Error|Traceback'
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
        Start-Process $editor -ArgumentList "`"$proje`" -game -windowed -ResX=1600 -ResY=900 $(if ($Arac) { "-SimArac=$Arac" }) $(if ($Hava) { '-SimHava' }) $(if ($Donanim) { "-SimDonanim=$Donanim" })"
    }
    'resim' {
        $ortak = "`"$proje`" -game -RenderOffscreen -unattended -nosplash -nosound -windowed -ResX=1280 -ResY=720 -benchmark -fps=60 -ExecCmds=DisableAllScreenMessages"
        if ($Liste) {
            $Liste = (Resolve-Path $Liste).Path
            $kareler = (Get-Content $Liste -Raw -Encoding UTF8 | ConvertFrom-Json).dosya
            $kareler | Where-Object { Test-Path $_ } | Remove-Item
            $p = Start-Process $editor -ArgumentList "$ortak -SimCekimler=`"$Liste`"" -PassThru -Wait
            $eksik = @($kareler | Where-Object { -not (Test-Path $_) })
            if ($p.ExitCode -ne 0 -or $eksik) { throw "Ekran görüntüleri alınamadı ($($p.ExitCode)): $eksik" }
            Write-Output $kareler
            return
        }
        if (-not $Dosya) { $Dosya = Join-Path $PSScriptRoot 'Saved\resim.png' }
        $Dosya = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Dosya)
        $arg = "$ortak " +
            "-SimResim=`"$Dosya`" -SimResimAn=$($An.ToString([cultureinfo]::InvariantCulture)) -SimKamera=$Kamera $(if ($Arac) { "-SimArac=$Arac" }) $(if ($Hava) { '-SimHava' }) $(if ($Donanim) { "-SimDonanim=$Donanim" })"
        $p = Start-Process $editor -ArgumentList $arg -PassThru -Wait
        if ($p.ExitCode -ne 0 -or -not (Test-Path $Dosya)) { throw "Ekran görüntüsü alınamadı ($($p.ExitCode))" }
        Write-Output $Dosya
    }
    'demo' {
        if (-not $Liste) { $Liste = Join-Path $PSScriptRoot 'Data\demo_kaan.json' }
        $Liste = (Resolve-Path $Liste).Path
        if (-not $Dosya) {
            Start-Process $editor -ArgumentList "`"$proje`" -game -windowed -ResX=1600 -ResY=900 -ExecCmds=DisableAllScreenMessages -SimDemo=`"$Liste`""
            return
        }
        # Kayıt gerçek zamanı beklemez: her kare tam çizilir, video her makinede akıcı olur. Kareler yaklaşık 2 GB tutar, sonra silinir.
        # ForceRes olmazsa görev çubuğuna sığmayan 1080 satırlık pencere küçülür.
        $Dosya = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Dosya)
        $blender = Find-Blender
        $kareler = Join-Path $PSScriptRoot 'Saved\Demo\kare'
        if (Test-Path $kareler) { Remove-Item "$kareler\*.jpg" } else { New-Item -ItemType Directory $kareler | Out-Null }
        $p = Start-Process $editor -ArgumentList "`"$proje`" -game -RenderOffscreen -unattended -nosplash -nosound -windowed -ForceRes -ResX=1920 -ResY=1080 -benchmark -fps=60 -ExecCmds=DisableAllScreenMessages -SimDemo=`"$Liste`" -SimKayit=`"$kareler`"" -PassThru -Wait
        if ($p.ExitCode -ne 0 -or -not (Test-Path "$kareler\*.jpg")) { throw "Demo kaydedilemedi ($($p.ExitCode))" }
        & $blender.FullName -b --factory-startup --python (Join-Path $PSScriptRoot 'Araclar\video_yap.py') -- $kareler $Dosya 60 | Select-String '^VIDEO|Error|Traceback'
        Assert-Success 'Video'
        Remove-Item "$kareler\*.jpg"
    }
    'duzenle' { Start-Process $editor -ArgumentList "`"$proje`"" }
}
