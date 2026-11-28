#!/usr/bin/env python3
"""Setzt <projekt>/daten.json in die Vorlage und schreibt <projekt>/analyse.html (eine Datei, Daten eingebettet).

  python3 baue_seite.py --projekt <dir> [--titel "Meta-Ads-Analyse Kunde X"] [--aus analyse.html]
"""
import argparse, html, json, os

HIER = os.path.dirname(os.path.abspath(__file__))
VORLAGE = os.path.join(os.path.dirname(HIER), "vorlage", "analyse.html")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--projekt", required=True)
    ap.add_argument("--titel", default="Meta-Ads-Analyse")
    ap.add_argument("--aus", default="analyse.html")
    a = ap.parse_args()
    P = os.path.abspath(os.path.expanduser(a.projekt))
    daten = open(os.path.join(P, "daten.json"), encoding="utf-8").read()
    json.loads(daten)  # Prüfung
    daten = daten.replace("</", "<\\/")  # kein vorzeitiges </script>
    seite = open(VORLAGE, encoding="utf-8").read().replace("__TITEL__", html.escape(a.titel)).replace("__DATEN__", daten)
    ziel = os.path.join(P, a.aus)
    open(ziel, "w", encoding="utf-8").write(seite)
    print(f"{ziel} ({len(seite) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
