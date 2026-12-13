#Requires -Version 5.1
#Requires -RunAsAdministrator
# Alleen op TFTPD64-BRU. Eerst netwerkstap en herstart.
# De servicebuild levert TFTP EN Syslog. Dit bestand installeert alleen de software.
param([string]$Installer = 'C:\Install\Tftpd64_Service_Installer_v4.74.exe')
$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'TFTPD64-BRU' -or (Get-CimInstance Win32_OperatingSystem).ProductType -ne 3) {
    throw 'Voer dit alleen in TFTPD64-BRU uit.'
}
$VerwachteHash = '175818a8f1bd75aededde4137761a24f850e4e43567f66293f759448999a2f78'
if ((Get-FileHash -LiteralPath $Installer -Algorithm SHA256).Hash -ne $VerwachteHash) {
    throw 'Verkeerde of onvolledige installer; niet gestart.'
}
if (Get-Service Tftpd32_svc -ErrorAction SilentlyContinue) {
    throw 'Tftpd64-service bestaat al. Sla de installatie over en bekijk eerst de bestaande instellingen.'
}

# Installeren zonder GUI. Een pad zonder spaties houdt de servicestap eenvoudig.
$Installatie = Start-Process $Installer -ArgumentList '/S','/D=C:\Tools\Tftpd64' -Wait -PassThru
if ($Installatie.ExitCode -ne 0) { throw 'De installer is mislukt.' }
$ServiceExe = 'C:\Tools\Tftpd64\tftpd64_svc.exe'
if (-not (Test-Path $ServiceExe)) { throw 'Serviceprogramma ontbreekt; installatie niet gereed.' }
if (-not (Get-Service Tftpd32_svc -ErrorAction SilentlyContinue)) { & $ServiceExe -install }
Get-Service Tftpd32_svc -ErrorAction Stop
Set-Service Tftpd32_svc -StartupType Manual
# Nog niet starten. Eerst de volgende bestanden: TFTP en Syslog.
