# eLGU Sablayan — One-Command Full Production Render Script (Windows PowerShell)
param(
    [switch]$SkipAudio,
    [switch]$Skip4K
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot "gesture-activation\.venv\Scripts\python.exe"
$Hyperframes = Join-Path $ProjectRoot "motion-graphics\node_modules\.bin\hyperframes.cmd"
$Ffmpeg = Join-Path $ProjectRoot "motion-graphics\node_modules\ffmpeg-static\ffmpeg.exe"
$Ffprobe = Join-Path $ProjectRoot "motion-graphics\node_modules\ffprobe-static\bin\win32\x64\ffprobe.exe"

$env:HYPERFRAMES_FFMPEG_PATH = $Ffmpeg
$env:HYPERFRAMES_FFPROBE_PATH = $Ffprobe

Push-Location $ProjectRoot
try {
    if (-not $SkipAudio) {
        Write-Host "[1/4] Producing & mastering audio assets..." -ForegroundColor Cyan
        & $Python (Join-Path $ProjectRoot "scripts\produce_audio.py")
        if ($LASTEXITCODE -ne 0) { throw "Audio production failed" }
    }

    Write-Host "[2/4] Rendering 1080p 30 FPS fallback master..." -ForegroundColor Cyan
    & $Hyperframes render "." --fps 30 --quality looks --low-memory-mode -o "output/final/eLGU_Sablayan_Digital_Launch_1080p.mp4"

    if ($LASTEXITCODE -ne 0) { throw "1080p render failed" }

    if (-not $Skip4K) {
        Write-Host "[3/4] Rendering 4K UHD (3840x2160) 30 FPS master..." -ForegroundColor Cyan
        & $Hyperframes render "." --resolution 4k --fps 30 --quality looks --low-memory-mode -o "output/final/eLGU_Sablayan_Digital_Launch_Seal_4K.mp4"

        if ($LASTEXITCODE -ne 0) { throw "4K render failed" }

        Write-Host "[4/4] Extracting 4K Final Hold Frame PNG..." -ForegroundColor Cyan
        & $Ffmpeg -y -sseof -0.15 -i "output/final/eLGU_Sablayan_Digital_Launch_Seal_4K.mp4" -frames:v 1 -q:v 1 "output/final/eLGU_Sablayan_Final_Frame_4K.png"
        if ($LASTEXITCODE -ne 0) { throw "Final frame extraction failed" }
    }

    Write-Host "Render pipeline complete! Outputs in output/final/." -ForegroundColor Green
} finally {
    Pop-Location
}
