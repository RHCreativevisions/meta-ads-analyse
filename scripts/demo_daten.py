#!/usr/bin/env python3
"""Erzeugt erfundene Beispieldaten (keine echten Konten, keine echten Zahlen) als <projekt>/daten.json.

  python3 demo_daten.py --projekt /tmp/demo [--seed 7] && python3 baue_seite.py --projekt /tmp/demo --titel "Demo"
"""
import argparse, json, math, os, random
from datetime import date, timedelta

THEMEN = ["Preis-Check", "Ratgeber", "Kundenstimme", "Vorher-Nachher", "Ranking", "Erklärung", "Angebot", "Behind the Scenes"]
EINSTIEGE = ["Zahl oder Fakt vor Ort", "Neugierfrage", "Lebenslage direkt angesprochen", "„Du willst …“", "These gegen die Erwartung"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--projekt", required=True)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--start", default="2026-06-01", help="erster Tag (JJJJ-MM-TT)")
    ap.add_argument("--tage", type=int, default=150, help="Laufzeit in Tagen, z. B. 1000 für ein Konto mit mehreren Jahren")
    a = ap.parse_args()
    R = random.Random(a.seed)
    P = os.path.abspath(os.path.expanduser(a.projekt))
    os.makedirs(P, exist_ok=True)
    start, tage_n = date.fromisoformat(a.start), a.tage
    konten = [{"id": "demo-konto-1", "name": "Beispiel GmbH"}, {"id": "demo-konto-2", "name": "Muster & Co"}]
    ads, tage, adset_tage = [], [], {}
    n = 0
    for ki, k in enumerate(konten):
        for c in range(3):
            kamp = f"{['Leads', 'Recruiting', 'Ratgeber'][c]} | Welle {c + 1}"
            for s in range(2):
                adset = f"demo-adset-{ki}{c}{s}"
                for j in range(R.randint(3, 6) * max(1, tage_n // 300)):
                    n += 1
                    video = R.random() < .65
                    beginn = R.randint(0, tage_n - 30)
                    dauer = R.randint(14, min(tage_n - beginn, 200))
                    hook0, hold0 = R.uniform(.12, .42), R.uniform(.18, .6)
                    drift = R.uniform(-.25, .1)
                    laenge = R.choice([18, 24, 32, 45, 58]) if video else None
                    ad = {"id": f"demo-ad-{n:03d}", "name": f"{'V' if video else 'S'}{n:02d} | {R.choice(THEMEN)}", "konto": k["id"],
                          "kampagne": kamp, "kampagne_id": f"demo-kamp-{ki}{c}", "adset": f"Zielgruppe {s + 1}", "adset_id": adset,
                          "angelegt": (start + timedelta(days=max(0, beginn - 2))).isoformat(), "status": "ACTIVE" if beginn + dauer >= tage_n - 3 else "PAUSED",
                          "aktiv": beginn + dauer >= tage_n - 3, "format": "video" if video else "static", "creative_id": f"demo-cr-{n:03d}",
                          "video_id": f"demo-vid-{n:03d}" if video else None, "laenge": laenge, "titel": R.choice(THEMEN),
                          "text": "Erfundener Beispieltext für die Vorschau.", "ziel": R.choice(["beispiel.de/angebot", "beispiel.de/ratgeber", "beispiel.de/termin"])}
                    if video:
                        ad["einstieg"] = R.choice(EINSTIEGE)
                    ads.append(ad)
                    for d in range(beginn, min(tage_n, beginn + dauer)):
                        if R.random() < .08:
                            continue
                        alter = (d - beginn) / max(1, dauer)
                        sp = round(R.uniform(3, 18) * (1 + .5 * math.sin(d / 9)), 2)
                        im = int(sp * R.uniform(60, 110))
                        hook = max(.05, hook0 * (1 + drift * alter) * R.uniform(.85, 1.15))
                        hold = max(.05, hold0 * (1 + drift * alter) * R.uniform(.85, 1.15))
                        p3 = int(im * hook) if video else 0
                        th = int(p3 * hold)
                        pl = int(im * .9) if video else 0
                        cpvv = round(sp / p3, 2) if p3 else 0
                        p25 = int(p3 * R.uniform(.45, .7)); p50 = int(p25 * R.uniform(.5, .75)); p75 = int(p50 * R.uniform(.55, .8))
                        p95 = int(p75 * R.uniform(.6, .85)); p100 = int(p95 * R.uniform(.8, .95))
                        kl = int(im * R.uniform(.004, .022)); lpv = int(kl * R.uniform(.6, .9)); le = sum(R.random() < .07 for _ in range(lpv))
                        dt = (start + timedelta(days=d)).isoformat()
                        tage.append([ad["id"], dt, sp, im, cpvv, pl, p25 if video else 0, p50 if video else 0, p75 if video else 0,
                                     p95 if video else 0, p100 if video else 0, th, R.randint(2, 9) if video else 0, kl, lpv, le])
                        if video:
                            x = adset_tage.setdefault((adset, dt), [adset, dt, 0, 0])
                            x[2] += p3; x[3] += im
    tage.sort(key=lambda r: (r[1], r[0]))
    meta = {"erstellt": (start + timedelta(days=tage_n + 30)).isoformat() + "T12:00:00", "konten": konten, "waehrung": "EUR", "von": tage[0][1], "bis": tage[-1][1], "luecken": [], "demo": True}
    json.dump({"meta": meta, "ads": ads, "tage": tage, "adset_tage": sorted(adset_tage.values(), key=lambda r: (r[1], r[0]))},
              open(os.path.join(P, "daten.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"Demo: {len(ads)} Ads, {len(tage)} Tageszeilen → {P}/daten.json")


if __name__ == "__main__":
    main()
