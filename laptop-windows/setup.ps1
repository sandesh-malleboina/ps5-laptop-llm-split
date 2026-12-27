$ErrorActionPreference = 'Stop';
$key = 'ssh-ed25519 AAAA_PUT_YOUR_PUBLIC_KEY_HERE';
$cableMac = '8C-47-BE-12-BD-33';
$ps5 = '__PS5ADDR__';
$sha = '788d8643464a01eb63640a2fd746f9ed23d106b5a901a35f88dc8cd40e446ac9';
$url = 'https://github.com/PowerShell/Win32-OpenSSH/releases/download/10.4.0.0p1-Preview/OpenSSH-Win64-v10.4.0.0.msi';
function Say($t, $c = 'Cyan') { Write-Host $t -ForegroundColor $c };
function AddKey($path) {
  $have = $false;
  if (Test-Path $path) {
    $raw = Get-Content -Path $path -Raw;
    if ($raw -and $raw.Contains($key)) { $have = $true };
    if ($raw -and -not $raw.EndsWith("`n")) { Add-Content -Path $path -Value '' -Encoding ascii };
  };
  if (-not $have) { Add-Content -Path $path -Value $key -Encoding ascii };
};
function GoodMsi($p) {
  if (-not (Test-Path $p)) { return $false };
  return ((Get-FileHash -Path $p -Algorithm SHA256).Hash -eq $sha);
};
if (-not ((whoami /groups) -match 'S-1-16-12288')) {
  Say 'STOP: this window is not running as administrator.' 'Red';
  Say 'Right-click the Start button, pick "Terminal (Admin)", and type the same line again.' 'Red';
  return;
};
try {
  if (-not (Get-Service -Name sshd -ErrorAction SilentlyContinue)) {
    $w = Join-Path $env:ProgramData 'ps5link';
    New-Item -ItemType Directory -Force -Path $w | Out-Null;
    $msi = Join-Path $w 'OpenSSH.msi';
    $log = Join-Path $w 'install.log';
    Push-Location $w;
    try {
      if (-not (GoodMsi $msi)) {
        Say '[1/5] Downloading the OpenSSH Server installer from Microsoft (GitHub)...';
        try { & curl.exe -sSL --connect-timeout 12 --max-time 180 -o 'OpenSSH.msi' $url } catch { Say ('      ' + $_.Exception.Message) 'Yellow' };
      } else { Say '[1/5] Installer is already here.' };
      if (-not (GoodMsi $msi)) {
        Say '      That did not work, copying it from the PS5 instead.' 'Yellow';
        Say '      When it asks for a password, type: ps5' 'Yellow';
        try { & scp.exe -q -o ConnectTimeout=10 -o StrictHostKeyChecking=accept-new ('ps5@' + $ps5 + ':laptop/win/OpenSSH.msi') 'OpenSSH.msi' } catch { Say ('      ' + $_.Exception.Message) 'Yellow' };
      };
      if (-not (GoodMsi $msi)) {
        Say '      One more way. When it asks for a password, type: ps5' 'Yellow';
        try { & cmd.exe /c ('ssh -o ConnectTimeout=10 -o StrictHostKeyChecking=accept-new ps5@' + $ps5 + ' cat laptop/win/OpenSSH.msi > OpenSSH.msi') } catch { Say ('      ' + $_.Exception.Message) 'Yellow' };
      };
    } finally { Pop-Location };
    if (-not (GoodMsi $msi)) { throw 'Could not get the OpenSSH installer onto this laptop (three ways tried).' };
    Say '[2/5] Installing OpenSSH Server (about a minute)...';
    $p = Start-Process -FilePath 'msiexec.exe' -ArgumentList ('/i "' + $msi + '" /qn /norestart ADDLOCAL=Server /l*v "' + $log + '"') -Wait -PassThru;
    if (($p.ExitCode -ne 0) -and ($p.ExitCode -ne 3010)) { throw ('The installer stopped with code ' + $p.ExitCode + '. Log: ' + $log) };
  } else {
    Say '[1/5] OpenSSH Server is already installed.';
    Say '[2/5] Nothing to install.';
  };
  if (-not (Get-Service -Name sshd -ErrorAction SilentlyContinue)) { throw 'OpenSSH Server is still missing after the install.' };
  Say '[3/5] Starting it, and making it start with Windows...';
  Set-Service -Name sshd -StartupType Automatic;
  Start-Service -Name sshd;
  $sshDir = Join-Path $env:ProgramData 'ssh';
  $n = 0;
  while ((-not (Test-Path (Join-Path $sshDir 'sshd_config'))) -and ($n -lt 20)) { Start-Sleep -Seconds 1; $n = $n + 1 };
  Say '[4/5] Adding the PS5 key (the only thing allowed to log in without a password)...';
  New-Item -ItemType Directory -Force -Path $sshDir | Out-Null;
  $adm = Join-Path $sshDir 'administrators_authorized_keys';
  AddKey $adm;
  & icacls.exe $adm /inheritance:r /grant '*S-1-5-32-544:F' /grant '*S-1-5-18:F' | Out-Null;
  if ($LASTEXITCODE -ne 0) { throw 'Could not set permissions on the key file.' };
  $userDir = Join-Path $env:USERPROFILE '.ssh';
  New-Item -ItemType Directory -Force -Path $userDir | Out-Null;
  AddKey (Join-Path $userDir 'authorized_keys');
  Say '[5/5] Firewall: SSH allowed only through the LAN cable...';
  Get-NetFirewallRule -Name 'ssh-from-ps5' -ErrorAction SilentlyContinue | Remove-NetFirewallRule;
  $fw = @{ Name = 'ssh-from-ps5'; DisplayName = 'SSH from PS5 (LAN cable only)'; Direction = 'Inbound'; Protocol = 'TCP'; LocalPort = '22'; Action = 'Allow'; Profile = 'Any'; RemoteAddress = @('169.254.1.3/16', 'fe80::/10') };
  $nic = Get-NetAdapter -Physical -ErrorAction SilentlyContinue | Where-Object { $_.MacAddress -eq $cableMac } | Select-Object -First 1;
  if ($nic) { $fw.InterfaceAlias = $nic.Name } else { $fw.InterfaceType = 'Wired' };
  try { New-NetFirewallRule @fw | Out-Null } catch {
    Say '      (Windows refused the narrow rule, using a simpler one)' 'Yellow';
    New-NetFirewallRule -Name 'ssh-from-ps5' -DisplayName 'SSH from PS5 (LAN cable only)' -Direction Inbound -Protocol TCP -LocalPort 22 -Action Allow -Profile Any -RemoteAddress '169.254.1.3/16' | Out-Null;
  };
  Get-NetFirewallRule -Name 'OpenSSH-Server-In-TCP' -ErrorAction SilentlyContinue | Disable-NetFirewallRule;
  Get-NetFirewallRule -DisplayName 'OpenSSH SSH Server Preview (sshd)' -ErrorAction SilentlyContinue | Disable-NetFirewallRule;
  if (-not (Get-NetTCPConnection -LocalPort 22 -State Listen -ErrorAction SilentlyContinue)) { throw 'OpenSSH Server is installed but is not listening on port 22.' };
  Say '';
  Say ('DONE. Nothing more to do on this laptop. Claude on the PS5 takes over now.   (user: ' + (whoami) + ')') 'Green';
} catch {
  Say ('FAILED: ' + $_.Exception.Message) 'Red';
  Say 'Go back to the PS5 and tell Claude the red line above.' 'Red';
};
