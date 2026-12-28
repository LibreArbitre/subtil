# Installation de Subtil sous Windows 10/11 avec une carte NVIDIA.
# Lancer par installer.cmd (double-clic). Relançable sans risque : chaque étape déjà faite est sautée.
#
# Sans compte Microsoft ni Microsoft Store (ni winget) : chaque outil est téléchargé depuis la page
# officielle de son projet, à une version fixée, et vérifié par son empreinte SHA-256 avant usage.
# Tout est rangé dans C:\subtil\ (un chemin sans accent, car certaines bibliothèques ne savent pas
# lire leurs fichiers dans C:\Users\Prénom-accentué\...) : désinstaller, c'est supprimer ce dossier.
# Rien n'est ajouté au PATH ni aux variables de Windows : Subtil.cmd règle tout à chaque lancement.

param([string]$Base = "C:\subtil")

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"          # la barre de progression ralentit beaucoup Invoke-WebRequest
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12  # GitHub l'exige ; Windows 10 ne l'active pas toujours

$App = Split-Path -Parent $PSScriptRoot          # dossier de l'archive décompressée
$Tools = "$Base\outils"
$Downloads = "$Base\telechargements"            # un fichier posé ici à la main (même nom) évite de le télécharger

# Versions fixées et empreintes publiées par chaque projet (ou calculées sur le fichier officiel).
$Uv = @{ Url = "https://github.com/astral-sh/uv/releases/download/0.13.7/uv-x86_64-pc-windows-msvc.zip"
         Sha256 = "0cdc5b38fe5a8168ed6a25814f5ba43c21d313dd3187314fccb37b7cec46e021" }
$SevenZip = @{ Url = "https://github.com/ip7z/7zip/releases/download/26.06/7zr.exe"
               Sha256 = "e80db2dad715a6c5adabe292d31ed54e11f4e9b99ca349827b50573b175891bc" }
$Ffmpeg = @{ Url = "https://github.com/GyanD/codexffmpeg/releases/download/9.0.2/ffmpeg-9.0.2-essentials_build.zip"
             Sha256 = "60f467265b1e312373dbcd92200c2618a74850f98d3d078e94296bb3fa2047ba" }
$Xxl = @{ Url = "https://github.com/Purfview/whisper-standalone-win/releases/download/Faster-Whisper-XXL/Faster-Whisper-XXL_r245.4_windows.7z"
          Sha256 = "237dee23939cdabfc96ef859fc5e584b842c3a5557e0d2ca744e1f87c14c5844" }
# Bibliothèques Visual C++ (exigées par PyTorch), seulement si Windows ne les a pas déjà : simple
# téléchargement chez Microsoft, sans compte. Version courante, donc pas d'empreinte fixe : on
# vérifie la signature numérique de Microsoft à la place.
$VcRedistUrl = "https://aka.ms/vs/17/release/vc_redist.x64.exe"

function Step($text) { Write-Host ""; Write-Host "== $text" -ForegroundColor Cyan }
function Fail($text) { Write-Host $text -ForegroundColor Red; exit 1 }

function Fetch($item) {
    # Télécharge (ou reprend) un fichier dans $Downloads et vérifie son empreinte.
    $file = Join-Path $Downloads ([IO.Path]::GetFileName($item.Url))
    $ok = (Test-Path $file) -and ((Get-FileHash $file -Algorithm SHA256).Hash -eq $item.Sha256)
    if (-not $ok) {
        Write-Host "Téléchargement de $($item.Url)"
        if (Get-Command curl.exe -ErrorAction SilentlyContinue) {
            & curl.exe -L --fail --retry 3 -C - -o $file $item.Url  # -C - : reprend un téléchargement interrompu
            if ($LASTEXITCODE -ne 0) { Remove-Item $file -ErrorAction SilentlyContinue; Fail "Téléchargement en échec (relancer installer.cmd)." }
        } else {
            Invoke-WebRequest -Uri $item.Url -OutFile $file -UseBasicParsing
        }
        if ((Get-FileHash $file -Algorithm SHA256).Hash -ne $item.Sha256) {
            Remove-Item $file
            Fail "Fichier corrompu ou modifié (empreinte inattendue) : $file supprimé. Relancer installer.cmd."
        }
    }
    return $file
}

function Run($exe, [string[]]$arguments) {
    # Lance un programme et attend sa fin (WinRAR est une appli fenêtrée : & ne l'attendrait pas).
    # Entre guillemets s'il y a une espace ; une barre finale doublée, sinon elle échapperait le guillemet.
    $quoted = $arguments | ForEach-Object { if ($_ -match '\s') { "`"$($_ -replace '\\$', '\\')`"" } else { $_ } }
    $process = Start-Process $exe -ArgumentList $quoted -Wait -PassThru -NoNewWindow
    return $process.ExitCode
}

function Installed($relative, $appPath) {
    # Programme installé : dossiers habituels, puis l'inscription « App Paths » de Windows.
    $dirs = @("$env:ProgramFiles", "${env:ProgramFiles(x86)}")
    $key = "SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\$appPath"
    foreach ($hive in "HKLM:", "HKCU:") {
        $registered = (Get-ItemProperty "$hive\$key" -ErrorAction SilentlyContinue).'(default)'
        if ($registered) { $dirs += Split-Path (Split-Path $registered.Trim('"')) }
    }
    foreach ($d in $dirs) {
        if ($d -and (Test-Path (Join-Path $d $relative))) { return (Join-Path $d $relative) }
    }
    return $null
}

function Extract7z($archive, $destination, $expected) {
    # Les .7z (seul format publié pour Faster-Whisper-XXL) : avec ce que la machine a déjà, et
    # seulement à défaut avec 7zr.exe, la version en ligne de commande de 7-Zip (600 Ko).
    # Un logiciel de décompression installé d'abord : 7-Zip est deux fois plus rapide que tar.
    $candidates = @()
    foreach ($seven in (Installed "7-Zip\7z.exe" "7zFM.exe"), (Installed "PeaZip\res\bin\7z\7z.exe" "peazip.exe")) {
        if ($seven) { $candidates += , @($seven, $seven, @("x", "-y", "-o$destination", $archive)) }
    }
    $winrar = Installed "WinRAR\WinRAR.exe" "WinRAR.exe"
    if ($winrar) { $candidates += , @($winrar, $winrar, @("x", "-ibck", "-y", "-o+", $archive, "$destination\")) }
    $tar = "$env:windir\System32\tar.exe"
    if ((Test-Path $tar) -and ((& $tar --version) -match "liblzma")) {  # Windows 11 ; celui de Windows 10 ne lit pas les .7z
        $candidates += , @("tar de Windows", $tar, @("-x", "-f", $archive, "-C", $destination))
    }
    foreach ($c in $candidates) {
        Write-Host "Décompression avec $($c[0])..."
        if ((Run $c[1] $c[2]) -eq 0 -and (Test-Path $expected)) { return }
        Write-Host "échec, essai suivant" -ForegroundColor Yellow
    }
    $sevenZipExe = "$Tools\7zr.exe"
    if (-not (Test-Path $sevenZipExe)) {
        Write-Host "Aucun logiciel de décompression capable de lire les .7z : téléchargement de 7zr.exe."
        Copy-Item (Fetch $SevenZip) $sevenZipExe
    }
    Write-Host "Décompression avec 7zr.exe..."
    if ((Run $sevenZipExe @("x", "-y", "-o$destination", $archive)) -ne 0 -or -not (Test-Path $expected)) {
        Fail "Décompression de $archive en échec."
    }
}

Step "Carte graphique"
$gpu = $null
if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
    $gpu = nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader 2>$null
    if ($LASTEXITCODE -ne 0) { $gpu = $null }
}
if (-not $gpu) {
    Write-Host "Pas de carte NVIDIA utilisable sur cette machine (nvidia-smi absent ou en échec)." -ForegroundColor Red
    Write-Host "- Elle a une carte NVIDIA : installer le pilote le plus récent (https://www.nvidia.com/drivers,"
    Write-Host "  sans compte), puis relancer installer.cmd."
    Write-Host "- La carte est dans une autre machine du réseau (une machine virtuelle, par exemple) : installer"
    Write-Host "  Subtil sur cette machine-là et y lancer Subtil-reseau.cmd, puis ouvrir dans le navigateur de ce PC"
    Write-Host "  l'adresse qu'il affiche. Rien à installer ici."
    exit 1
}
$gpu

Step "Dossiers dans $Base"
foreach ($d in $Base, "$Base\travail", "$Base\modeles", "$Base\modeles-separation", $Tools, $Downloads) {
    New-Item -ItemType Directory -Force -Path $d | Out-Null
}

Step "Bibliothèques Visual C++"
if ((Test-Path "$env:windir\System32\msvcp140.dll") -and (Test-Path "$env:windir\System32\vcruntime140_1.dll")) {
    Write-Host "déjà présentes"
} else {
    $vc = "$Downloads\vc_redist.x64.exe"
    Invoke-WebRequest -Uri $VcRedistUrl -OutFile $vc -UseBasicParsing
    $sig = Get-AuthenticodeSignature $vc
    if ($sig.Status -ne "Valid" -or $sig.SignerCertificate.Subject -notmatch "O=Microsoft Corporation") {
        Remove-Item $vc; Fail "vc_redist.x64.exe n'est pas signé par Microsoft : abandon."
    }
    Write-Host "Installation (Windows demande l'autorisation)..."
    Start-Process $vc -ArgumentList "/install", "/quiet", "/norestart" -Verb RunAs -Wait
}

Step "uv (gestionnaire Python d'Astral)"
$UvExe = "$Tools\uv\uv.exe"
if (Test-Path $UvExe) { Write-Host "déjà présent" } else {
    Expand-Archive -Path (Fetch $Uv) -DestinationPath "$Tools\uv" -Force
}

Step "FFmpeg"
if (Test-Path "$Tools\ffmpeg\bin\ffmpeg.exe") { Write-Host "déjà présent" } else {
    $tmp = "$Tools\ffmpeg-extraction"
    Expand-Archive -Path (Fetch $Ffmpeg) -DestinationPath $tmp -Force
    Move-Item (Get-ChildItem $tmp -Directory | Select-Object -First 1).FullName "$Tools\ffmpeg"
    Remove-Item $tmp -Recurse
}

Step "Faster-Whisper-XXL (langues hors des 11 de Qwen, détection de langue, locuteurs)"
$XxlExe = "$Tools\Faster-Whisper-XXL\faster-whisper-xxl.exe"
if (Test-Path $XxlExe) { Write-Host "déjà présent" } else {
    Write-Host "1,4 Go depuis le GitHub de Purfview, patience..."
    $archive = Fetch $Xxl
    Extract7z $archive $Tools $XxlExe
    Remove-Item $archive  # 1,4 Go qui ne servent plus
}

# Même réglage que Subtil.cmd : Python, son cache et l'environnement restent dans $Base.
$env:Path = "$Tools\uv;$Tools\ffmpeg\bin;$env:Path"
$env:UV_PROJECT_ENVIRONMENT = "$Base\venv"
$env:UV_PYTHON_INSTALL_DIR = "$Base\python"
$env:UV_PYTHON_PREFERENCE = "only-managed"   # jamais un Python déjà installé ailleurs sur la machine
if (-not $env:UV_CACHE_DIR) { $env:UV_CACHE_DIR = "$Base\cache-uv" }

Step "Environnement Python et dépendances (plusieurs Go, patience)"
Push-Location $App
& $UvExe sync --extra gpu --no-dev
if ($LASTEXITCODE -ne 0) { Pop-Location; Fail "Installation des dépendances Python en échec (relancer installer.cmd)." }
Pop-Location

Step "Configuration"
$config = Join-Path $App "subtil.toml"
if (Test-Path $config) { Write-Host "subtil.toml existe : conservé" } else {
    $slash = $Base -replace "\\", "/"
    $text = (Get-Content (Join-Path $App "config.example.toml") -Raw -Encoding UTF8) `
        -replace "D:/subtil", $slash -replace "//serveur/partage/FILMS", "D:/Films"
    # Sans BOM : Set-Content -Encoding UTF8 de PowerShell 5 en ajoute un, que Python refuse.
    [IO.File]::WriteAllText($config, $text, (New-Object Text.UTF8Encoding $false))
    Write-Host "subtil.toml créé (dossiers dans $slash)"
}
$envFile = Join-Path $App ".env"
if (-not (Test-Path $envFile)) {
    Write-Host "Clé OpenRouter pour la traduction (laisser vide pour l'ajouter plus tard dans l'interface) :"
    # Saisie masquée : la clé ne doit pas apparaître à l'écran (capture, partage, voisin).
    $secure = Read-Host "OPENROUTER_API_KEY" -AsSecureString
    $key = [Net.NetworkCredential]::new("", $secure).Password
    "OPENROUTER_API_KEY=$key" | Set-Content $envFile -Encoding ASCII
}

Step "Vérification"
Push-Location $App
& $UvExe run --no-dev --extra gpu subtil doctor
$doctor = $LASTEXITCODE
Pop-Location
Write-Host ""
if ($doctor -ne 0) { Fail "Le diagnostic signale un problème (lignes en rouge ci-dessus)." }
Write-Host "Installation terminée. Lancer Subtil avec Subtil.cmd (double-clic)." -ForegroundColor Green
