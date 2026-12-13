#Requires -Version 5.1
#Requires -RunAsAdministrator
# Alleen op TFTPD64-BRU, na de TFTP-stap. Tftpd64 gebruikt voor beide rollen een service.
$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'TFTPD64-BRU' -or (Get-CimInstance Win32_OperatingSystem).ProductType -ne 3) {
    throw 'Voer dit alleen in TFTPD64-BRU uit.'
}
$Exe = 'C:\Tools\Tftpd64\tftpd64_svc.exe'
$IniPad = 'C:\Tools\Tftpd64\tftpd32.ini'
Stop-Service Tftpd32_svc

# Services=9 betekent TFTP(1) + Syslog(8). DHCP/DNS/SNTP van Tftpd64 blijven UIT.
$Ini = Get-Content -LiteralPath $IniPad
$Ini = $Ini -replace '^Services=.*', 'Services=9'
$Ini = $Ini -replace '^SaveSyslogFile=.*', 'SaveSyslogFile=C:\Serverlab\Logs\syslog.log'
$Ini | Set-Content -LiteralPath $IniPad -Encoding ASCII
New-ItemProperty 'HKLM:\SOFTWARE\TFTPD32' -Name Services -Value 9 -PropertyType DWord -Force | Out-Null
New-ItemProperty 'HKLM:\SOFTWARE\TFTPD32' -Name SaveSyslogFile `
    -Value 'C:\Serverlab\Logs\syslog.log' -PropertyType String -Force | Out-Null

New-NetFirewallRule -DisplayName 'AllSafe Syslog' -Direction Inbound -Action Allow `
    -Protocol UDP -LocalPort 514 -Program $Exe `
    -RemoteAddress 10.1.0.0/16,10.3.0.0/16,10.4.0.0/16,172.16.0.0/16 -Profile Any | Out-Null
Set-Service Tftpd32_svc -StartupType Automatic
Start-Service Tftpd32_svc
Get-NetUDPEndpoint | Where-Object { $_.LocalPort -in @(69,514) }
# Configureer daarna logging host 10.4.5.67 op Cisco en stuur een echte testmelding.
# Get-Content C:\Serverlab\Logs\syslog.log -Tail 20
