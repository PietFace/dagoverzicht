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
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import gui
import update
import zoek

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
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--donker:#1f4e5f;--accent:#2a7f8f;--licht:#f3f6f8;--tekst:#1d2a31;--grijs:#6b7b84;--ok:#e6f4ea;--ok-t:#1e6b34;--fout:#fdecea;--fout-t:#9b1c1c}
*{box-sizing:border-box}
body{margin:0;font-family:"Segoe UI",system-ui,Arial,sans-serif;background:var(--licht);color:var(--tekst);font-size:14px}
header{background:linear-gradient(90deg,var(--donker),var(--accent));color:#fff;padding:18px 28px;display:flex;align-items:center;justify-content:space-between}
header h1{font-size:18px;margin:0;font-weight:600;letter-spacing:.2px}
.pil{background:rgba(255,255,255,.18);border-radius:999px;padding:4px 12px;font-size:12px}
main{max-width:980px;margin:22px auto;padding:0 20px;display:grid;gap:18px}
.kaart{background:#fff;border-radius:12px;box-shadow:0 1px 3px rgba(0,0,0,.08);padding:20px 22px}
.kaart h2{font-size:14px;margin:0 0 14px;color:var(--donker);text-transform:uppercase;letter-spacing:.6px}
.rooster{display:grid;grid-template-columns:1fr 1fr;gap:14px 18px}
.veld label{display:block;font-weight:600;margin-bottom:6px;font-size:13px}
select,input{width:100%;padding:9px 10px;border:1px solid #cfd8dc;border-radius:8px;font-size:14px;background:#fff;color:var(--tekst)}
.vink{display:flex;gap:10px;align-items:center;margin-top:16px;cursor:pointer}
.vink input{width:18px;height:18px;flex:none;margin:0}
select:focus,input:focus{outline:2px solid var(--accent);border-color:transparent}
.hint{color:var(--grijs);font-size:12px;margin-top:12px}
.chips{display:flex;flex-wrap:wrap;gap:6px;padding-top:4px}
.chip{background:#e6f1f4;color:var(--donker);border-radius:999px;padding:5px 11px;font-size:13px}
.leeg{color:var(--grijs);font-size:13px}
.knoppen{display:flex;gap:10px;flex-wrap:wrap;margin-top:16px;align-items:center}
button{padding:9px 16px;border-radius:8px;border:1px solid #cfd8dc;background:#fff;color:var(--tekst);font-size:14px;cursor:pointer}
button:hover{border-color:var(--accent)}
button.primair{background:var(--donker);color:#fff;border-color:var(--donker);font-weight:600}
button.primair:hover{background:var(--accent)}
#updatestatus{margin-left:auto;font-size:13px;color:var(--grijs)}
.zoekrij{display:flex;gap:10px}
#zoekuit{margin-top:14px;min-height:0;max-height:480px;overflow:auto}
.uitvoer{white-space:pre-wrap;font-family:Consolas,"Courier New",monospace;font-size:13px;line-height:1.5;min-height:200px;padding:14px;border-radius:8px;background:#fbfcfd;border:1px solid #e3e9ec;margin:0}
.uitvoer.ok{background:var(--ok);color:var(--ok-t);border-color:#bfe3c9}
.uitvoer.fout{background:var(--fout);color:var(--fout-t);border-color:#f5c2be}
.melding{font-size:13px;padding:8px 12px;border-radius:8px;display:inline-block}
.melding.ok{background:var(--ok);color:var(--ok-t)}
.melding.fout{background:var(--fout);color:var(--fout-t)}
@media (max-width:700px){.rooster{grid-template-columns:1fr}#updatestatus{margin-left:0;width:100%}}
</style></head><body>
<header><h1>Dagoverzicht Trainin / Intramed</h1><span class="pil">versie {{VERSIE}}</span></header>
<main>
<section class="kaart">
  <h2>Bestanden en datum</h2>
  <div class="rooster">
    <div class="veld"><label>Trainin-exports in map invoer</label><div class="chips">{{EXPORTLIJST}}</div></div>
    <div class="veld"><label for="formaat">Formaat export</label>
      <select id="formaat"><option value="sessie">sessie-overzicht</option><option value="declaratie">declaratie (oud tabblad)</option></select></div>
    <div class="veld"><label for="koppeling">koppeling.csv (optioneel)</label><select id="koppeling"><option value="">— geen koppeling —</option>{{KOPPELING}}</select></div>
    <div class="veld"><label for="agendas">agendas.csv</label><select id="agendas">{{AGENDAS}}</select></div>
    <div class="veld"><label for="datum">Datum (JJJJ-MM-DD)</label><input id="datum" value="{{VANDAAG}}"></div>
  </div>
  <label class="vink"><input type="checkbox" id="heledagen"> <span><b>Hele dagen kopiëren</b> &ndash; instructie per dag, onderverdeeld per uur (uit = per groep)</span></label>
  <div class="hint">Zet je bestanden in de map <b>invoer</b> naast het programma. Daarna verschijnen ze hier.</div>
  <div class="knoppen">
    <button class="primair" onclick="maak()">Maak overzicht</button>
    <button onclick="document.getElementById('kiezer').click()">Exports toevoegen</button>
    <input type="file" id="kiezer" multiple accept=".xlsx,.xlsm,.csv" style="display:none" onchange="uploadKiezer(this)">
    <button onclick="openMap()">Open uitvoermap</button>
    <button onclick="zoekUpdate()">Controleer op update</button>
    <button id="installeer" onclick="installeer()" style="display:none">Installeer update</button>
    <span id="updatestatus"></span>
  </div>
</section>
<section class="kaart">
  <h2>Iemand opzoeken</h2>
  <form class="zoekrij" onsubmit="zoekIemand();return false">
    <input id="zoekterm" placeholder="Typ een (deel van een) naam" autocomplete="off" aria-label="Naam">
    <button class="primair" type="submit">Zoek</button>
  </form>
  <pre id="zoekuit" class="uitvoer" style="display:none"></pre>
</section>
<section class="kaart">
  <h2>Uitvoer</h2>
  <pre id="uitvoer" class="uitvoer">Kies de bestanden en klik op Maak overzicht.</pre>
</section>
</main>
<script>
const T = "{{TOKEN}}";
const uit = document.getElementById("uitvoer");
function v(id){ return document.getElementById(id).value; }
async function post(pad, body){
  const r = await fetch(pad, {method:"POST", headers:{"X-Token":T,"Content-Type":"application/json"}, body:JSON.stringify(body||{})});
  return r.json();
}
function zet(el, tekst, soort){ el.textContent = tekst; el.className = (el.tagName === "PRE" ? "uitvoer " : "") + (soort || ""); }
function zoekIemand(){
  const el = document.getElementById("zoekuit"); el.style.display = "";
  zet(el, "Bezig met zoeken...");
  post("/api/zoek", {naam:v("zoekterm"), hele_dagen:document.getElementById("heledagen").checked})
    .then(r => zet(el, r.tekst, r.gelukt ? "" : "fout"));
}
function maak(){
  for (const id of ["agendas"]) {
    if (!v(id)) { zet(uit, "Kies eerst een bestand bij " + id + ".csv (zet het bestand in de map invoer).", "fout"); return; }
  }
  zet(uit, "Bezig...");
  post("/api/draai", {koppeling:v("koppeling"), agendas:v("agendas"), datum:v("datum"), formaat:v("formaat"), hele_dagen:document.getElementById("heledagen").checked})
    .then(r => zet(uit, r.tekst, r.gelukt ? "ok" : "fout"));
}
function openMap(){ post("/api/open-map", {}); }
async function uploadKiezer(invoer){
  const bestanden = Array.from(invoer.files);
  invoer.value = "";
  if (!bestanden.length) return;
  const s = document.getElementById("updatestatus");
  let ok = 0, fouten = [];
  for (const f of bestanden) {
    s.textContent = "Bezig met toevoegen: " + f.name + " (" + (ok + fouten.length + 1) + " van " + bestanden.length + ")";
    const r = await fetch("/api/upload", {method:"POST", headers:{"X-Token":T,"X-Naam":encodeURIComponent(f.name)}, body:f});
    const antwoord = await r.json();
    if (antwoord.ok) ok++; else fouten.push(f.name + ": " + antwoord.fout);
  }
  s.textContent = ok + " van " + bestanden.length + " toegevoegd." + (fouten.length ? " Niet toegevoegd: " + fouten.join("; ") : "");
  setTimeout(() => location.reload(), 1200);
}
function zoekUpdate(){
  const s = document.getElementById("updatestatus");
  s.textContent = "Bezig met controleren...";
  post("/api/update-check", {}).then(r => {
    if (r.fout) { s.textContent = r.fout; return; }
    if (r.beschikbaar) {
      s.textContent = "Nieuwe versie " + r.nieuw + " beschikbaar (nu " + r.huidig + ").";
      document.getElementById("installeer").style.display = "inline-block";
    } else {
      s.textContent = "Je hebt de nieuwste versie (" + r.huidig + ").";
    }
  });
}
function installeer(){
  const s = document.getElementById("updatestatus");
  s.textContent = "Bezig met installeren...";
  post("/api/update", {}).then(r => {
    s.textContent = r.fout ? r.fout : "Bijgewerkt naar " + r.versie + ". Het programma start opnieuw.";
  });
}
setInterval(() => post("/api/ping"), 5000);
post("/api/ping");
</script></body></html>"""


def _bestanden(map_, suffixen):
    if not map_.is_dir():
        return []
    return sorted(p.name for p in map_.iterdir() if p.is_file() and p.suffix.lower() in suffixen)


VASTE_BESTANDEN = {"koppeling.csv", "agendas.csv"}


def _export_bestanden(map_):
    """Alle exports in de map: xlsx en csv, behalve de koppeling en de agendas."""
    return [n for n in _bestanden(map_, {".xlsx", ".xlsm", ".csv"}) if n not in VASTE_BESTANDEN]


MAX_UPLOAD = 50 * 1024 * 1024
TOEGESTANE_UPLOAD = {".xlsx", ".xlsm", ".csv"}


def _sla_export_op(map_, naam, inhoud):
    """Slaat een geüploade export op in de map invoer. Geeft {'ok': ...} of {'fout': ...}."""
    naam = Path(naam.replace("\\", "/")).name  # alleen de bestandsnaam, nooit een pad
    if not naam or naam.startswith("."):
        return {"ok": False, "fout": "ongeldige bestandsnaam"}
    if Path(naam).suffix.lower() not in TOEGESTANE_UPLOAD:
        return {"ok": False, "fout": "alleen .xlsx, .xlsm of .csv"}
    if naam.lower() in {v.lower() for v in VASTE_BESTANDEN}:
        return {"ok": False, "fout": "koppeling en agendas worden niet vervangen door een export"}
    if len(inhoud) > MAX_UPLOAD:
        return {"ok": False, "fout": "bestand is groter dan 50 MB"}
    map_.mkdir(exist_ok=True)
    (map_ / naam).write_bytes(inhoud)
    return {"ok": True, "naam": naam}


def _opties(namen, gekozen=None, kop="— kies een bestand uit de map invoer —"):
    """Keuzelijst met een kop. 'gekozen' wordt vooraf geselecteerd als het bestand bestaat."""
    delen = [f'<option value="">{html.escape(kop)}</option>']
    for n in namen:
        sel = " selected" if n == gekozen else ""
        delen.append(f'<option value="{html.escape(n)}"{sel}>{html.escape(n)}</option>')
    return "".join(delen)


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
            csvs = _bestanden(invoer, {".csv"})
            exports = _export_bestanden(invoer)
            lijst_tekst = ("".join(f'<span class="chip">{html.escape(n)}</span>' for n in exports)
                           or '<span class="leeg">Nog geen exports in de map invoer</span>')
            pagina = (PAGINA.replace("{{EXPORTLIJST}}", lijst_tekst)
                            .replace("{{KOPPELING}}", _opties(csvs, "koppeling.csv"))
                            .replace("{{AGENDAS}}", _opties(csvs, "agendas.csv"))
                            .replace("{{VANDAAG}}", date.today().isoformat())
                            .replace("{{TOKEN}}", token)
                            .replace("{{VERSIE}}", update.lees_versie(HIER)))
            self._stuur(200, pagina)

        def do_POST(self):
            if not self._geldig():
                return self._json(403, {"tekst": "Geen toegang."})
            lengte = int(self.headers.get("Content-Length") or 0)
            pad = self.path.split("?")[0]
            if pad == "/api/upload":
                ruwe = self.rfile.read(lengte)
                return self._json(200, _sla_export_op(invoer, urllib.parse.unquote(self.headers.get("X-Naam", "")), ruwe))
            body = json.loads(self.rfile.read(lengte) or b"{}")
            if pad == "/api/ping":
                laatste_ping["t"] = time.time()
                return self._json(200, {"ok": True})
            if pad == "/api/open-map":
                if os.name == "nt" and uit.is_dir():
                    os.startfile(uit)
                return self._json(200, {"ok": True})
            if pad == "/api/update-check":
                huidig = update.lees_versie(HIER)
                info = update.haal_release_op(huidig)
                info["huidig"] = huidig
                if info.get("url"):
                    _UPDATE["info"] = info
                return self._json(200, info)
            if pad == "/api/update":
                info = _UPDATE.get("info")
                if not info or not info.get("beschikbaar"):
                    return self._json(400, {"fout": "Geen update gevonden. Controleer eerst op updates."})
                try:
                    with urllib.request.urlopen(urllib.request.Request(
                            info["url"], headers={"User-Agent": "Dagoverzicht"}), timeout=120) as r:
                        data = r.read()
                    with urllib.request.urlopen(urllib.request.Request(
                            info["sha_url"], headers={"User-Agent": "Dagoverzicht"}), timeout=30) as r:
                        sha = r.read().decode("utf-8")
                except Exception as fout:
                    return self._json(200, {"fout": f"Downloaden mislukt: {fout}. Er is niets veranderd."})
                resultaat = update.pas_update_toe(data, sha, info["nieuw"], HIER)
                if resultaat.get("ok"):
                    threading.Thread(target=_herstart, daemon=True).start()
                return self._json(200, resultaat)
            if pad == "/api/zoek":
                exports = _export_bestanden(invoer)
                if not exports:
                    return self._json(200, {"tekst": "Er staan nog geen exports in de map invoer.", "gelukt": False})
                try:
                    gelukt, tekst = zoek.zoek([str(invoer / n) for n in exports], str(body.get("naam") or ""),
                                              body.get("hele_dagen") is True)
                except Exception as fout:
                    gelukt, tekst = False, f"Zoeken lukt niet met deze exports ({type(fout).__name__}: {fout})."
                return self._json(200, {"gelukt": gelukt, "tekst": tekst})
            if pad == "/api/draai":
                exports = _export_bestanden(invoer)
                csvs = _bestanden(invoer, {".csv"})
                if not exports:
                    return self._json(400, {"tekst": "Er staan nog geen exports in de map invoer.", "gelukt": False})
                kop = body.get("koppeling") or ""
                if (kop and kop not in csvs) or body.get("agendas") not in csvs:
                    return self._json(400, {"tekst": "Kies een bestand uit de lijst (map 'invoer').", "gelukt": False})
                gelukt, tekst = gui.draai(
                    [str(invoer / n) for n in exports], str(invoer / kop) if kop else "",
                    str(invoer / body["agendas"]), body.get("datum", ""),
                    body.get("formaat", "sessie"), str(uit), body.get("hele_dagen") is True)
                return self._json(200, {"gelukt": gelukt, "tekst": tekst})
            return self._json(404, {"tekst": "Onbekende opdracht."})

    return Handler


_UPDATE = {}
_SERVER = None


def _herstart():
    """Na een update: nieuwe versie starten en deze stoppen."""
    time.sleep(1.5)
    exe = sys.executable
    if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
        exe = exe[:-10] + "pythonw.exe"
    subprocess.Popen([exe, str(HIER / "start_dagoverzicht.pyw")], cwd=str(HIER))
    if _SERVER is not None:
        _SERVER.shutdown()


def maak_server(invoer, uit, token=None):
    """Maakt de server (nog niet gestart). Geeft (server, token, laatste_ping)."""
    token = token or secrets.token_urlsafe(24)
    laatste_ping = {"t": time.time()}
    server = ThreadingHTTPServer(("127.0.0.1", 0), maak_handler(invoer, uit, token, laatste_ping))
    return server, token, laatste_ping


def _zoek_edge():
    kandidaten = list(EDGE)
    lokaal = os.environ.get("LOCALAPPDATA")
    if lokaal:
        kandidaten.append(os.path.join(lokaal, "Microsoft", "Edge", "Application", "msedge.exe"))
    for pad in kandidaten:
        if os.path.exists(pad):
            return pad
    return None


def open_venster(url):
    """Opent het dagoverzicht in een Edge-appvenster met een eigen profiel (raakt je gewone Edge niet)."""
    edge = _zoek_edge()
    if edge:
        subprocess.Popen([edge, f"--app={url}", "--user-data-dir=" + str(HIER / "edge-profiel"),
                          "--window-size=1100,800", "--no-first-run", "--no-default-browser-check",
                          "--disable-features=Translate,msEdgeSidebarV2"])
    else:
        webbrowser.open(url)


def _lnk_bytes(doel, argumenten, werkmap, icoon, naam):
    """Schrijft een Windows-snelkoppeling (.lnk) zonder PowerShell of COM.
    Geen PowerShell of COM: die worden onder Smart App Control vaak geblokkeerd."""
    import struct
    flags = 0x02 | 0x04 | 0x10 | 0x20 | 0x40 | 0x80  # LinkInfo, Name, WorkingDir, Arguments, IconLocation, Unicode
    kop = struct.pack("<I16sIIQQQIiIHHII", 0x4C,
                      bytes.fromhex("0114020000000000c000000000000046"),
                      flags, 0x20, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0)
    assert len(kop) == 76
    basis = doel.encode("mbcs" if os.name == "nt" else "latin-1", "replace") + b"\0"
    basis_u = doel.encode("utf-16-le") + b"\0\0"
    volume = struct.pack("<IIII", 16, 3, 0, 16) + b"\0"
    kop_li = 0x24
    vol_off = kop_li
    base_off = vol_off + len(volume)
    suffix_off = base_off + len(basis)
    base_u_off = suffix_off + 1
    suffix_u_off = base_u_off + len(basis_u)
    totaal = suffix_u_off + 2
    linkinfo = struct.pack("<IIIIIIIII", totaal, kop_li, 1, vol_off, base_off, 0, suffix_off,
                           base_u_off, suffix_u_off) + volume + basis + b"\0" + basis_u + b"\0\0"

    def tekst(t):
        return struct.pack("<H", len(t)) + t.encode("utf-16-le")
    return kop + linkinfo + tekst(naam) + tekst(werkmap) + tekst(argumenten) + tekst(icoon) + b"\0\0\0\0"


def bureaublad():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            return os.path.expandvars(winreg.QueryValueEx(k, "Desktop")[0])
    except Exception:
        return str(Path.home() / "Desktop")


def maak_snelkoppeling():
    """Snelkoppeling op het bureaublad (alleen Windows). Wijst een bestaande naar een oude map of Python, dan wordt die bijgewerkt."""
    if os.name != "nt":
        return None
    exe = sys.executable
    if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
        exe = exe[:-10] + "pythonw.exe"
    script = str(HIER / "start_dagoverzicht.pyw")
    pad = os.path.join(bureaublad(), "Dagoverzicht.lnk")
    return _schrijf_als_anders(pad, _lnk_bytes(exe, f'"{script}"', str(HIER), exe, "Dagoverzicht"))


def _schrijf_als_anders(pad, inhoud):
    try:
        if not os.path.exists(pad) or Path(pad).read_bytes() != inhoud:
            Path(pad).write_bytes(inhoud)
        return pad
    except OSError:
        return None


# Leeg op purpose: zonder trainers in dit bestand komt geen enkele regel als 'klaar'.
# Vul je eigen trainers en agenda's één keer in via de map invoer/agendas.csv.
STANDAARD_AGENDAS = "trainer;agenda\n"


def zorg_voor_mappen():
    """Maakt de mappen en, als die er nog niet is, een leeg agendabestand om in te vullen."""
    INVOER.mkdir(exist_ok=True)
    UIT.mkdir(exist_ok=True)
    agendas = INVOER / "agendas.csv"
    if not agendas.exists():
        agendas.write_text(STANDAARD_AGENDAS, encoding="utf-8")


def start():
    zorg_voor_mappen()
    global _SERVER
    server, token, laatste_ping = maak_server(INVOER, UIT)
    _SERVER = server
    url = f"http://127.0.0.1:{server.server_address[1]}/?t={token}"

    def bewaak():
        while time.time() - laatste_ping["t"] < STILTE_MAX:
            time.sleep(2)
        server.shutdown()

    threading.Thread(target=bewaak, daemon=True).start()
    threading.Thread(target=maak_snelkoppeling, daemon=True).start()
    open_venster(url)
    server.serve_forever()
    server.server_close()
