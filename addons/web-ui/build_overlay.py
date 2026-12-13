"""Build a separate Web UI directory for the supported GNS3 3.1.0a6 bundle."""

import argparse
import hashlib
import shutil
import tempfile
from pathlib import Path


BASE_MAIN = "main-D46BBTLD.js"
BASE_SHA256 = "331b8b4fb7cb52ec060f3d010434bbdfc23673593cf7c1d44936239868f25edc"
ROOT = Path(__file__).resolve().parent
CAMERA_CONSTRUCTOR = 'constructor(e){this.context=e,this.currentScale=1}getScale()'
CAMERA_SET_SCALE = ('setScale(e){this.currentScale=e,this.context.transformation.k=this.currentScale,'
                    'this.scaleChangeEmitter.emit(this.currentScale)}resetToDefault()')


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected a single match for {old[:100]!r}")
    return text.replace(old, new, 1)


def patch_main(stock, collaboration, consoles=False):
    patched = replace_once(stock, CAMERA_CONSTRUCTOR, CAMERA_CONSTRUCTOR.replace(
        'this.currentScale=1}', 'this.currentScale=1,SchoollabCamera.bind(this)}'))
    patched = replace_once(patched, CAMERA_SET_SCALE, CAMERA_SET_SCALE.replace(
        'this.currentScale=e,', 'this.currentScale=SchoollabCamera.anchor(this.context,e),').replace(
            'emit(this.currentScale)}', 'emit(this.currentScale),SchoollabCamera.afterScale()}'))
    imports = 'import * as SchoollabCamera from "./schoollab/camera-control.mjs";\n'
    if consoles:
        imports += 'import * as LabConsoles from "./schoollab/consoles.mjs";\n'
        for args in ('this.controller(),this.node()', 'this.controller,this.node'):
            socket = f'this.socket=new WebSocket(this.consoleService.getUrl({args}))'
            patched = replace_once(patched, socket, socket + f',LabConsoles.track(this.socket,{args})')
    if not (collaboration or consoles):
        return imports + patched

    anchor = patched.index('connectProjectWS(e){')
    start = patched.rindex('class n{', 0, anchor)
    suffix = '}return n})();'
    end = patched.index(suffix, anchor) + len(suffix)
    component = patched[start:end]
    if 'selectors:[["app-project-map"]]' not in component:
        raise ValueError("The GNS3 project map hook did not match")
    modules = ['LabConsoles'] if consoles else []
    if collaboration:
        imports += 'import * as SchoollabPresence from "./schoollab/presence-client.mjs";\n'
        modules.append('SchoollabPresence')
    for hook, call in [('connectProjectWS(e){', 'bind(this,e)'), ('ngOnDestroy(){', 'destroy(this)')]:
        component = replace_once(component, hook, hook + ''.join(f'{mod}.{call};' for mod in modules))
    return imports + patched[:start] + component + patched[end:]


def build(source, output, collaboration, consoles=False):
    index = (source / "index.html").read_text(encoding="utf-8")
    raw = (source / BASE_MAIN).read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASE_SHA256:
        raise ValueError("Web UI fingerprint differs from the supported 3.1.0a6 build")
    main = patch_main(raw.decode(), collaboration, consoles).encode()
    name = f"main-schoollab-{hashlib.sha256(main).hexdigest()[:12]}.js"
    index = replace_once(index, f'src="{BASE_MAIN}"', f'src="{name}"')
    if output is None:
        return name

    output = output.resolve()
    if output.exists() or output.is_relative_to(source.resolve()):
        raise ValueError("Choose a new directory outside the source Web UI")
    output.parent.mkdir(parents=True, exist_ok=True)
    if (source / "schoollab").exists():
        raise ValueError("Use the original Web UI directory as source")
    with tempfile.TemporaryDirectory(prefix="schoollab-ui-", dir=output.parent) as temp:
        stage = Path(temp) / "web-ui"
        shutil.copytree(source, stage)
        assets = stage / "schoollab"
        assets.mkdir()
        files = ["camera-control.mjs"]
        if collaboration:
            files.extend(["presence-client.mjs", "awareness.mjs", "collaboration-ui.mjs"])
        for file in files:
            shutil.copyfile(ROOT / "frontend" / file, assets / file)
        if consoles:
            folder = ROOT if (ROOT / 'consoles.mjs').exists() else ROOT.parent / 'console-presence'
            for file in ['consoles.mjs', 'session-details.mjs']:
                shutil.copyfile(folder / file, assets / file)
            vnc = stage / "assets/vnc-console/vnc-controller.js"
            code = vnc.read_text(encoding="utf-8")
            code = replace_once(code, "isConnected = true;", "isConnected = true; reportVnc(rfbInstance, wsUrl);")
            vnc.write_text("import { reportVnc } from '../../schoollab/consoles.mjs';\n" + code, encoding="utf-8")
        (stage / name).write_bytes(main)
        (stage / "index.html").write_text(index, encoding="utf-8")
        stage.rename(output)
    return name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="Original gns3server/static/web-ui")
    parser.add_argument("--output", type=Path, help="New directory. Omit for a compatibility check.")
    parser.add_argument("--collaboration", action="store_true", help="Add team cursors and follow mode")
    parser.add_argument("--consoles", action="store_true", help="Show connected web consoles")
    args = parser.parse_args()
    try:
        print(build(args.source, args.output, args.collaboration, args.consoles))
    except (OSError, ValueError) as error:
        parser.exit(1, f"Overlay: {error}\n")


if __name__ == "__main__":
    main()
