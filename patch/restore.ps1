param(
  [string]$GamePath = '',
  [switch]$NoPause
)

$ErrorActionPreference = 'Stop'
$exeName = 'Doki Doki Literature Club Plus.exe'
$relative = 'Doki Doki Literature Club Plus_Data\Managed\ArabicOutlineFix.dll'
$oldHash = 'D3B736100306D67EE689145832563A0179171CF1D0F3B9B52A71746CD270420C'

function Pause-IfNeeded {
  if (-not $NoPause) { Read-Host 'Press Enter to exit' | Out-Null }
}

try {
  if (Get-Process -Name 'Doki Doki Literature Club Plus' -ErrorAction SilentlyContinue) {
    throw 'Close the game before restoring the backup.'
  }
  $answer = $GamePath
  if ([string]::IsNullOrWhiteSpace($answer)) {
    $answer = Read-Host 'Game folder (or press Enter for the default Steam folder)'
  }
  if ([string]::IsNullOrWhiteSpace($answer)) {
    $answer = 'C:\Program Files (x86)\Steam\steamapps\common\Doki Doki Literature Club Plus'
  }
  $game = $answer.Trim().Trim('"')
  if (-not (Test-Path -LiteralPath (Join-Path $game $exeName))) {
    throw 'The game folder was not found.'
  }
  $backup = Join-Path $game '_DDLCPlus_Arabic_Backup\v1.5.0-to-v1.5.1\ArabicOutlineFix.dll'
  if (-not (Test-Path -LiteralPath $backup)) { throw 'The v1.5.0 backup was not found.' }
  if ((Get-FileHash -LiteralPath $backup -Algorithm SHA256).Hash -ne $oldHash) {
    throw 'The backup hash is not the expected v1.5.0 file.'
  }
  $destination = Join-Path $game $relative
  Copy-Item -LiteralPath $backup -Destination $destination -Force
  if ((Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash -ne $oldHash) {
    throw 'Restored-file verification failed.'
  }
  Write-Host 'V1.5.0_RESTORED'
  Pause-IfNeeded
  exit 0
}
catch {
  Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red
  Pause-IfNeeded
  exit 1
}
