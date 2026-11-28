#!/usr/bin/env python3
"""Macht aus <projekt>/roh_gesammelt.json die kompakte <projekt>/daten.json für die Analyse-Seite.

  python3 aufbereiten.py --projekt <dir>
      [--konten 123,456]                 nur diese Werbekonten
      [--name 123="Kunde A"]             Anzeigename eines Kontos überschreiben (mehrfach)
      [--anonym]                         Konten als „Konto 1, 2 …“ (für Vorführungen)
      [--einordnung einordnung.json]     {ad_id: {thema, einstieg, hook_text, segmente: [{start, ende, text}]}} aus den Transkripten
      [--medien medien.json]             {ad_id: {video: "pfad/oder/url.mp4", bild: "pfad/oder/url.jpg"}}

Standardmäßig liest es <projekt>/einordnung.json und <projekt>/medien.json, wenn vorhanden.
"""
import argparse, datetime, json, os, re, sys
from urllib.parse import urlsplit


def geld(v):
    if isinstance(v, dict):
        v = v.get("value")
    try:
        return round(float(v), 2) if v not in (None, "") else 0.0
    except Exception:
        return 0.0


def zahl(v):
    try:
        return int(float(v)) if v not in (None, "") else 0
    except Exception:
        return 0


def einheit(v):
    return v.get("unit") if isinstance(v, dict) else None


def ziel_url(c):
    urls = []
    afs = c.get("asset_feed_spec") or {}
    for l in afs.get("link_urls") or []:
        urls.append(l.get("website_url") or l.get("display_url"))
    oss = c.get("object_story_spec") or {}
    ld = oss.get("link_data") or {}
    urls.append(ld.get("link"))
    vd = oss.get("video_data") or {}
    urls.append(((vd.get("call_to_action") or {}).get("value") or {}).get("link"))
    for u in urls:
        if u:
            p = urlsplit(u)
            return (p.netloc + p.path).rstrip("/") or u
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--projekt", required=True)
    ap.add_argument("--konten", default="")
    ap.add_argument("--name", action="append", default=[])
    ap.add_argument("--anonym", action="store_true")
    ap.add_argument("--einordnung")
    ap.add_argument("--medien")
    a = ap.parse_args()
    P = os.path.abspath(os.path.expanduser(a.projekt))
    G = json.load(open(os.path.join(P, "roh_gesammelt.json"), encoding="utf-8"))
    nur = {k.strip() for k in a.konten.split(",") if k.strip()}
    namen = dict(x.split("=", 1) for x in a.name if "=" in x)
    pfad = lambda n, d: n or (os.path.join(P, d) if os.path.exists(os.path.join(P, d)) else None)
    einord = json.load(open(pfad(a.einordnung, "einordnung.json"))) if pfad(a.einordnung, "einordnung.json") else {}
    medien = json.load(open(pfad(a.medien, "medien.json"))) if pfad(a.medien, "medien.json") else {}

    stamm = {i: e for i, e in G["stamm"].items() if not nur or str(e.get("account_id")) in nur}
    if not stamm:
        sys.exit("Keine Stammdaten für die gewählten Konten.")
    crea, vids = G["creatives"], G["videos"]

    # Tageswerte
    tage, plays_je_ad, waehrung = [], {}, None
    for e in G["ad_tage"].values():
        if e["id"] not in stamm:
            continue
        sp, im = geld(e.get("amount_spent")), zahl(e.get("impressions"))
        if not sp and not im:
            continue
        waehrung = waehrung or einheit(e.get("amount_spent"))
        cpvv = geld(e.get("cost_per_video_view"))
        pl = zahl(e.get("video_play_actions"))
        plays_je_ad[e["id"]] = plays_je_ad.get(e["id"], 0) + pl
        tage.append([e["id"], e["date_start"], sp, im, cpvv, pl,
                     zahl(e.get("video_p25_watched_actions")), zahl(e.get("video_p50_watched_actions")),
                     zahl(e.get("video_p75_watched_actions")), zahl(e.get("video_p95_watched_actions")),
                     zahl(e.get("video_p100_watched_actions")), zahl(e.get("video_thruplay_watched_actions")),
                     zahl(e.get("video_avg_time_watched_actions")), zahl(e.get("link_click")),
                     zahl(e.get("landing_page_view")), zahl(e.get("lead"))])
    tage.sort(key=lambda r: (r[1], r[0]))
    adsets = {e.get("adset_id") for e in stamm.values()}
    adset_tage = sorted([[e["id"], e["date_start"], zahl(e.get("3_second_video_plays")), zahl(e.get("impressions"))]
                         for e in G["adset_tage"].values() if e["id"] in adsets and zahl(e.get("impressions"))], key=lambda r: (r[1], r[0]))

    # Ads
    mit_tagen = {r[0] for r in tage}
    ads = []
    for i, e in stamm.items():
        if i not in mit_tagen:
            continue
        c = crea.get(str(e.get("creative_id")), {})
        afs = c.get("asset_feed_spec") or {}
        vid = c.get("video_id") or next((v.get("video_id") for v in afs.get("videos") or [] if v.get("video_id")), None)
        v = vids.get(str(vid), {}) if vid else {}
        titel = c.get("title") or next((t.get("text") for t in afs.get("titles") or [] if t.get("text")), None) or v.get("title")
        text = c.get("body") or next((t.get("text") for t in afs.get("bodies") or [] if t.get("text")), None)
        ist_video = bool(vid) or plays_je_ad.get(i, 0) > 0
        o = {"id": i, "name": e.get("name") or i, "konto": str(e.get("account_id")), "kampagne": e.get("campaign_name") or "",
             "kampagne_id": str(e.get("campaign_id") or e.get("campaign_name") or ""), "adset": e.get("adset_name") or "",
             "adset_id": str(e.get("adset_id") or ""), "angelegt": (e.get("created_time") or "")[:10],
             "status": e.get("effective_status") or "", "aktiv": e.get("effective_status") == "ACTIVE",
             "format": "video" if ist_video else "static", "creative_id": str(e.get("creative_id") or ""),
             "video_id": str(vid) if vid else None, "laenge": float(v["length"]) if v.get("length") else None,
             "titel": titel, "text": (text or "")[:1200] or None, "ziel": ziel_url(c)}
        o.update({k: x for k, x in (einord.get(i) or {}).items() if k in ("thema", "einstieg", "hook_text", "segmente")})
        o.update({k: x for k, x in (medien.get(i) or {}).items() if k in ("video", "bild")})
        ads.append(o)

    kids = sorted({x["konto"] for x in ads})
    konten = []
    for n, k in enumerate(kids, 1):
        name = namen.get(k) or (G["konten"].get(k) or {}).get("name") or ("Konto " + k[-4:])
        konten.append({"id": k, "name": f"Konto {n}" if a.anonym else name})
    meta = {"erstellt": datetime.datetime.now().isoformat(timespec="seconds"), "konten": konten, "waehrung": waehrung or "EUR",
            "von": tage[0][1] if tage else None, "bis": tage[-1][1] if tage else None,
            "felder_tage": ["ad", "datum", "budget", "impressionen", "kosten_videoansicht", "plays", "p25", "p50", "p75", "p95", "p100",
                            "thruplays", "wiedergabe_s", "link_klicks", "zielseitenaufrufe", "leads"],
            "felder_adset_tage": ["adset", "datum", "plays_3s", "impressionen"]}
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from planung import luecken
    lk = luecken(G, set(kids))
    meta["luecken"] = [{"id": x["id"], "name": x["name"], "gesamt": x["gesamt"], "tage": x["tage"]} for x in lk]
    out = {"meta": meta, "ads": ads, "tage": tage, "adset_tage": adset_tage}
    with open(os.path.join(P, "daten.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    nv = sum(1 for x in ads if x["format"] == "video")
    ohne_l = sum(1 for x in ads if x["format"] == "video" and not x["laenge"])
    print(f"{len(ads)} Ads ({nv} Videos, {len(ads) - nv} Statics) in {len(konten)} Konten, {len(tage)} Tageszeilen "
          f"{meta['von']}–{meta['bis']}, {len(adset_tage)} Gruppen-Tage")
    print("Konten:", ", ".join(f"{k['name']} ({k['id']})" for k in konten))
    if ohne_l:
        print(f"Hinweis: {ohne_l} Videos ohne Länge (Abruf E fehlt oder Video nicht gefunden) – ohne Kurve in Sekunden.")
    fehlt_c = sum(1 for x in ads if x["creative_id"] and x["creative_id"] not in crea)
    if fehlt_c:
        print(f"Hinweis: {fehlt_c} Ads ohne Creative-Daten (Abruf D) – Titel, Text und Zielseite fehlen dort.")
    if lk:
        print(f"LÜCKEN: Bei {len(lk)} Ads ergeben die Tageswerte nicht den Gesamtwert, es fehlen "
              f"{sum(x['gesamt'] - x['tage'] for x in lk):.2f}. Nachholen: planung.py nachholen + auftraege/nachholen.md")
    ohne_adset = {x["adset_id"] for x in ads if x["format"] == "video"} - {r[0] for r in adset_tage}
    if ohne_adset:
        print(f"Hinweis: {len(ohne_adset)} Video-Anzeigengruppen ohne Tageswerte (Abruf C) – Hook-Rate dort nur geschätzt.")


if __name__ == "__main__":
    main()
