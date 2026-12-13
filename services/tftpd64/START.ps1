#Requires -Version 5.1
#Requires -RunAsAdministrator
# Alleen in de bestaande TFTPD64-BRU-VM. Geen account- of wachtwoordwijziging.
param([ValidateSet('Netwerk','Diensten')][string]$Phase = 'Netwerk')
$ErrorActionPreference = 'Stop'
$Mac = '0C-5D-42-34-00-00'
if ((Get-CimInstance Win32_OperatingSystem).ProductType -ne 3) { throw 'Geen Windows Server.' }
$Kaart = @(Get-NetAdapter | Where-Object MacAddress -eq $Mac)
if ($Kaart.Count -ne 1) { throw 'Niet de gecontroleerde TFTPD64-BRU-kaart.' }
$Setup = 'C:\Serverlab\Setup'
New-Item -ItemType Directory -Path $Setup,'C:\Install' -Force | Out-Null
foreach ($Naam in @('START.ps1','05-tftpd64-installeren.ps1','06-tftp.ps1','07-syslog.ps1','tftpd32.ini','Tftpd64_Service_Installer_v4.74.exe')) {
    if ($PSScriptRoot.TrimEnd('\') -ne $Setup) {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $Naam) -Destination $Setup -Force
    }
}
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Tftpd64_Service_Installer_v4.74.exe') -Destination 'C:\Install' -Force
if ($Phase -eq 'Netwerk') {
    $Bestaand = @(Get-NetIPAddress -InterfaceIndex $Kaart[0].ifIndex -AddressFamily IPv4 |
        Where-Object { $_.PrefixOrigin -eq 'Manual' -and $_.IPAddress -notlike '169.254.*' })
    if ($Bestaand.Count -eq 0) {
        New-NetIPAddress -InterfaceIndex $Kaart[0].ifIndex -IPAddress 10.4.5.67 -PrefixLength 26 -DefaultGateway 10.4.5.126 | Out-Null
    } elseif ($Bestaand.Count -ne 1 -or $Bestaand[0].IPAddress -ne '10.4.5.67' -or $Bestaand[0].PrefixLength -ne 26) {
        throw 'Onverwacht bestaand vast adres; niet vervangen.'
    }
    Set-DnsClientServerAddress -InterfaceIndex $Kaart[0].ifIndex -ServerAddresses 10.4.5.65
    Set-DnsClient -InterfaceIndex $Kaart[0].ifIndex -ConnectionSpecificSuffix 'allsafe.test' -RegisterThisConnectionsAddress $false
    Set-TimeZone -Id 'Romance Standard Time'
    if (-not (Get-NetFirewallRule -DisplayName 'AllSafe ping' -ErrorAction SilentlyContinue)) {
        New-NetFirewallRule -DisplayName 'AllSafe ping' -Direction Inbound -Action Allow -Protocol ICMPv4 -RemoteAddress 10.1.0.0/16,10.3.0.0/16,10.4.0.0/16,172.16.0.0/16 -Profile Any | Out-Null
    }
    if ($env:COMPUTERNAME -ne 'TFTPD64-BRU') { Rename-Computer -NewName 'TFTPD64-BRU' -Force }
    Get-NetIPConfiguration -InterfaceIndex $Kaart[0].ifIndex
    Write-Host 'Controleer .67/26 en gateway .126. Herstart deze VM, meld opnieuw aan en voer START.ps1 -Phase Diensten uit.'
    return
}
if ($env:COMPUTERNAME -ne 'TFTPD64-BRU') { throw 'Eerst gecontroleerde hostname en herstart.' }
if (-not (Get-NetIPAddress -InterfaceIndex $Kaart[0].ifIndex -AddressFamily IPv4 | Where-Object IPAddress -eq '10.4.5.67')) { throw 'Serveradres ontbreekt.' }
$NieuweInstallatie = -not (Get-Service Tftpd32_svc -ErrorAction SilentlyContinue)
$IniPad = 'C:\Tools\Tftpd64\tftpd32.ini'
if (Test-Path $IniPad) { throw 'Bestaande TFTP-config eerst uitlezen; niet blind overschrijven.' }
if ($NieuweInstallatie) {
    & (Join-Path $Setup '05-tftpd64-installeren.ps1')
    # Alleen een eventueel zojuist door deze installer gemaakt standaardbestand.
    # Een vooraf bestaande configuratie werd hierboven al uitgesloten.
    if (Test-Path $IniPad) {
        Move-Item -LiteralPath $IniPad -Destination ($IniPad + '.installer-default') -ErrorAction Stop
    }
}
& (Join-Path $Setup '06-tftp.ps1')
& (Join-Path $Setup '07-syslog.ps1')
'Project 2026 TFTPD64-BRU verificatiebestand; geen credentials.' | Set-Content -LiteralPath 'C:\Serverlab\TFTP\verification.txt' -Encoding ASCII
Get-Service Tftpd32_svc
Get-NetUDPEndpoint | Where-Object LocalPort -in @(69,514)
Resolve-DnsName dns.allsafe.test -Server 10.4.5.65
Test-Connection 10.4.5.126 -Count 3
Write-Host 'Diensten actief; echte upload/download en Cisco-syslog afzonderlijk testen.'
