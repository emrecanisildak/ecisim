# Unreal projesinin komutları. Kullanım: .\ecisim.ps1 <derle|aktar|test|sur|resim|duzenle>
param(
    [ValidateSet('derle', 'aktar', 'test', 'sur', 'resim', 'duzenle')][string]$Komut = 'sur',
    [string]$Arac = '',        # sur, resim: başlangıçtaki tür, örneğin taksi
    [string]$Dosya = '',       # resim: çıktı
    [double]$An = 3,           # resim: simülasyon saniyesi
    [int]$Kamera = 0,          # resim: 0 arkadan, 1 sürücü veya pilot gözü, 2 yandan
    [switch]$Hava,             # sur, resim: uçak havada başlar
    [string]$Donanim = ''      # sur, resim: sim-core\data\fits içindeki paket, örneğin f16_iki_tank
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
        $betik = Join-Path $PSScriptRoot 'Araclar\modelleri_aktar.py'
        & $konsol $proje -run=pythonscript "-script=$betik" -unattended -nosplash -stdout -FullStdOutLogOutput -UTF8Output |
            Select-String 'AKTARILDI|atlandı|Error:' | ForEach-Object { $_.Line -replace '^\[.*?\]\[.*?\]', '' }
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
        if (-not $Dosya) { $Dosya = Join-Path $PSScriptRoot 'Saved\resim.png' }
        $Dosya = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Dosya)
        $arg = "`"$proje`" -game -RenderOffscreen -unattended -nosplash -nosound -windowed -ResX=1280 -ResY=720 -benchmark -fps=60 -SimDeneme " +
            "-SimResim=`"$Dosya`" -SimResimAn=$($An.ToString([cultureinfo]::InvariantCulture)) -SimKamera=$Kamera $(if ($Arac) { "-SimArac=$Arac" }) $(if ($Hava) { '-SimHava' }) $(if ($Donanim) { "-SimDonanim=$Donanim" }) -ExecCmds=DisableAllScreenMessages"
        $p = Start-Process $editor -ArgumentList $arg -PassThru -Wait
        if ($p.ExitCode -ne 0 -or -not (Test-Path $Dosya)) { throw "Ekran görüntüsü alınamadı ($($p.ExitCode))" }
        Write-Output $Dosya
    }
    'duzenle' { Start-Process $editor -ArgumentList "`"$proje`"" }
}
