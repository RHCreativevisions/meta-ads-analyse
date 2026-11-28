#!/usr/bin/env python3
"""Baut „Meta-Ads-Analyse.app“ für diesen Mac und legt sie auf den Schreibtisch.

  python3 app/app_bauen.py [--ziel ~/Desktop]

Die App holt beim Start Updates aus dem Repository (git pull), startet den Server (app/server.py) und öffnet die Seite
als eigenes Chrome-Fenster (ohne Chrome im Standardbrowser). Eine vorhandene App wird zu „…app.alt-<Zeit>“ umbenannt.
"""
import argparse, os, shutil, subprocess, sys, tempfile, time

HIER = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HIER)
NAME = "Meta-Ads-Analyse.app"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ziel", default="~/Desktop")
    a = ap.parse_args()
    ziel_ordner = os.path.expanduser(a.ziel)
    text = open(os.path.join(HIER, "start.applescript"), encoding="utf-8").read().replace("__ORDNER__", SKILL.replace("\\", "\\\\").replace('"', '\\"'))
    with tempfile.TemporaryDirectory() as t:
        skript = os.path.join(t, "start.applescript")
        open(skript, "w", encoding="utf-8").write(text)
        app = os.path.join(t, NAME)
        r = subprocess.run(["osacompile", "-o", app, skript], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            sys.exit("osacompile: " + r.stderr)
        symbol = os.path.join(HIER, "symbol.icns")
        res = os.path.join(app, "Contents", "Resources")
        if os.path.exists(symbol):
            shutil.copy2(symbol, os.path.join(res, "applet.icns"))
            car = os.path.join(res, "Assets.car")
            if os.path.exists(car):
                os.remove(car)
            subprocess.run(["/usr/libexec/PlistBuddy", "-c", "Delete :CFBundleIconName", os.path.join(app, "Contents", "Info.plist")], capture_output=True)
        subprocess.run(["codesign", "--force", "--deep", "-s", "-", app], capture_output=True, timeout=60)
        ziel = os.path.join(ziel_ordner, NAME)
        if os.path.exists(ziel):
            os.rename(ziel, ziel + ".alt-" + time.strftime("%Y%m%d-%H%M%S"))
        shutil.copytree(app, ziel, symlinks=True)
    print("App liegt hier:", ziel)


if __name__ == "__main__":
    main()
