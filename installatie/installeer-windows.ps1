# Installeert of werkt Prijscheck bij op Windows.
# Gebruik (in PowerShell, één regel):
#   irm https://github.com/easyby-commerce-outlook-com/prijslijst/releases/latest/download/installeer-windows.ps1 | iex
#
# KEUZE: geen eigen .exe. Windows (SmartScreen, Smart App Control, Defender)
# blokkeert programma's zonder digitale handtekening, soms zonder 'Toch uitvoeren'.
# Dit script zet een eigen kopie van Python neer (python.exe is ondertekend door de
# Python Software Foundation; dat wordt hieronder gecontroleerd) en draait Prijscheck
# daarmee. Er wordt dus geen enkel onondertekend programma gestart.
# Alles komt in %LOCALAPPDATA%\Prijscheck (geen beheerdersrechten nodig);
# de gegevens staan apart in %USERPROFILE%\Prijscheck en blijven bij bijwerken staan.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Basis    = "https://github.com/easyby-commerce-outlook-com/prijslijst/releases/latest/download"
$PyVersie = "3.12.8"
$Map      = Join-Path $env:LOCALAPPDATA "Prijscheck"
$Py       = Join-Path $Map "python"
$Code     = Join-Path $Map "programma"
$Tmp      = Join-Path $env:TEMP ("prijscheck-" + [guid]::NewGuid())

function Ondertekend($bestand) {
    $sig = Get-AuthenticodeSignature $bestand
    return ($sig.Status -eq 'Valid' -and $sig.SignerCertificate.Subject -match 'Python Software Foundation')
}

try {
    New-Item -ItemType Directory -Force $Map, $Tmp | Out-Null

    if (-not ((Test-Path "$Py\pythonw.exe") -and (Ondertekend "$Py\python.exe"))) {
        Write-Host "Python klaarzetten (eenmalig, ongeveer 1 minuut)..."
        Invoke-WebRequest "https://www.nuget.org/api/v2/package/python/$PyVersie" -OutFile "$Tmp\python.zip" -UseBasicParsing
        Expand-Archive "$Tmp\python.zip" "$Tmp\python" -Force
        if (-not (Ondertekend "$Tmp\python\tools\python.exe")) { throw "De Python-download is niet echt ondertekend. Installatie gestopt." }
        if (Test-Path $Py) { Remove-Item $Py -Recurse -Force }
        Move-Item "$Tmp\python\tools" $Py
        & "$Py\python.exe" -m ensurepip --default-pip 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Python klaarzetten mislukt." }
    }

    Write-Host "Prijscheck downloaden..."
    if ($env:PRIJSCHECK_BRON) { Copy-Item $env:PRIJSCHECK_BRON "$Tmp\bron.zip" }   # alleen voor de test op GitHub
    else { Invoke-WebRequest "$Basis/Prijscheck-bron.zip" -OutFile "$Tmp\bron.zip" -UseBasicParsing }
    Expand-Archive "$Tmp\bron.zip" "$Tmp\bron" -Force

    # draaiende Prijscheck stoppen, oude programmabestanden vervangen
    Get-Process pythonw, python -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$Py*" } | Stop-Process -Force
    Start-Sleep -Milliseconds 500
    if (Test-Path $Code) { Remove-Item $Code -Recurse -Force }
    Move-Item "$Tmp\bron" $Code
    New-Item -ItemType File -Force "$Code\.geinstalleerd" | Out-Null   # gegevens naar %USERPROFILE%\Prijscheck

    Write-Host "Onderdelen installeren..."
    & "$Py\python.exe" -m pip install --disable-pip-version-check --no-warn-script-location -q -r "$Code\requirements.txt"
    if ($LASTEXITCODE -ne 0) { throw "Onderdelen installeren mislukt. Controleer de internetverbinding en probeer opnieuw." }

    $ws = New-Object -ComObject WScript.Shell
    foreach ($plek in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {
        $s = $ws.CreateShortcut((Join-Path $plek "Prijscheck.lnk"))
        $s.TargetPath = "$Py\pythonw.exe"
        $s.Arguments = "-m prijscheck"
        $s.WorkingDirectory = $Code
        $s.Description = "Prijscheck"
        $s.Save()
    }

    Write-Host ""
    Write-Host "Klaar. Prijscheck staat op je bureaublad." -ForegroundColor Green
    Write-Host "Je gegevens staan in $env:USERPROFILE\Prijscheck."
    if (-not $env:PRIJSCHECK_NIET_STARTEN) {
        Start-Process "$Py\pythonw.exe" -ArgumentList "-m", "prijscheck" -WorkingDirectory $Code
    }
}
catch {
    Write-Host ""
    Write-Host "Er ging iets mis: $_" -ForegroundColor Red
    Write-Host "Maak een schermafbeelding van dit venster en stuur die door."
    if ($env:PRIJSCHECK_NIET_STARTEN) { exit 1 }
}
finally {
    Remove-Item $Tmp -Recurse -Force -ErrorAction SilentlyContinue
}
