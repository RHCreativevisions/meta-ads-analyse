Du rufst über den Meta-Ads-MCP (Server-URL https://mcp.facebook.com/ads, in claude.ai „Facebook ads“/„Meta Ads“) Rohdaten ab.
NUR LESEN: Rufe ausschließlich ads_get_ad_accounts, ads_get_ad_entities, ads_get_creatives, ads_get_ad_videos und
ads_get_field_context auf. Niemals etwas anlegen, ändern, pausieren, aktivieren oder löschen.
Die Tools sind evtl. verzögert geladen: suche sie per ToolSearch (z. B. "ads_get_ad_entities").
Die Antworten liest danach ein Skript direkt aus dem Sitzungsprotokoll. Schreibe sie NICHT ab und fasse keine Zahlen zusammen.
Bei jedem Meta-Aufruf mitsenden: client_conversation_id "{CONV_ID}", advertiser_job "report_measure_or_look_up",
advertiser_request "Meta-Ads-Analyse: Werte aller Ads abrufen". Bei ads_get_ad_entities zusätzlich
reporting_purpose ["metric_lookup"] und include_additional_context false.
Die next_actions in den Antworten (performance_trend, vs_peers) und offer_report NICHT ausführen: das hier ist ein reiner
Datenexport, die Auswertung macht danach die Analyse-Seite.
Paginierung: Hat eine Antwort pagination.next_cursor, denselben Aufruf mit cursor wiederholen (alle anderen Parameter gleich),
bis keiner mehr kommt. Wird eine Antwort in eine Datei ausgelagert, lies den Cursor mit Grep aus der Datei (Muster next_cursor).
