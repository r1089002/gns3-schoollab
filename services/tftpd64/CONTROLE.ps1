# Alleen uitlezen; uitvoeren binnen de ingerichte TFTPD64-BRU-VM.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if ($env:COMPUTERNAME -ne 'TFTPD64-BRU') { throw 'Verkeerde server.' }
$IniPad = 'C:\Tools\Tftpd64\tftpd32.ini'
$Ini = (Get-Content -LiteralPath $IniPad -Raw) -replace '(?m)^Console Password=.*$', 'Console Password=[AFGESCHERMD]'
$Regels = @(Get-NetFirewallRule -DisplayName 'AllSafe*' | ForEach-Object {
    $Regel = $_
    $Poort = $Regel | Get-NetFirewallPortFilter
    $Adres = $Regel | Get-NetFirewallAddressFilter
    $Programma = $Regel | Get-NetFirewallApplicationFilter
    [pscustomobject]@{
        Name=$Regel.DisplayName; Enabled=$Regel.Enabled.ToString(); Action=$Regel.Action.ToString()
        Profile=$Regel.Profile.ToString(); Protocol=$Poort.Protocol; LocalPort=$Poort.LocalPort
        RemoteAddress=$Adres.RemoteAddress; Program=$Programma.Program
    }
})
[pscustomobject]@{
    Name=$env:COMPUTERNAME
    Boot=(Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('o')
    Clock=(Get-Date).ToString('o')
    TimeZone=(Get-TimeZone).Id
    OS=(Get-CimInstance Win32_OperatingSystem).Caption
    Service=@(Get-CimInstance Win32_Service -Filter "Name='Tftpd32_svc'" | Select Name,State,StartMode,StartName,PathName)
    Network=@(Get-NetIPAddress -AddressFamily IPv4 | Select InterfaceAlias,IPAddress,PrefixLength)
    Gateway=@(Get-NetRoute -DestinationPrefix '0.0.0.0/0' | Select NextHop,InterfaceIndex)
    DNS=@(Get-DnsClientServerAddress -InterfaceIndex 4 -AddressFamily IPv4 | Select ServerAddresses)
    DNSAnswer=@(Resolve-DnsName dns.allsafe.test -Server 10.4.5.65 -Type A | Select Name,IPAddress)
    GatewayPing=@(Test-Connection 10.4.5.126 -Count 3 | Select Address,StatusCode,ResponseTime)
    Endpoints=@(Get-NetUDPEndpoint | Where-Object LocalPort -in @(69,514) | Select LocalAddress,LocalPort,OwningProcess)
    INI=$Ini
    INIAcl=(Get-Acl -LiteralPath $IniPad).Sddl
    Rules=$Regels
    Firewall=@(Get-NetFirewallProfile -PolicyStore ActiveStore | Select Name,Enabled,DefaultInboundAction)
    Files=@(Get-ChildItem C:\Serverlab\TFTP | Select Name,Length)
} | ConvertTo-Json -Depth 7
