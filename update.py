"""Updates via GitHub-releases, zoals in de Rozengracht-inbox.

Een release bevat Dagoverzicht.zip en Dagoverzicht.zip.sha256. Het programma:
1. vraagt de nieuwste release op,
2. downloadt de zip alleen van een GitHub-release-link van deze repository,
3. controleert de SHA-256,
4. controleert dat de zip compleet is en de juiste versie heeft,
5. zet de bestanden pas neer als alles klopt.
Bij een fout verandert er niets.
"""
import hashlib
import io
import json
import os
import re
import urllib.request
import zipfile
from pathlib import Path

UPDATE_REPO = "PietFace/dagoverzicht"
UPDATE_API = f"https://api.github.com/repos/{UPDATE_REPO}/releases/latest"
DOWNLOAD_PREFIX = f"https://github.com/{UPDATE_REPO}/releases/download/"
ZIP_NAAM = "Dagoverzicht.zip"
SHA_NAAM = "Dagoverzicht.zip.sha256"
MAP_IN_ZIP = "Dagoverzicht/"


def lees_versie(map_):
    try:
        return (Path(map_) / "VERSIE").read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"


def versie_tuple(v):
    return tuple(int(x) for x in v.split("."))


def lees_release(rel, huidig):
    """Leest het antwoord van de GitHub-API. Geeft beschikbaar, nieuw en de downloadlinks."""
    nieuw = str(rel.get("tag_name", "")).lstrip("v")
    if not re.fullmatch(r"\d+\.\d+\.\d+", nieuw):
        return {"beschikbaar": False, "fout": "De nieuwste release heeft een ongeldig versienummer."}
    assets = {a.get("name"): a.get("browser_download_url", "") for a in rel.get("assets", [])}
    zip_url, sha_url = assets.get(ZIP_NAAM, ""), assets.get(SHA_NAAM, "")
    if not zip_url.startswith(DOWNLOAD_PREFIX) or not sha_url.startswith(DOWNLOAD_PREFIX):
        return {"beschikbaar": False, "fout": "Deze release heeft geen geldige download of controle-som."}
    return {"beschikbaar": versie_tuple(nieuw) > versie_tuple(huidig), "nieuw": nieuw,
            "url": zip_url, "sha_url": sha_url}


def haal_release_op(huidig, timeout=15):
    """Vraagt de nieuwste release op bij GitHub. Geeft hetzelfde dict als lees_release, of een fout."""
    try:
        req = urllib.request.Request(UPDATE_API, headers={
            "Accept": "application/vnd.github+json", "User-Agent": f"Dagoverzicht/{huidig}"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            rel = json.loads(r.read().decode("utf-8"))
        return lees_release(rel, huidig)
    except Exception as fout:
        return {"beschikbaar": False, "fout": f"Kon niet controleren op updates: {fout}"}


def pas_update_toe(data, sha_tekst, versie, doel):
    """Controleert de zip en zet de bestanden neer. Bij een fout verandert er niets."""
    delen = sha_tekst.split()
    verwacht = delen[0].lower() if delen else ""
    if hashlib.sha256(data).hexdigest() != verwacht:
        return {"fout": "De controle-som van de download klopt niet; er is niets veranderd."}
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        return {"fout": "Het updatebestand is geen geldige zip; er is niets veranderd."}
    namen = z.namelist()
    if MAP_IN_ZIP + "dagweb.py" not in namen or MAP_IN_ZIP + "VERSIE" not in namen:
        return {"fout": "Het updatebestand is niet compleet; er is niets veranderd."}
    if z.read(MAP_IN_ZIP + "VERSIE").decode("utf-8").strip() != versie:
        return {"fout": "Het updatebestand heeft een onverwachte versie; er is niets veranderd."}
    doel = Path(doel)
    klaar = []
    for n in namen:
        if not n.startswith(MAP_IN_ZIP) or n.endswith("/"):
            continue
        rel = n[len(MAP_IN_ZIP):]
        if ".." in rel.split("/") or rel.startswith("/"):
            continue
        pad = doel.joinpath(*rel.split("/"))
        pad.parent.mkdir(parents=True, exist_ok=True)
        nieuw = pad.with_name(pad.name + ".nieuw")
        nieuw.write_bytes(z.read(n))
        klaar.append((nieuw, pad))
    for nieuw, pad in klaar:
        os.replace(nieuw, pad)
    return {"ok": True, "versie": versie}
