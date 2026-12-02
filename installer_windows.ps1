# Viki — installe une IA locale sous Windows, sans droits administrateur et sans toucher au système.
# Tout va dans ton dossier perso (%LOCALAPPDATA%\Viki). Usage (lancé par Viki dans une fenêtre visible) :
#   powershell -ExecutionPolicy Bypass -File installer_windows.ps1 -Quoi images -Dossier "C:\...\comfyui" -Langue fr
# Quoi : images (moteur d'images et de musique ComfyUI) | voix_legere | voix_naturelle | manga_ocr | nettete
param(
    [Parameter(Mandatory = $true)][string]$Quoi,
    [Parameter(Mandatory = $true)][string]$Dossier,
    [string]$Langue = "fr",
    [string]$Piper = "",
    [string]$VoixPiper = ""
)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}

$M = @{
  fr = @{ uv = "J'installe « uv » (gestionnaire de Python, rien d'autre ne change sur ton PC)"; dl = "Téléchargement"; venv = "Environnement Python séparé"; pkg = "Installation des bibliothèques (ça peut être long)"; gpu_n = "Carte NVIDIA détectée"; gpu_o = "Carte NVIDIA plus ancienne détectée"; gpu_d = "Carte AMD / Intel détectée (DirectML)"; gpu_c = "Pas de carte graphique compatible : ça marchera, mais plus lentement (processeur)"; model = "Téléchargement du modèle et premier essai (quelques minutes la 1re fois)"; ok = "C'est fini ! Tu peux fermer cette fenêtre et revenir dans Viki."; err = "Oups, l'installation a échoué :"; retry = "Vérifie ta connexion internet et la place sur ton disque, puis relance depuis Viki." }
  en = @{ uv = "Installing “uv” (Python manager, nothing else changes on your PC)"; dl = "Downloading"; venv = "Separate Python environment"; pkg = "Installing libraries (this can take a while)"; gpu_n = "NVIDIA card detected"; gpu_o = "Older NVIDIA card detected"; gpu_d = "AMD / Intel card detected (DirectML)"; gpu_c = "No compatible graphics card: it will work, but more slowly (processor)"; model = "Downloading the model and first test (a few minutes the first time)"; ok = "All done! You can close this window and go back to Viki."; err = "Oops, the installation failed:"; retry = "Check your internet connection and disk space, then try again from Viki." }
  es = @{ uv = "Instalo «uv» (gestor de Python, nada más cambia en tu PC)"; dl = "Descarga"; venv = "Entorno Python separado"; pkg = "Instalación de las bibliotecas (puede tardar)"; gpu_n = "Tarjeta NVIDIA detectada"; gpu_o = "Tarjeta NVIDIA antigua detectada"; gpu_d = "Tarjeta AMD / Intel detectada (DirectML)"; gpu_c = "Sin tarjeta gráfica compatible: funcionará, pero más despacio (procesador)"; model = "Descarga del modelo y primera prueba (unos minutos la 1.ª vez)"; ok = "¡Listo! Puedes cerrar esta ventana y volver a Viki."; err = "Vaya, la instalación ha fallado:"; retry = "Comprueba tu conexión y el espacio en disco, y vuelve a intentarlo desde Viki." }
  ru = @{ uv = "Устанавливаю «uv» (менеджер Python, больше ничего на ПК не меняется)"; dl = "Загрузка"; venv = "Отдельное окружение Python"; pkg = "Установка библиотек (может занять время)"; gpu_n = "Обнаружена видеокарта NVIDIA"; gpu_o = "Обнаружена старая видеокарта NVIDIA"; gpu_d = "Обнаружена видеокарта AMD / Intel (DirectML)"; gpu_c = "Нет подходящей видеокарты: всё заработает, но медленнее (процессор)"; model = "Загрузка модели и первая проверка (несколько минут в первый раз)"; ok = "Готово! Можно закрыть это окно и вернуться к Viki."; err = "Ой, установка не удалась:"; retry = "Проверь интернет и место на диске, затем попробуй снова из Viki." }
  zh = @{ uv = "正在安装 “uv”（Python 管理器，电脑上其他东西都不会改变）"; dl = "下载"; venv = "独立的 Python 环境"; pkg = "安装依赖库（可能需要一段时间）"; gpu_n = "检测到 NVIDIA 显卡"; gpu_o = "检测到较旧的 NVIDIA 显卡"; gpu_d = "检测到 AMD / Intel 显卡（DirectML）"; gpu_c = "没有兼容的显卡：可以运行，但会慢一些（处理器）"; model = "下载模型并首次测试（第一次需要几分钟）"; ok = "完成了！可以关闭此窗口，回到 Viki。"; err = "哎呀，安装失败了："; retry = "请检查网络连接和磁盘空间，然后在 Viki 里重试。" }
  ja = @{ uv = "「uv」（Python 管理ツール）を入れるよ。PCのほかの部分は何も変わらないよ"; dl = "ダウンロード"; venv = "専用の Python 環境"; pkg = "ライブラリをインストール中（時間がかかることがあるよ）"; gpu_n = "NVIDIA のカードを検出"; gpu_o = "古めの NVIDIA のカードを検出"; gpu_d = "AMD / Intel のカードを検出（DirectML）"; gpu_c = "対応するグラフィックカードなし：動くけど遅めだよ（CPU）"; model = "モデルのダウンロードと最初のテスト（初回は数分）"; ok = "完了！このウィンドウを閉じて Viki に戻ってね。"; err = "あれ、インストールに失敗したよ："; retry = "ネット接続とディスクの空きを確認して、Viki からもう一度試してね。" }
  hi = @{ uv = "«uv» (Python मैनेजर) इंस्टॉल कर रही हूँ, पीसी पर और कुछ नहीं बदलेगा"; dl = "डाउनलोड"; venv = "अलग Python वातावरण"; pkg = "लाइब्रेरी इंस्टॉल हो रही हैं (समय लग सकता है)"; gpu_n = "NVIDIA कार्ड मिला"; gpu_o = "पुराना NVIDIA कार्ड मिला"; gpu_d = "AMD / Intel कार्ड मिला (DirectML)"; gpu_c = "कोई संगत ग्राफ़िक्स कार्ड नहीं: चलेगा, पर धीमा (प्रोसेसर)"; model = "मॉडल डाउनलोड और पहला टेस्ट (पहली बार कुछ मिनट)"; ok = "हो गया! यह विंडो बंद करके Viki पर लौट आओ।"; err = "उफ़, इंस्टॉलेशन विफल रहा:"; retry = "इंटरनेट और डिस्क की जगह जाँचो, फिर Viki से दोबारा कोशिश करो।" }
}
$T = $M[$Langue]; if (-not $T) { $T = $M["en"] }
function Etape($k, $suite = "") { Write-Host ""; Write-Host ("==> " + $T[$k] + $suite) -ForegroundColor Magenta }
function Telecharger($url, $dest) {
    Write-Host ("    " + $T["dl"] + " : " + $url) -ForegroundColor DarkGray
    $tmp = "$dest.part"
    Invoke-WebRequest -Uri $url -OutFile $tmp -UseBasicParsing -Headers @{ "User-Agent" = "viki-bureau" }
    Move-Item -Force $tmp $dest
}
function Lance($exe, [string[]]$arguments) {
    Write-Host ("    > " + (Split-Path $exe -Leaf) + " " + ($arguments -join " ")) -ForegroundColor DarkGray
    & $exe @arguments
    if ($LASTEXITCODE -ne 0) { throw ((Split-Path $exe -Leaf) + " : code $LASTEXITCODE") }
}

$Base = Join-Path $env:LOCALAPPDATA "Viki"
New-Item -ItemType Directory -Force -Path $Base, $Dossier | Out-Null

# --- uv : télécharge un Python 3.11/3.12 rien que pour Viki (aucun Python système requis)
function Get-Uv {
    $cmd = Get-Command uv -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $u = Join-Path $Base "uv\uv.exe"
    if (Test-Path $u) { return $u }
    Etape "uv"
    $zip = Join-Path $env:TEMP "viki-uv.zip"
    Telecharger "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip" $zip
    Expand-Archive -Force $zip (Join-Path $Base "uv")
    Remove-Item -Force $zip
    $trouve = Get-ChildItem -Recurse (Join-Path $Base "uv") -Filter uv.exe | Select-Object -First 1
    if ($trouve -and $trouve.FullName -ne $u) { Copy-Item -Force $trouve.FullName $u }
    return $u
}

# --- carte graphique -> PyTorch adapté
function Get-Carte {
    $noms = @()
    try { $noms = (Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name }) -join " | " } catch {}
    if ($noms -match "NVIDIA") {
        $cap = ""
        try { $cap = (& nvidia-smi --query-gpu=compute_cap --format=csv,noheader 2>$null | Select-Object -First 1).Trim() } catch {}
        if ($cap -and [double]$cap -lt 7.5) { Etape "gpu_o"; return @{ type = "nvidia"; idx = "https://download.pytorch.org/whl/cu126" } }
        Etape "gpu_n"; return @{ type = "nvidia"; idx = "https://download.pytorch.org/whl/cu128" }
    }
    if ($noms -match "AMD|Radeon|Intel\(R\) Arc|Arc\(TM\)") { Etape "gpu_d"; return @{ type = "directml"; idx = "" } }
    Etape "gpu_c"; return @{ type = "cpu"; idx = "https://download.pytorch.org/whl/cpu" }
}

function Venv($uv, $nom, $pyver) {
    Etape "venv" " ($nom)"
    $py = Join-Path $Dossier "$nom\Scripts\python.exe"
    if (Test-Path $py) {
        & $py -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)" 2>$null
        if ($LASTEXITCODE -ne 0) { Remove-Item -Recurse -Force (Join-Path $Dossier $nom) }
    }
    if (-not (Test-Path $py)) { Lance $uv @("venv", "--python", $pyver, (Join-Path $Dossier $nom)) }
    $env:VIRTUAL_ENV = Join-Path $Dossier $nom
    return $py
}

try {
    switch ($Quoi) {
        "images" {
            # ComfyUI : le moteur qui crée les images ET la musique sur ton PC
            $uv = Get-Uv
            if (-not (Test-Path (Join-Path $Dossier "main.py"))) {
                $zip = Join-Path $env:TEMP "viki-comfyui.zip"
                Telecharger "https://github.com/comfyanonymous/ComfyUI/archive/refs/heads/master.zip" $zip
                $tmp = Join-Path $env:TEMP "viki-comfyui-x"
                if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
                Expand-Archive -Force $zip $tmp
                $racine = Get-ChildItem $tmp -Directory | Select-Object -First 1
                Copy-Item -Recurse -Force (Join-Path $racine.FullName "*") $Dossier
                Remove-Item -Recurse -Force $tmp, $zip
            }
            $carte = Get-Carte
            $py = Venv $uv ".venv" "3.12"
            Etape "pkg"
            if ($carte.type -eq "directml") {
                Lance $uv @("pip", "install", "torch-directml")
                Set-Content -Path (Join-Path $Dossier ".viki_directml") -Value "1"
            } else {
                Lance $uv @("pip", "install", "torch", "torchvision", "torchaudio", "--index-url", $carte.idx)
                Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $Dossier ".viki_directml")
            }
            Lance $uv @("pip", "install", "-r", (Join-Path $Dossier "requirements.txt"))
            New-Item -ItemType Directory -Force -Path (Join-Path $Dossier "models\checkpoints") | Out-Null
            Set-Content -Path (Join-Path $Dossier ".viki_ok") -Value "1"
        }
        "voix_legere" {
            $uv = Get-Uv
            $py = Venv $uv ".venv-voix-legere" "3.12"
            Etape "pkg"
            Lance $uv @("pip", "install", "pocket-tts", "scipy", "--extra-index-url", "https://download.pytorch.org/whl/cpu",
                        "--index-strategy", "unsafe-best-match")
            Etape "model"
            Lance $py @("-c", "from pocket_tts import TTSModel; m = TTSModel.load_model(language='french'); s = m.get_state_for_audio_prompt('estelle'); m.generate_audio(s, 'Bonjour !'); print('    OK')")
        }
        "voix_naturelle" {
            $uv = Get-Uv
            $carte = Get-Carte
            $py = Venv $uv ".venv-voix" "3.11"
            Etape "pkg"
            Lance $uv @("pip", "install", "chatterbox-tts", "setuptools<81")
            if ($carte.type -eq "nvidia") {
                Lance $uv @("pip", "install", "--reinstall", "torch==2.6.0", "torchaudio==2.6.0", "--index-url", "https://download.pytorch.org/whl/cu124")
            }
            if ($Piper -and $VoixPiper -and (Test-Path $Piper) -and (Test-Path $VoixPiper)) {
                New-Item -ItemType Directory -Force -Path (Join-Path $Dossier "voices") | Out-Null
                "Bonjour ! Je suis ravie de te retrouver. Aujourd'hui, il fait beau, et j'ai plein de choses à te raconter." |
                    & $Piper -m $VoixPiper -f (Join-Path $Dossier "voices\extrait_defaut.wav")
            }
            Etape "model"
            Lance $py @("-c", "import torch; from chatterbox.mtl_tts import ChatterboxMultilingualTTS; ChatterboxMultilingualTTS.from_pretrained(device='cuda' if torch.cuda.is_available() else 'cpu'); print('    OK')")
        }
        "manga_ocr" {
            $uv = Get-Uv
            $py = Venv $uv ".venv-manga-ocr" "3.12"
            Etape "pkg"
            Lance $uv @("pip", "install", "manga-ocr", "--extra-index-url", "https://download.pytorch.org/whl/cpu",
                        "--index-strategy", "unsafe-best-match")
            Etape "model"
            Lance $py @("-c", "from manga_ocr import MangaOcr; MangaOcr(); print('    OK')")
        }
        "nettete" {
            $dest = Join-Path $Dossier "tools\realesrgan"
            if (-not (Test-Path (Join-Path $dest "realesrgan-ncnn-vulkan.exe"))) {
                New-Item -ItemType Directory -Force -Path $dest | Out-Null
                $zip = Join-Path $env:TEMP "viki-realesrgan.zip"
                Telecharger "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip" $zip
                Expand-Archive -Force $zip $dest
                Remove-Item -Force $zip
                $exe = Get-ChildItem -Recurse $dest -Filter realesrgan-ncnn-vulkan.exe | Select-Object -First 1
                if ($exe -and $exe.DirectoryName -ne $dest) { Copy-Item -Recurse -Force (Join-Path $exe.DirectoryName "*") $dest }
            }
        }
        default { throw "Quoi = $Quoi ?" }
    }
    Write-Host ""
    Write-Host $T["ok"] -ForegroundColor Green
} catch {
    Write-Host ""
    Write-Host ($T["err"] + " " + $_.Exception.Message) -ForegroundColor Red
    Write-Host $T["retry"] -ForegroundColor Yellow
}
Write-Host ""
Read-Host " "
