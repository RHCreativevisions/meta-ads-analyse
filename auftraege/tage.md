Tageswerte, IMMER je Kalendermonat ein eigener Aufruf (große Zeiträume liefert Meta still unvollständig, mit Nullen statt Werten).
Arbeite genau diese Liste ab, jede Zeile ist ein Werbekonto mit einem time_range:
{STUECKE}

Für jede Zeile zwei Aufrufe mit ads_get_ad_entities, beide mit time_range wie angegeben (als JSON-String
'{"since":"…","until":"…"}'), time_increment "1", limit 500, filtering [{"field":"amount_spent","operator":"GREATER_THAN","value":["0"]}]:
B) level "ad", fields ["id","amount_spent","impressions","reach","cost_per_video_view","video_play_actions","video_p25_watched_actions","video_p50_watched_actions","video_p75_watched_actions","video_p95_watched_actions","video_p100_watched_actions","video_thruplay_watched_actions","video_avg_time_watched_actions","link_click","landing_page_view","lead"]
C) level "adset", fields ["id","name","3_second_video_plays","impressions","amount_spent"]

Schlägt ein Aufruf fehl, einmal mit limit 200 wiederholen. Antworte am Ende nur mit „fertig“, der Zahl der Aufrufe und wörtlichen Fehlern.
