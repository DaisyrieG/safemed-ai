# Rebuilds the React production bundle (frontend/dist) and compiles SAFEMED.exe in the repo root.
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$FrontendDir = Join-Path $RepoRoot "frontend"
$SourceFile = Join-Path $PSScriptRoot "SafeMedAI.cs"
$OutExe = Join-Path $RepoRoot "SAFEMED.exe"

Write-Host "[1/2] Building React production bundle..."
Push-Location $FrontendDir
try {
    npm run build
    if ($LASTEXITCODE -ne 0) {
        throw "npm run build failed with exit code $LASTEXITCODE"
    }
}
finally {
    Pop-Location
}

Write-Host "[2/2] Compiling SAFEMED.exe..."
$Csc = Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path $Csc)) {
    throw "C# compiler not found at $Csc"
}

& $Csc /nologo /target:exe /optimize+ /platform:x64 /out:$OutExe $SourceFile
if ($LASTEXITCODE -ne 0) {
    throw "csc.exe failed with exit code $LASTEXITCODE"
}

Write-Host "Done! Executable ready at: $OutExe"
