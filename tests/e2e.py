"""End-to-end check against a throwaway Home Assistant: python e2e.py <venv> <config dir>."""
import asyncio, json, os, shutil, signal, struct, subprocess, sys, time, zlib
from pathlib import Path
import aiohttp

VENV, CFG = Path(sys.argv[1]), Path(sys.argv[2])
SRC = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8199"
KO = 0

def ck(name, ok, info=""):
    global KO
    KO += not ok
    print("OK " if ok else "KO ", name, "" if ok else info, flush=True)

def png(rgb):
    raw = b"".join(b"\0" + bytes(rgb) * 64 for _ in range(64))
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")

def start():
    return subprocess.Popen([VENV / "bin/hass", "-c", CFG], stdout=open(CFG / "out.log", "a"), stderr=subprocess.STDOUT,
                            env={**os.environ, "PATH": f"{VENV}/bin:{VENV.parent}/bin:" + os.environ["PATH"]})

class HA:
    def __init__(s, http): s.h = http; s.tok = None; s.n = 0
    async def wait(s):
        for _ in range(240):
            try:
                async with s.h.get(BASE + "/api/onboarding") as r:
                    if r.status == 200: return
            except aiohttp.ClientError: pass
            await asyncio.sleep(0.5)
        raise SystemExit("HA not up")
    async def req(s, m, p, **k):
        async with s.h.request(m, BASE + p, headers={"Authorization": f"Bearer {s.tok}"} if s.tok else {}, **k) as r:
            t = (await r.read()).decode("utf-8", "replace")
            try: return r.status, json.loads(t)
            except ValueError: return r.status, t
    async def login(s):
        _, u = await s.req("POST", "/api/onboarding/users", json=dict(client_id=BASE + "/", name="t", username="t", password="test1234", language="fr"))
        _, t = await s.req("POST", "/auth/token", data=dict(client_id=BASE + "/", grant_type="authorization_code", code=u["auth_code"]))
        s.refresh = t["refresh_token"]; s.tok = t["access_token"]
    async def ws(s, **m):
        async with s.h.ws_connect(BASE + "/api/websocket") as w:
            await w.receive_json(); await w.send_json({"type": "auth", "access_token": s.tok}); await w.receive_json()
            await w.send_json({"id": 1, **m}); return await w.receive_json()
    async def ready(s):
        need = ("light.bed_light", "light.kitchen_lights", "media_player.walkman", "switch.ac")
        for _ in range(90):
            _, d = await s.req("GET", "/api/states"); have = {x["entity_id"] for x in d if not x["attributes"].get("restored")}
            if have.issuperset(need): return
            await asyncio.sleep(1)
        raise SystemExit(f"demo entities missing: {sorted(have)[:60]}")
    async def pic(s, e, a="entity_picture"):
        _, d = await s.req("GET", "/api/states/" + e); return d.get("attributes", {}).get(a)
    async def call(s, d, sv, **k): return await s.req("POST", f"/api/services/{d}/{sv}", json=k)
    async def up(s, data, name="a.png"):
        f = aiohttp.FormData(); f.add_field("file", data, filename=name, content_type="image/png")
        st, d = await s.req("POST", "/api/file_upload", data=f); return d["file_id"]
    async def sub(s, entry, data, inp, sid=None):
        body = {"handler": [entry, "picture"], **({"subentry_id": sid} if sid else {})}
        _, f = await s.req("POST", "/api/config/config_entries/subentries/flow", json=body)
        inp = {**inp, "file": await s.up(data)}
        _, r = await s.req("POST", "/api/config/config_entries/subentries/flow/" + f["flow_id"], json=inp)
        if r.get("type") == "form": await s.req("DELETE", "/api/config/config_entries/subentries/flow/" + f["flow_id"])
        return r

async def main():
    shutil.rmtree(CFG, ignore_errors=True); CFG.mkdir(parents=True)
    shutil.copy(SRC / "tests/configuration.yaml", CFG)
    shutil.copytree(SRC / "custom_components", CFG / "custom_components")
    folder = CFG / "entity_pictures"; files = lambda: sorted(p.name for p in folder.iterdir())
    proc = start()
    async with aiohttp.ClientSession() as http:
        ha = HA(http)
        try:
            await ha.wait(); await ha.login(); await ha.ready()
            _, f = await ha.req("POST", "/api/config/config_entries/flow", json={"handler": "entity_picture"})
            _, r = await ha.req("POST", "/api/config/config_entries/flow/" + f["flow_id"], json={})
            entry = r["result"]["entry_id"]; ck("setup from the UI flow", r["type"] == "create_entry", r)
            _, r = await ha.req("POST", "/api/config/config_entries/flow", json={"handler": "entity_picture"})
            ck("second setup refused", r.get("reason") == "single_instance_allowed", r)

            L, Y, M = "light.bed_light", "light.kitchen_lights", "media_player.walkman"
            native = await ha.pic(M); base = {e: await ha.pic(e) for e in (L, Y, M)}
            local = await ha.pic(M, "entity_picture_local"); print("   before:", base, local)
            ck("YAML picture present", base[Y] == "/local/yaml.png", base)
            for e in (L, Y, M):
                r = await ha.sub(entry, png((255, 0, 0)), {"entity_id": e}); await asyncio.sleep(.5)
                p = await ha.pic(e); ck(f"picture set on {e}", (p or "").startswith("/entity_pictures/"), (r, p))
            st, _ = await ha.req("GET", await ha.pic(L)); ck("file is served", st == 200, st)
            p = await ha.pic(L); await ha.call("light", "toggle", entity_id=L); ck("held across a state change", await ha.pic(L) == p)
            p = await ha.pic(M); await ha.call("media_player", "media_next_track", entity_id=M)
            ck("held across a track change", await ha.pic(M) == p and await ha.pic(M, "entity_picture_local") == p)

            r = await ha.sub(entry, png((0, 0, 9)), {"entity_id": L}); ck("duplicate refused", r.get("errors") == {"entity_id": "already_has_picture"}, r)
            await ha.req("POST", "/api/states/sensor.fake", json={"state": "1"})
            r = await ha.sub(entry, png((0, 0, 9)), {"entity_id": "sensor.fake"}); ck("state without entity refused", r.get("errors") == {"entity_id": "not_supported"}, r)
            for what, d, err in (("SVG", b"<svg xmlns='http://www.w3.org/2000/svg'><script/></svg>", "not_an_image"), ("6 MB", png((1, 1, 1)) + b"0" * 6 * 2**20, "too_large")):
                r = await ha.sub(entry, d, {"entity_id": "switch.ac"}); ck(f"{what} refused", r.get("errors") == {"file": err}, r)
            ck("no stray file", len(files()) == 3, files())

            await ha.call("homeassistant", "reload_core_config"); await asyncio.sleep(1)
            for e in (L, Y): await ha.call("light", "toggle", entity_id=e)
            await ha.call("media_player", "media_next_track", entity_id=M); await asyncio.sleep(1)
            for e in (L, Y, M): ck(f"held after reload_core_config: {e}", (await ha.pic(e) or "").startswith("/entity_pictures/"), await ha.pic(e))

            lst = lambda: ha.ws(type="config_entries/subentries/list", entry_id=entry)
            subs = {s["unique_id"]: s["subentry_id"] for s in (await lst())["result"]}
            old = await ha.pic(L); r = await ha.sub(entry, png((0, 255, 0)), {}, subs[L]); await asyncio.sleep(1)
            new = await ha.pic(L); ck("changed: new URL, old file gone", new != old and old.split("/")[-1] not in files() and len(files()) == 3, (r, old, new, files()))

            await asyncio.sleep(1); proc.send_signal(signal.SIGTERM); proc.wait(60); proc = start(); await ha.wait()
            _, t = await ha.req("POST", "/auth/token", data=dict(client_id=BASE + "/", grant_type="refresh_token", refresh_token=ha.refresh)); ha.tok = t["access_token"]
            await ha.ready()
            for e in (L, Y, M): ck(f"held after a restart: {e}", (await ha.pic(e) or "").startswith("/entity_pictures/"), await ha.pic(e))

            for e in (L, Y, M):
                await ha.ws(type="config_entries/subentries/delete", entry_id=entry, subentry_id=subs[e]); await asyncio.sleep(.7)
                p = await ha.pic(e)
                ok = p == base[e] if e != M else bool(p) and "/entity_pictures/" not in p and await ha.pic(e, "entity_picture_local") == local
                ck(f"original back after delete: {e}", ok, p)
            ck("folder empty", files() == [], files())

            await ha.sub(entry, png((9, 9, 9)), {"entity_id": L}); await asyncio.sleep(.5)
            await ha.req("DELETE", "/api/config/config_entries/entry/" + entry); await asyncio.sleep(1)
            ck("integration removed: picture and files gone", await ha.pic(L) is None and files() == [], (await ha.pic(L), files()))
        finally:
            if "--keep" not in sys.argv: proc.send_signal(signal.SIGTERM); proc.wait(60)
    log = (CFG / "home-assistant.log").read_text() if (CFG / "home-assistant.log").exists() else (CFG / "out.log").read_text()
    bad = [l for l in log.splitlines() if "entity_picture" in l and "not been tested" not in l]
    ck("clean log", not bad, "\n".join(bad[:15])); print("FAILED:", KO)

asyncio.run(main())
