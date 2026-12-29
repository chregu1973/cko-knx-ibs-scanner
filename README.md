# CKO KNX IBS Scanner

Lokaler Windows-Assistent für KNX-Inbetriebnahme, ETS-Projektvergleich,
KNX/IP- und KNX-USB-Diagnose.

## Version 1.2.4

- **Geräteinfo für alte Geräte:** BCU 1, BCU 2 und BIM M112 (Maske 7.0) werden zusätzlich über ihre Speicherstellen gelesen (Hersteller, Applikation). Antwortet ein Gerät nur teilweise oder baut es die Verbindung ab, bleiben die bereits gelesenen Angaben erhalten; bisher erschien nur eine Fehlermeldung.
- Geräteinfo zeigt den Hersteller mit Namen (bisher nur Siemens).

## Version 1.2.3

- **«Werte lesen» liest alle lesbaren Adressen:** Mit ETS-Projekt entscheidet das L-Flag der verknüpften Objekte statt Name und Datentyp. Bisher wurden z. B. Ausfallmeldungen, Stellgrössen und Betriebsarten übersprungen. Gilt auch für «Status lesen» in der Raumansicht; ohne Projekt bleibt die bisherige Auswahl.

## Version 1.2.2

- Linienscan prüft auch Adresse 0 (Linien-/Bereichskoppler, IP-Router); bisher begann er bei 1.

## Version 1.2.1

- **Linienscan verliert keine Abfragen mehr:** Telegramme gehen einzeln auf den Bus, das nächste erst nach der Bestätigung des vorherigen. Vorher liefen vier Abfragen gleichzeitig, und je nach Schnittstelle gingen dabei Abfragen verloren.
- Linienscan: «Parallele Abfragen» (Standard 1) und «Wartezeit je Adresse» (Standard 1,5 s) einstellbar. Adressen, die wegen eines Sendefehlers nicht geprüft werden konnten, werden gemeldet statt als frei gewertet.

## Version 1.2.0 – Funktionserkennung und Raum-Visu

- **Funktionen automatisch erkennen** – ohne Namenskonvention: Aus Verknüpfungen, Datentypen, Flags und Geräten wird erkannt, was geschaltet wird (Licht geschaltet/gedimmt/Farbe, Steckdose, Storen mit Lamelle, Rollladen, Markise, Vorhang, Heizung/Raumregler, Messwerte, Szenen). Alle Adressen eines Aktorkanals bilden eine Funktion (Schalten + Status + Dimmen + Wert bzw. Auf/Ab + Stopp + Position + Lamelle). GAs an mehreren Kanälen werden zu Gruppen- bzw. Zentralfunktionen. ETS6-Funktionen im Raum haben Vorrang.
- **Raum aus dem Projekt:** vom Taster/Sensor im Raum, der dieselbe GA sendet (Aktoren sitzen im Verteiler), sonst aus Raumnummer/-name im GA-Namen (führende Nullen egal). Vom GA-Namen wird nur die im Raum eindeutige Bezeichnung gebraucht – Etage, Raum, Gewerk und Befehlswörter werden entfernt.
- **Raumansicht als einfache Visu:** Klick auf einen Raum zeigt die Funktionen als Kacheln mit Live-Status und Bedienung (Ein/Aus, Helligkeit, Auf/Stopp/Ab, Position), «Status lesen», Details mit Begründung und Typ-Korrektur (gespeichert auf diesem PC).
- **Taster-Abbild:** jede Taste/Wippe mit der Funktion, die sie bedient, und ihren Parametern aus dem Projekt (z. B. «Szenennummer: Szene 15», «Wert für langen Tastendruck: Aus») – ausgeblendete Alt-Einstellungen werden nach den Regeln der Applikation weggelassen; ⚠ wenn ein Taster einen Befehl sendet, den kein Gerät empfängt (mit Befehl und GA).
- **Messwerte:** Temperatur, Luftfeuchte (% rF und g/m³), CO₂ und Helligkeit; «↻ Lesen» auf den Kacheln.
- **Szenen:** 1-Byte-Adressen mit «Szene» im Namen oder Objekttext werden als Szenennummer gelesen statt als Impulse.
- **Gebäude:** Etagen immer von oben nach unten (UG/EG/OG/DG aus dem Namen erkannt) – vorher konnte das 1.OG unter dem EG stehen. Übersicht mit Anzahl erkannter Funktionen, «Zentral & ohne Raum» und Export der Funktionsliste als CSV.
- ETS-Projekt wird mit deutschen Objekttexten gelesen («Taste 1, links», «Schalten»).

## Version 1.1.1

- Datentyp-Vermutung: 1-Byte-Adressen ohne Hinweis im Namen werden als Prozent (5.001) vermutet statt als Zähler (5.010) – z. B. «40 %» statt «102 counter pulses».
- Englische Einheiten aus xknx auf Deutsch («Impulse» statt «counter pulses»/«pulses»).

## Version 1.1.0

Neuer Aufbau in sechs Schritten: **1 Projekt** (ETS-Projekt, Projektpasswort und Secure-Schlüsselbund – alles optional) · **2 Verbindung** (einrichten und Linie scannen) · **3 Gruppenmonitor** · **4 Topologie & Geräte** · **5 SCO-Objekt** · **6 Gebäude**. «↺ Zurücksetzen» leert alles für ein neues Projekt, die KNX-Verbindung bleibt bestehen.

- **Schnellbedienung in jeder Ansicht:** Gruppenadresse oder Name eingeben, Wert, «Lesen»/«Senden»/«Umschalten» – die Rückmeldung (auch auf der zugehörigen Status-Adresse) erscheint direkt daneben mit Antwortzeit.
- **Gebäude:** Haus mit Etagen und Räumen aus der ETS-Gebäudestruktur; Räume leuchten bei Busaktivität und zeigen den letzten Wert. Klick auf einen Raum zeigt Funktionen, Gruppenadressen mit aktuellen Werten und Geräte.
- **Datentyp ohne Projekt-DPT:** DPT vom verknüpften Kommunikationsobjekt, sonst vermutet aus Name/Einheit und Telegrammlänge (wie die ETS) und als «vermutet» gekennzeichnet; pro Kachel bestätigen oder ändern – gilt sofort, auch für den letzten Wert.

Gruppenmonitor zum Beobachten, Bedienen und Testen – mit oder ohne ETS-Projekt:

- **Live-Kacheln:** jede Gruppenadresse als Kachel nach Haupt-/Mittelgruppe oder Funktion. Lampen leuchten, Dimmer füllen sich, Storen fahren, Thermometer, CO₂-Ampel, Wind-Rad, RGB-Farbe, Betriebsart. Jede Kachel pulsiert beim Telegramm (Schreiben, Lesen, Antwort, eigenes Senden).
- **Bedienen:** Klick auf die Kachel öffnet das passende Bedienelement (Ein/Aus, Auf/Ab, Dimmen, Prozent-Regler, Wert, Szene, Farbe, Betriebsart) und «Wert lesen». Senden ist gesperrt, bis es oben für 30 Minuten freigegeben wird.
- **Ohne Projekt:** Gruppenadressen erscheinen mit dem ersten Telegramm; Datentyp pro Kachel festlegen oder Rohwert (Hex) senden.
- **Bus-Netz:** animierte Ansicht – Sender (nach Linie) links, Gruppenadressen rechts, jedes Telegramm fliegt als Lichtpunkt über den Bus.
- **Busaktivität:** Telegramme pro Sekunde, geschätzte Buslast, aktivster Sender, Live-Ticker.
- **Funktionstest mit Rückmeldung:** in vier erklärten Schritten. Bedienbare Befehls- und Status-Adressen werden aus dem Projekt vorgeschlagen (Melder wie Magnetkontakte nie), aber nicht vorausgewählt; gruppiert nach Haupt-/Mittelgruppe oder Funktion, Suche und Filter («nur Fehler»), ganze Gruppe testen, Tests einzeln/ausgewählt/alle entfernen. Wartet auf den passenden Statuswert (bei Bedarf nachlesen), Ergebnis mit Antwortzeit, Prüfprotokoll als HTML und CSV.
- **Aufnahme & Wiedergabe:** Busverkehr mit Zeitstempeln aufnehmen, speichern, laden, animiert abspielen (1–10×) und auf Wunsch die Schreib-Telegramme erneut auf den Bus senden.
- **KNX Data Secure für jede Verbindungsart** (KNX/IP UDP/TCP, TCP Secure, USB): ETS-Schlüsselbund (.knxkeys) in der Übersicht laden – verschlüsselte Gruppenadressen werden lesbar, mit 🔒 markiert und lassen sich schalten. Ohne Schlüssel erscheinen Secure-Telegramme als «🔒 Schlüssel fehlt» statt zu verschwinden. Der Scanner zeigt, ob die aktuelle Quelladresse als Data-Secure-Sender eingetragen ist, und schlägt passende Tunneladressen aus dem Schlüsselbund vor. Schlüssel bleiben nur im Arbeitsspeicher.
- Telegrammliste als CSV speichern; Windows-Build mit selbst übersetztem PyInstaller-Bootloader (weniger Fehlalarme von Virenscannern).

## Version 1.0.11

- SCO-Vorschläge: Gruppenadressen ohne verknüpftes Kommunikationsobjekt werden nur noch bei eindeutigem Namen vorgeschlagen («Griesser», «SCO», «SunControl», «6 Byte»). «Sektor» allein reicht nicht mehr – damit erscheinen keine 1-Bit-Adressen wie «Fensterreinigung | Sektor 2» mehr.

## Version 1.0.10

- Seitenleiste: scrollt in niedrigen Fenstern, statt die unteren Buttons (Feedback, Beenden, Zurück zur Toolbox) abzuschneiden; bei wenig Höhe kompakteres Logo.

## Version 1.0.9

- Update-Hinweis: Beim Start fragt der Scanner einmal die öffentliche Versionsliste der CKO Toolbox ab und zeigt bei einer neueren Version «⬆ Version x.y.z verfügbar» in der Seitenleiste (Link zur Download-Seite). Es werden keine Projekt- oder Anlagendaten übertragen; ohne Internet erscheint einfach nichts. Abschaltbar über «Beim Start auf Updates prüfen».
- Enthält die Änderungen aus 1.0.8.

## Version 1.0.8

- SCO-Objekt: Vorschläge für die Gruppenadresse kommen aus der Objektgrösse im ETS-Projekt – nur GAs mit 6-Byte-Objekten erscheinen (vorher reichte z. B. «Sektor» im Namen, wodurch auch 1-Bit-Adressen auftauchten). GAs ohne verknüpftes Objekt werden weiter über den Namen erkannt.
- «Sperre zurücksetzen» schlägt nur 1-Bit-Adressen vor; die Live-Dekodierung nutzt die Objektgrösse ebenfalls.
- Übersicht: «offen» heisst jetzt «ungeprüft» (noch nicht am Bus geprüft) – mit Hinweis, wie viele Platzhalter-/Dummy-Geräte nicht geprüft werden.

## Version 1.0.7

- SCO-Objekt: Button «⟲ Sperre zurücksetzen (1 Bit)» bei den Befehlen. Ein Dialog sendet True oder False an eine frei wählbare Gruppenadresse – z. B. um die Automatiksperre eines Aktors nach Handbedienung zurückzusetzen, damit SCO-Befehle wieder ankommen. Vorschläge aus dem ETS-Projekt (1-Bit-Adressen mit «Sperre», «Automatik», «Hand» … im Namen), letzte Adresse und Wert werden gemerkt; das Telegramm erscheint im Gruppenmonitor als «IBS-Test: Sperre zurücksetzen».

## Version 1.0.6

- Helles und dunkles Design: Umschalter «☀ Helles Design / ☾ Dunkles Design» in der Seitenleiste. Das helle Design ist bei Sonne oder Spiegelungen auf dem Bildschirm besser lesbar. Die Wahl bleibt gespeichert; ohne eigene Wahl folgt der Scanner der Windows-Einstellung.
- Das helle Design wird mit `tools/gen_light_theme.py` aus den dunklen Stylesheets erzeugt (`light.css`), Handkorrekturen in `light-overrides.css`.

## Version 1.0.5

- SCO-Objekt: fester Hinweis oben in der Maske – ohne ETS-Projekt nutzbar, zum Senden und für den Live-Mitschnitt ist aber eine bestehende KNX-Verbindung nötig; mit Button «Zur Verbindung».
- Bei den Senden-Buttons steht jetzt, warum Senden gesperrt ist (keine Verbindung oder Vorschau noch nicht bestätigt). Vorher blieb ein Klick auf den deaktivierten Button ohne Rückmeldung.

## Version 1.0.4

- Sidebar: Button «Fehler oder Idee melden» öffnet das Feedback-Formular der CKO Toolbox im Standardbrowser – Tool und Version sind bereits eingetragen.
- «Zurück zur Toolbox» öffnet ebenfalls den Standardbrowser, statt das Programmfenster zu ersetzen.

## Version 1.0.3

- SCO-Objekt: Befehl 23 mit der ETS-App bestätigt – «Grenzen Automatik Lokalbedienung: Beschattungsposition frei von P0 bis P1» (P1 = von, P2 = bis). Vorher wurden die Parameter fälschlich als Winkel/Höhe gelesen.
- Befehle 17 und 20 nach demselben Muster (Beschattungsposition bei den Sicherheitsgrenzen), als «Annahme» markiert.
- Nicht bestätigte Befehle zeigen die Rohparameter mit «Belegung unbestätigt» statt einer geratenen Deutung; Vorschau und Mitschnitt kennzeichnen sie mit «Annahme».

## Version 1.0.2

- SCO-Objekt: **ETS-Aufzeichnung importieren** – «Telegramme speichern» (XML) oder Gruppenmonitor-Export (CSV) lokal auswerten. Übernommen werden nur Gruppentelegramme mit genau 6 Datenbyte; sie erscheinen mit Herkunft «Import: Dateiname» im Mitschnitt, in der Sektorübersicht und im Export.
- Sidebar: noch nicht verfügbare Bereiche (Gebäude, Prüfungen, Protokoll) vorerst ausgeblendet; Versionsanzeige kommt aus dem laufenden Dienst.
- Optionen: Mitschnitt vor dem Import leeren, nur markierte SCO-Gruppenadressen übernehmen. GA-Namen aus einem geladenen ETS-Projekt werden ergänzt.
- Sektorübersicht unabhängig von der physikalischen Adresse: eine Zeile je GA, Sektor und Herkunft (Bus, Import, IBS-Test); Quelladressen und Prioritäten werden mit ihren Quellen aufgelistet, weil sich Adressen je Tunnel oder nach Neuadressierung ändern.
- Dekodierung Byte für Byte mit den GPA-Auswertungen der Testaufzeichnungen abgeglichen.

## Version 1.0.1

- **Neuer Reiter «Freigabe»** auf der Seite SCO-Objekt: einfache Freigabe wie die Zentrale, wenn die Sicherheit nicht mehr aktiv ist. Es werden nur die Sperren gelöscht (Fahrbefehlssperre und Lokalbedienung oder einzeln), ohne Fahrbefehl und ohne Freigabe für Sicherheitsbefehle.

## Version 1.0.0

Erste stabile Version mit SCO-Objekt. Alle sendbaren Befehle sind am Bus mit einer Beschattungszentrale und der ETS-App geprüft (28.09.2026):

- **Fahrbefehle:** obere/untere Endlage, Beschattungsposition P1–P4, Wipp Auf/Ab (Wippdauer vom Aktor), Stopp – mit Grenz-, Automatik- oder Prioritätsbefehl.
- **Lokalbedienung:** Lang/Kurz Auf/Ab, Stopp, Lang-Kurz; Bit 7 = Automatiksperre setzen (1) oder löschen (0). Die bisherige Deutung lokal/Gruppe stammte aus KNXUltimate und war falsch.
- **Sicherheit:** Setzen = Sperre (Lokalbedienung und/oder Fahrbefehlssperre, P1 = betroffene, P2 = gesetzte Sperren), danach Fahrbefehl mit Warn-, Sicherheits- oder Gefahrenpriorität; Aufheben = beide Sperren einzeln löschen.
- **Dekodierung** wie die ETS-App, abgesichert mit Referenztests aus deren Protokoll; Export in den Downloads-Ordner; Programmfenster schliesst beim Beenden.

## Version 0.9.3

- **Dekodierung nach der ETS-App (GPA) abgeglichen:** Wipp Auf/Ab (Wippdauer vom Aktor) und Stopp als Fahrbefehle, «Lokalbedienung sperren/freigeben», Lamellenwinkel-Korrekturfaktor, «Grenzen Sicherheit», «Grenzen Sicherheit/Automatik Lokalbedienung», Busüberwachung aktiv/inaktiv.
- **Sperre als Maske:** P1 = betroffene Sperren, P2 = gesetzte Sperren. Ungültige Kombinationen (z. B. `01 10 01 02`) werden als «Sperre unbekannt» angezeigt. Die Fahrbefehlssperre setzt jetzt `01 10 01 01` (am Bus mit der ETS-App bestätigt).
- **Neue Masken:** Wipp Auf, Wipp Ab und Stopp bei der Beschattungsposition.
- **Beenden:** Das Programmfenster wird direkt aus der Anwendung geschlossen und hängt nicht mehr an der JavaScript-Brücke.

## Version 0.9.2

- **Export JSON/CSV** speichert den Mitschnitt direkt im **Downloads-Ordner** des angemeldeten Benutzers (auch bei verschobenem Downloads-Ordner). Der Pfad wird angezeigt, «Im Explorer anzeigen» markiert die Datei. Das Programmfenster blockiert Browser-Downloads, deshalb speichert der lokale Dienst die Datei selbst.

## Version 0.9.1

- **Sicherheit wie die Zentrale:** Nach einem Mitschnitt einer Beschattungszentrale korrigiert. Die Sperre trägt keine Priorität (P1 = Sperrart, P2 = 02 zum Setzen, 00 zum Löschen). Setzen = Sperre, danach Fahrbefehl mit Warn-, Sicherheits- oder Gefahrenpriorität; Aufheben = Fahrbefehlssperre und Tastensperre einzeln löschen. Die Telegramme der Zentrale werden Byte für Byte nachgebildet.
- Am Bus mit der ETS-App geprüft: Fahrbefehl (Sektor, Priorität, Fixposition) und lokale Bedienung.

## Version 0.9.0 – SCO-Objekt (6 Byte)

Neue Seite **SCO-Objekt** für das proprietäre SCO-Objekt (6 Byte, «SunControl Object»):

- **Testmaske:** Gruppenadresse, einzelner Sektor (1–512) oder Sektorgruppe; Beschattungsposition (obere/untere Endlage, Fixposition P1–P4) mit Grenz-, Automatik- oder Prioritätsbefehl; lokale oder Gruppenbedienung; Rohtelegramm (Replay aus dem Mitschnitt).
- **Sicherheit für den Sektor:** Setzen = Fahrbefehl mit Warn-, Sicherheits- oder Gefahrenpriorität + Sperre aktiv; Aufheben = Sperre passiv mit gleicher Priorität und Sperrart. Nur nach ausdrücklicher Freigabe. Ein Banner zeigt von hier gesetzte Sperren mit «Aufheben», bis sie gelöscht sind.
- Jede Sendung erst nach **Vorschau** (Hex und Klartext) und Bestätigung; gesendet wird als GroupValueWrite mit genau 6 Datenbyte über die bestehende KNX-Verbindung.
- **Mitschnitt und Datenauflösung:** SCO-Telegramme auf markierten GAs und auf GAs ohne Standard-DPT werden dekodiert (Sektor, Befehl, Priorität, Aktion, P1–P4). «= Vorschau» markiert Byte-gleiche Telegramme – so lassen sich eigene Befehle mit denen der Beschattungszentrale (z. B. im Simulationsbetrieb) vergleichen.
- **Sektorübersicht** je GA, Sektor und Quelle mit Befehlen und Prioritäten; Export des Mitschnitts als JSON oder CSV.
- Belegung nach Flow v3 (hbTec) und KNXUltimate `dpt60001`.

## Version 0.8.2

Version 0.8.2 verhindert veraltete WebView-Inhalte nach einem Update. Die Oberfläche wird immer aus der aktuell installierten Version geladen; die Versionsnummer bleibt direkt in der Sidebar sichtbar.
Der frühere externe Referenzverweis ist vollständig entfernt.

Version 0.8.0 ergänzt eine gezielte Linienauswahl für die KNX-Geräteprüfung und
hebt den ohne ETS-Projekt nutzbaren Linienscan deutlicher hervor. Der native
Windows-Schließablauf wurde zusätzlich abgesichert: Nach dem sauberen Trennen der
KNX-Verbindung wird das WebView-Fenster asynchron geschlossen; ein Watchdog beendet
eine blockierte WebView-Instanz.

Neu: Der KNX-Gruppenmonitor hat eine eigene, übersichtliche Seite. Die Aufzeichnung
kann ohne Trennung der KNX-Verbindung gestoppt und anschließend nach Gruppenadresse,
GA-Bezeichnung, Quelle, Dienst oder Secure-Telegrammen gefiltert werden.

Nach einem physikalischen Adressscan kann eine gefundene Adresse ausgewählt
und über **Gerätedaten lesen** abgefragt werden. Das Tool liest – soweit vom Gerät
unterstützt – Maskenversion, Herstellerkennung, Seriennummer, Firmware,
Programmversion, Bestellinformation, Objektname und PEI-Typ. Nicht jedes KNX-Gerät
stellt alle standardisierten Management-Eigenschaften bereit; fehlende Angaben
werden deshalb nicht als Gerätefehler bewertet.

- Direkte KNX-USB-Verbindung über USB-HID/cEMI
- Siemens OCI702 USB als erstes Referenzmodell
- lokale USB-Erkennung mit Gerätekennung und Seriennummer
- Gruppenmonitor und Geräteprüfung über dieselbe USB-Verbindung
- wählbare physikalische Quelladresse für linienübergreifende Diagnose
- noch nicht implementierte Sidebar-Bereiche sind als „folgt“ deaktiviert
- USB-Verbindungen erfordern zwingend eine freie physikalische Quelladresse
- eigenständiger Linienscan nach belegten physikalischen Adressen ohne ETS-Projekt
- KNX-Verbindung separat trennen, ohne die Anwendung zu beenden
- verständliche Diagnose, wenn die lokale KNX-Busbestätigung ausbleibt

Vor dem Öffnen der OCI702 muss die ETS-Verbindung zur USB-Schnittstelle getrennt werden.
Eine USB-Schnittstelle kann normalerweise nicht gleichzeitig von ETS und dem IBS Scanner
verwendet werden.

## Funktionsumfang

Der erste Prototyp bietet:

- lokales Windows-WebView2-Fenster im CKO-Design (kein separates Browserfenster)
- automatische Suche nach KNXnet/IP-Schnittstellen
- Anzeige und optionale Anforderung der physikalischen KNX-Tunneladresse
- Diagnosetest vor dem vollständigen Gerätescan
- Anzeige von Tunnelling-, Routing- und Secure-Eigenschaften
- lokaler Import von ETS-4/5/6-Projekten (`.knxproj`)
- erste grafische Projekt- und Topologieübersicht
- Windows-Installer mit CKO-Programmsymbol, Startmenü und Deinstallation

## Windows-Signatur

Der Build ist für Authenticode-Code-Signing vorbereitet. Sobald ein gültiges
Code-Signing-Zertifikat als GitHub-Secret hinterlegt ist, werden Anwendung und
Installer automatisch signiert. Zertifikat und Passwort werden niemals im
öffentlichen Repository gespeichert.

Alle Projekt- und Verbindungsdaten werden ausschließlich auf dem Rechner des
Benutzers verarbeitet. Die Weboberfläche ist nur an `127.0.0.1` gebunden.

## Lokal starten

Voraussetzung: Python 3.12 oder neuer.

```bash
python -m venv .venv
.venv/bin/pip install -e .[dev]
.venv/bin/python launcher.py
```

Unter Windows lauten die letzten beiden Befehle:

```powershell
.venv\Scripts\pip install -e .[dev]
.venv\Scripts\python launcher.py
```

## Open Source

Dieses Projekt steht unter GPL-3.0. Es nutzt unter anderem
[xknx](https://github.com/XKNX/xknx) und
[xknxproject](https://github.com/XKNX/xknxproject).