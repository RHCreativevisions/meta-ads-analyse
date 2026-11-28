#!/usr/bin/env python3
"""Prüft, dass keine Kunden- oder Kontodaten ins Repository gehen. Läuft als pre-commit-Hook (hooks/pre-commit) oder von Hand.

  python3 scripts/pruefe_leck.py            alle Dateien, die git verfolgen würde (getrackt + neu, ohne .gitignore)
  python3 scripts/pruefe_leck.py --staged   nur was gerade committet wird

Fund = Abbruch mit Liste. Geprüft wird:
  - verbotene Dateien (roh_gesammelt.json, daten.json, analyse.html außerhalb von beispiel/, *.jsonl, tool-results)
  - Zahlenfolgen mit 14 bis 20 Stellen (Meta-IDs für Konten, Kampagnen, Ads, Creatives, Videos)
  - Wörter aus ~/.config/meta-ads-analyse/sperrliste.txt (Kundennamen, Domains, eine Zeile je Eintrag, liegt nie im Repo)
"""
import os, re, subprocess, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPERR = os.path.expanduser("~/.config/meta-ads-analyse/sperrliste.txt")
VERBOTEN = re.compile(r"(^|/)(roh_gesammelt\.json|daten\.json|einordnung\.json|medien\.json|projekt\.json|.*\.jsonl)$|(^|/)(roh|tool-results)/")
ID = re.compile(r"(?<![\d.])\d{14,20}(?![\d.])")
TEXT = {".py", ".md", ".html", ".json", ".js", ".css", ".txt", ".applescript", ".sh", ".yml", ".yaml", ""}


def dateien(staged):
    if staged:
        out = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"], cwd=REPO, capture_output=True, text=True).stdout
    else:
        out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=REPO, capture_output=True, text=True).stdout
    return [f for f in out.splitlines() if f]


def main():
    staged = "--staged" in sys.argv
    sperr = []
    if os.path.exists(SPERR):
        sperr = [z.strip() for z in open(SPERR, encoding="utf-8") if z.strip() and not z.startswith("#")]
    funde = []
    for f in dateien(staged):
        if VERBOTEN.search(f) or (f.endswith("analyse.html") and not f.startswith(("vorlage/", "beispiel/"))):
            funde.append((f, "Datei darf nicht ins Repository"))
            continue
        if os.path.splitext(f)[1].lower() not in TEXT:
            continue
        p = os.path.join(REPO, f)
        if not os.path.isfile(p):
            continue
        if staged:
            text = subprocess.run(["git", "show", ":" + f], cwd=REPO, capture_output=True, text=True).stdout
        else:
            text = open(p, encoding="utf-8", errors="replace").read()
        for m in ID.finditer(text):
            funde.append((f, f"lange Zahlenfolge {m.group(0)[:4]}…{m.group(0)[-3:]} (Meta-ID?)"))
            break
        low = text.lower()
        for w in sperr:
            if w.lower() in low:
                funde.append((f, f"Sperrwort „{w}“"))
    if funde:
        print("STOPP: mögliche Kunden- oder Kontodaten:")
        for f, g in funde:
            print(f"  {f}: {g}")
        print("Entfernen oder (nur wenn sicher harmlos) mit git commit --no-verify übergehen.")
        return 1
    print(f"Keine Kundendaten gefunden ({len(dateien(staged))} Dateien, {len(sperr)} Sperrwörter).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
