$ErrorActionPreference = 'Stop'
$RootDir = $PSScriptRoot
$VenvDir = Join-Path $RootDir '.venv'
$VenvPython = Join-Path $VenvDir 'Scripts\python.exe'
$Optimal = $false
$ClientArgs = [System.Collections.Generic.List[string]]::new()

foreach ($Argument in $args) {
    if ($Argument -eq '--optimal') { $Optimal = $true }
    else { $ClientArgs.Add([string]$Argument) }
}

if (-not (Test-Path -LiteralPath $VenvPython)) {
    $PythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if ($PythonCommand) { & $PythonCommand.Source -m venv $VenvDir }
    else {
        $PyCommand = Get-Command py -ErrorAction SilentlyContinue
        if (-not $PyCommand) { throw 'Python 3.11+ is required. Install Python and run this script again.' }
        & $PyCommand.Source -3.11 -m venv $VenvDir
    }
}

if (-not (Test-Path -LiteralPath $VenvPython)) { throw "Could not create virtual environment at $VenvDir" }
$PythonVersion = & $VenvPython -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'
if ([version]$PythonVersion -lt [version]'3.11') { throw 'Python 3.11 or newer is required.' }

Write-Host "Using virtual environment: $VenvDir"
& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $VenvPython -m pip --version

if ($Optimal) { & $VenvPython -m pip install --prefer-binary -e $RootDir }
else { & $VenvPython -m pip install -e $RootDir }
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Push-Location $RootDir
try { & $VenvPython -m localmcp client @ClientArgs; exit $LASTEXITCODE }
finally { Pop-Location }
