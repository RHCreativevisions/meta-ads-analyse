Bei diesen Ads fehlen Tageswerte (Summe der Tage kleiner als Metas Gesamtwert). Hole sie gezielt über object_ids nach.
Jede Zeile ist ein Aufruf: Werbekonto, time_range und die Ad-IDs:
{STUECKE}

Je Zeile ein Aufruf ads_get_ad_entities: level "ad", object_ids wie angegeben, time_range wie angegeben (JSON-String),
time_increment "1", ohne filtering und ohne limit,
fields ["id","amount_spent","impressions","reach","cost_per_video_view","video_play_actions","video_p25_watched_actions","video_p50_watched_actions","video_p75_watched_actions","video_p95_watched_actions","video_p100_watched_actions","video_thruplay_watched_actions","video_avg_time_watched_actions","link_click","landing_page_view","lead"]
Steht in einer Zeile auch "adsets", zusätzlich ein Aufruf level "adset" mit diesen object_ids und fields ["id","name","3_second_video_plays","impressions","amount_spent"].
Antworte am Ende nur mit „fertig“, der Zahl der Aufrufe und wörtlichen Fehlern.
