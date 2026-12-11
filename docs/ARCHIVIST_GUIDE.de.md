# Notenarchiv im Alltag

## Projektvorlagen und Vergleich

Vorlagen übernehmen nur die ausdrücklich ausgewählten Projektbereiche. Gespeicherte
Projekt-Standardstimmen bleiben maßgeblich; spätere Mitgliederänderungen ersetzen
sie nicht automatisch. Instrumentgruppen verwenden diese gespeicherten Stimmen,
persönliche Zuordnungen bleiben bei der Vorbereitung wirksam.

Auch archivierte Projekte erlauben das Lesen ihrer Geschichte und Ausgabehinweise.
Alte Revisionen ohne gespeicherten Vergleichsstand werden ausdrücklich markiert.
Vergleiche ändern keine historischen Ausgaben und starten keine Neuerzeugung.
Überschreitet ein Vergleichsstand die Größenbegrenzung von 8 MiB, wird die gesamte
Änderung zurückgenommen. Wenden Sie sich für eine unterstützte Wiederherstellung
an die Administration; löschen Sie keine unveränderliche Geschichte.

Dieser Leitfaden richtet sich an Archivar:innen. Die Schritte lassen sich
mit der synthetischen Testinstallation üben. Verwenden Sie für die
Vorbereitung der Installation die [Installationsanleitung](INSTALL.de.md).

## Neue PDFs ins Archiv übernehmen

1. Legen Sie die PDFs über den vereinbarten Eingangsweg im vorgesehenen
   RAW-Ordner ab. Öffnen Sie in Notenarchiv **Indizierung** und wählen Sie
   den betreffenden Ordner. Ein leeres Ordnerfeld umfasst den gesamten
   RAW-Bestand.
2. Bestätigen Sie den Umfang und starten Sie **Indizieren**. Der
   Auftragsstatus zeigt, wann die Archivkopien geprüft werden können.
   Die Originale in RAW bleiben unverändert.
3. Öffnen Sie **Prüfwarteschlange** und bei einer neuen Version
   **Version prüfen und zuordnen**. Vergleichen Sie die sichtbaren
   Seiten mit Titel, Ausgabe, Instrument und musikalischer Stimme.
4. Speichern Sie die Zuordnung und danach die ausdrücklich bestätigte
   visuelle Prüfung. Beauftragen Sie die Freigabe. Bei Sammelfreigaben
   wird die visuelle Prüfung jeder betroffenen Version vorausgesetzt.

Für eine Texterkennung können Sie alle Seiten, eine bestimmte Seite
oder einen markierten Bereich auswählen. Verwenden Sie die erkannten
Titel und Stimmen als Hinweise und prüfen Sie diese am PDF. Ein OCR-Hinweis
ändert die Freigabe nicht. Ist OCR gesperrt, beachten Sie die eingeblendete
Voraussetzung. Sie können das PDF weiterhin ansehen und manuell zuordnen.

Bei mehreren Werken auf einer Seite markieren Sie die Bereiche im
Notenbetrachter, speichern sie und ordnen die Inhaltsfolge ausdrücklich
zu. Prüfen Sie Übergänge und gemeinsam verwendete Seiten, bevor Sie die
Inhalte bestätigen. Bewahren Sie bei Abweichungen die ursprüngliche
Seitenfolge als Ausgangspunkt für die Prüfung auf.

## Aufbereitung vergleichen und prüfen

Öffnen Sie **Scanaufbereitung** und wählen Sie eine Archivkopie. Laden
Sie bei Bedarf ein gespeichertes Profil und vergleichen Sie auf einer
repräsentativen Seite **Vorher und nachher vergleichen**. Prüfen Sie
insbesondere Notenlinien, Vorzeichen, handschriftliche Einträge und Ränder.
Erstellen Sie anschließend mit **Neue Bearbeitung zur Prüfung erstellen**
eine separate Fassung für die Prüfwarteschlange. Die Aufbereitung verwendet
die verifizierte Archivkopie und ändert weder RAW noch die bestehende
CLEAN-Kopie. Prüfen und bestätigen Sie die neue Fassung vor der Verwendung.

## Finden, im Projekt verwenden und als PDF ausgeben

- In der **Notenbibliothek** können Sie Freitext, Kategorien, Genres,
  Tags und Dauer kombinieren. Entfernen Sie einen aktiven Filter über
  seinen Chip. Blenden Sie bei Bedarf vorübergehend alle Filter ein.
- Öffnen Sie das Arrangement der gesuchten Ausgabe. Die Notenansicht
  unterstützt Seitenwahl, Breitenanpassung und vorübergehende Drehung.
  Vergleichen Sie bei mehreren Ausgaben die musikalische Stimme und
  Edition vor der Auswahl.
- Legen Sie in **Projekte** die gemeinsame Reihenfolge und Reserveplätze
  fest. Speichern Sie die Stimmvorgaben pro Person und prüfen Sie die
  Matrix auf fehlende oder abweichende Zuordnungen. Lesen Sie die
  Vorprüfung und bestätigen Sie bewusst, wenn bei fehlenden Noten ein
  Platzhalter ausgegeben werden soll.
- Erzeugen Sie anschließend die Lese-PDF oder verwenden Sie eine
  passende **Druckvorlage** für eine separate Druck-PDF. Prüfen Sie
  Blattseiten, Drehlage, Skalierung und Bindekante in der Blattvorschau.
  Das gilt besonders für Marschbücher und beidseitige Blätter.
- Die Ausgabenbibliothek enthält vorhandene Erzeugnisse und deren
  Status. Nutzen Sie eine neue Ausgabe für geänderte Zuordnungen und
  lassen Sie historische Ausgaben erhalten. Für einen historischen
  Nachdruck können vollständige Blätter mit ihren Rückseiten gewählt
  werden. Prüfen Sie mitgedruckte Nachbarstücke auf gemeinsam belegten
  Bögen.

### Für forScore ausgeben

Wählen Sie bei der Projektvorprüfung oder bei der musikalischen Leitung
**forScore-Paket**. Prüfen Sie Ausgaben und Fehlnoten wie bei einer Lesemappe.
Nach erfolgreicher Verarbeitung enthält jedes persönliche ZIP seine PDFs,
`Setlist.4ss` und ein Manifest. Packen Sie das ZIP in „Dateien“ aus und
importieren Sie zuerst die PDFs und danach `Setlist.4ss`. Die Setlist zeigt
die gemeinsame Reihenfolge mit Platzhaltern für Reserven und bestätigte
Fehlnoten.

Öffnen Sie in der früheren oder neuen Ausgabengruppe den Paketvergleich.
Importieren Sie unveränderte PDFs nicht erneut. Bei einer neuen Version
importieren Sie den neuen Dateinamen zusätzlich und behalten die ältere
markierte PDF. Ein Überschreiben gleicher Dateinamen nach einer
Metadatenänderung entscheiden Sie nach einer Sicherung Ihrer
forScore-Bibliothek. Entfernte Setlist-Verweise löschen keine PDF.
Der iPad-Praxistest für Import und Annotationen steht noch aus.

## Wenn ein Auftrag fehlschlägt

Öffnen Sie **Aufträge** und wählen Sie den Eintrag. Notieren Sie Zeitpunkt,
Auftragskennung und die angezeigte Meldung ohne Mitglieder- oder Notendaten
weiterzugeben. Prüfen Sie die in der Meldung genannte Voraussetzung.
Bei einer unklaren Publikation oder einem unklaren Prozessstatus ist
die dokumentierte Wiederherstellung durch den Betrieb vorgesehen.
Sicherung und Wiederherstellung sind im [Betriebsleitfaden](BACKUP.md)
beschrieben. Eine Schrittfolge für die spätere Produktabnahme finden Sie
in den [manuellen Abnahmetests](MANUAL_ACCEPTANCE_TESTS.md).
