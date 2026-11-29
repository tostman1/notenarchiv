# Einzelprüfung und Freigabe

## Drehung einzelner Inhaltsplätze

Die unabhängige, unbestätigte Regionsvorschau erhält im Folgepaket ebenfalls eine
eigene Vorschaudrehung pro Platz. Diese reine Vorschau speichert keine logischen
Seiten und ersetzt weder einen gespeicherten Inhaltsvorschlag noch dessen Prüfung.
Leere Plätze übertragen ihre Drehung nicht; wiederholte Regionen können in der
Vorschau verschieden gedreht werden. Die Erweiterung ist lokal getestet, noch
nicht in der abschließenden Integrations-CI verifiziert.

Im getrennten Formular „Regionsfolge als musikalischen Inhaltsvorschlag speichern“
hat jeder Inhaltsplatz eine eigene Drehung im Uhrzeigersinn: 0°, 90°, 180° oder
270°. Leere Plätze werden ausgelassen; ihre Drehung wird nicht auf den nächsten
Platz übertragen. Dieselbe Region darf mehrfach mit verschiedenen Drehungen
vorkommen. Die Drehung wird im gespeicherten Inhaltsvorschlag festgehalten und in
dessen Inspektionsvorschau wiedergegeben. Originaldatei, Regionsgrenzen und frühere
Vorschläge bleiben unverändert. Speichern ist weiterhin weder Sichtprüfung noch
musikalische Freigabe. Diese Erweiterung ist lokal getestet; die native Browser-
und Integrationsprüfung dieses Folgepakets steht noch aus.

## Ausgewählte Regionen als Inhaltsvorschlag speichern

Die Regionsfolge lässt sich getrennt von der Ganzdokument-Zuordnung speichern.
Vorhandene Inhaltsausgaben zuerst prüfen; falls nötig unter **Neue musikalische
Inhaltsausgabe anlegen** Arrangement und Stimme bewusst wählen und das Anlegen
ausdrücklich bestätigen. Gleiche Titel sind keine gemeinsame Identität.

Unter **Regionsfolge als musikalischen Inhaltsvorschlag speichern** die Ausgabe
und ihre angezeigte aktuelle Vorschlagsrevision wählen (0 vor dem ersten
Vorschlag). Regionen in Reihenfolge auswählen; leere Plätze werden ausgelassen,
Wiederholungen bleiben eigene Vorkommen. Ein veralteter Stand wird abgewiesen.
Nur aktuelle Regionsrevisionen sind für neue Vorschläge zulässig; historische
Revisionen bleiben separat vorschaufähig. Das Speichern erzeugt weder visuelle
Inspektion noch musikalische Freigabe oder Nutzbarkeit in neuen Ausgaben.
Die bisherige Ganzdokument-Zuordnung bleibt unverändert.

### Gespeicherten Inhaltsvorschlag prüfen und separat freigeben

Unter **Gespeicherte Inhaltsvorschläge ansehen** die gewünschte Revision öffnen.
Die Vorschau verwendet deren gespeicherte Reihenfolge und exakte Regionsrevisionen,
nicht die aktuell ausgewählten Felder. Alle Seiten, wiederholten Vorkommen und
Fortsetzungen prüfen; das Öffnen allein speichert keine Prüfung.

Erst anschließend die Erklärung zur vollständigen Sichtprüfung aktivieren und
**Diese Inhaltsrevision als visuell geprüft bestätigen** wählen. Dies erteilt
noch keine musikalische Freigabe. Danach kann ausschließlich derselbe Prüfer mit
eigener Erklärung **Diese geprüfte Inhaltsrevision musikalisch freigeben** wählen.
Geänderte Regionen, Quellen oder Vorschläge werden abgewiesen: aktuellen Vorschlag
erstellen und erneut prüfen. Eine Teilfreigabe bestätigt weder andere Sätze noch
die ganze Komposition oder Originaldatei. Historische Vorschauen bleiben sichtbar,
sind aber keine Abkürzung zur Freigabe veralteter Inhalte.

Dieser zusätzliche Workflow ist lokal implementiert; native Browser- und kombinierte
Integrationsprüfung des Folgepakets sind noch offen. Er ersetzt nicht die folgende
Ganzdokument-Prüfung und deren Publikationsauftrag.

1. **Prüfwarteschlange** öffnen und **Version prüfen und zuordnen** wählen.
2. Die tatsächliche PDF Seite für Seite betrachten. Dateiname und erkannter
   Text stehen daneben als Hinweise, nicht als Freigabe. Erkennungskonflikte
   immer manuell klären; bei Scans ersetzt ein guter Dateiname keine Prüfung.
3. Arrangement/Ausgabe, Instrumentenvarianten mit Stimmung/Notation und sämtliche
   enthaltenen Stimmen kontrolliert auswählen. Mehrfachauswahl ist möglich;
   kombinierte Stimmen bleiben eine ungeteilte PDF. **Zuordnung speichern**.
4. Alle Seiten und die jetzt gespeicherte Zuordnung visuell kontrollieren.
   Die persönliche Erklärung aktivieren und **Visuelle Prüfung speichern**.
   Ein Neuladen, Vorschauöffnung oder die Prüfung eines anderen Kontos ersetzt
   diesen Schritt nicht. Jede Korrektur erzeugt einen neuen Prüfstand.
5. Die getrennte Freigabeerklärung aktivieren und **Freigabe beauftragen**.
   Die Auftragsseite zeigt Fortschritt/Fehler. Nutzbar wird diese Version erst
   nach der sicheren, verifizierten kanonischen Publikation durch den Worker.
6. Ein falscher gespeicherter Vorschlag kann verworfen werden. PDF und Historie
   bleiben erhalten. Anschließend eine neue Zuordnung speichern und erneut prüfen.

Bei veraltetem Prüfstand oder geändertem Dateihash: Seite neu laden, Zuordnung
kontrollieren und erneut prüfen. Fehlgeschlagene oder ungeklärte Publikation
erteilt keine Freigabe. Alte bereits bestätigte Ausgaben werden durch neue
Kandidaten oder fehlende RAW-Dateien nicht gelöscht oder stillschweigend ersetzt.

RAW bleibt unverändert; nur eigene CLEAN-Kopien erhalten kanonische Namen. Die
Prüfgeschichte hält Konto, Zeit, Version und Zuordnungsereignisse fest. Export
ist hier keine automatisch verfügbare Funktion.

## Lokale OCR ausdrücklich starten

**Alle Seiten lokal mit OCR analysieren** startet einen Hintergrundauftrag für
die unveränderte, verifizierte CLEAN-Quellkopie. Auf der Auftragsseite sind
Fortschritt und Abbruch verfügbar. OCR berücksichtigt alle Quellseiten auch bei
vorhandenem PDF-Text; Dateiname und erkannte Texte bleiben lediglich Vorschläge.
Anschließend zeigt die Prüfseite lokale OCR-Evidenz mit Quellseite und Kontext.
Eine erneute Analyse verwendet passende bereits gespeicherte Seitenevidenz.

OCR verändert weder gespeicherte Zuordnungen noch eine vorhandene Freigabe und
ersetzt niemals Ihre visuelle Prüfung. Falsche Vorschläge wie gewohnt manuell
korrigieren. Die lokale OCR-Laufzeit ist zunächst im Server-Container enthalten;
eine native Windows-Verteilung und der vollständige Segmentierungseditor sind noch
nicht geliefert. Ein ungeklärter Prozessabbruch erfordert Prüfung statt eines
automatischen erneuten Versuchs.

### Quellseite und rechteckigen Bereich analysieren

Die ausgewählte OCR-Seite und die Bereichsgrenzen beziehen sich auf die
angezeigte Originalseite, nicht auf eine musikalisch bestätigte Region.
Grenzen werden als Prozentwerte von links/oben eingegeben: links und oben
`0`, rechts und unten `100` bedeuten die ganze ausgewählte Seite. Links muss
kleiner als rechts und oben kleiner als unten sein. Die Seitennummer beginnt
bei `1`. Gedrehte Seiten und abweichende Seitenformate werden anhand ihrer
Originalgeometrie berücksichtigt.

Die Analyse eines Bereichs verarbeitet nur diese Seite und dieses Rechteck.
Sie erstellt keine musikalischen Teilseiten, teilt kein Heft auf und verändert
keine bestehende Freigabe. Gespeicherte OCR-Bilder sind geschützte Auszüge der
erneut hashgeprüften Quelle. Bild, Text und Wort-Konfidenz dienen zur Erklärung
des Vorschlags; sie ersetzen weder die vollständige Sichtprüfung noch die
gesonderte Freigabe. Ein unbekannter oder widersprüchlicher Titel beziehungsweise
eine unklare Stimme muss weiterhin manuell geklärt werden.

### Ausgewählten Bereich ausdrücklich teilen

Im Abschnitt **Ausgewählten Bereich ausdrücklich in zwei neue Bereiche teilen**
wählen Sie horizontal (oben/unten) oder vertikal (links/rechts). Die Prozentposition
gilt innerhalb des ausgewählten sichtbaren Rechtecks; `50` teilt mittig.
Bestätigen Sie ausdrücklich, dass zwei neue Bereiche entstehen, und speichern Sie.
Beide Bereiche werden gemeinsam angelegt oder bei einem Konflikt gar nicht.
Bestehende Regionen, frühere Inhaltsfolgen und Freigaben bleiben unverändert.
Das ist keine automatische Segmentierung oder musikalische Freigabe. Wählen Sie
die gewünschten Bereiche anschließend ausdrücklich für Vorschau beziehungsweise
einen neuen Inhaltsvorschlag aus. Diese neue Bedienfunktion wartet noch auf ihre
native Browser- und Integrationsverifikation.

### Zwei angrenzende Regionen ausdrücklich vereinigen

Im gesonderten Abschnitt **Zwei angrenzende Regionen ausdrücklich vereinigen**
wählen Sie zwei aktuelle Regionen derselben Quellseite. Nur exakt angrenzende
Rechtecke mit einer vollständig gemeinsamen Kante lassen sich vereinigen:
Lücken, Überlappungen oder eine nicht rechteckige Gesamtfläche werden abgewiesen.
Bestätigen Sie die Vereinigung ausdrücklich. Es entsteht eine neue Region;
beide bisherigen Regionen und alle historischen Inhalts- und Freigabepins bleiben
erhalten. Veraltete Revisionen erfordern erneutes Laden. Die neue Region muss für
einen Inhaltsvorschlag anschließend ausdrücklich gewählt und gesondert geprüft
werden. Native Browser- und Integrationsverifikation dieser Ergänzung sind offen.

### Rechteck speichern und bearbeiten

Im nachfolgenden Editor-Inkrement kann derselbe Bereich mit **Region unbestätigt
speichern** dauerhaft erfasst werden. Diese Funktion ist von der OCR-Analyse
getrennt: OCR allein speichert keine musikalische Region. Die Originaldatei bleibt
unverändert; das gespeicherte Rechteck ist noch keinem Werk oder einer Stimme
zugeordnet und weder geprüft noch freigegeben.

Eine gespeicherte Region über ihre Schaltfläche laden, Grenzen kontrollieren und
erneut speichern: Es entsteht eine neue Revision derselben Region. **Neue Region**
löst die Bearbeitung von der bisherigen Region. Während die PDF lädt oder eine
andere Seite rendert, sind gespeicherte Regionsschaltflächen deaktiviert. Bei
veraltetem Stand neu laden; fremde Änderungen werden nicht überschrieben.
Fehlt die verifizierte CLEAN-Kopie oder die gespeicherte Originalgeometrie,
wird nicht gespeichert. Frühere Revisionen und historische Ausgaben bleiben
erhalten. Zusammenlegen, Reihenfolge, Dokumentvorschau und die musikalische
Regionsfreigabe sind weiterhin offene Funktionen. Die technische Browserabnahme
dieses Editor-Inkrements steht vor seiner Integration noch aus.

### Temporäre Regionsfolge vorschauen

Im nachfolgenden Vorschau-Batch lassen sich gespeicherte Regionsrevisionen über
acht Vorschauplätze ausdrücklich anordnen. Leere Plätze werden ausgelassen;
dieselbe Region darf bewusst mehrfach vorkommen. **Unbestätigte Folge vorschauen**
öffnet die sichere PDF-Ansicht dieser Reihenfolge. Dies speichert keine Edition
und ist weder musikalische Freigabe noch regulärer Archivexport. Die ausgewählten
Revisionen bleiben fest: Eine spätere Grenzkorrektur verändert diese Vorschau-URL
nicht. **Zurück zur Quellprüfung** führt zur unveränderten Originalquelle zurück.
Die native Browserprüfung dieses Folge-Batches steht noch aus.

## Navigation und Stapelfreigabe

**Vorherige Version** und **Nächste Version** wechseln durch die Prüfwarteschlange.
Die eigene visuelle Prüfung bleibt pro Version/Zuordnung gespeichert. In der
Warteschlange können nur einzeln von Ihnen geprüfte Entwürfe ausgewählt werden.
Maximal 25 Versionen auf der aktuellen Seite auswählen, die getrennte Erklärung
aktivieren und **Stapel-Freigabe beauftragen** wählen. Veraltete, geänderte,
ungeprüfte oder widersprüchliche Versionen führen zur Ablehnung des ganzen Stapels;
es werden keine Teilaufträge gespeichert. Die Auswahl läuft nach einer Stunde ab.
Nach Neuladen ist eine aktuelle Auswahl möglich. Die Dateien werden erst nach ihren
individuellen erfolgreichen Publikationsaufträgen nutzbar; der Stapel ist keine
gemeinsame atomare Dateisystempublikation.
# Intakte Originalseiten als Inhaltsfolge

Unter „Originalseiten ohne Regionsaufteilung als Inhaltsfolge speichern“ eine
vorhandene Inhaltsausgabe wählen und deren aktuelle Revision eingeben. Die
kommagetrennten Seitennummern beginnen bei 1; beispielsweise `2,1,2` erhält diese
Reihenfolge einschließlich der Wiederholung. Höchstens 500 Vorkommen sind erlaubt.
Die gewählte Drehung gilt für jedes Vorkommen. Ganze Originalseiten bleiben erhalten;
es werden dafür keine Regionen angelegt und keine RAW- oder CLEAN-Dateien verändert.

Der gespeicherte Inhaltsvorschlag lässt sich mit seinen festgehaltenen Seiten und
Drehungen ansehen. Speichern und Vorschau sind keine Sichtprüfung oder Freigabe.
Die getrennte Sichtprüfung jedes Vorkommens und anschließende musikalische Freigabe
bleiben erforderlich. Veraltete Datei- oder Ausgabenstände werden abgewiesen.
Bereits gespeicherte gemischte Folgen aus ganzen Seiten und Regionen können im
Folgeinkrement mit höchstens 16 Vorkommen vorgeschaut werden. Eine gemeinsame
gemischte Bearbeitungsmaske ist noch nicht verfügbar. Physische Druck- und
NAS-Abnahme bleiben getrennte Schritte.
# Gemischte Originalseiten und Regionen

Für intakte Bücher akzeptiert die Originalseitenfolge auch ausdrücklich angegebene
aufsteigende Bereiche, etwa `1-25,27,27`. Reihenfolge und Wiederholungen bleiben
erhalten; höchstens 500 Vorkommen werden ausgewählt. Absteigende, ungültige oder
überlange Bereiche werden abgewiesen. Dies teilt keine Originalseite und erzeugt
keine automatische Sichtprüfung oder Freigabe.

Unter „Originalseiten und Regionen ausdrücklich kombinieren“ können bis zu acht
Positionen als ganze Originalseite oder aktuelle Regionsversion gewählt werden.
Leere Plätze werden ausgelassen; Reihenfolge, Wiederholungen und die Drehung jeder
Position bleiben ausdrücklich gespeichert. Ausgabe und aktuelle Vorschlagsrevision
müssen bewusst gewählt werden. Ein veralteter Quell- oder Regionsstand wird
abgewiesen. Das Speichern erzeugt nur einen Inhaltsvorschlag: Sichtprüfung und
musikalische Freigabe bleiben getrennte, ausdrücklich auszuführende Schritte.
