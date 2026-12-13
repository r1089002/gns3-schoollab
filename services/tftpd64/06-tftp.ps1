#Requires -Version 5.1
#Requires -RunAsAdministrator
# Alleen op TFTPD64-BRU, na installatie. Voer deze stap eenmalig VOOR Syslog uit.
$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'TFTPD64-BRU' -or (Get-CimInstance Win32_OperatingSystem).ProductType -ne 3) {
    throw 'Voer dit alleen in TFTPD64-BRU uit.'
}
$Exe = 'C:\Tools\Tftpd64\tftpd64_svc.exe'
$IniPad = 'C:\Tools\Tftpd64\tftpd32.ini'
if (-not (Test-Path $Exe)) { throw 'Voer eerst de installatiestap uit.' }
Stop-Service Tftpd32_svc

# 1. Backupmap en logmap maken. De eigenlijke TFTP-instellingen staan in tftpd32.ini.
New-Item -ItemType Directory -Path 'C:\Serverlab\TFTP','C:\Serverlab\Logs' -Force | Out-Null
$Ini = Get-Content (Join-Path $PSScriptRoot 'tftpd32.ini') -Raw
# Alleen het lokale GUI-consolewachtwoord wordt automatisch willekeurig gemaakt.
$Ini = $Ini.Replace('WORDT_LOKAAL_WILLEKEURIG_INGESTELD', [guid]::NewGuid().ToString('N'))
$Ini | Set-Content -LiteralPath $IniPad -Encoding ASCII
& icacls.exe $IniPad /inheritance:r /grant:r '*S-1-5-18:(F)' '*S-1-5-32-544:(F)' | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'INI-toegangsrechten niet ingesteld; gestopt.' }

# 2. Dezelfde kerninstellingen in de registry voor builds die die locatie gebruiken.
$Reg = 'HKLM:\SOFTWARE\TFTPD32'
New-Item -Path $Reg -Force | Out-Null
New-ItemProperty $Reg -Name Services -Value 1 -PropertyType DWord -Force | Out-Null
New-ItemProperty $Reg -Name BaseDirectory -Value 'C:\Serverlab\TFTP' -PropertyType String -Force | Out-Null
New-ItemProperty $Reg -Name LocalIP -Value '10.4.5.67' -PropertyType String -Force | Out-Null

# 3. UDP69 start de overdracht; 20000-20050 zijn de ingestelde TFTP-datapoorten.
New-NetFirewallRule -DisplayName 'AllSafe TFTP' -Direction Inbound -Action Allow `
    -Protocol UDP -LocalPort 69,20000-20050 -Program $Exe `
    -RemoteAddress 10.1.0.0/16,10.3.0.0/16,10.4.0.0/16,172.16.0.0/16 -Profile Any | Out-Null
Set-Service Tftpd32_svc -StartupType Automatic
Start-Service Tftpd32_svc
Get-NetUDPEndpoint | Where-Object LocalPort -eq 69
# Vanaf Cisco: copy running-config tftp: naar 10.4.5.67. Controleer het bestand:
Get-ChildItem 'C:\Serverlab\TFTP'
