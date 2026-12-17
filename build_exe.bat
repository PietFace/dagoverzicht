@echo off
REM Maakt Dagoverzicht.exe in de map dist. Eénmalig uitvoeren op de pc waar het programma moet draaien.
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --onefile --windowed --name Dagoverzicht gui.py
if errorlevel 1 (
  echo Bouwen is mislukt. Stuur de foutmelding.
  pause
  exit /b 1
)
copy /Y agendas_ronde1.csv dist\ >nul
echo.
echo Klaar: dist\Dagoverzicht.exe
echo Zet koppeling.csv naast Dagoverzicht.exe, of kies hem in het venster.
pause
