#!/usr/bin/env python3
"""Sammelt die Antworten des Meta-Ads-MCP aus einer Claude-Code-Sitzung (Protokoll, Subagenten, ausgelagerte
Tool-Ergebnisse) und aus <projekt>/roh/*.json in <projekt>/roh_gesammelt.json.

  python3 sammle.py --projekt ~/Meta-Ads-Analyse/<name>              # aktuelle (zuletzt geänderte) Sitzung
  python3 sammle.py --projekt <dir> --sitzung <session-id> [...]      # bestimmte Sitzung(en)

Mehrfach aufrufen ist sicher: Bestehende Daten werden ergänzt, gleiche Zeilen (Ad + Tag) durch die neuere ersetzt.
Erkannt wird nach Inhalt, nicht nach Aufruf:
  Stammdaten Ad      Zeile mit created_time und adset_id
  Tageswert Ad       date_start == date_stop, ohne created_time, ohne 3_second_video_plays
  Tageswert Gruppe   date_start == date_stop mit 3_second_video_plays
  Creatives          creatives / ad_creatives
  Videos             ad_videos
  Werbekonten        ad_accounts
"""
import argparse, glob, json, os, sys

PROJEKTE = os.path.expanduser("~/.claude/projects")


def finde_sitzungen(ids):
    if ids:
        out = []
        for sid in ids:
            treffer = glob.glob(os.path.join(PROJEKTE, "*", sid + ".jsonl"))
            if not treffer:
                sys.exit(f"Sitzung {sid} nicht gefunden unter {PROJEKTE}")
            out += treffer
        return out
    alle = glob.glob(os.path.join(PROJEKTE, "*", "*.jsonl"))
    if not alle:
        sys.exit("Keine Sitzungsprotokolle gefunden.")
    return [max(alle, key=os.path.getmtime)]


def texte_aus_jsonl(pfad):
    for line in open(pfad, encoding="utf-8", errors="replace"):
        if "ad_entities" not in line and "creatives" not in line and "ad_videos" not in line and "ad_accounts" not in line:
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        m = o.get("message") or {}
        c = m.get("content") if isinstance(m, dict) else None
        if not isinstance(c, list):
            continue
        for x in c:
            if not isinstance(x, dict) or x.get("type") != "tool_result":
                continue
            t = x.get("content")
            if isinstance(t, list):
                t = "".join(y.get("text", "") for y in t if isinstance(y, dict))
            if isinstance(t, str):
                yield t


def json_objekte(text):
    """Ein Tool-Ergebnis kann reines JSON sein oder eine Liste von Text-Blöcken mit JSON darin."""
    text = text.strip()
    if not text.startswith(("{", "[")):
        i = text.find("{")
        if i < 0:
            return
        text = text[i:]
    try:
        o = json.loads(text)
    except Exception:
        return
    if isinstance(o, list):
        for y in o:
            if isinstance(y, dict) and isinstance(y.get("text"), str):
                yield from json_objekte(y["text"])
            elif isinstance(y, dict):
                yield y
    elif isinstance(o, dict):
        yield o


def lade(pfad, default):
    if os.path.exists(pfad):
        with open(pfad, encoding="utf-8") as f:
            return json.load(f)
    return default


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--projekt", required=True)
    ap.add_argument("--sitzung", nargs="*", default=None, help="Session-IDs, leer = zuletzt geänderte Sitzung")
    a = ap.parse_args()
    projekt = os.path.abspath(os.path.expanduser(a.projekt))
    os.makedirs(os.path.join(projekt, "roh"), exist_ok=True)
    ziel = os.path.join(projekt, "roh_gesammelt.json")
    G = lade(ziel, {"stamm": {}, "ad_tage": {}, "adset_tage": {}, "creatives": {}, "videos": {}, "konten": {}, "quellen": []})

    quellen = []  # (mtime, name, text)
    for s in finde_sitzungen(a.sitzung):
        ordner = s[:-6]
        dateien = [s] + glob.glob(os.path.join(ordner, "subagents", "*.jsonl"))
        for d in dateien:
            for t in texte_aus_jsonl(d):
                quellen.append((os.path.getmtime(d), d, t))
        for d in glob.glob(os.path.join(ordner, "**", "*"), recursive=True):
            if os.path.isfile(d) and not d.endswith(".jsonl") and os.path.getsize(d) < 200 * 1024 * 1024:
                try:
                    t = open(d, encoding="utf-8", errors="replace").read()
                except Exception:
                    continue
                if "ad_entities" in t or "ad_videos" in t or "creatives" in t:
                    quellen.append((os.path.getmtime(d), d, t))
        G["quellen"].append(os.path.basename(s)[:-6])
    for d in sorted(glob.glob(os.path.join(projekt, "roh", "*.json"))):
        quellen.append((os.path.getmtime(d), d, open(d, encoding="utf-8").read()))
    quellen.sort(key=lambda q: q[0])

    z = {"stamm": 0, "ad_tage": 0, "adset_tage": 0, "creatives": 0, "videos": 0, "konten": 0}
    for _, _, text in quellen:
        for r in json_objekte(text):
            ents = r.get("ad_entities")
            if isinstance(ents, str):
                try:
                    ents = json.loads(ents)
                except Exception:
                    ents = None
            for e in ents or []:
                if not isinstance(e, dict) or "id" not in e:
                    continue
                if "created_time" in e and "adset_id" in e:
                    alt = G["stamm"].get(e["id"], {})
                    alt.update({k: v for k, v in e.items() if v is not None})
                    G["stamm"][e["id"]] = alt; z["stamm"] += 1
                elif e.get("date_start") and e.get("date_start") == e.get("date_stop") and "created_time" not in e:
                    key = e["id"] + "|" + e["date_start"]
                    if "3_second_video_plays" in e:
                        G["adset_tage"][key] = e; z["adset_tage"] += 1
                    else:
                        G["ad_tage"][key] = e; z["ad_tage"] += 1
            for k in ("creatives", "ad_creatives"):
                for c in r.get(k) or []:
                    if isinstance(c, dict) and c.get("id"):
                        G["creatives"][c["id"]] = c; z["creatives"] += 1
            for v in r.get("ad_videos") or []:
                if isinstance(v, dict) and v.get("id"):
                    G["videos"][v["id"]] = v; z["videos"] += 1
            for k in r.get("ad_accounts") or []:
                if isinstance(k, dict) and k.get("ad_account_id"):
                    G["konten"][str(k["ad_account_id"])] = {"id": str(k["ad_account_id"]), "name": k.get("ad_account_name") or "",
                                                            "waehrung": k.get("currency")}
                    z["konten"] += 1
    G["quellen"] = sorted(set(G["quellen"]))
    with open(ziel, "w", encoding="utf-8") as f:
        json.dump(G, f, ensure_ascii=False)
    print("Gelesen (Treffer, inkl. Doppelte):", z)
    print("Bestand:", {k: len(v) for k, v in G.items() if isinstance(v, dict)}, "→", ziel)
    if not G["stamm"]:
        print("WARNUNG: keine Stammdaten (Abruf A) gefunden – ohne sie lassen sich die Tageswerte keinem Konto zuordnen.")


if __name__ == "__main__":
    main()
