"""Start het dagoverzicht. Dubbelklik dit bestand (of de snelkoppeling op het bureaublad)."""
import os
import subprocess
import sys
import traceback

TITEL = "Dagoverzicht"


def melding(tekst, vraag=False):
    """Toont een Windows-venster. Bij een vraag: True als er op Ja is geklikt."""
    if os.name != "nt":
        print(tekst)
        return False
    import ctypes
    soort = (0x4 | 0x20) if vraag else 0x10  # Ja/Nee met vraagteken, of een foutmelding
    return ctypes.windll.user32.MessageBoxW(None, tekst, TITEL, soort | 0x10000) == 6


def zorg_voor_openpyxl():
    """Installeert openpyxl, na toestemming, in precies de Python die dit programma draait."""
    try:
        import openpyxl  # noqa: F401
        return True
    except ImportError:
        pass
    if not melding("Het onderdeel 'openpyxl' (om Excel te lezen) ontbreekt nog.\n\n"
                   "Nu installeren? Dit duurt ongeveer een minuut en hoeft maar één keer.", vraag=True):
        return False
    r = subprocess.run([sys.executable, "-m", "pip", "install", "openpyxl"], stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, errors="replace",
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        melding("Installeren is niet gelukt:\n\n" + (r.stderr or r.stdout)[-1000:])
        return False
    return True


def main():
    try:
        if zorg_voor_openpyxl():
            import dagweb
            dagweb.start()
    except Exception:
        melding("Het programma kon niet starten:\n\n" + traceback.format_exc()[-1500:])


if __name__ == "__main__":
    main()
