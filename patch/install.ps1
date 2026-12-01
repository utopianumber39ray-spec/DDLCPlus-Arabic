param(
  [string]$GamePath = '',
  [switch]$NoPause
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$exeName = 'Doki Doki Literature Club Plus.exe'
$relative = 'Doki Doki Literature Club Plus_Data\Managed\ArabicOutlineFix.dll'
$oldHash = 'D3B736100306D67EE689145832563A0179171CF1D0F3B9B52A71746CD270420C'
$newHash = '4DAA99406A53A7F7B20FFAF912EDD82FB02977FFABF4659AEB50B80046B5E2E6'
$source = Join-Path $root ('files\' + $relative)

function Find-Game([string]$path) {
  if ([string]::IsNullOrWhiteSpace($path)) { return $null }
  $candidate = $path.Trim().Trim('"')
  if (Test-Path -LiteralPath (Join-Path $candidate $exeName)) { return $candidate }
  return $null
}

function Pause-IfNeeded {
  if (-not $NoPause) { Read-Host 'Press Enter to exit' | Out-Null }
}

try {
  Write-Host 'DDLC+ Arabic patch: v1.5.0 -> v1.5.1'
  if (Get-Process -Name 'Doki Doki Literature Club Plus' -ErrorAction SilentlyContinue) {
    throw 'Close the game before installing the patch.'
  }
  if (-not (Test-Path -LiteralPath $source)) { throw 'The patch payload is missing.' }
  $sourceHash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
  if ($sourceHash -ne $newHash) { throw 'The patch payload is damaged.' }

  $game = Find-Game $GamePath
  if (-not $game) { $game = Find-Game $root }
  if (-not $game) {
    $candidates = New-Object System.Collections.Generic.List[string]
    $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    if ($steam) {
      $steam = $steam -replace '/', '\'
      $candidates.Add((Join-Path $steam 'steamapps\common\Doki Doki Literature Club Plus'))
      $vdf = Join-Path $steam 'steamapps\libraryfolders.vdf'
      if (Test-Path -LiteralPath $vdf) {
        foreach ($line in Get-Content -LiteralPath $vdf) {
          if ($line -match '"path"\s+"(.+?)"') {
            $library = $matches[1] -replace '\\\\', '\'
            $candidates.Add((Join-Path $library 'steamapps\common\Doki Doki Literature Club Plus'))
          }
        }
      }
    }
    $candidates.Add('C:\Program Files (x86)\Steam\steamapps\common\Doki Doki Literature Club Plus')
    $candidates.Add('C:\Program Files\Steam\steamapps\common\Doki Doki Literature Club Plus')
    foreach ($candidate in $candidates) {
      $game = Find-Game $candidate
      if ($game) { break }
    }
  }
  if (-not $game) {
    $answer = Read-Host 'Folder containing Doki Doki Literature Club Plus.exe'
    $game = Find-Game $answer
  }
  if (-not $game) { throw 'The game folder was not found.' }

  $destination = Join-Path $game $relative
  if (-not (Test-Path -LiteralPath $destination)) {
    throw 'ArabicOutlineFix.dll is missing. This patch requires Arabic v1.5.0.'
  }
  $currentHash = (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash
  if ($currentHash -ne $oldHash -and $currentHash -ne $newHash) {
    throw 'This is not Arabic v1.5.0. No files were changed.'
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
