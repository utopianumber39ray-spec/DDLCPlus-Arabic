param([switch]$NoPause)

$ErrorActionPreference = 'Stop'
$patchRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$exeName = 'Doki Doki Literature Club Plus.exe'
$relative = 'Doki Doki Literature Club Plus_Data\Managed\ArabicOutlineFix.dll'
$oldHash = 'D3B736100306D67EE689145832563A0179171CF1D0F3B9B52A71746CD270420C'
$newHash = '4DAA99406A53A7F7B20FFAF912EDD82FB02977FFABF4659AEB50B80046B5E2E6'
$source = Join-Path $patchRoot ('files\' + $relative)
$maxSearchDepth = 6

function Pause-IfNeeded {
  if (-not $NoPause) { Read-Host 'Press Enter to exit' | Out-Null }
}

function Find-Game {
  $roots = New-Object System.Collections.Generic.List[string]
  $roots.Add($patchRoot)
  if ($env:USERPROFILE) {
    $roots.Add((Join-Path $env:USERPROFILE 'Desktop'))
    $roots.Add((Join-Path $env:USERPROFILE 'Downloads'))
    $roots.Add((Join-Path $env:USERPROFILE 'Documents'))
  }
  if ($env:OneDrive) {
    $roots.Add((Join-Path $env:OneDrive 'Desktop'))
    $roots.Add((Join-Path $env:OneDrive 'Downloads'))
    $roots.Add((Join-Path $env:OneDrive 'Documents'))
  }
  foreach ($drive in [System.IO.DriveInfo]::GetDrives()) {
    if ($drive.IsReady -and $drive.DriveType -eq [System.IO.DriveType]::Fixed) {
      $roots.Add($drive.RootDirectory.FullName)
    }
  }

  $visitedRoots = @{}
  $stopwatch = [System.Diagnostics.Stopwatch]::StartNew()
  $skip = @{
    'Windows' = $true; 'ProgramData' = $true; 'AppData' = $true
    '$Recycle.Bin' = $true; 'System Volume Information' = $true
    'Recovery' = $true; 'PerfLogs' = $true; 'MSOCache' = $true
  }
  foreach ($start in $roots) {
    if ([string]::IsNullOrWhiteSpace($start)) { continue }
    if (-not (Test-Path -LiteralPath $start -PathType Container)) { continue }
    $fullStart = [System.IO.Path]::GetFullPath($start)
    if ($visitedRoots.ContainsKey($fullStart)) { continue }
    $visitedRoots[$fullStart] = $true
    $queue = New-Object System.Collections.Generic.Queue[object]
    $queue.Enqueue(@{ Path = $fullStart; Depth = 0 })
    while ($queue.Count -gt 0) {
      if ($stopwatch.Elapsed.TotalSeconds -ge 60) { return $null }
      $item = $queue.Dequeue()
      if (Test-Path -LiteralPath (Join-Path $item.Path $exeName) -PathType Leaf) {
        return $item.Path
      }
      if ($item.Depth -ge $maxSearchDepth) { continue }
      foreach ($dir in Get-ChildItem -LiteralPath $item.Path -Directory -ErrorAction SilentlyContinue) {
        if ($skip.ContainsKey($dir.Name)) { continue }
        $queue.Enqueue(@{ Path = $dir.FullName; Depth = ($item.Depth + 1) })
      }
    }
  }
  return $null
}

try {
  Write-Host 'DDLC+ Arabic patch: v1.5.0 -> v1.5.1'
  if (Get-Process -Name 'Doki Doki Literature Club Plus' -ErrorAction SilentlyContinue) {
    throw 'Close the game before installing the patch.'
  }
  if (-not (Test-Path -LiteralPath $source)) { throw 'The patch payload is missing.' }
  $sourceHash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
  if ($sourceHash -ne $newHash) { throw 'The patch payload is damaged.' }

  Write-Host 'Searching user folders and fixed drives for the game...'
  $game = Find-Game
  if (-not $game) {
    $answer = Read-Host 'Game not found automatically. Paste the folder path containing Doki Doki Literature Club Plus.exe'
    if (-not [string]::IsNullOrWhiteSpace($answer)) {
      $candidate = $answer.Trim().Trim('"')
      if (Test-Path -LiteralPath (Join-Path $candidate $exeName) -PathType Leaf) {
        $game = $candidate
      }
    }
  }
  if (-not $game) { throw 'The pasted path does not contain Doki Doki Literature Club Plus.exe.' }
  Write-Host ('Game folder: ' + $game)
  Set-Content -LiteralPath (Join-Path $patchRoot 'install-location.txt') -Value $game -Encoding UTF8
  $destination = Join-Path $game $relative
  if (-not (Test-Path -LiteralPath $destination)) {
    throw 'ArabicOutlineFix.dll is missing. This patch requires Arabic v1.5.0.'
  }
  $currentHash = (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash
  if ($currentHash -ne $oldHash -and $currentHash -ne $newHash) {
    throw 'This is not Arabic v1.5.0. No files were changed.'
  }
  if ($currentHash -eq $newHash) {
    Write-Host 'PATCH_ALREADY_INSTALLED'
    Pause-IfNeeded
    exit 0
  }

  $backupDir = Join-Path $game '_DDLCPlus_Arabic_Backup\v1.5.0-to-v1.5.1'
  $backup = Join-Path $backupDir 'ArabicOutlineFix.dll'
  New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
  if (-not (Test-Path -LiteralPath $backup)) {
    Copy-Item -LiteralPath $destination -Destination $backup
  }
  Copy-Item -LiteralPath $source -Destination $destination -Force
  $installedHash = (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash
  if ($installedHash -ne $newHash) { throw 'Installed-file verification failed.' }
  Write-Host 'PATCH_INSTALLED: one dialogue-advance fix updated.'
  Write-Host ('Backup: ' + $backup)
  Pause-IfNeeded
  exit 0
}
catch {
  Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red
  Pause-IfNeeded
  exit 1
}
