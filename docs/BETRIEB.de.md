# Notenarchiv installieren, sichern und wiederherstellen

## Synology

1. Wählen Sie das für Ihre Installation freigegebene Paket. In der
   [Installationsanleitung](INSTALL.de.md) finden Sie den Einstieg für das
   historische Web-Preview und den Link zur separaten, worker-fähigen
   [Testinstallation](../deploy/synology-test/README.de.md).
2. Halten Sie das tatsächliche Container-Manager-Projekt, das geprüfte Image
   mit seinem SHA-256-Digest, die privaten Einstellungen und den passenden
   Django-Schlüssel zusammen. Verwenden Sie für jede Installation eigene
   Verzeichnisse. Binden Sie RAW schreibgeschützt ein.
3. Beenden Sie Gateway, Web und Worker vor einer Sicherung oder einem Update.
   Lassen Sie offene Dateivorgänge zuerst über die vorgesehene Wiederaufnahme
   oder die manuelle Prüfung abschließen. Lassen Sie vorhandene Sperrdateien
   an ihrem Platz.
4. Erstellen Sie mit dem zur Installation passenden Verfahren eine Sicherung
   in einem neuen, geschützten Ziel. Die worker-fähige Version prüft eine
   unabhängige RAW-Sicherung und erfasst SQLite, CLEAN, PROCESSED, STATUS
   sowie Konfiguration und Schlüssel. Verwenden Sie `--include-exports`,
   wenn vorhandene PDFs oder forScore-ZIPs bytegenau erhalten bleiben müssen.
   Bewahren Sie den Prüfsummenwert des Manifests separat auf.
   [Sicherung und Aufbewahrung](BACKUP.md)
5. Wechseln Sie auf den freigegebenen Image-Digest. Führen Sie die vorgesehene
   einmalige Migration aus, während Web und Worker gestoppt sind. Starten Sie
   die Dienste neu und prüfen Sie Anmeldung, aktuellen Worker-Status und den
   Download einer historischen Datei. Bewahren Sie die Sicherung und das alte
   Image bis zur Abnahme der Wiederherstellung auf.
   [Genaue Befehle für Update und Rückkehr](UPDATE.md)

Bei einem fehlgeschlagenen Update bewahren Sie den betroffenen Datenstand
separat auf. Stellen Sie den alten, geprüften Stand in neuen Verzeichnissen
wieder her. Konfigurieren Sie für den Test eigene Mounts und einen eigenen
privaten HTTPS-Zugang. Starten Sie das dazu passende alte Image und prüfen
Sie Anmeldung, Sicherungsintegrität und historische Ausgaben, bevor Sie den
privaten Zugang umschalten. Für das historische Web-Preview gilt das
[separate Wiederherstellungsverfahren](RESTORE.md).

## Windows-Technikvorschau

Die deutsche Setup-Datei installiert eine private x64-Laufzeit und die
gemeinsame Anwendung für einen synthetischen Test. Wählen Sie einen leeren
lokalen Installationsordner. Öffnen Sie anschließend **Notenarchiv-Laufzeit
prüfen** im Startmenü. Die Prüfung erstellt und entfernt ein temporäres
Testarchiv. Sie prüft Einzelinstanz, lokalen Webserver, Anmeldung und CSRF,
Worker-Shutdown sowie die Wiederherstellung der Testdatenbank.

Für eine erneute Installation beenden Sie die Prüfung, deinstallieren die
Technikvorschau in Windows und starten die Setup-Datei erneut. Wählen Sie
wieder einen leeren Codeordner. Der reguläre Windows-Programmstart,
Archivbetrieb, native OCR, Migrationen bestehender Installationen und die
Wiederherstellung eines vollständigen Windows-Archivs folgen mit dem
freigegebenen Windows-Paket. Die Technikvorschau arbeitet ausschließlich mit
synthetischen Daten. [Windows-Prüfnachweise](windows-offline-installer.md)

## Installierter Windows-Anwendungskandidat

1. Prüfen Sie die Prüfsumme der für den Test vorgesehenen Setup-Datei. Starten
   Sie das Setup mit einem normalen Windows-Benutzerkonto. Wählen Sie einen
   leeren lokalen Installationsordner.
2. Öffnen Sie **Notenarchiv** im Startmenü. Beim ersten Start folgt die
   Einrichtung des Archivkontos im Konsolenfenster. Danach öffnet sich die
   Anmeldeseite im Standardbrowser. Lassen Sie das Konsolenfenster geöffnet,
   solange Sie Notenarchiv verwenden. Drücken Sie dort zum Beenden die
   Eingabetaste und warten Sie, bis Server und Hintergrundarbeit beendet sind.
3. Für eine Aktualisierung beenden Sie Notenarchiv, bewahren die bisherige
   Setup-Datei auf, deinstallieren das Programm und installieren die neue
   Programmversion. Der getrennte Datenordner
   `%LOCALAPPDATA%\Notenarchiv` bleibt erhalten.
4. Falls die neue Programmversion eine Datenbankaktualisierung verlangt,
   führen Sie im Installationsordner in PowerShell aus:

   ```powershell
   .\runtime\python.exe -I -B .\app\scripts\windows_launcher.py --update-database
   ```

   Bewahren Sie die angezeigte Sicherungskennung auf. Für die Rückkehr zur
   vorherigen Programmversion installieren Sie deren Setup-Datei erneut.
   Verwenden Sie dann den zum alten Stand passenden Sicherungsbezeichner
   für die Wiederherstellung:

   ```powershell
   .\runtime\python.exe -I -B .\app\scripts\windows_launcher.py --restore-database SICHERUNGSKENNUNG
   ```

   Die Datenbankwartung benötigt einen beendeten Anwendungsbetrieb. Die
   Sicherung der Datenbank ergänzt die separate Archiv- und Dateisicherung.

Verwenden Sie für die Erprobung synthetische Daten. Verwaltete Schreibvorgänge
ins Windows-Archiv bleiben bis zur Freigabe der Speicherprüfung gesperrt.
[Windows-Prüfnachweise](windows-offline-installer.md)
