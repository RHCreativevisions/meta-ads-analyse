#!/usr/bin/env python3
"""Plant die Tageswert-Abrufe und findet Lücken (seit 28.11.2026).

Hintergrund: Meta liefert Tageswerte über lange Zeiträume oder viele Ads still unvollständig. Die Zeilen sind da, stehen
aber auf 0, ohne Cursor und ohne Hinweis (gemessen: Gesamtlaufzeit eines Kontos mit 44 Ads, nur Juli kam an). Deshalb:
Tageswerte immer je Kalendermonat abrufen und danach je Ad gegen den Gesamtwert (Stammdaten, date_preset maximum) prüfen.

  python3 planung.py --projekt <dir> monate  [--konten 1,2] [--seit 2026-11-01]   Zeilen für auftraege/tage.md
  python3 planung.py --projekt <dir> luecken [--konten 1,2]                       Bericht, was fehlt
  python3 planung.py --projekt <dir> nachholen [--konten 1,2]                     Zeilen für auftraege/nachholen.md

Ausgabe von monate/nachholen: eine JSON-Zeile je Aufruf, leer = nichts zu tun.
"""
import argparse, json, os, sys
from datetime import date, timedelta

TOLERANZ_EUR, TOLERANZ_ANTEIL = 0.5, 0.01


def geld(v):
    if isinstance(v, dict):
        v = v.get("value")
    try:
        return float(v or 0)
    except Exception:
        return 0.0


def monate(von, bis):
    """[(since, until)] je Kalendermonat zwischen zwei Daten."""
    out, d = [], date(von.year, von.month, 1)
    while d <= bis:
        n = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        out.append((max(d, von).isoformat(), min(n - timedelta(days=1), bis).isoformat()))
        d = n
    return out


def grenze(heute=None):
    """Ältester Tag, für den Meta noch Tageswerte liefert (Insights reichen 37 Monate zurück), auf den Monatsersten gerundet."""
    h = heute or date.today()
    m = h.year * 12 + h.month - 1 - 36  # 37 Monate inklusive des laufenden
    return date(m // 12, m % 12 + 1, 1)


def lade(P):
    return json.load(open(os.path.join(P, "roh_gesammelt.json"), encoding="utf-8"))


def luecken(G, konten=None):
    """Ads, deren Tageswerte nicht den Gesamtwert ergeben: [{id, konto, name, gesamt, tage, angelegt, adset_id}]"""
    summe = {}
    for e in G["ad_tage"].values():
        summe[e["id"]] = summe.get(e["id"], 0.0) + geld(e.get("amount_spent"))
    out = []
    for i, e in G["stamm"].items():
        k = str(e.get("account_id"))
        if konten and k not in konten:
            continue
        if (e.get("created_time") or "9")[:10] < grenze().isoformat():
            continue  # älter als Metas Fenster: der Gesamtwert enthält Tage, die es als Tageswert nicht mehr gibt
        ges, t = geld(e.get("amount_spent")), summe.get(i, 0.0)
        if ges - t > max(TOLERANZ_EUR, ges * TOLERANZ_ANTEIL):
            out.append({"id": i, "konto": k, "name": e.get("name"), "gesamt": round(ges, 2), "tage": round(t, 2),
                        "angelegt": (e.get("created_time") or "")[:10], "adset_id": str(e.get("adset_id") or "")})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--projekt", required=True)
    ap.add_argument("was", choices=["monate", "luecken", "nachholen"])
    ap.add_argument("--konten", default="")
    ap.add_argument("--seit")
    a = ap.parse_args()
    P = os.path.abspath(os.path.expanduser(a.projekt))
    G = lade(P)
    konten = {k for k in a.konten.split(",") if k} or {str(e.get("account_id")) for e in G["stamm"].values()}
    heute = date.today()
    if a.was == "monate":
        for k in sorted(konten):
            ads = [e for e in G["stamm"].values() if str(e.get("account_id")) == k and geld(e.get("amount_spent")) > 0]
            if not ads:
                continue
            start = date.fromisoformat(a.seit) if a.seit else min(date.fromisoformat(e["created_time"][:10]) for e in ads)
            for s, u in monate(max(start, grenze(heute)), heute):
                print(json.dumps({"ad_account_id": k, "time_range": {"since": s, "until": u}}))
    elif a.was == "luecken":
        l = luecken(G, konten)
        fehl = sum(x["gesamt"] - x["tage"] for x in l)
        print(f"{len(l)} Ads mit Lücken, zusammen {fehl:.2f} fehlendes Budget")
        for x in sorted(l, key=lambda x: x["tage"] - x["gesamt"])[:40]:
            print(f"  {x['konto']}  {x['name'][:50]:50s} gesamt {x['gesamt']:9.2f}  Tage {x['tage']:9.2f}")
    else:
        l = luecken(G, konten)
        je_konto = {}
        for x in l:
            je_konto.setdefault(x["konto"], []).append(x)
        for k, xs in sorted(je_konto.items()):
            start = min(date.fromisoformat(x["angelegt"]) for x in xs if x["angelegt"]) if any(x["angelegt"] for x in xs) else heute - timedelta(days=365)
            for s, u in monate(max(start, grenze(heute)), heute):
                ids = [x["id"] for x in xs if not x["angelegt"] or x["angelegt"] <= u]
                sets = sorted({x["adset_id"] for x in xs if x["adset_id"] and (not x["angelegt"] or x["angelegt"] <= u)})
                for i in range(0, len(ids), 500):
                    z = {"ad_account_id": k, "time_range": {"since": s, "until": u}, "object_ids": ids[i:i + 500]}
                    if i == 0 and sets:
                        z["adsets"] = sets
                    print(json.dumps(z))


if __name__ == "__main__":
    main()
