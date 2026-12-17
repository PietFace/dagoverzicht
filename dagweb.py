"""Dagoverzicht als lokale webpagina in Microsoft Edge (geen .exe, geen extra downloads).

- Server alleen op 127.0.0.1, met een geheim token per start.
- Bestanden kies je uit de map 'invoer' naast het programma; de uitvoer komt in 'dagen'.
- De server stopt vanzelf ongeveer 30 seconden nadat het venster dicht is (geen pings meer).
"""
import html
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import gui

HIER = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
INVOER = HIER / "invoer"
UIT = HIER / "dagen"
STILTE_MAX = 30  # seconden zonder ping voordat de server stopt
EDGE = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

PAGINA = """<!DOCTYPE html>
<html lang="nl"><head><meta charset="utf-8"><title>Dagoverzicht</title>
<style>
body{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:#222}
h1{font-size:20px;margin:0 0 16px}
label{display:block;margin-top:10px;font-weight:600}
select,input{width:100%;max-width:640px;padding:6px;font-size:14px}
button{margin:16px 12px 0 0;padding:8px 16px;font-size:14px}
pre{background:#f5f5f5;padding:12px;border-radius:4px;min-height:220px;white-space:pre-wrap}
.hint{color:#666;font-size:12px}
</style></head><body>
<h1>Dagoverzicht Trainin / Intramed</h1>
<label>Trainin-export</label><select id="lijst">{{EXPORTS}}</select>
<label>koppeling.csv</label><select id="koppeling">{{CSVS}}</select>
<label>agendas.csv</label><select id="agendas">{{CSVS}}</select>
<label>Datum (JJJJ-MM-DD)</label><input id="datum" value="{{VANDAAG}}">
<label>Formaat export</label><select id="formaat"><option value="sessie">sessie-overzicht</option><option value="declaratie">declaratie (oud tabblad)</option></select>
<div class="hint">Zet je bestanden in de map 'invoer' naast het programma. Daarna is het hier zichtbaar.</div>
<button onclick="maak()">Maak overzicht</button>
<button onclick="openMap()">Open uitvoermap</button>
<pre id="uitvoer"></pre>
<script>
const T = "{{TOKEN}}";
const uit = document.getElementById("uitvoer");
function v(id){ return document.getElementById(id).value; }
async function post(pad, body){
  const r = await fetch(pad, {method:"POST", headers:{"X-Token":T,"Content-Type":"application/json"}, body:JSON.stringify(body||{})});
  return r.json();
}
function maak(){
  uit.textContent = "Bezig...";
  post("/api/draai", {lijst:v("lijst"), koppeling:v("koppeling"), agendas:v("agendas"), datum:v("datum"), formaat:v("formaat")})
    .then(r => uit.textContent = r.tekst);
}
function openMap(){ post("/api/open-map", {}); }
setInterval(() => post("/api/ping"), 5000);
post("/api/ping");
</script></body></html>"""


def _bestanden(map_, suffixen):
    if not map_.is_dir():
        return []
    return sorted(p.name for p in map_.iterdir() if p.is_file() and p.suffix.lower() in suffixen)


def _opties(namen):
    return "".join(f'<option value="{html.escape(n)}">{html.escape(n)}</option>' for n in namen) or \
        '<option value="">(map invoer is leeg)</option>'


def maak_handler(invoer, uit, token, laatste_ping):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # geen logregels in een pyw-programma
            pass

        def _stuur(self, code, tekst, soort="text/html; charset=utf-8"):
            data = tekst.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", soort)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _json(self, code, obj):
            self._stuur(code, json.dumps(obj), "application/json; charset=utf-8")

        def _geldig(self):
            return secrets.compare_digest(self.headers.get("X-Token", ""), token)

        def do_GET(self):
            from datetime import date
            from urllib.parse import parse_qs, urlparse
            deel = urlparse(self.path)
            if not secrets.compare_digest(parse_qs(deel.query).get("t", [""])[0], token):
                return self._stuur(403, "Geen toegang.")
            if deel.path != "/":
                return self._stuur(404, "Niet gevonden.")
            pagina = (PAGINA.replace("{{EXPORTS}}", _opties(_bestanden(invoer, {".xlsx", ".xlsm", ".csv"})))
                            .replace("{{CSVS}}", _opties(_bestanden(invoer, {".csv"})))
                            .replace("{{VANDAAG}}", date.today().isoformat())
                            .replace("{{TOKEN}}", token))
            self._stuur(200, pagina)

        def do_POST(self):
            if not self._geldig():
                return self._json(403, {"tekst": "Geen toegang."})
            lengte = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(lengte) or b"{}")
            pad = self.path.split("?")[0]
            if pad == "/api/ping":
                laatste_ping["t"] = time.time()
                return self._json(200, {"ok": True})
            if pad == "/api/open-map":
                if os.name == "nt" and uit.is_dir():
                    os.startfile(uit)
                return self._json(200, {"ok": True})
            if pad == "/api/draai":
                exports = _bestanden(invoer, {".xlsx", ".xlsm", ".csv"})
                csvs = _bestanden(invoer, {".csv"})
                if body.get("lijst") not in exports or body.get("koppeling") not in csvs \
                        or body.get("agendas") not in csvs:
                    return self._json(400, {"tekst": "Kies een bestand uit de lijst (map 'invoer')."})
                gelukt, tekst = gui.draai(
                    str(invoer / body["lijst"]), str(invoer / body["koppeling"]),
                    str(invoer / body["agendas"]), body.get("datum", ""),
                    body.get("formaat", "sessie"), str(uit))
                return self._json(200, {"gelukt": gelukt, "tekst": tekst})
            return self._json(404, {"tekst": "Onbekende opdracht."})

    return Handler


def maak_server(invoer, uit, token=None):
    """Maakt de server (nog niet gestart). Geeft (server, token, laatste_ping)."""
    token = token or secrets.token_urlsafe(24)
    laatste_ping = {"t": time.time()}
    server = ThreadingHTTPServer(("127.0.0.1", 0), maak_handler(invoer, uit, token, laatste_ping))
    return server, token, laatste_ping


def _zoek_edge():
    for pad in EDGE:
        if os.path.exists(pad):
            return pad
    return None


def maak_snelkoppeling():
    """Zet een snelkoppeling op het bureaublad (alleen Windows; wordt één keer gemaakt)."""
    if os.name != "nt":
        return
    bureaublad = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
    lnk = bureaublad / "Dagoverzicht.lnk"
    if lnk.exists() or not bureaublad.is_dir():
        return
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    doel = str(pythonw if pythonw.exists() else sys.executable)
    script = str(HIER / "start_dagoverzicht.pyw")
    ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}');"
          f"$s.TargetPath='{doel}';$s.Arguments='\"{script}\"';"
          f"$s.WorkingDirectory='{HIER}';$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False)


STANDAARD_AGENDAS = """trainer;agenda
Arjan;Pietersma, F.S.
Frank;Pietersma, F.S.
Anoeska;Pietersma, F.S.
"""


def zorg_voor_mappen():
    """Maakt de mappen en, als die er nog niet is, het agendabestand (alle trainers naar één agenda)."""
    INVOER.mkdir(exist_ok=True)
    UIT.mkdir(exist_ok=True)
    agendas = INVOER / "agendas.csv"
    if not agendas.exists():
        agendas.write_text(STANDAARD_AGENDAS, encoding="utf-8")


def start():
    zorg_voor_mappen()
    server, token, laatste_ping = maak_server(INVOER, UIT)
    url = f"http://127.0.0.1:{server.server_address[1]}/?t={token}"

    def bewaak():
        while time.time() - laatste_ping["t"] < STILTE_MAX:
            time.sleep(2)
        server.shutdown()

    threading.Thread(target=bewaak, daemon=True).start()
    maak_snelkoppeling()
    edge = _zoek_edge()
    if edge:
        subprocess.Popen([edge, f"--app={url}"])
    else:
        webbrowser.open(url)
    server.serve_forever()
    server.server_close()
