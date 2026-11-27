[Deutsch](messen.md) | [Anleitungen](README.md) | [Übersicht](../README.md)

# Was SPIELRaum misst und wie man es liest

## Kurz

```
spielraum messungen                  # alles
spielraum messungen vostok           # auf ein Spiel eingeschränkt
```

Gemessen wird automatisch, sobald ein Spiel über `spielraum starten` läuft
und im Profil `mangohud = true` steht. Die Protokolle landen unter
`~/.local/share/spielraum/messungen/<App-ID>/`.

## Die drei Zahlen

```
102,3 Bilder/s im Mittel, 1-%-Tief 28,6, 0,1-%-Tief 10,4
```

**Das Mittel** ist die bekannteste und die am wenigsten nützliche Zahl. Sie
sagt nichts darüber, wie gleichmäßig das Bild lief.

**Der 1-%-Tiefstwert** ist der Wert, den ein Hundertstel der Stichproben
unterschreitet. Das ist die Zahl, auf die es ankommt: Ruckler spürt man, einen
guten Durchschnitt nicht. Ein Spiel mit 100 Bildern im Mittel und einem
1-%-Tief von 30 fühlt sich schlechter an als eines mit 70 und 60.

**Der 0,1-%-Tiefstwert** ist dasselbe eine Größenordnung weiter unten – die
einzelnen harten Aussetzer.

## Die ersten zehn Sekunden zählen nicht

SPIELRaum verwirft die Aufwärmphase, und das ist kein Detail. Nachgemessen am
30.09.2026 an einem zwanzigsekündigen Lauf:

| | SPIELRaum (ab 10 s) | über den ganzen Lauf |
|---|---|---|
| Mittel | **102,3** | **50,8** |
| 1-%-Tief | 28,6 | 29,3 |
| 0,1-%-Tief | 10,4 | 10,4 |

Der Mittelwert ist **doppelt so hoch**, sobald der Anfang draußen ist. Dort
übersetzt das Spiel Shader und lädt nach; wer das mitrechnet, misst die
Ladezeit. Die Tiefstwerte bleiben dagegen fast gleich – die Ruckler verteilen
sich über den ganzen Lauf.

Zum Vergleich in der Tabelle diente MangoHuds eigene Zusammenfassung
(`*_summary.csv`), die SPIELRaum nicht verwendet: Sie rundet auf eine
Nachkommastelle und rechnet immer über den ganzen Lauf.

## Was ein Unterschied wert ist

Unterschiede unter drei Prozent weist SPIELRaum ausdrücklich als »kein
nennenswerter Unterschied« aus. Zwei Läufe desselben Spiels schwanken auch
ohne Zutun – andere Stelle im Spiel, anderer Hintergrundprozess, wärmere
Grafikkarte. Ein Programm, das jede Schwankung als Erfolg verkauft, ist ein
schlechter Ratgeber.

Für einen belastbaren Vergleich:

* **Dieselbe Stelle im Spiel.** Der Anfang eines Levels lässt sich
  wiederholen, eine Schießerei nicht.
* **Mindestens eine Minute**, besser mehrere.
* **Eine Änderung auf einmal.** Wer Renderer und Shader-Zwischenspeicher
  gleichzeitig umstellt, weiß hinterher nicht, was gewirkt hat.

## Was diese Messung *nicht* kann

Nachgewiesen am 01.10.2026, und der Nachweis geht gegen das eigene
Werkzeug: **Für den Vergleich von Bildraten zwischen zwei Läufen taugt diese
Methode nicht** – jedenfalls nicht bei einem Spiel ohne wiederholbare Szene.

Hier die Bildrate innerhalb *eines einzigen* Laufs von Road to Vostok,
aufgeschlüsselt nach Zweiminutenabschnitten:

```
 0- 2 min:  35,2
 2- 4 min:  30,9
 4- 6 min:  46,3
 6- 8 min:  47,8
 8-10 min:  45,9
10-12 min:  53,8
```

**Von 30,9 auf 53,8 – 74 Prozent Unterschied.** Gleiches Spiel, gleiche
Einstellungen, gleicher Rechner, gleicher Lauf. Der Unterschied ist allein,
wo der Spieler gerade stand und was gerendert werden musste.

Zum Vergleich die Unterschiede, die wir zwischen *verschiedenen* Läufen
gemessen haben und denen wir eine Bedeutung geben wollten:

| Vergleich | Unterschied |
|---|---|
| D3D12 gegen Vulkan | 0,6 % |
| Festplatte gegen SSD | 16 % |
| **innerhalb eines Laufs** | **74 %** |

Die Störgröße ist größer als alles, was wir messen wollten. Ein Mittelwert
aus einem Lauf sagt deshalb vor allem, wo gespielt wurde – nicht, wie gut die
Einstellungen sind.

### Was trotzdem trägt

**Die Ladezeit.** Sie hängt fast ausschließlich am Datenträger und kaum am
Spielgeschehen. Deshalb ist der Umzug von der Festplatte auf die SSD auch
sauber nachgewiesen: 23,8 Sekunden gegen 6,6.

**Die Aussetzer**, mit Einschränkung. Sie entstehen beim Nachladen und hängen
damit ebenfalls am Datenträger – aber eben auch daran, *was* nachgeladen
werden musste.

### Was man bräuchte

Eine wiederholbare Szene: dieselbe Stelle, derselbe Weg, dieselbe Dauer. Die
meisten Spiele geben das nicht her, und Road to Vostok schon gar nicht. Ohne
sie bleibt nur, viele Läufe zu sammeln und auf die Verteilung zu sehen statt
auf einzelne Mittelwerte – was Geduld braucht und trotzdem nie so scharf wird
wie ein Vergleich an derselben Stelle.

Solange das nicht da ist, gilt: **SPIELRaum misst Ladezeiten zuverlässig und
Bildraten nur grob.** Wer das anders darstellt, verkauft Rauschen als
Ergebnis.

## Der Taktregler im Protokoll

MangoHud schreibt in die Kopfzeile jedes Protokolls, welcher Taktregler
während des Laufs galt. SPIELRaum zeigt ihn mit an:

```
  vostok_2026-09-30_20-14-02, Taktregler performance
```

Damit lässt sich nachprüfen, ob GameMode überhaupt gegriffen hat, statt es zu
glauben. Stehen zwei verglichene Läufe auf verschiedenen Reglern, weist
SPIELRaum darauf hin – dann misst man womöglich den Regler und nicht die
Änderung, die man untersuchen wollte.

## Die CPU-Last verrät, ob jemand mitlief

Seit dem 12.11.2026 führt SPIELRaum die mittlere CPU-Last jedes Laufs mit:

```
  RTV_2026-11-12_15-21-19, Taktregler powersave
      46.9 Bilder/s im Mittel, 1-%-Tief 17.4, 0,1-%-Tief 0.1
      Ladezeit 10 s, dazu 7.5 s Aussetzer im Spiel, CPU-Last 59 %
```

Sie steht nicht da, weil sie interessant wäre, sondern weil sie die Frage
beantwortet, ob der Lauf überhaupt etwas über das Spiel aussagt. Liegen zwei
verglichene Läufe mehr als zehn Prozentpunkte auseinander, sagt SPIELRaum es:

```
  CPU-Last       24.9  ->    59.1   +34.3 Punkte
  Achtung: Die CPU-Last unterscheidet sich um 34 Prozentpunkte (25 % gegen
  59 %). Beim zweiten Lauf lief vermutlich etwas mit …
```

**Der Anlass.** An diesem Tag nahm OBS während eines Messlaufs auf und
kodierte dabei auf dem Prozessor. Aufgefallen ist es nur, weil die Aufnahme
mitten im Lauf endete – danach sprang die Bildrate von 48,8 auf 57,7. Gegen
denselben Streckenabschnitt zwei Tage davor gerechnet:

```
Minute  2-10, OBS läuft .....  39,1 gegen 47,2     -17,3 %
Minute 11-12, OBS aus .......  56,0 gegen 53,8      +4,1 %
```

**17 Prozent** – mehr, als in diesem Projekt je eine Einstellung gebracht
hat. Und es stand die ganze Zeit in der Messdatei, Spalte `cpu_load`: 26 bis
29 Prozent in den sauberen Läufen gegen 69 in diesem. Niemand hat
hingesehen, und zwei falsche Schlüsse landeten im Repo, bevor es auffiel.

Verglichen werden die beiden **jüngsten** Läufe, nicht alle gezeigten. Was
bei einem Spiel normal schwankt, ist je Spiel verschieden: Bei Road to Vostok
liegen die sauberen Läufe innerhalb von 2,9 Prozentpunkten, bei Enshrouded
von 38,9 bis 53,0. Eine Warnung über Höchst gegen Tiefst käme dort bei jedem
Blick – und eine Warnung, die immer kommt, liest nach der dritten niemand
mehr.

Gewarnt wird erst ab einer Minute gemessener Spielzeit. Ohne diese Grenze
stützte sich die Warnung auf einen Lauf von **13 Sekunden** – eine Zahl aus
zu wenig Material, also genau der Fehler, den sie verhindern soll. Die
CPU-Last steht für kurze Läufe weiter in der Liste, nur verglichen wird sie
nicht.

Die zehn Prozentpunkte sind eine Hausnummer aus vier Läufen, keine
hergeleitete Schwelle; die Rechnung steht bei `messen.MITLAEUFER_SPANNE`.
Verglichen wird nur die **Differenz zwischen zwei Läufen desselben Spiels** –
ein absoluter Grenzwert wäre falsch, denn 70 Prozent CPU-Last können beim
einen Spiel der Mitläufer und beim nächsten der Normalfall sein.

SPIELRaum **sagt** es und verwirft nichts von selbst. Es kann der Mitläufer
gewesen sein, es kann auch die Stelle im Spiel gewesen sein. Welches von
beidem, weiß das Protokoll nicht – und was es nicht weiß, soll es nicht
entscheiden.

## Die Anzeige im Spiel

Sie sitzt oben links, lässt sich pro Profil woanders hinlegen und ist zu
einem Viertel deckend:

```toml
[messen]
ecke      = "top-right"   # top oder bottom, je -left oder -right
deckkraft = 0.25          # 0 = kein Kasten, 1 = voll deckend
umfang    = "fahrt"       # "voll", "klein", "fahrt" oder "aus"
```

**Zu verstellen ist das auch in der Oberfläche**, unten rechts neben
»Anzeige:«. Zwei Felder: wo sie sitzt und wie viel sie zeigt. Beide
schreiben ins Profil und wirken beim nächsten Spielstart – das steht auch in
der Rückmeldung, damit niemand im laufenden Spiel darauf wartet.

### »nur bei der Messfahrt« – unsichtbar spielen, trotzdem messen

Die vermutlich nützlichste Einstellung, und sie kam vom Anwender: Beim
gewöhnlichen Spielen ist nichts im Bild, beim Klick auf **Messfahrt** steht
alles da. Gemessen wird in beiden Fällen.

Möglich ist das, weil MangoHud zwei verschiedene Dinge kennt, die beide wie
»aus« aussehen:

```
no_display                     hält Anzeige UND Mitschreiben an
alpha=0, background_alpha=0    zeichnet weiter, nur durchsichtig –
                               und protokolliert dabei
```

Gemessen am 12.11.2026 mit `vkcube`: 60 protokollierte Zeilen bei `alpha=0`,
null bei `no_display`.

**Was daran ungeprüft ist:** ob wirklich nichts zu sehen bleibt. MangoHud
umrandet seine Schrift von sich aus, und ob diese Umrandung die
Durchsichtigkeit mitmacht, ließ sich hier nicht nachstellen – ein
Wayland-Fenster von außen abzulichten ging auf diesem Rechner nicht.
`text_outline=0` steht deshalb mit dabei. Ein Blick ins Spiel beantwortet
es in zwei Sekunden, und nach dem Fehler mit den Tastenkürzeln am selben Tag
steht hier lieber eine offene Frage als eine zuversichtliche Behauptung.

### »aus« schaltet auch die Messung ab

Das ist der Grund, warum der Eintrag in der Oberfläche **»nichts – misst dann
auch nicht«** heißt und nicht einfach »nichts«. Gemessen am 12.11.2026 mit
`vkcube`, zwei Durchgänge je Einstellung, sonst alles gleich:

```
voll ............ 55 protokollierte Zeilen
nur Bilder/s .... 55 bis 60 Zeilen
aus .............  0 Zeilen
```

MangoHuds `no_display` hält also nicht nur die Anzeige an, sondern auch das
Mitschreiben. Wer die Anzeige wegnimmt, verliert die Messung mit – und würde
es sonst nie erfahren, weil ein Lauf ohne Protokoll genauso aussieht wie
einer, der nie stattgefunden hat.

Deshalb steht die Folge im Auswahltext selbst und nicht in einer Fußnote
darunter: Wer sie erst nach dem Klick liest, hat schon gewählt. Im Befund
steht dann **»es wird nicht gemessen«** statt »jeder Lauf wird gemessen«.

**Wer nur weniger im Bild haben will, nimmt »nur Bilder/s«** – MangoHuds
`fps_only`, eine Zahl statt zwölf Zeilen, und die Messung läuft weiter.

`deckkraft` betrifft nur den Kasten hinter den Zahlen. Die Schrift bleibt
voll deckend – durchsichtige Zahlen vor einem hellen Himmel kann man nicht
lesen. Bei `0` steht die Schrift ohne Kasten im Bild und bleibt lesbar, weil
MangoHud die Buchstaben umrandet.

**Verschieben geht nur über das Profil, nicht im laufenden Spiel.**

Hier stand am 12.11.2026 kurz das Gegenteil: `Shift rechts + F11` schalte eine
Stelle weiter. MangoHud 0.8.4 kennt diese Option, SPIELRaum setzt sie auch –
sie wirkte bei Road to Vostok aber nicht. Nachgesehen war die Schreibweise der
Option, nicht ob sie etwas tut. Das ist derselbe halbe Schritt wie bei
`PROTON_USE_XALIA` am 09.11.2026.

Was dazu belegt ist:

* An der Schreibweise liegt es nicht – MangoHud nimmt die Zeilen ohne Klage
  an, geprüft mit `vkcube`.
* An fehlenden Lesewegen auch nicht – die Bibliothek hängt an
  `libwayland-client` und `libxkbcommon` und lädt `libX11.so.6` bei Bedarf
  nach; die liegt auf diesem Rechner.
* Woran es dann liegt: ungeklärt. Offener Punkt in [TODO.md](../TODO.md).

Die Kürzel bleiben gesetzt, weil sie nichts kosten und bei einem nativen
Wayland-Spiel durchaus greifen können. Versprochen wird sie nicht.

Frei mit der Maus ziehen geht ohnehin nicht; das kennt MangoHud nicht.

## Die Aufnahmen aus dem Spiel

Steam legt sie an einer Stelle ab, die niemand errät:

```
~/.local/share/Steam/userdata/<Konto-Nummer>/760/remote/<App-ID>/screenshots/
```

Die `760` ist Steams eigene App-Nummer für die Aufnahmefunktion, die
Konto-Nummer ist die Steam3-ID. Daneben liegt ein `thumbnails`-Ordner mit den
Vorschaubildern.

In der Oberfläche steht dafür rechts neben »Mod Loader einbauen« der Knopf
**Aufnahmen**, mit der Anzahl darauf. Er bleibt grau, wenn keine vorliegt --
Steam legt den Ordner schon beim ersten Spielstart an, »Ordner vorhanden«
sagt also nichts. Im Spiel macht **F12** eine Aufnahme.

Sucht man den Ordner von Hand, lohnt der Hinweis, dass `~/.steam/steam`
meist nur ein Verweis auf `~/.local/share/Steam` ist. Beide Pfade führen zum
selben Ordner; SPIELRaum löst das auf, damit es nicht doppelt zählt.

## Wenn »zu kurz für eine Aussage« dasteht

Nach der Aufwärmzeit müssen mindestens fünfzig Stichproben übrig bleiben. Bei
der üblichen Schrittweite von 100 Millisekunden sind das fünf Sekunden. Kommt
weniger zusammen, gibt SPIELRaum keine Zahl aus – lieber keine als eine, die
auf zwanzig Stichproben beruht.


## Die Bildschirmaufnahme steuern

SPIELRaum nimmt nichts selbst auf – es sagt **OBS** Bescheid. Dieselbe
Entscheidung wie bei GameMode: Ein fertiges Programm, das seine Sache kann,
wird gerufen und nicht nachgebaut.

```toml
[aufnahme]
quelle      = "obs"
automatisch = true     # beginnt und endet mit dem Spiel
```

Mit `automatisch = true` braucht es **keine Taste und keinen Klick**:
SPIELRaum umhüllt den Spielstart ohnehin und weiß, wann das Spiel endet. Die
Aufnahme läuft genau so lange wie das Spiel – kein vergessener Mitschnitt,
kein Schreibtisch am Anfang der Datei.

In der Oberfläche steht daneben ein Knopf, der den Zustand zeigt:

```
Aufnahme starten        OBS läuft, nimmt nicht auf
Aufnahme läuft (2:14)   mit mitlaufender Zeit
Aufnahme     (grau)     OBS nicht erreichbar, Grund steht im Tooltip
```

### OBS muss nicht offen sein

Steht `automatisch = true` und OBS ist zu, **startet SPIELRaum es selbst** –
mit `--minimize-to-tray`, damit es dem startenden Spiel nicht den Fokus
nimmt, und ohne `--startrecording`. Das zweite ist wichtig: Liefe die
Aufnahme schon beim Programmstart, hätte SPIELRaum sie nicht begonnen und
würde sie am Spielende auch nicht anhalten. Erst starten, dann über den
Websocket aufnehmen – ein Weg, eine Verantwortung.

Gemessen am 27.11.2026: OBS war nach **einer Sekunde** ansprechbar. Nach
zwanzig Sekunden gibt SPIELRaum auf und startet das Spiel ohne Aufnahme; ein
Spielstart darf nicht an einem hängenden OBS verhungern.

Ist der Websocket-Server in OBS ausgeschaltet, wird OBS **gar nicht erst
gestartet** – ein Programm zu öffnen, das danach doch nicht antwortet, ist
schlimmer als die klare Meldung.

### Einmal einschalten

In OBS unter **Werkzeuge → WebSocket-Servereinstellungen** den Server
einschalten. Ohne das bleibt der Knopf grau – und das soll er auch, statt
stillschweigend nichts zu tun.

**Das Passwort bleibt bei OBS.** SPIELRaum liest es beim Verbinden aus OBS'
eigener Einstellungsdatei und schreibt es nirgendwo hin – weder in ein Profil
noch in seine eigene Konfiguration. Ein Profil nennt nur `quelle = "obs"`,
einen Wert aus fester Liste.

### Zwei Festlegungen, die bewusst so sind

**Eine laufende Aufnahme wird nicht abgewürgt.** Wer vor dem Spielstart von
Hand aufgenommen hat, behält seine Aufnahme; SPIELRaum hält am Ende nur an,
was es selbst gestartet hat.

**Ein nicht erreichbares OBS verhindert das Spiel nicht.** Die Aufnahme ist
Beiwerk, das Spielen nicht. Gemeldet wird es, verhindert wird nichts.

### Warum keine Taste im Spiel

keyd kann Tasten mit Befehlen belegen, läuft auf diesem Rechner aber als
**root** – seine eigene Anleitung warnt davor ausdrücklich. Eine Taste, die
als root ein Skript startet, widerspricht der Regel, auf der dieses Programm
steht: Profile enthalten keine Befehle.

Wer trotzdem eine Taste will, nimmt **OBS' eigene Tastenkürzel**. Ob die
unter Wayland greifen, ist ungeprüft – bei MangoHud taten sie es nicht.
