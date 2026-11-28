---
name: meta-ads-analyse
description: Analysetool für Meta-Ads (Facebook/Instagram) über den Meta-Ads-MCP: holt alle Ads eines oder mehrerer Werbekonten Tag für Tag (Videos und Statics), prüft die Daten auf Lücken und baut eine interaktive Analyse-Seite mit Creative-Map (Hook gegen Hold, zoombar, Zeitraffer), frei wählbarem Ausspielzeitraum, Aufmerksamkeitskurven, Tabelle aller Ads, Zielseiten-, Kampagnen- und Monatsvergleich. Läuft im Chat oder als Desktop-App mit Einrichtung (Claude anmelden, Meta verbinden). Immer verwenden, wenn Meta-Ads, Facebook-Ads oder Instagram-Ads ausgewertet, verglichen oder als Dashboard gezeigt werden sollen, bei „Best Performer“, „welche Ads laufen am besten“, „Hook-Rate/Hold-Rate“, „Creative-Analyse“, „Ads nach Zeitraum“, „Analysetool aktualisieren“ oder wenn jemand die Meta-Ads-Analyse-App einrichten will.
---

# Meta-Ads-Analyse

Ein Werkzeug, drei Schritte: **abrufen** (Meta-Ads-MCP) → **sammeln und prüfen** (Skripte) → **ansehen** (eine HTML-Seite).
Die Daten bleiben auf dem Rechner der Person, die abruft. Ins Repository gehört nie ein Projektordner.

## Zwei Wege

**A) Desktop-App** (für Kundinnen und Kunden, ohne Chat):

```bash
python3 ~/.claude/skills/meta-ads-analyse/app/app_bauen.py
```

legt `Meta-Ads-Analyse.app` auf den Schreibtisch. Beim Start: 1. bei Claude anmelden, 2. Meta-Ads verbinden (trägt
`https://mcp.facebook.com/ads` als MCP-Server `meta-ads` ein und öffnet die Anmeldung über `/mcp`, oder nutzt einen vorhandenen
claude.ai-Connector „Facebook ads“), 3. Werbekonten wählen, Name eingeben, abrufen. Die App startet dafür Claude Code ohne
Fenster (`claude -p`, Modus `dontAsk`, nur die Lese-Tools des Meta-Servers plus ToolSearch/Read/Grep) und baut danach die Seite.
„Aktualisieren“ holt nur die letzten Tage nach. Daten: `~/Meta-Ads-Analyse/<projekt>/`.

**B) Im Chat** (diese Sitzung macht den Abruf selbst). Ablauf unten.

## Ablauf im Chat

Projektordner festlegen, Standard `~/Meta-Ads-Analyse/<name>/` (nie im Skill-Ordner). `S=~/.claude/skills/meta-ads-analyse/scripts`.

1. **Konten.** `ads_get_ad_accounts`, die Person wählt eines oder mehrere (`is_queryable` muss true sein).
2. **Ads (Stammdaten).** Auftrag `auftraege/gemeinsam.md` + `auftraege/stamm.md` befolgen (je Konto ein Aufruf, level ad,
   date_preset maximum). Dann `python3 $S/sammle.py --projekt <P>` (liest die Antworten aus dem Protokoll dieser Sitzung,
   auch aus Subagenten und ausgelagerten Tool-Ergebnissen).
3. **Tageswerte je Monat.** `python3 $S/planung.py --projekt <P> monate` gibt die Monatsstücke aus, dann `auftraege/tage.md`
   mit diesen Zeilen befolgen. Viele Aufrufe → gern einen Subagenten damit beauftragen (er muss nichts abschreiben, nur aufrufen).
   Danach wieder `sammle.py`.
4. **Lücken.** `python3 $S/planung.py --projekt <P> luecken`. Gibt es welche: `planung.py … nachholen` und `auftraege/nachholen.md`
   befolgen, `sammle.py`, erneut prüfen. Verbleibende Lücken der Person nennen.
5. **Creatives und Videos.** IDs aus `roh_gesammelt.json` (Stammdaten `creative_id`, dann `video_id` und
   `asset_feed_spec.videos`) nach `auftraege/creatives.md` und `auftraege/videos.md` abrufen, `sammle.py`.
6. **Bauen.** `python3 $S/aufbereiten.py --projekt <P> [--name <konto>="Anzeigename"]` und
   `python3 $S/baue_seite.py --projekt <P> --titel "Meta-Ads-Analyse · <Name>"`. Ergebnis `<P>/analyse.html` (eine Datei,
   Daten eingebettet, d3 von jsDelivr). Zum Ansehen öffnen oder der Person schicken. Als Artifact nur veröffentlichen, wenn
   die Person das will: die Zahlen gehören dem Kunden.

Bei Meta-Aufrufen immer `client_conversation_id`, `advertiser_job` und `advertiser_request` mitsenden (siehe `gemeinsam.md`).
Die `next_actions` der Antworten (Trend, Peers) gehören nicht zum Datenexport. Sie passen erst, wenn die Person danach eine
Bewertung oder Empfehlungen will.

## Optional anreichern

- **Einstiege, Themen und Transkripte** (`<P>/einordnung.json`, `{ad_id: {thema, einstieg, hook_text, segmente: [{start, ende, text}]}}`): die fertigen Videos transkribieren
  (nicht die Skripte, am Set wird frei gesprochen), den ersten gesprochenen Satz als `hook_text`, die Art des Einstiegs als
  `einstieg` (z. B. „Zahl oder Fakt vor Ort“, „Neugierfrage“, „Lebenslage direkt angesprochen“, „Du willst …“). Dann zeigt
  die Seite den Abschnitt „Der erste Satz“, und die Detailansicht zeigt das Transkript (Klick springt im Video an die Stelle).
  Kopien einer Ad (`ZZ_AUS_…`, andere Anzeigengruppe) haben eigene Creatives und Video-IDs: Einordnung über alle Video-IDs des
  Creatives und den Namen ohne Präfix/Suffix weitergeben, nur innerhalb desselben Kontos.
- **Medien** (`<P>/medien.json`, `{ad_id: {video, bild}}`, Pfade relativ zu `<P>` oder URLs): Web-Kopien der Videos
  (H.264, höchstens 960 px hoch, in `<P>/medien/`; der App-Server liefert sie mit Range, damit Sprünge im Video gehen) und Anzeigenbilder (`ads_get_ad_images` → `download_url`, laufen ab, darum herunterladen; vorher fragen).
  Meta-Bild-Hashes sind nicht die MD5 der lokalen Dateien, ein Abgleich mit Originaldateien klappt nur über den Inhalt.

Nach dem Anreichern `aufbereiten.py` und `baue_seite.py` erneut.

## Was die Seite rechnet

- Alles aus Tageswerten je Ad, summiert über den gewählten Zeitraum. Erste/letzte Ausspielung = Tage mit Impressionen.
- **Hook-Rate** = 3-s-Plays ÷ Impressionen. Meta gibt 3-s-Plays nicht je Ad: je Tag Budget ÷ Kosten je Videoansicht, dann je
  Anzeigengruppe auf deren exakte 3-s-Plays im Zeitraum hochgerechnet. **Hold-Rate** = ThruPlays ÷ 3-s-Plays.
- Leads = Metas Leads (Pixel/CAPI/Formular). Anrufe zählt Meta nicht. Reichweite/Frequenz sind über Tage nicht addierbar.
- Unter 1.000 Impressionen im Zeitraum = „Tendenz“ (hohl in der Map).
- **Zeitraum:** Rückblicke (7 Tage bis 12 Monate), Kalender (Monat, Quartal, Jahr, Vorperioden), jedes Kalenderjahr der Daten
  und frei per Von/Bis. Die Zeitleiste zeigt nur den gewählten Zeitraum (bis 120 Tage je Tag, bis gut zwei Jahre je Woche,
  darüber je Monat), darunter die ganze Laufzeit mit verschiebbarem Fenster. Rückblicke zählen bis zum Tag vor dem Abruf.

## Fallen (gemessen)

- **Stille Nullen:** Tageswerte über die ganze Laufzeit eines Kontos mit vielen Ads kamen nur teilweise an, der Rest als
  0-Zeilen ohne Cursor. Darum Monatsstücke und die Lückenprüfung gegen den Gesamtwert. Nie überspringen.
- `limit` zählt Ads, nicht Zeilen. `filtering amount_spent > 0` wirkt auf den ganzen Zeitraum, Nulltage kommen trotzdem.
- `3_second_video_plays` gibt es nicht auf Ad-Ebene, nur Anzeigengruppe/Kampagne/Konto.
- `object_ids` liefert alles in einer Antwort (kein Cursor), bis 1.000 IDs.
- Meta hält Tageswerte nur **37 Monate** vor. `planung.py` fängt deshalb frühestens am Monatsersten vor 36 Monaten an, und
  Ads, die vor dieser Grenze angelegt wurden, zählen nicht als Lücke. Bei Konten, die schon jahrelang werben, der Person sagen,
  dass ältere Ausspielung nicht mehr abrufbar ist.
- Große Antworten landen als Datei in `<sitzung>/tool-results/`. `sammle.py` liest sie dort, nicht abtippen.
- Videotitel in Meta können vertauscht sein (Titel ≠ gesprochener Inhalt). Bei Zweifeln die Transkripte nehmen.

## Datenschutz im Repository

Kein Projektordner, keine Rohdaten, keine Konto-IDs, keine Kundennamen ins Repository. `.gitignore` sperrt die üblichen
Dateien. `hooks/pre-commit` (einmal `git config core.hooksPath hooks`) bricht ab, wenn eine Datei lange Zahlenfolgen wie
Meta-IDs, Geldbeträge in Daten oder Wörter aus `~/.config/meta-ads-analyse/sperrliste.txt` (eine Zeile je Kundenname, liegt
nur lokal) enthält. Prüfen von Hand: `python3 scripts/pruefe_leck.py`.
Zum Ausprobieren ohne echte Daten: `python3 scripts/demo_daten.py --projekt /tmp/demo [--start 2023-11-01 --tage 1100] && python3 scripts/baue_seite.py --projekt /tmp/demo` (mit `--tage 1100` ein Konto über drei Jahre).
