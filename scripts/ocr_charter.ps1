# OCR a scanned Citizen Charter PDF into a searchable PDF (free: Tesseract + OCRmyPDF).
# Prerequisites:
#   1) Install Tesseract: https://github.com/UB-Mannheim/tesseract/wiki
#   2) Install Ghostscript: https://ghostscript.com/releases/gsdnld.html
#   3) From project venv:  python -m pip install ocrmypdf
#
# Usage (from project root, venv active):
#   .\scripts\ocr_charter.ps1
#   .\scripts\ocr_charter.ps1 -InputPdf "data\my_scanned_charter.pdf"
#   .\scripts\ocr_charter.ps1 -ForceOcr   # re-OCR every page (ignore weak text layers)

param(
    [string]$InputPdf = "data\charter_scanned.pdf",
    [string]$OutputPdf = "data\charter_searchable.pdf",
    [switch]$ForceOcr,
    [switch]$Deskew,
    [string]$Language = "eng"
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Test-Path $InputPdf)) {
    Write-Host "Input PDF not found: $InputPdf"
    Write-Host "Place your scanned charter PDF there (or pass -InputPdf)."
    exit 1
}

$tesseract = Get-Command tesseract -ErrorAction SilentlyContinue
if (-not $tesseract) {
    Write-Host "Tesseract not found on PATH. Install it and reopen the terminal."
    exit 1
}

$ocrArgs = @(
    "-m", "ocrmypdf",
    "--language", $Language,
    "--optimize", "1"
)

if ($ForceOcr) {
    $ocrArgs += "--force-ocr"
    Write-Host "Mode: --force-ocr (re-OCR all pages)"
} else {
    $ocrArgs += "--skip-text"
    Write-Host "Mode: --skip-text (skip pages that already have text)"
}

if ($Deskew) {
    $ocrArgs += @("--deskew", "--clean")
    Write-Host "Extras: --deskew --clean"
}

$ocrArgs += @($InputPdf, $OutputPdf)

Write-Host "OCR in progress (600 pages can take hours)..."
Write-Host "  in:  $InputPdf"
Write-Host "  out: $OutputPdf"
Write-Host "  lang: $Language"

python @ocrArgs

Write-Host ""
Write-Host "Done. Next steps:"
Write-Host "  1) Copy or rename output over data\charter_data.pdf  OR point the app at $OutputPdf"
Write-Host "  2) Restart uvicorn — index rebuilds automatically when PDF/FAQ fingerprints change"
Write-Host "  3) Optional quality check: python scripts\audit_pdf_text.py"
Write-Host ""
Write-Host "Tip: If many pages are still weak/empty, re-run with -ForceOcr -Deskew"
