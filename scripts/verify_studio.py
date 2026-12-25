"""Optional standalone WebGL test for a local desktop with Playwright."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import io
from PIL import Image, ImageStat
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from threading import Thread
import time


def exercise(page, folder, url, room, evidence, source):
    from playwright.sync_api import expect
    page.goto(url + "?room=" + room + "&mode=greybox")
    def el(key):
        return page.locator("#"+key)
    ready = re.compile("Project ready|Restored browser|Saved in this browser|Saved v2 project|Loaded v2 project")
    expect(el("status")).to_have_text(ready, timeout=60000)
    assert page.locator("canvas").first.evaluate("c => !!c.getContext('webgl2')")
    base = json.loads((source/("sample_manifest.json" if room=="sample" else "scene_manifest.json")).read_text(encoding="utf-8"))
    key = base["props"][0]["id"]
    select = page.locator(".node-name").filter(has_text=re.compile("^"+re.escape(key)+"$"))
    select.click()
    doors = [o["id"] for w in base["walls"] for o in w.get("openings",[]) if o["type"]=="door"]
    if doors:
        el("toggleDoorBtn").click()
        expect(el("selectedLabel")).to_contain_text(doors[0])
        el("undo").click()
        select.click()
    else:
        evidence.setdefault("no_door_to_test",[]).append(base["room_id"])
        expect(el("toggleDoorBtn")).to_be_disabled()
    fields = el("fields").locator("input")
    def read(i):
        return float(fields.nth(i).input_value())
    x, width, yaw = round(read(0)+.07,5), round(read(3)+.04,5), read(6)
    fields.nth(0).fill(str(x))
    fields.nth(3).fill(str(width))
    el("apply").click()
    el("rotRightBtn").click()
    el("undo").click()
    assert read(6) == yaw
    el("redo").click()
    badges = {"Realistic":"REALISTIC PBR", "Stylized":"STYLIZED CC0", "Greybox":"GREYBOX"}
    has_ceiling = base.get("ceiling") is not None and base["ceiling"].get("enabled",True)
    ceiling = page.locator(".node-row").filter(has_text=re.compile("Ceiling")).locator("input")
    for mode, badge in badges.items():
        start = time.perf_counter()
        el("mode"+mode+"Btn").click()
        expect(el("modeBadge")).to_have_text(badge,timeout=60000)
        expect(el("status")).to_have_text(ready,timeout=60000)
        if has_ceiling:
            expect(ceiling).not_to_be_checked()
        evidence["mode_seconds"][room+"_"+mode] = time.perf_counter()-start
        assert (read(0),read(3),read(6)) == (x,width,yaw+15)
        page.screenshot(path=folder/(room+"_"+mode+".png"))
        data = page.locator("canvas").first.screenshot()
        spread = ImageStat.Stat(Image.open(io.BytesIO(data)).convert("RGB")).stddev
        evidence.setdefault("canvas_channel_stddev", {})[room+"_"+mode] = spread
        assert max(spread)>2, "Viewport appears blank"
    for control in ("viewTopBtn","viewInsideBtn","view34Btn","toggleLabelsBtn","toggleLabelsBtn"):
        el(control).click()
        if has_ceiling:
            expect(ceiling).to_be_checked(checked=control=="viewInsideBtn")
    el("template").select_option(index=1)
    el("replace").click()
    expect(el("selectedLabel")).to_contain_text("_copy")
    el("undo").click()
    select.click()
    rect = page.locator('#plan rect[data-entity="'+key+'"]')
    rect.scroll_into_view_if_needed()
    box = rect.bounding_box()
    cx,cy = box["x"]+box["width"]/2,box["y"]+box["height"]/2
    page.mouse.move(cx,cy)
    page.mouse.down()
    page.mouse.move(cx+8,cy+4,steps=5)
    page.mouse.up()
    assert read(0) != x
    measured = round(float(el("meters").input_value())*1.02,4)
    el("meters").fill(str(measured))
    el("calibrate").click()
    def download(label):
        target = folder/(room+label+".json")
        with page.expect_download() as event:
            el("download").click()
        event.value.save_as(target)
        return target,json.loads(target.read_text(encoding="utf-8"))
    saved,edit = download("_edit")
    edit_scene = edit["scene"] if edit.get("walk2world_studio_project") else edit
    assert edit_scene["studio"]["measurement"]["meters"] == measured
    el("undo").click()
    el("restore").set_input_files(saved)
    expect(el("calibration")).to_contain_text(str(measured))
    for mode in ("Realistic","Greybox","Realistic","Stylized"):
        el("mode"+mode+"Btn").click()
    expect(el("modeBadge")).to_have_text(badges["Stylized"],timeout=60000)
    expect(el("status")).to_have_text(ready,timeout=60000)
    reload_edit = download("_reload")[1]
    reload_scene = reload_edit["scene"] if reload_edit.get("walk2world_studio_project") else reload_edit
    assert reload_scene == edit_scene
    el("fileInput").set_input_files({"name":"bad.glb","mimeType":"model/gltf-binary","buffer":bytes(40)})
    expect(el("status")).to_contain_text("Invalid GLB")
    el("restore").set_input_files({"name":"bad.json","mimeType":"application/json","buffer":b"{}"})
    expect(el("status")).to_contain_text("Invalid Studio")
    page.goto("about:blank")
    subprocess.run([sys.executable,"-m","src.pipeline_runner",str(source),
                    "--studio-manifest",str(saved),"--runs-dir",str(folder/"exports")],check=True)


def main():
    from playwright.sync_api import sync_playwright
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel",default="msedge")
    parser.add_argument("--headless",action="store_true")
    parser.add_argument("--offline",action="store_true",help="Abort all external (non-localhost) requests to prove offline Studio operation")
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--sample",action="store_true",help="Use a temporary public fixture only")
    inputs.add_argument("--results",type=Path,help="Test downloaded room_01 and room_02 exports in an isolated site")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if Path.cwd() != root:
        parser.error("Run from the repository root")
    (root/"outputs").mkdir(exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix="webgl_",dir=root/"outputs"))
    print(dest,flush=True)
    import shutil
    site = dest/"site"
    shutil.copytree(root/"viewer",site/"viewer")
    rooms = ("sample",) if args.sample else ("phase0","room_02")
    sources = {}
    if args.sample:
        from src.artifact_io import atomic_json
        from src.pipeline_runner import run_project
        sample = json.loads(Path("schemas/sample_manifest.json").read_text(encoding="utf-8"))
        sample["realistic_textures"] = {"source":"fallback_synthesized"}
        atomic_json(dest/"fixture/scene_manifest.json",sample)
        _, built = run_project(dest/"fixture",runs_dir=dest/"build")
        atomic_json(site/"schemas/sample_manifest.json",sample)
    for room in rooms:
        source = built if args.sample else root/"outputs"/room
        if args.results:
            source = args.results/("room_01" if room=="phase0" else room)
        sources[room] = Path("schemas") if args.sample else source
        target = site/"outputs" if args.sample else site/"outputs"/room
        target.mkdir(exist_ok=True,parents=True)
        if not args.sample:
            shutil.copyfile(source/"scene_manifest.json",target/"scene_manifest.json")
        for mode in ("scene","realistic","stylized"):
            stem = "sample_bedroom_01"+("" if mode=="scene" else "_"+mode) if args.sample else "room_"+mode
            shutil.copyfile(source/("room_"+mode+".glb"),target/(stem+".glb"))
    server = ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(site)))
    Thread(target=server.serve_forever,daemon=True).start()
    evidence = {"mode_seconds":{},"errors":[],"complete":False}
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel=None if args.channel=="bundled" else args.channel,
                headless=args.headless,args=["--enable-unsafe-swiftshader"] if args.headless else [])
            page = browser.new_page(viewport={"width":1280,"height":800},accept_downloads=True,
                                    device_scale_factor=.75 if args.headless else 1)
            evidence["browser_version"] = browser.version
            evidence["offline_mode"] = bool(args.offline)
            evidence["blocked_external_requests"] = []
            if args.offline:
                def _block_external(route):
                    url = route.request.url
                    if url.startswith("http://127.0.0.1") or url.startswith("http://localhost") or url.startswith("data:") or url.startswith("blob:"):
                        route.continue_()
                    else:
                        evidence["blocked_external_requests"].append(url)
                        route.abort("blockedbyclient")
                page.route("**/*", _block_external)
            page.on("pageerror",lambda err:evidence["errors"].append(str(err)))
            page.on("console",lambda msg:evidence["errors"].append(msg.text) if msg.type=="error" else None)
            try:
                for room in rooms:
                    exercise(page,dest,f"http://127.0.0.1:{server.server_port}/viewer/",room,evidence,sources[room])
                assert not evidence["errors"],evidence["errors"]
                if args.offline:
                    assert not evidence["blocked_external_requests"], f"Unexpected external requests in offline mode: {evidence['blocked_external_requests']}"
                evidence["complete"]=True
            finally:
                if not evidence["complete"] and not page.is_closed():
                    page.screenshot(path=dest/"failure.png")
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        (dest/"evidence.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")


if __name__=="__main__":
    main()
