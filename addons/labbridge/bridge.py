"""A single, isolated Ethernet uplink for an existing GNS3 Cloud."""
import argparse
import base64
import ipaddress
import json
import os
from pathlib import Path
import subprocess
import time

NS="sl-bridge"
WG="sl-wg"
PORT="sl-cloud"
LAB="lab0"
KEY=Path("/etc/schoollab-bridge/private")
STATE=Path("/run/schoollab-bridge.json")


def run(*cmd,data=None,check=True):
    result=subprocess.run(cmd,input=data,text=True,capture_output=True,timeout=12)
    if check and result.returncode:
        raise RuntimeError(f"{cmd[0]}: {result.stderr.strip()[:300]}")
    return result.stdout.strip()


def inside(*cmd):
    return run("ip","netns","exec",NS,*cmd)


def ip(*args):
    return run("ip","-n",NS,*args)


def generate():
    KEY.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not KEY.exists():
        private=run("wg","genkey")
        with KEY.open("x") as f:
            f.write(private+"\n")
    print("Publieke sleutel",run("wg","pubkey",data=KEY.read_text()))


def down():
    if not STATE.is_file():
        raise ValueError("Geen eigen verbinding geregistreerd.")
    state=json.loads(STATE.read_text())
    if not Path("/run/netns",NS).exists():
        raise ValueError("Naamruimte ontbreekt. Controleer de host.")
    if state.get("ifindex"):
        info=json.loads(ip("-j","-d","link","show",WG))[0]
        if info["ifindex"]!=state["ifindex"] or info.get("ifalias")!="schoollab-bridge":
            raise ValueError("Onbekende tunnel. Afbouw gestopt.")
    if state["role"]=="client" and run("ip","-n",NS,"link","show",LAB,check=False):
        ip("link","set",LAB,"down")
        ip("link","set",LAB,"nomaster")
        ip("link","set",LAB,"netns",str(os.getpid()))
    run("ip","netns","del",NS)
    STATE.unlink()
    print("Tunnel gestopt. Controleer de virtuele bekabeling.")


def up(role,peer,endpoint):
    if len(base64.b64decode(peer,validate=True))!=32 or not KEY.is_file():
        raise ValueError("Maak eerst een sleutelpaar en controleer de publieke sleutel.")
    if (role=="client")!=bool(endpoint):
        raise ValueError("Alleen de client verwacht het IPv4-adres van de server.")
    if endpoint:
        endpoint=str(ipaddress.IPv4Address(endpoint))
    names={item["ifname"] for item in json.loads(run("ip","-j","link"))}
    if names.intersection({PORT,WG}) or STATE.exists() or Path("/run/netns",NS).exists():
        raise ValueError("Bezet. Controleer eerst de bestaande verbinding.")
    server=role=="server"
    if not server:
        nic=json.loads(run("ip","-j","addr","show","dev",LAB))[0]
        if (nic.get("master") or nic["addr_info"] or "UP" in nic["flags"] or
                nic["link_type"]!="ether" or run("ip","route","show","dev",LAB)):
            raise ValueError("Alleen een vrije, uitgeschakelde lab0 zonder IP of routes is bruikbaar.")
    local,remote=("10.253.200.1","10.253.200.2")
    if not server:
        local,remote=remote,local
    state={"role":role}
    run("ip","netns","add",NS)
    STATE.write_text(json.dumps(state))
    try:
        # The encrypted UDP socket stays on the host. Ethernet stays inside NS.
        run("ip","link","add",WG,"type","wireguard")
        try:
            run("ip","link","set",WG,"netns",NS)
        except Exception:
            run("ip","link","del",WG)
            raise
        ip("link","set",WG,"alias","schoollab-bridge")
        state["ifindex"]=json.loads(ip("-j","link","show",WG))[0]["ifindex"]
        STATE.write_text(json.dumps(state))
        opts=["listen-port","51871"] if server else []
        client=[] if server else ["endpoint",endpoint+":51871","persistent-keepalive","20"]
        inside("wg","set",WG,"private-key",str(KEY),*opts,"peer",peer,"allowed-ips",remote+"/32",*client)
        ip("address","add",local+"/30","dev",WG)
        ip("link","set",WG,"mtu","1420","up")
        ip("link","add","sl-gre","type","gretap","local",local,"remote",remote,"dev",WG,"nopmtudisc","ignore-df")
        ip("link","add","sl-br","type","bridge","stp_state","0","forward_delay","0")
        edge="sl-in" if server else LAB
        if server:
            ip("link","add",edge,"type","veth","peer","name",PORT)
            ip("link","set",PORT,"netns",str(os.getpid()))
            run("ip","link","set",PORT,"up")
        else:
            run("ip","link","set",LAB,"netns",NS)
        for dev in ("sl-gre",edge):
            ip("link","set",dev,"master","sl-br")
            if dev=="sl-gre":
                ip("link","set",dev,"mtu","1500")
            ip("link","set",dev,"up")
        ip("link","set","sl-br","up")
        status()
    except (Exception,KeyboardInterrupt):
        down()
        raise


def status():
    state=json.loads(STATE.read_text())
    last=int(inside("wg","show",WG,"latest-handshakes").split()[-1])
    print("LabBridge  /  "+state["role"])
    print("WireGuard     ", "geen handshake" if not last else f"laatste handshake {int(time.time())-last} s geleden")
    print("Ethernet      ",PORT if state["role"]=="server" else LAB)
    print(ip("-br","link","show"))
    print("Controleer het volledige pad met een ping tussen labclients.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    for name in ("key","status","down"):
        sub.add_parser(name)
    start=sub.add_parser("up")
    start.add_argument("role",choices=["server","client"])
    start.add_argument("peer")
    start.add_argument("endpoint",nargs="?")
    args=parser.parse_args()
    if os.geteuid()!=0:parser.error("Gebruik sudo.")
    os.umask(0o077)
    try:
        if args.action=="key":generate()
        elif args.action=="up":up(args.role,args.peer,args.endpoint)
        elif args.action=="down":down()
        else:status()
    except (ValueError,RuntimeError,OSError,subprocess.TimeoutExpired) as exc:
        parser.exit(1,f"LabBridge: {exc}\n")


if __name__=="__main__":
    main()
