param(
    [Parameter(Mandatory = $true)][string]$SourceDir
)
$ErrorActionPreference = 'Stop'
$source = [System.IO.Path]::GetFullPath($SourceDir)
$parent = Split-Path -Parent $source
$grandparent = Split-Path -Parent $parent
$candidates = @(
    $source,
    (Join-Path $source 'Launcher'),
    $parent,
    (Join-Path $parent 'Launcher'),
    $grandparent,
    (Join-Path $grandparent 'Launcher')
) | Select-Object -Unique

$root = $null
foreach ($folder in $candidates) {
    if ((Test-Path -LiteralPath (Join-Path $folder 'Nicholas.py') -PathType Leaf) -and
        (Test-Path -LiteralPath (Join-Path $folder 'Runtime') -PathType Container)) {
        $root = $folder
        break
    }
}
if (-not $root) {
    Write-Host 'Nicholas and Choice Runtime were not found together.' -ForegroundColor Yellow
    Write-Host 'Checked folders:'
    foreach ($folder in $candidates) { Write-Host ('  ' + $folder) }
    $manual = Read-Host 'Enter the FULL path to the folder with Nicholas.py and Runtime (empty to cancel)'
    $manual = $manual.Trim().Trim([char]34)
    if ($manual -and (Test-Path -LiteralPath (Join-Path $manual 'Nicholas.py') -PathType Leaf) -and
        (Test-Path -LiteralPath (Join-Path $manual 'Runtime') -PathType Container)) {
        $root = [System.IO.Path]::GetFullPath($manual)
    } else {
        Write-Host 'ERROR: No matching Nicholas.py and Runtime folder. Existing files were not changed.' -ForegroundColor Red
        exit 1
    }
}
$runtime = Join-Path $root 'Runtime'
$pythonw = Join-Path $runtime 'pythonw.exe'
$python = Join-Path $runtime 'python.exe'
if (-not (Test-Path -LiteralPath $pythonw -PathType Leaf)) {
    Write-Host ('ERROR: ' + $pythonw + ' was not found.') -ForegroundColor Red
    Write-Host 'The existing Runtime has no local GUI Python; it cannot yet be packaged as a portable Python runtime.'
    exit 1
}
$runner = $python
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    $runner = $pythonw
    Write-Host 'Runtime contains pythonw.exe but no python.exe. Using pythonw.exe with a status report.'
}
$builder = Join-Path $source 'portable\build_portable.py'
if (-not (Test-Path -LiteralPath $builder -PathType Leaf)) {
    Write-Host ('ERROR: build_portable.py missing at ' + $builder) -ForegroundColor Red
    exit 1
}
$destination = Join-Path $root 'Nicholas_Portable.zip'
if (Test-Path -LiteralPath $destination) {
    Write-Host ('ERROR: Existing archive: ' + $destination) -ForegroundColor Red
    Write-Host 'Rename or move the existing archive before running again. No files were changed.'
    exit 1
}
Write-Host ('Nicholas folder: ' + $root)
Write-Host ('Python executable: ' + $runner)
Write-Host ('Output: ' + $destination)
$report = [System.IO.Path]::GetTempFileName()
try {
    $arguments = @(
        ('"' + $builder + '"'), '--launcher-root', ('"' + $root + '"'),
        '--out', ('"' + $destination + '"'), '--report-file', ('"' + $report + '"')
    )
    $process = Start-Process -FilePath $runner -ArgumentList $arguments -PassThru -Wait
    if (Test-Path -LiteralPath $report) {
        $message = [System.IO.File]::ReadAllText($report, [System.Text.Encoding]::UTF8)
        if ($message) { Write-Host $message }
    }
    if ($process.ExitCode -ne 0) {
        Write-Host ('ERROR: Portable builder exited with code ' + $process.ExitCode) -ForegroundColor Red
        exit 1
    }
    if (-not (Test-Path -LiteralPath $destination -PathType Leaf)) {
        Write-Host 'ERROR: Builder finished but archive was not created.' -ForegroundColor Red
        exit 1
    }
    Write-Host 'Portable archive created successfully.' -ForegroundColor Green
} finally {
    Remove-Item -LiteralPath $report -Force -ErrorAction SilentlyContinue
}