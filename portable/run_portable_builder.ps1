param(
    [Parameter(Mandatory = $true)][string]$SourceDir
)
$ErrorActionPreference = 'Stop'

try {
    $source = [System.IO.Path]::GetFullPath($SourceDir)
    $builder = Join-Path $source 'portable\build_portable.py'
    if (-not (Test-Path -LiteralPath $builder -PathType Leaf)) {
        throw "The portable builder was not found: $builder"
    }

    # Search only a bounded neighborhood, not entire drives or user profiles.
    $anchors = New-Object 'System.Collections.Generic.List[string]'
    $current = $source
    for ($level = 0; $level -lt 4; $level++) {
        if (-not $current -or $anchors.Contains($current)) { break }
        $anchors.Add($current)
        $parent = Split-Path -Parent $current
        if (-not $parent -or $parent -eq $current) { break }
        $current = $parent
    }

    $visited = @{}
    $queue = New-Object System.Collections.Queue
    foreach ($anchor in $anchors) {
        if (Test-Path -LiteralPath $anchor -PathType Container) {
            $queue.Enqueue(@{ Path = $anchor; Depth = 0 })
        }
    }
    $scripts = New-Object 'System.Collections.Generic.List[string]'
    $runtimes = New-Object 'System.Collections.Generic.List[string]'
    $skip = @('.git', '.venv', 'venv', '__pycache__', 'node_modules', 'Data', 'site-packages', '.idea', '.vs')
    $checked = 0
    while ($queue.Count -gt 0 -and $checked -lt 1200) {
        $item = $queue.Dequeue()
        $folder = $item.Path
        if ($visited.ContainsKey($folder)) { continue }
        $visited[$folder] = $true
        $checked++

        $scriptFile = Join-Path $folder 'Nicholas.py'
        if ((Test-Path -LiteralPath $scriptFile -PathType Leaf) -and -not $scripts.Contains($scriptFile)) {
            $scripts.Add($scriptFile)
        }
        $guiPython = Join-Path $folder 'pythonw.exe'
        if ((Split-Path -Leaf $folder) -ieq 'Runtime' -and
            (Test-Path -LiteralPath $guiPython -PathType Leaf) -and
            -not $runtimes.Contains($folder)) {
            $runtimes.Add($folder)
        }
        if ($item.Depth -ge 4 -or (Split-Path -Leaf $folder) -ieq 'Runtime') { continue }
        foreach ($sub in @(Get-ChildItem -LiteralPath $folder -Directory -ErrorAction SilentlyContinue)) {
            if ($skip -contains $sub.Name) { continue }
            $queue.Enqueue(@{ Path = $sub.FullName; Depth = $item.Depth + 1 })
        }
    }

    $nicholas = $null
    $runtime = $null
    foreach ($found in $runtimes) {
        $installed = Join-Path (Split-Path -Parent $found) 'Nicholas.py'
        if (Test-Path -LiteralPath $installed -PathType Leaf) {
            $runtime = $found
            $nicholas = $installed
            break
        }
    }
    if (-not $runtime -and $runtimes.Count -gt 0) { $runtime = $runtimes[0] }
    if (-not $nicholas) {
        $downloadSource = Join-Path $source 'Nicholas.py'
        if (Test-Path -LiteralPath $downloadSource -PathType Leaf) {
            $nicholas = $downloadSource
        } elseif ($scripts.Count -gt 0) {
            $nicholas = $scripts[0]
        }
    }

    if (-not $runtime) {
        Write-Host 'Runtime with pythonw.exe was not found near the downloaded files.' -ForegroundColor Yellow
        Write-Host ('Checked ' + $checked + ' nearby folders. The downloaded Nicholas repository does NOT include a Python Runtime.')
        $manual = Read-Host 'Enter the path to your EXISTING Runtime folder (or its parent), empty to cancel'
        $manual = $manual.Trim().Trim([char]34)
        if ($manual) {
            $manual = [System.IO.Path]::GetFullPath($manual)
            if ((Split-Path -Leaf $manual) -ieq 'Runtime') {
                $runtime = $manual
            } else {
                $runtime = Join-Path $manual 'Runtime'
            }
        }
    }
    if (-not $runtime -or -not (Test-Path -LiteralPath (Join-Path $runtime 'pythonw.exe') -PathType Leaf)) {
        Write-Host 'Cannot package Nicholas: no complete Windows Runtime has been located.' -ForegroundColor Red
        Write-Host 'To locate it on your PC, search for pythonw.exe in the Runtime folder of your working Choice installation.'
        exit 1
    }

    if (-not $nicholas) {
        Write-Host 'Nicholas.py was not found near the downloaded repository.' -ForegroundColor Yellow
        $manual = Read-Host 'Enter the full path to Nicholas.py (or the folder containing it), empty to cancel'
        $manual = $manual.Trim().Trim([char]34)
        if ($manual) {
            $manual = [System.IO.Path]::GetFullPath($manual)
            $nicholas = if ((Split-Path -Leaf $manual) -ieq 'Nicholas.py') { $manual } else { Join-Path $manual 'Nicholas.py' }
        }
    }
    if (-not $nicholas -or -not (Test-Path -LiteralPath $nicholas -PathType Leaf)) {
        Write-Host 'Cannot package Nicholas: Nicholas.py not found.' -ForegroundColor Red
        exit 1
    }

    $python = Join-Path $runtime 'python.exe'
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        $python = Join-Path $runtime 'pythonw.exe'
    }
    $root = Split-Path -Parent $runtime
    $destination = Join-Path $root 'Nicholas_Portable.zip'
    if (Test-Path -LiteralPath $destination) {
        Write-Host ('Archive already exists, will not overwrite: ' + $destination) -ForegroundColor Red
        exit 1
    }

    Write-Host ('Nicholas.py: ' + $nicholas) -ForegroundColor Cyan
    Write-Host ('Runtime: ' + $runtime) -ForegroundColor Cyan
    Write-Host ('Python: ' + $python)
    Write-Host ('Archive: ' + $destination)
    $report = [System.IO.Path]::GetTempFileName()
    try {
        $arguments = @(
            ('"' + $builder + '"'), '--launcher-root', ('"' + $root + '"'),
            '--nicholas', ('"' + $nicholas + '"'),
            '--out', ('"' + $destination + '"'), '--report-file', ('"' + $report + '"')
        )
        $process = Start-Process -FilePath $python -ArgumentList $arguments -PassThru -Wait
        if (Test-Path -LiteralPath $report) {
            $message = [System.IO.File]::ReadAllText($report, [System.Text.Encoding]::UTF8)
            if ($message) { Write-Host $message }
        }
        if ($process.ExitCode -ne 0) {
            Write-Host ('ERROR: Portable builder exited with code ' + $process.ExitCode) -ForegroundColor Red
            exit 1
        }
        if (-not (Test-Path -LiteralPath $destination -PathType Leaf)) {
            Write-Host 'ERROR: Builder exited successfully but archive is absent.' -ForegroundColor Red
            exit 1
        }
        Write-Host 'Nicholas portable archive created successfully.' -ForegroundColor Green
    } finally {
        Remove-Item -LiteralPath $report -Force -ErrorAction SilentlyContinue
    }
} catch {
    Write-Host ('Portable builder ERROR: ' + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
