#!/usr/bin/env python3
"""Meta-Ads-Analyse als Desktop-App: kleiner Server auf 127.0.0.1, Einrichtung (Claude anmelden, Meta-Ads verbinden),
Werbekonten wählen, Abruf über Claude Code ohne Fenster, danach die Analyse-Seite.

  python3 app/server.py [--port 8812] [--leise]

Daten je Analyse unter ~/Meta-Ads-Analyse/<projekt>/ (anderer Ort: Umgebungsvariable META_ANALYSE_DATEN). Der Abruf läuft
mit `claude -p` im Modus dontAsk: erlaubt sind nur die Lese-Tools des Meta-Servers sowie ToolSearch, Read und Grep.
Niemand nutzt fremde Zugänge: Claude und Meta meldet jede Person auf ihrem eigenen Mac selbst an.
"""
import argparse, glob, json, os, random, re, shlex, shutil, string, subprocess, sys, threading, time, uuid
from datetime import date, timedelta
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, unquote

HIER = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HIER)
SKRIPTE = os.path.join(SKILL, "scripts")
AUFTRAEGE = os.path.join(SKILL, "auftraege")
DATEN = os.path.expanduser(os.environ.get("META_ANALYSE_DATEN") or "~/Meta-Ads-Analyse")
META_URL = "https://mcp.facebook.com/ads"
EIGENER_NAME = "meta-ads"
LESE_TOOLS = ["ads_get_ad_accounts", "ads_get_ad_entities", "ads_get_creatives", "ads_get_ad_videos", "ads_get_field_context"]
MODELL_ABRUF = os.environ.get("META_ANALYSE_MODELL") or "sonnet"
MODELL_KLEIN = os.environ.get("META_ANALYSE_MODELL_KLEIN") or "haiku"
PFAD_ZUSATZ = [os.path.expanduser("~/.local/bin"), "/opt/homebrew/bin", "/usr/local/bin"]
LEISE = False


def log(*a):
    if not LEISE:
        print(time.strftime("%H:%M:%S"), *a, flush=True)


def umgebung():
    env = dict(os.environ)
    env["PATH"] = ":".join([p for p in PFAD_ZUSATZ if p not in env.get("PATH", "")] + [env.get("PATH", "/usr/bin:/bin")])
    return env


def finde_cli():
    for p in (os.environ.get("META_ANALYSE_CLAUDE_CLI") or "", os.path.expanduser("~/.local/bin/claude"), "/opt/homebrew/bin/claude", "/usr/local/bin/claude"):
        if p and os.access(p, os.X_OK):
            return p
    kand = glob.glob(os.path.expanduser("~/Library/Application Support/Claude/claude-code/*/*/claude.app/Contents/MacOS/claude"))
    ver = lambda p: tuple(int(x) for x in (re.search(r"claude-code/([\d.]+)/", p) or [None, "0"])[1].split(".") if x.isdigit())
    kand = sorted((p for p in kand if os.access(p, os.X_OK)), key=ver)
    return kand[-1] if kand else None


def terminal(befehl):
    skript = 'tell application "Terminal"\n activate\n do script ' + json.dumps(befehl) + '\nend tell'
    r = subprocess.run(["osascript", "-e", skript], capture_output=True, text=True, timeout=20)
    return {"ok": r.returncode == 0, "fehler": (r.stderr or "").strip()[:200] or None}


# ---------------- Zugänge ----------------
_ZU = {"claude": None, "claude_zeit": 0, "mcp": None, "mcp_zeit": 0, "mcp_laeuft": False}
_LOCK = threading.Lock()


def claude_stand(frisch=False):
    if not frisch and _ZU["claude"] and time.time() - _ZU["claude_zeit"] < 60:
        return _ZU["claude"]
    cli = finde_cli()
    if not cli:
        st = {"stand": "fehlt", "meldung": "Claude ist auf diesem Mac nicht installiert. Lade die Claude-App von claude.ai/download."}
    else:
        try:
            r = subprocess.run([cli, "auth", "status"], capture_output=True, text=True, timeout=40, env=umgebung())
            a = json.loads(r.stdout or "{}")
            st = ({"stand": "verbunden", "meldung": "Angemeldet" + (f" als {a['email']}" if a.get("email") else "")} if a.get("loggedIn")
                  else {"stand": "anmelden", "meldung": "Noch nicht bei Claude angemeldet."})
        except Exception as x:
            st = {"stand": "fehler", "meldung": f"Anmeldung nicht prüfbar: {x}"}
    _ZU.update(claude=st, claude_zeit=time.time())
    return st


def _mcp_pruefen():
    cli = finde_cli()
    try:
        r = subprocess.run([cli, "mcp", "list"], capture_output=True, text=True, timeout=180, env=umgebung(), cwd=os.path.expanduser("~"))
        treffer = []
        for z in (r.stdout or "").splitlines():
            m = re.match(r"^(?P<name>[^:]+?):\s+(?P<ziel>\S+).*?-\s+(?P<rest>.+)$", z.strip())
            if not m:
                continue
            name, ziel, rest = m.group("name").strip(), m.group("ziel"), m.group("rest")
            if "mcp.facebook.com" in ziel or re.search(r"facebook ads|meta ads", name, re.I):
                stand = "verbunden" if "Connected" in rest else "anmelden" if "authentication" in rest.lower() else "fehler"
                treffer.append({"name": name, "ziel": ziel, "stand": stand, "praefix": tool_praefix(name)})
        rang = {"verbunden": 2, "anmelden": 1, "fehler": 0}
        treffer.sort(key=lambda t: -rang[t["stand"]])
        _ZU.update(mcp=treffer, mcp_zeit=time.time())
    except Exception as x:
        _ZU.update(mcp=[{"name": "?", "stand": "fehler", "meldung": str(x), "praefix": None}], mcp_zeit=time.time())
    finally:
        _ZU["mcp_laeuft"] = False


def tool_praefix(name):
    """Name in `claude mcp list` → Präfix der Tools. Connectoren aus claude.ai heißen dort „claude.ai <Name>“."""
    if name.startswith("claude.ai "):
        return "mcp__claude_ai_" + re.sub(r"[^A-Za-z0-9_-]", "_", name[len("claude.ai "):]) + "__"
    return "mcp__" + re.sub(r"[^A-Za-z0-9_-]", "_", name) + "__"


def meta_stand(frisch=False):
    with _LOCK:
        if (frisch or _ZU["mcp"] is None or time.time() - _ZU["mcp_zeit"] > 300) and not _ZU["mcp_laeuft"] and finde_cli():
            _ZU["mcp_laeuft"] = True
            threading.Thread(target=_mcp_pruefen, daemon=True).start()
    t = _ZU["mcp"]
    if t is None or (_ZU["mcp_laeuft"] and not t):
        return {"stand": "pruefe", "meldung": "Prüfe die Verbindung zu Meta … (dauert bis zu einer halben Minute)"}
    if not t:
        return {"stand": "fehlt", "meldung": "Meta-Ads ist noch nicht mit Claude verbunden."}
    b = t[0]
    return {"stand": b["stand"], "server": b["name"], "praefix": b["praefix"],
            "meldung": {"verbunden": f"Verbunden über „{b['name']}“", "anmelden": f"„{b['name']}“ ist eingetragen, die Anmeldung fehlt noch.",
                        "fehler": f"„{b['name']}“ antwortet nicht."}[b["stand"]], "pruefe": _ZU["mcp_laeuft"]}


def claude_anmelden():
    cli = finde_cli()
    if not cli:
        subprocess.run(["open", "https://claude.ai/download"])
        return {"ok": True, "meldung": "Die Download-Seite ist offen. Nach der Installation hier „Neu prüfen“."}
    _ZU["claude_zeit"] = 0
    r = terminal(f"clear && echo 'Anmeldung bei Claude: Gleich öffnet sich der Browser. Dort mit deinem eigenen Konto anmelden.' && {shlex.quote(cli)} auth login")
    return {**r, "meldung": "Im Terminal läuft die Anmeldung. Danach hier „Neu prüfen“."}


def meta_verbinden():
    cli = finde_cli()
    st = meta_stand()
    if st["stand"] in ("fehlt", "fehler") or not st.get("server"):
        subprocess.run([cli, "mcp", "remove", EIGENER_NAME, "--scope", "user"], capture_output=True, text=True, timeout=60, env=umgebung())
        r = subprocess.run([cli, "mcp", "add", "--transport", "http", "--scope", "user", EIGENER_NAME, META_URL],
                           capture_output=True, text=True, timeout=60, env=umgebung())
        if r.returncode != 0:
            return {"ok": False, "fehler": "Eintragen ging nicht: " + (r.stderr or r.stdout or "").strip()[:300]}
        server = EIGENER_NAME
    else:
        server = st["server"]
    if server.startswith("claude.ai "):
        subprocess.run(["open", "https://claude.ai/settings/connectors"])
        return {"ok": True, "meldung": "Der Connector kommt aus claude.ai. Die Einstellungen sind offen: bei „Facebook ads“ auf Verbinden. Danach hier „Neu prüfen“."}
    hinweis = (f"Meta-Ads verbinden: Gleich startet Claude. Tippe /mcp, wähle „{server}“ und dann „Authenticate“. "
               "Im Browser mit deinem Facebook-Konto anmelden, das die Werbekonten sieht, danach Claude mit /exit schließen.")
    _ZU["mcp_zeit"] = 0
    r = terminal(f"cd ~ && clear && echo {shlex.quote(hinweis)} && {shlex.quote(cli)}")
    return {**r, "meldung": "Im Terminal: /mcp, „" + server + "“ wählen, „Authenticate“. Danach hier „Neu prüfen“."}


# ---------------- Claude-Läufe ----------------
def auftrag(name, **werte):
    t = open(os.path.join(AUFTRAEGE, "gemeinsam.md"), encoding="utf-8").read() + "\n\n" + open(os.path.join(AUFTRAEGE, name + ".md"), encoding="utf-8").read()
    for k, v in werte.items():
        t = t.replace("{" + k + "}", v)
    return t


def claude_lauf(prompt, cwd, modell, job=None, schritt=""):
    """claude -p ohne Fenster, nur Lese-Tools. Gibt (session_id, ergebnis_text, fehler) zurück."""
    st = meta_stand()
    for _ in range(100):  # Prüfung läuft noch (z. B. direkt nach dem Start): bis zu 200 s warten
        if st["stand"] != "pruefe" and not _ZU["mcp_laeuft"]:
            break
        time.sleep(2)
        st = meta_stand()
    praefix = st.get("praefix")
    if not praefix or st["stand"] != "verbunden":
        return None, None, "Meta-Ads ist nicht verbunden: " + st.get("meldung", "")
    erlaubt = ["ToolSearch", "Read", "Grep"] + [praefix + t for t in LESE_TOOLS]
    sid = str(uuid.uuid4())
    cmd = [finde_cli(), "-p", prompt, "--output-format", "stream-json", "--verbose", "--model", modell, "--session-id", sid,
           "--permission-mode", "dontAsk", "--allowedTools", ",".join(erlaubt), "--max-turns", "80"]
    log("Lauf", schritt, sid)
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=umgebung())
    ergebnis, fehler, aufrufe = None, None, 0
    for z in p.stdout:
        try:
            e = json.loads(z)
        except Exception:
            continue
        if e.get("type") == "assistant":
            for c in (e.get("message") or {}).get("content") or []:
                if c.get("type") == "tool_use":
                    aufrufe += 1
                    if job:
                        job["detail"] = f"{schritt}: {aufrufe} Aufrufe ({c.get('name', '').split('__')[-1]})"
        elif e.get("type") == "result":
            ergebnis = e.get("result")
            if e.get("is_error"):
                fehler = ergebnis or e.get("subtype")
            if job is not None:
                job["kosten"] = round(job.get("kosten", 0) + (e.get("total_cost_usd") or 0), 3)
    p.wait()
    if p.returncode != 0 and not fehler:
        fehler = (p.stderr.read() or "").strip()[-400:] or f"Claude endete mit Code {p.returncode}"
    return sid, ergebnis, fehler


def konten_holen():
    os.makedirs(DATEN, exist_ok=True)
    sid, erg, fehler = claude_lauf(auftrag("konten", CONV_ID=konv_id()), DATEN, MODELL_KLEIN, schritt="Konten")
    if fehler:
        return {"ok": False, "fehler": fehler}
    m = re.search(r"\[.*\]", erg or "", re.S)
    try:
        return {"ok": True, "konten": json.loads(m.group(0)) if m else []}
    except Exception:
        return {"ok": False, "fehler": "Die Antwort war keine Kontenliste: " + (erg or "")[:300]}


def konv_id():
    return "".join(random.choice(string.ascii_letters + string.digits) for _ in range(20))


def py(skript, *args):
    r = subprocess.run([sys.executable, os.path.join(SKRIPTE, skript), *args], capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError(f"{skript}: " + (r.stderr or r.stdout).strip()[-500:])
    return r.stdout.strip()


JOBS = {}


def projekt_ordner(name):
    slug = re.sub(r"[^a-z0-9äöüß_-]+", "-", name.lower()).strip("-") or "analyse"
    return slug, os.path.join(DATEN, slug)


def abruf(job, slug, name, konten, aktualisieren):
    P = os.path.join(DATEN, slug)
    os.makedirs(os.path.join(P, "roh"), exist_ok=True)
    meta_p = os.path.join(P, "projekt.json")
    info = json.load(open(meta_p)) if os.path.exists(meta_p) else {"name": name, "konten": konten, "erstellt": time.strftime("%Y-%m-%d %H:%M")}
    info.update(name=name or info["name"], konten=konten or info["konten"])
    konten = info["konten"]
    conv = konv_id()
    try:
        if aktualisieren and os.path.exists(os.path.join(P, "daten.json")):
            bis = json.load(open(os.path.join(P, "daten.json")))["meta"].get("bis")
            seit = (date.fromisoformat(bis) - timedelta(days=3)).isoformat() if bis else None
        else:
            seit = None
        job.update(schritt="Ads abrufen", detail="Claude startet …")
        sid, _, f = claude_lauf(auftrag("stamm", CONV_ID=conv, KONTEN=", ".join(konten)), P, MODELL_ABRUF, job, "Ads")
        if f:
            raise RuntimeError(f)
        py("sammle.py", "--projekt", P, "--sitzung", sid)
        # Tageswerte je Kalendermonat (große Zeiträume liefert Meta still mit Nullen)
        stuecke = py("planung.py", "--projekt", P, "monate", "--konten", ",".join(konten), *(["--seit", seit] if seit else []))
        if stuecke:
            job.update(schritt="Tageswerte abrufen", detail=f"{len(stuecke.splitlines())} Monate")
            sid, _, f = claude_lauf(auftrag("tage", CONV_ID=conv, STUECKE=stuecke), P, MODELL_ABRUF, job, "Tageswerte")
            if f:
                raise RuntimeError(f)
            py("sammle.py", "--projekt", P, "--sitzung", sid)
        # Lücken gezielt nachholen, einmal
        stuecke = py("planung.py", "--projekt", P, "nachholen", "--konten", ",".join(konten))
        if stuecke:
            job.update(schritt="Lücken nachholen", detail=f"{len(stuecke.splitlines())} Aufrufe")
            sid, _, f = claude_lauf(auftrag("nachholen", CONV_ID=conv, STUECKE=stuecke), P, MODELL_ABRUF, job, "Lücken")
            if f:
                raise RuntimeError(f)
            py("sammle.py", "--projekt", P, "--sitzung", sid)
        G = json.load(open(os.path.join(P, "roh_gesammelt.json")))
        fehlen = {}
        for e in G["stamm"].values():
            c = str(e.get("creative_id") or "")
            alt = G["creatives"].get(c)
            unvollstaendig = alt is None or ("object_story_spec" not in alt and not (alt.get("asset_feed_spec") or {}).get("link_urls"))
            if c and unvollstaendig and str(e.get("account_id")) in konten:
                fehlen.setdefault(str(e.get("account_id")), set()).add(c)
        if fehlen:
            pakete = [ids[i:i + 50] for ids in (sorted(v) for v in fehlen.values()) for i in range(0, len(ids), 50)]
            job.update(schritt="Creatives abrufen", detail=f"{sum(map(len, pakete))} Creatives")
            sid, _, f = claude_lauf(auftrag("creatives", CONV_ID=conv, PAKETE="\n".join(json.dumps(p) for p in pakete)), P, MODELL_ABRUF, job, "Creatives")
            if f:
                raise RuntimeError(f)
            py("sammle.py", "--projekt", P, "--sitzung", sid)
            G = json.load(open(os.path.join(P, "roh_gesammelt.json")))
        vfehlen = {}
        konto_von = {str(e.get("creative_id")): str(e.get("account_id")) for e in G["stamm"].values()}
        for cid, c in G["creatives"].items():
            k = konto_von.get(cid)
            if k not in konten:
                continue
            ids = [c.get("video_id")] + [v.get("video_id") for v in (c.get("asset_feed_spec") or {}).get("videos") or []]
            for v in ids:
                if v and str(v) not in G["videos"]:
                    vfehlen.setdefault(k, set()).add(str(v))
        if vfehlen:
            pakete = [{"ad_account_id": k, "video_ids": ids[i:i + 50]} for k, v in vfehlen.items() for ids in [sorted(v)] for i in range(0, len(ids), 50)]
            job.update(schritt="Videos abrufen", detail=f"{sum(len(p['video_ids']) for p in pakete)} Videos")
            sid, _, f = claude_lauf(auftrag("videos", CONV_ID=conv, PAKETE="\n".join(json.dumps(p) for p in pakete)), P, MODELL_ABRUF, job, "Videos")
            if f:
                raise RuntimeError(f)
            py("sammle.py", "--projekt", P, "--sitzung", sid)
        job.update(schritt="Analyse bauen", detail="")
        job["bericht"] = py("aufbereiten.py", "--projekt", P, "--konten", ",".join(konten))
        py("baue_seite.py", "--projekt", P, "--titel", "Meta-Ads-Analyse · " + info["name"])
        info["aktualisiert"] = time.strftime("%Y-%m-%d %H:%M")
        json.dump(info, open(meta_p, "w"), ensure_ascii=False, indent=1)
        job.update(status="fertig", schritt="Fertig", url=f"/p/{slug}/")
    except Exception as x:
        log("Fehler", x)
        job.update(status="fehler", fehler=str(x)[:600])


def projekte():
    out = []
    for p in sorted(glob.glob(os.path.join(DATEN, "*", "projekt.json"))):
        try:
            i = json.load(open(p))
        except Exception:
            continue
        slug = os.path.basename(os.path.dirname(p))
        out.append({**i, "slug": slug, "fertig": os.path.exists(os.path.join(os.path.dirname(p), "analyse.html"))})
    return sorted(out, key=lambda i: i.get("aktualisiert") or "", reverse=True)


# ---------------- HTTP ----------------
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def antwort(self, code, daten, typ="application/json; charset=utf-8"):
        b = daten if isinstance(daten, bytes) else (json.dumps(daten, ensure_ascii=False).encode() if not isinstance(daten, str) else daten.encode())
        self.send_response(code)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def datei(self, pfad):
        typ = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
               ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".mp4": "video/mp4", ".svg": "image/svg+xml"}.get(os.path.splitext(pfad)[1].lower(), "application/octet-stream")
        if not os.path.isfile(pfad):
            return self.antwort(404, {"fehler": "nicht gefunden"})
        groesse = os.path.getsize(pfad)
        m = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range") or "")
        if not m or (not m.group(1) and not m.group(2)):
            if groesse > 8 * 1024 * 1024:  # große Medien gestreamt, Sprünge im Video brauchen Range
                self.send_response(200)
                self.send_header("Content-Type", typ); self.send_header("Content-Length", str(groesse)); self.send_header("Accept-Ranges", "bytes")
                self.end_headers()
                with open(pfad, "rb") as f:
                    shutil.copyfileobj(f, self.wfile, 1024 * 1024)
                return
            return self.antwort(200, open(pfad, "rb").read(), typ)
        if m.group(1):
            a, b = int(m.group(1)), int(m.group(2)) if m.group(2) else groesse - 1
        else:
            a, b = max(0, groesse - int(m.group(2))), groesse - 1
        b = min(b, groesse - 1)
        if a > b:
            self.send_response(416); self.send_header("Content-Range", f"bytes */{groesse}"); self.end_headers(); return
        with open(pfad, "rb") as f:
            f.seek(a)
            daten = f.read(b - a + 1)
        self.send_response(206)
        self.send_header("Content-Type", typ); self.send_header("Content-Length", str(len(daten)))
        self.send_header("Content-Range", f"bytes {a}-{b}/{groesse}"); self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        self.wfile.write(daten)

    def koerper(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return {}

    def do_GET(self):
        u = urlsplit(self.path).path
        if u in ("/", "/index.html"):
            return self.datei(os.path.join(HIER, "ui", "index.html"))
        if u == "/api/stand":
            return self.antwort(200, {"claude": claude_stand(), "meta": meta_stand(), "projekte": projekte(), "daten": DATEN})
        if u.startswith("/api/job/"):
            j = JOBS.get(u.rsplit("/", 1)[1])
            return self.antwort(200 if j else 404, j or {"fehler": "unbekannt"})
        m = re.match(r"^/p/([^/]+)/(.*)$", u)
        if m:
            slug, rest = m.group(1), unquote(m.group(2)) or "analyse.html"
            basis = os.path.realpath(os.path.join(DATEN, slug))
            ziel = os.path.realpath(os.path.join(basis, rest))
            if not ziel.startswith(basis + os.sep) or rest.startswith(("roh", ".")) or rest in ("roh_gesammelt.json",):
                return self.antwort(403, {"fehler": "nicht erlaubt"})
            return self.datei(ziel)
        self.antwort(404, {"fehler": "nicht gefunden"})

    def do_POST(self):
        if self.headers.get("Origin") not in (None, f"http://127.0.0.1:{self.server.server_port}", f"http://localhost:{self.server.server_port}"):
            return self.antwort(403, {"fehler": "fremde Herkunft"})
        u, k = urlsplit(self.path).path, self.koerper()
        if u == "/api/pruefen":
            claude_stand(True); meta_stand(True)
            return self.antwort(200, {"ok": True})
        if u == "/api/claude/anmelden":
            return self.antwort(200, claude_anmelden())
        if u == "/api/meta/verbinden":
            return self.antwort(200, meta_verbinden())
        if u == "/api/konten":
            return self.antwort(200, konten_holen())
        if u == "/api/abruf":
            name = (k.get("name") or "").strip()
            if k.get("slug"):
                slug, P = k["slug"], os.path.join(DATEN, k["slug"])
                if not os.path.isdir(P):
                    return self.antwort(404, {"fehler": "Analyse nicht gefunden"})
            else:
                if not name or not k.get("konten"):
                    return self.antwort(400, {"fehler": "Name und mindestens ein Werbekonto nötig"})
                slug, P = projekt_ordner(name)
            if any(j["slug"] == slug and j["status"] == "laeuft" for j in JOBS.values()):
                return self.antwort(409, {"fehler": "Für diese Analyse läuft schon ein Abruf."})
            jid = uuid.uuid4().hex[:10]
            JOBS[jid] = {"id": jid, "slug": slug, "status": "laeuft", "schritt": "Start", "detail": "", "start": time.time(), "kosten": 0}
            threading.Thread(target=abruf, args=(JOBS[jid], slug, name, [str(x) for x in k.get("konten") or []], bool(k.get("slug")) and not k.get("voll")), daemon=True).start()
            return self.antwort(200, {"ok": True, "job": jid})
        self.antwort(404, {"fehler": "nicht gefunden"})


def main():
    global LEISE
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("META_ANALYSE_PORT") or 8812))
    ap.add_argument("--leise", action="store_true")
    a = ap.parse_args()
    LEISE = a.leise
    os.makedirs(DATEN, exist_ok=True)
    meta_stand()
    s = ThreadingHTTPServer(("127.0.0.1", a.port), H)
    log(f"Meta-Ads-Analyse läuft auf http://127.0.0.1:{a.port}/  Daten: {DATEN}")
    s.serve_forever()


if __name__ == "__main__":
    main()
