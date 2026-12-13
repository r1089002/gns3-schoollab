"""Build a private, timestamped config collection for one GNS3 project."""
import argparse
import datetime as dt
import hashlib
import html
import json
import os
from pathlib import Path
import re
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

import disk_signature as disks


def capture(args):
    files = {}
    manifest = {}

    def add(name, raw, source):
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,88}\.(cfg|xml|vpc|txt|conf|set)", name):
            raise ValueError("Gebruik een korte bestandsnaam zonder spaties: "+name)
        if name.lower() in {key.lower() for key in files}:
            raise ValueError("Dubbele naam: "+name)
        if not raw.strip() or b"\0" in raw or len(raw)>disks.MAX_XML or len(files)>=100:
            raise ValueError("Leeg, binair of te groot bestand, of meer dan 100 bestanden.")
        if name.endswith(".xml"):
            disks.pan_signature(raw)
        files[name]=raw
        manifest[name]={"bron":source, "sha256":hashlib.sha256(raw).hexdigest()}

    if args.demo:
        add("SW-01.cfg",b"version 15.2\nhostname SW-01\ninterface Loopback0\n description Oefening\nend\n","Voorbeeld")
        add("PC-01.vpc",b"ip 192.0.2.11/24\n","Voorbeeld")
    for item in args.file:
        path=Path(item)
        if path.is_symlink() or not path.is_file() or path.stat().st_size>disks.MAX_XML:
            raise ValueError("Kies een gewoon bestand van maximaal 8 MiB.")
        add(path.name,path.read_bytes(),"Bestand · handmatige export")
    if args.images:
        disks.IMAGE_ROOT=Path(args.images).resolve(strict=True)
    for platform,name,filename in args.disk:
        disk=Path(filename).resolve(strict=True)
        if not args.stopped or not disk.is_file() or disk.suffix!=".qcow2":
            raise ValueError("Stop eerst de VM en bevestig met --stopped. Kies de actieve qcow2-schijf.")
        paths=disks.chain_for(disk)
        before=disks.chain_stamp(paths)
        with tempfile.TemporaryDirectory(prefix="schoollab-") as work:
            raw=disks.read_config(disk,platform,Path(work))
        if before!=disks.chain_stamp(disks.chain_for(disk)):
            raise ValueError("Schijf gewijzigd tijdens opname.")
        add(name+(".cfg" if platform=="cisco" else ".xml"),raw,"Opgeslagen · "+platform)
    if not files:
        raise ValueError("Kies --demo, --file of --disk.")
    stamp=dt.datetime.now(dt.timezone.utc)
    project=args.project
    if not re.fullmatch("[a-zA-Z0-9_-]{1,60}",project):
        raise ValueError("Kies een korte projectnaam zonder spaties.")
    folder=Path.home()/".local/state/schoollab/configcache"/project/stamp.strftime("%Y%m%d-%H%M%S-%f")
    folder.mkdir(mode=0o700,parents=True)
    metadata=json.dumps({"project":project,"opname_utc":stamp.isoformat(),"bestanden":manifest},indent=2,ensure_ascii=False)
    (folder/"controle.json").write_text(metadata,encoding="utf-8")
    rows=""
    with ZipFile(folder/"configs.zip","x",ZIP_DEFLATED) as bundle:
        bundle.writestr("controle.json",metadata)
        for name,data in files.items():
            (folder/name).write_bytes(data)
            bundle.writestr(name,data)
            rows+=f'<article><b>{name}</b><span>{manifest[name]["bron"]}</span><a download href="{name}">Download ↓</a></article>'
    page=f"""<!doctype html><html lang="nl"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1"><title>Configcache · {project}</title>
    <style>body{{margin:5% auto;padding:0 20px;max-width:780px;background:#f4f7f5;color:#142c39;font:17px/1.5 system-ui}}
    h1{{font-size:36px;margin:6px 0}}small,a{{color:#166047;font-weight:bold}}
    article{{display:flex;gap:12px;flex-wrap:wrap;justify-content:space-between;padding:18px;background:white;border-bottom:1px solid #d5e0dc}}
    footer{{margin:25px 0}}footer a:first-child{{background:#146447;padding:12px;border-radius:7px;color:white;text-decoration:none;margin-right:20px;display:inline-block}}</style>
    <small>GNS3 SCHOOLLAB　 /　 {project}</small><h1>Configcache</h1>
    <p>{len(files)} bestanden · Opname {stamp:%d-%m-%Y om %H:%M} UTC · Geen live status</p>
    {rows}<footer><a download href="configs.zip">Download alle configs ↓</a><a href="controle.json">SHA-256 bekijken</a></footer></html>"""
    (folder/"index.html").write_text(page,encoding="utf-8")
    print(folder)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    parser.add_argument("--demo",action="store_true")
    parser.add_argument("--file",action="append",default=[])
    parser.add_argument("--disk",nargs=3,action="append",default=[],metavar=("PLATFORM","NAAM","SCHIJF"))
    parser.add_argument("--stopped",action="store_true")
    parser.add_argument("--images")
    os.umask(0o077)
    try:
        capture(parser.parse_args())
    except (ValueError,OSError,disks.ET.ParseError) as error:
        parser.exit(1,f"Geen nieuwe opname: {error}\n")
