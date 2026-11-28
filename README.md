# Meta-Ads-Analyse

Analysetool für Meta-Ads (Facebook und Instagram) auf Basis des offiziellen Meta-Ads-MCP (`https://mcp.facebook.com/ads`).
Es holt alle Ads eines oder mehrerer Werbekonten Tag für Tag, prüft die Daten auf Lücken und baut eine interaktive Seite:

- **Creative-Map:** jede Video-Ad als Kreis (Hook-Rate gegen Hold-Rate, Achsen frei wählbar), zoombar, mit Zeitraffer
- **Zeitraum frei wählbar:** Voreinstellungen, Datumsfelder oder einen Bereich in der Ausspiel-Zeitleiste aufziehen
- Kennzahlen, Tabelle aller Ads (Videos und Statics) mit erster und letzter Ausspielung, CSV-Export
- Aufmerksamkeitskurven, Detailansicht je Ad mit Tagesverlauf und Link in den Werbeanzeigenmanager
- Vergleich nach Zielseite, Kampagne und Format, Monat, optional nach Art des Einstiegs (erster Satz)

Die Daten bleiben auf dem Mac der Person, die abruft (`~/Meta-Ads-Analyse/`). Dieses Repository enthält nur Werkzeug,
keine Kundendaten. Eine Vorschau mit erfundenen Zahlen liegt in `beispiel/analyse.html`.

## Einrichten auf einem Mac

Voraussetzungen: die Claude-App (oder Claude Code), Python 3, Google Chrome (für das App-Fenster, sonst Standardbrowser).

```bash
git clone https://github.com/RHCreativevisions/meta-ads-analyse.git ~/.claude/skills/meta-ads-analyse
```

```bash
python3 ~/.claude/skills/meta-ads-analyse/app/app_bauen.py
```

Danach liegt **Meta-Ads-Analyse.app** auf dem Schreibtisch. Beim ersten Start:

1. **Bei Claude anmelden.** Mit dem eigenen Konto, die App öffnet dafür das Terminal.
2. **Meta-Ads verbinden.** Die App trägt den Meta-Server in Claude ein und öffnet die Anmeldung (`/mcp` → „meta-ads“ →
   Authenticate) mit dem Facebook-Konto, das die Werbekonten sieht. Wer in claude.ai schon den Connector „Facebook ads“
   verbunden hat, ist hier direkt fertig.
3. **Neue Analyse.** Werbekonten anhaken, Namen eingeben, abrufen. Der erste Abruf dauert je nach Menge ein paar Minuten
   und kostet über Claude grob 1–3 $. „Aktualisieren“ holt später nur die letzten Tage.

Die App holt beim Start Updates aus diesem Repository (`git pull`).

## Im Chat mit Claude

Der Ordner ist zugleich ein Claude-Skill. In einer Claude-Code-Sitzung reicht „Analysiere meine Meta-Ads“ oder
„Meta-Ads-Analyse für Konto X“. Der Ablauf steht in `SKILL.md`.

## Für Mitwirkende

```bash
git config core.hooksPath hooks
```

Der Hook `hooks/pre-commit` stoppt Commits mit Meta-IDs, Projektdateien oder Wörtern aus der lokalen Sperrliste
`~/.config/meta-ads-analyse/sperrliste.txt` (Kundennamen, nie im Repository). Prüfen von Hand: `python3 scripts/pruefe_leck.py`.

| Ordner | Inhalt |
|---|---|
| `app/` | Server, Einrichtungsseite, App-Bau |
| `auftraege/` | Die Abruf-Aufträge an Claude (nur Lese-Tools) |
| `scripts/` | sammeln, planen und Lücken prüfen, aufbereiten, Seite bauen, Demo, Leck-Prüfung |
| `vorlage/` | Die Analyse-Seite (eine HTML-Datei, Daten werden eingebettet) |
