-- Meta-Ads-Analyse: holt Updates aus dem Repository (nur wenn der Server noch nicht läuft), startet den Server und öffnet die
-- Seite als eigenes Chrome-Fenster. Vorlage für app/app_bauen.py, der Skill-Ordner wird beim Bauen eingesetzt.
on run
	set ordner to "__ORDNER__"
	set url_ to "http://127.0.0.1:8812/"
	try
		do shell script "export PATH=/opt/homebrew/bin:/usr/local/bin:$PATH; cd " & quoted form of ordner & " && if ! curl -s -m 1 " & url_ & "api/stand >/dev/null; then (git pull --ff-only -q >>/tmp/meta-ads-analyse-update.log 2>&1 || true); (nohup /usr/bin/python3 app/server.py --leise >/tmp/meta-ads-analyse.log 2>&1 &); fi; for i in $(seq 1 40); do curl -s -m 1 " & url_ & "api/stand >/dev/null && break; sleep 0.3; done"
	end try
	try
		do shell script "open -na 'Google Chrome' --args --app=" & url_ & " --window-size=1400,920"
	on error
		do shell script "open " & url_
	end try
end run
