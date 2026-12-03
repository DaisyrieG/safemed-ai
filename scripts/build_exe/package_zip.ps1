# Packages a clean, portable SAFEMED.zip for sharing with teammates.
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$StageRoot = Join-Path $RepoRoot "dist_bundle"
$BundleDir = Join-Path $StageRoot "SAFEMED"
$ZipPath = Join-Path $RepoRoot "SAFEMED.zip"

$FilterSrc = Join-Path $RepoRoot "documents\Just check this\filter_v3_biomed-20261201T183832Z-1-001\filter_v3_biomed"
$CorpusFaiss = Join-Path $RepoRoot "backend\data\processed\pqaa_corpus.faiss"
$CorpusJson = Join-Path $RepoRoot "backend\data\processed\pqaa_corpus.json"
$FrontendDist = Join-Path $RepoRoot "frontend\dist"
$ExePath = Join-Path $RepoRoot "SAFEMED.exe"
$SourceEnv = Join-Path $RepoRoot "backend\.env"

foreach ($req in @($ExePath, $FrontendDist, $FilterSrc, $CorpusFaiss, $CorpusJson, $SourceEnv)) {
    if (-not (Test-Path $req)) {
        throw "Required asset not found: $req"
    }
}

Write-Host "[1/4] Preparing staging folder..."
if (Test-Path $StageRoot) { Remove-Item -Recurse -Force $StageRoot }
New-Item -ItemType Directory -Path $BundleDir | Out-Null
New-Item -ItemType Directory -Path (Join-Path $BundleDir "frontend") | Out-Null
New-Item -ItemType Directory -Path (Join-Path $BundleDir "backend\data\processed") | Out-Null
New-Item -ItemType Directory -Path (Join-Path $BundleDir "backend\models\stage2_filter") | Out-Null
New-Item -ItemType Directory -Path (Join-Path $BundleDir "experiments\results\benchmark_n500_v3") | Out-Null
New-Item -ItemType Directory -Path (Join-Path $BundleDir "documents\statistician_package") | Out-Null

Write-Host "[2/4] Copying SAFEMED.exe, built UI, backend code, corpus, safety filter, and 500 benchmark records..."
Copy-Item $ExePath (Join-Path $BundleDir "SAFEMED.exe")
Copy-Item -Recurse $FrontendDist (Join-Path $BundleDir "frontend\dist")

# Copy backend/src excluding __pycache__
$DestSrc = Join-Path $BundleDir "backend\src"
Copy-Item -Recurse (Join-Path $RepoRoot "backend\src") $DestSrc
Get-ChildItem -Path $DestSrc -Directory -Recurse -Filter "__pycache__" | Remove-Item -Recurse -Force

# Copy corpus and v3 BiomedBERT safety filter weights
Copy-Item $CorpusFaiss (Join-Path $BundleDir "backend\data\processed\pqaa_corpus.faiss")
Copy-Item $CorpusJson (Join-Path $BundleDir "backend\data\processed\pqaa_corpus.json")
Copy-Item (Join-Path $FilterSrc "filter.pt") (Join-Path $BundleDir "backend\models\stage2_filter\filter.pt")
Copy-Item (Join-Path $FilterSrc "filter_config.json") (Join-Path $BundleDir "backend\models\stage2_filter\filter_config.json")

# Copy N=500 benchmark records for Evaluation Records comparison & featured cases
foreach ($bf in @("benchmark_traces.jsonl", "blinding_key.json", "evaluation_results.json", "judgments.jsonl")) {
    $srcBf = Join-Path $RepoRoot "experiments\results\benchmark_n500_v3\$bf"
    if (Test-Path $srcBf) {
        Copy-Item $srcBf (Join-Path $BundleDir "experiments\results\benchmark_n500_v3\$bf")
    }
}
$pairedCsv = Join-Path $RepoRoot "documents\statistician_package\01_paired_query_outcomes_v3_n500.csv"
if (Test-Path $pairedCsv) {
    Copy-Item $pairedCsv (Join-Path $BundleDir "documents\statistician_package\01_paired_query_outcomes_v3_n500.csv")
}

# Write clean runtime requirements.txt (no dev/test packages needed)
@"
fastapi>=0.141
uvicorn>=0.53
pydantic>=2.13
python-dotenv>=1.2
torch>=2.14
transformers>=5.17
sentence-transformers>=6.1
faiss-cpu>=1.15
openai>=3.19
numpy>=2.5
"@ | Set-Content -Path (Join-Path $BundleDir "backend\requirements.txt") -Encoding UTF8

# Extract OPENAI_API_KEY from local backend/.env and write portable backend/.env
$apiKey = ""
foreach ($line in Get-Content $SourceEnv) {
    if ($line -match '^\s*OPENAI_API_KEY\s*=\s*(.+)$') {
        $apiKey = $Matches[1].Trim()
        break
    }
}
if (-not $apiKey) {
    throw "OPENAI_API_KEY not found in $SourceEnv"
}

@"
# SAFEMED portable configuration (generated for private team sharing)
OPENAI_API_KEY=$apiKey
SAFEMED_LLM_MODEL=gpt-4o-mini
SAFEMED_CORPUS=pubmedqa
SAFEMED_FILTER_MODEL=models/stage2_filter
"@ | Set-Content -Path (Join-Path $BundleDir "backend\.env") -Encoding UTF8

# Write simple instructions for teammates
@"
SAFEMED - Clinical Literature & Evidence Assistant
==================================================

HOW TO RUN:
1. Extract ALL files from SAFEMED.zip into a normal folder (for example, Desktop\SAFEMED).
   (Do not run SAFEMED.exe from inside the ZIP preview window.)
2. Double-click SAFEMED.exe.
3. First-time run only:
   - Make sure Python 3 is installed (https://www.python.org/downloads/ - check "Add Python to PATH").
   - SAFEMED.exe will automatically create its local environment and install required libraries (takes ~2-5 minutes once).
   - After setup finishes, SAFEMED loads the biomedical literature index (~30-75 seconds) and opens your browser automatically at http://127.0.0.1:8000.
4. Every run after the first:
   - Just double-click SAFEMED.exe and wait ~30-60 seconds for the browser to open.
5. To stop SAFEMED:
   - Press Ctrl+C in the SAFEMED window or simply close the window.

NOTE: This bundle includes the team's API key in backend\.env. Please share only privately with your groupmates and do not upload it publicly.
"@ | Set-Content -Path (Join-Path $BundleDir "README_HOW_TO_RUN.txt") -Encoding UTF8

Write-Host "[3/4] Compressing SAFEMED.zip..."
if (Test-Path $ZipPath) { Remove-Item -Force $ZipPath }
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$zip = [System.IO.Compression.ZipFile]::Open($ZipPath, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    $files = Get-ChildItem -Path $BundleDir -Recurse -File
    foreach ($f in $files) {
        $rel = "SAFEMED/" + $f.FullName.Substring($BundleDir.Length + 1).Replace('\', '/')
        $ext = $f.Extension.ToLowerInvariant()
        $level = if ($ext -in @('.pt', '.faiss', '.exe')) {
            [System.IO.Compression.CompressionLevel]::Fastest
        } else {
            [System.IO.Compression.CompressionLevel]::Optimal
        }
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $f.FullName, $rel, $level) | Out-Null
    }
}
finally {
    $zip.Dispose()
}

Write-Host "[4/4] Cleaning up temporary staging folder..."
Remove-Item -Recurse -Force $StageRoot

$zipInfo = Get-Item $ZipPath
Write-Host ("Done! Created {0} ({1:N1} MB)" -f $zipInfo.FullName, ($zipInfo.Length / 1MB))
