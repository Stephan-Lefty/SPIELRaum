"""Das Hauptfenster: Spiele links, Befund rechts.

Der Entwurf folgt einer Lehre aus dem 01.10.2026. An dem Tag stellte sich
heraus, dass von allem, was SPIELRaum für Road to Vostok eingestellt hatte,
genau **eine** Sache nachweislich wirkte – und drei Umgebungsvariablen gar
nichts taten, weil sie für OpenGL gedacht sind und das Spiel Vulkan fährt.

Eine Oberfläche, die daraufhin »Optimiert!« meldet, wäre eine Lüge mit
Knöpfen. Deshalb zeigt dieses Fenster nicht, was SPIELRaum *tun könnte*,
sondern was **gemessen** ist – und sagt ausdrücklich dazu, wenn nichts
gemessen wurde.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QIcon
from PySide6.QtWidgets import (
    QApplication, QComboBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMainWindow, QMessageBox, QPushButton, QSplitter, QTextBrowser,
    QVBoxLayout, QWidget,
)

from .. import (__version__, aufnahme, fahrt, farben, messen, profil,
                stellschrauben, steam, tasten, umgebung, varianten, zustand)


# Die vier Ecken, in der Reihenfolge, in der man sie im Bild sucht: oben
# vor unten, links vor rechts. Die beiden Mittelstellen, die MangoHud
# zusätzlich kennt, sind am 12.11.2026 wieder herausgeflogen -- auf halber
# Höhe sitzt die Anzeige mitten im Blickfeld.
OVERLAY_NAMEN = (
    ("top-left", "oben links"),
    ("top-right", "oben rechts"),
    ("bottom-left", "unten links"),
    ("bottom-right", "unten rechts"),
)


# Wie viel von der Anzeige im Bild steht.
#
# Bei »aus« steht die Folge IM Auswahltext und nicht in einer Fußnote:
# MangoHuds no_display hält auch das Mitschreiben an -- belegt am 12.11.2026
# mit vkcube, null protokollierte Zeilen gegen 55 bei den anderen beiden.
# Wer die Anzeige wegklickt, hätte hinterher keine Messung und erführe es
# nie. Also liest er es, bevor er wählt.
OVERLAY_UMFANG_NAMEN = (
    ("voll", "alles"),
    ("klein", "nur Bilder/s"),
    ("fahrt", "nur bei der Messfahrt"),
    ("aus", "nichts – misst dann auch nicht"),
)


# Wie keyd die Tasten nennt und wie sie auf einer deutschen Tastatur
# beschriftet sind. Nur die, die sich unterscheiden -- »w« heißt »w«.
TASTENNAMEN = {
    "up": "Pfeil hoch", "down": "Pfeil runter",
    "left": "Pfeil links", "right": "Pfeil rechts",
    "pageup": "Bild hoch", "pagedown": "Bild runter",
    "home": "Pos 1", "end": "Ende", "insert": "Einfg", "delete": "Entf",
    "space": "Leertaste", "enter": "Enter", "esc": "Esc",
    "leftshift": "Umschalt links", "rightshift": "Umschalt rechts",
    "leftcontrol": "Strg links", "rightcontrol": "Strg rechts",
    "leftalt": "Alt links", "rightalt": "Alt Gr",
    "layer(shift)": "Umschalt", "layer(control)": "Strg",
    "layer(alt)": "Alt", "layer(meta)": "Meta",
}


def _tastenblatt(spiel: steam.Spiel) -> Path | None:
    """Das eigene Tastenblatt zu diesem Spiel, falls eines erzeugt wurde.

    Liegt im Ordner ``tastenblaetter/`` und wird von Git ignoriert: Die
    Belegung hängt an der Hand, die die Maus führt, und an den Tastaturen,
    die auf dem Tisch stehen. Sie gehört niemandem sonst.

    Erzeugt wird sie mit ``werkzeuge/tastenblatt.py``.
    """
    ordner = Path(__file__).resolve().parent.parent.parent / "tastenblaetter"
    if not ordner.is_dir():
        return None
    # Nach dem Spielnamen suchen, nicht nach der App-ID: Die Dateien sind
    # zum Lesen gedacht, nicht zum Nachschlagen durch ein Programm.
    stamm = spiel.name.replace(" ", "-")
    for endung in (".pdf", ".md", ".html"):
        treffer = sorted(ordner.glob(f"{stamm}*{endung}"))
        if treffer:
            return treffer[0]
    return None


def _tastenname(name: str) -> str:
    """Den keyd-Namen so zeigen, wie die Taste beschriftet ist.

    ``pageup`` steht auf keiner deutschen Tastatur. Wer in der Übersicht
    nachsieht, sucht »Bild hoch«.
    """
    return TASTENNAMEN.get(name, name.upper() if len(name) == 1 else name)


def _stil() -> str:
    """Das Aussehen, aus der gemeinsamen Palette.

    Keine Zahlen von Hand: Die Werte stammen aus ``spielraum/farben.py``,
    das unverändert aus den anderen Programmen übernommen ist.
    """
    return f"""
    QMainWindow, QWidget {{
        background: {farben.GRAU_PAPIER};
        color: {farben.GRAU};
    }}
    QListWidget {{
        background: white;
        border: 1px solid {farben.GRAU_HELL};
        border-radius: 6px;
        padding: 4px;
        font-size: 11pt;
    }}
    QListWidget::item {{ padding: 7px 6px; border-radius: 4px; }}
    QListWidget::item:selected {{ background: {farben.BLAU}; color: white; }}
    QTextBrowser {{
        background: white;
        border: 1px solid {farben.GRAU_HELL};
        border-radius: 6px;
        padding: 10px;
        font-size: 10.5pt;
    }}
    QPushButton {{
        background: {farben.BLAU};
        color: white;
        border: none;
        border-radius: 6px;
        padding: 9px 18px;
        font-weight: bold;
    }}
    QPushButton:hover {{ background: {farben.BLAU_HELL}; }}
    QPushButton:disabled {{ background: {farben.GRAU_HELL}; color: {farben.GRAU_LEISE}; }}
    QLabel#ueberschrift {{
        color: {farben.GRAU_DUNKEL};
        font-size: 15pt;
        font-weight: bold;
    }}
    QLabel#unterzeile {{ color: {farben.GRAU_LEISE}; font-size: 9.5pt; }}
    """


class Fenster(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"SPIELRaum {__version__}")
        self.resize(1000, 640)
        self.setStyleSheet(_stil())

        symbol = Path(__file__).resolve().parent.parent.parent / "assets" / "icon-128.png"
        if symbol.exists():
            self.setWindowIcon(QIcon(str(symbol)))

        self.spiele: list[steam.Spiel] = []

        kopf = QLabel("SPIELRaum")
        kopf.setObjectName("ueberschrift")
        umg = umgebung.ermitteln()
        self.unterzeile_ruhe = (f"{umg.name} · Spiel wählen, dann steht "
                                f"rechts, was gemessen ist")
        unter = QLabel(self.unterzeile_ruhe)
        unter.setObjectName("unterzeile")
        self.unterzeile = unter

        self.liste = QListWidget()
        self.liste.currentRowChanged.connect(self._gewaehlt)
        # Auch ein Klick auf das BEREITS gewählte Spiel liest neu.
        #
        # ``currentRowChanged`` feuert nur bei einem Zeilenwechsel. Wer auf
        # das ohnehin ausgewählte Spiel klickt, um den Befund aufzufrischen,
        # bekam bis zum 09.11.2026 nichts – der Mod-Loader-Knopf blieb grau,
        # obwohl im Zwischenlager längst eine neuere Fassung lag. Erst »Neu
        # einlesen« half, weil das Leeren der Liste einen Zeilenwechsel
        # erzwingt.
        #
        # Der Befund ist eine Momentaufnahme und fragt von sich aus nichts
        # nach; genau deshalb friert das Fenster nie ein. Dann muss aber der
        # naheliegende Griff – noch einmal draufklicken – auch wirken.
        self.liste.itemClicked.connect(
            lambda _: self._gewaehlt(self.liste.currentRow()))

        self.befund = QTextBrowser()
        # Verweise NICHT selbst verfolgen.
        #
        # ``setOpenExternalLinks(True)`` allein genügt nicht: Ein
        # QTextBrowser hält eine ``file://``-Adresse für ein Dokument, das
        # er selbst anzeigen kann, und lädt sie in sein eigenes Feld. Am
        # 05.11.2026 stand deshalb beim Klick auf »Tastenblatt öffnen« der
        # Rohtext der PDF im Befund – »%PDF-1.4 ReportLab Generated…«.
        #
        # Mit ``setOpenLinks(False)`` verfolgt er gar nichts mehr und
        # meldet den Klick nur; geöffnet wird dann über das System, also
        # mit dem Programm, das der Anwender für PDFs eingerichtet hat.
        self.befund.setOpenLinks(False)
        self.befund.anchorClicked.connect(QDesktopServices.openUrl)

        self.knopf_start = QPushButton("Über Steam starten")
        self.knopf_start.clicked.connect(self._starten)
        self.knopf_start.setEnabled(False)
        self.knopf_neu = QPushButton("Neu einlesen")
        self.knopf_neu.clicked.connect(self._einlesen)

        # Tasten von Hand umlegen. Im Normalfall braucht es diesen Knopf
        # nicht -- beim Start über SPIELRaum passiert das von allein. Er ist
        # für den Fall, dass jemand ein Spiel direkt über Steam startet und
        # die Belegung trotzdem haben will.
        self.tasten_liegen = False
        self.knopf_tasten = QPushButton("Belegung jetzt setzen")
        self.knopf_tasten.clicked.connect(self._tasten_umschalten)
        self.knopf_tasten.setToolTip(
            "Setzt die Tastenbelegung dieses Spiels sofort, ohne es zu starten.\n"
            "Beim Start über SPIELRaum passiert das von allein.")
        self.knopf_tasten.setEnabled(False)

        # Die Messfahrt. Heißt bewusst nicht »Optimieren«: Ein Knopf, der
        # in fünf Minuten die besten Werte verspricht, wäre gelogen -- und
        # zwar nachweisbar, siehe docs/messfahrt.md.
        self.knopf_fahrt = QPushButton("Messfahrt")
        self.knopf_fahrt.clicked.connect(self._messfahrt)
        self.knopf_fahrt.setEnabled(False)

        # Den Mod Loader einbauen. Erscheint benutzbar nur, wenn wirklich
        # etwas Neueres heruntergeladen danebenliegt -- ein Knopf, der
        # meistens nichts tut, ist schlimmer als keiner.
        self.knopf_modloader = QPushButton("Mod Loader einbauen")
        self.knopf_modloader.clicked.connect(self._modloader_einbauen)
        self.knopf_modloader.setEnabled(False)
        self.knopf_modloader.setToolTip(
            "Übernimmt die heruntergeladene Fassung des Mod Loaders.\n"
            "Die alte wird vorher gesichert.")

        # Die Aufnahmen aus dem Spiel. Steam legt sie an einer Stelle ab, die
        # niemand errät -- userdata/<Konto>/760/remote/<App-ID>/screenshots.
        # Der Knopf ersetzt also keine Funktion, er erspart das Suchen.
        self.knopf_bilder = QPushButton("Aufnahmen")
        self.knopf_bilder.clicked.connect(self._bilder_oeffnen)
        self.knopf_bilder.setEnabled(False)

        # Die Bildschirmaufnahme von OBS. Angefordert am 27.11.2026.
        #
        # SPIELRaum nimmt nichts selbst auf -- es sagt OBS Bescheid. Der
        # Knopf zeigt den Zustand, statt ihn nur umzuschalten: Eine
        # laufende Aufnahme, von der man nichts weiß, ist der Fehler, den
        # er verhindern soll.
        self.knopf_aufnahme = QPushButton("Aufnahme")
        self.knopf_aufnahme.clicked.connect(self._aufnahme_umschalten)
        self.knopf_aufnahme.setEnabled(False)

        # Wo die MangoHud-Anzeige im Bild sitzt. Angefordert am 12.11.2026,
        # nachdem sich zeigte, dass MangoHuds eigene Tastenkürzel hier nicht
        # wirken -- siehe den offenen Punkt in TODO.md. Das Feld schreibt
        # »ecke« ins Profil; wirksam wird es beim nächsten Spielstart, und
        # genau das steht auch daneben, damit niemand im laufenden Spiel
        # darauf wartet.
        self.anzeige_ecke = QComboBox()
        for kennung, beschriftung in OVERLAY_NAMEN:
            self.anzeige_ecke.addItem(beschriftung, kennung)
        self.anzeige_ecke.setEnabled(False)
        self.anzeige_ecke.setToolTip(
            "Wo die Mess-Anzeige im Bild sitzt.\n"
            "Wird ins Profil geschrieben und gilt ab dem nächsten Start.")
        self.anzeige_ecke.currentIndexChanged.connect(self._ecke_gewaehlt)
        # Während des Befüllens darf das Feld nicht melden, der Anwender
        # habe etwas gewählt -- sonst schreibt jeder Spielwechsel ins
        # Profil. Dieselbe Falle wie bei currentRowChanged am 09.11.2026,
        # nur in die andere Richtung.
        self._ecke_wird_gesetzt = False
        self.beschriftung_ecke = QLabel("Anzeige:")

        # Wie viel angezeigt wird. Angefordert am 12.11.2026, nachdem sich
        # zeigte, dass MangoHuds Tastenkürzel hier nicht wirken -- auch das
        # Ein- und Ausblenden lief über sie.
        self.anzeige_umfang = QComboBox()
        for kennung, beschriftung in OVERLAY_UMFANG_NAMEN:
            self.anzeige_umfang.addItem(beschriftung, kennung)
        self.anzeige_umfang.setEnabled(False)
        self.anzeige_umfang.setToolTip(
            "Wie viel im Bild steht.\n\n"
            "»nur bei der Messfahrt«: beim gewöhnlichen Spielen unsichtbar,\n"
            "während einer Messfahrt vollständig – gemessen wird beides Mal.\n\n"
            "»nichts« schaltet dagegen auch die Messung ab; MangoHud\n"
            "schreibt dann nicht mit, nachgemessen am 12.11.2026.\n\n"
            "Gilt ab dem nächsten Start.")
        self.anzeige_umfang.currentIndexChanged.connect(self._umfang_gewaehlt)

        knoepfe = QHBoxLayout()
        knoepfe.addWidget(self.knopf_neu)
        knoepfe.addWidget(self.knopf_tasten)
        knoepfe.addWidget(self.knopf_fahrt)
        knoepfe.addWidget(self.knopf_modloader)
        knoepfe.addWidget(self.knopf_bilder)
        knoepfe.addWidget(self.knopf_aufnahme)
        knoepfe.addStretch()
        knoepfe.addWidget(self.beschriftung_ecke)
        knoepfe.addWidget(self.anzeige_ecke)
        knoepfe.addWidget(self.anzeige_umfang)
        knoepfe.addWidget(self.knopf_start)

        links = QVBoxLayout()
        links.addWidget(QLabel("Installierte Spiele"))
        links.addWidget(self.liste)
        linksW = QWidget()
        linksW.setLayout(links)

        rechts = QVBoxLayout()
        rechts.addWidget(QLabel("Befund"))
        rechts.addWidget(self.befund)
        rechtsW = QWidget()
        rechtsW.setLayout(rechts)

        teiler = QSplitter(Qt.Horizontal)
        teiler.addWidget(linksW)
        teiler.addWidget(rechtsW)
        teiler.setSizes([340, 660])

        haupt = QVBoxLayout()
        haupt.addWidget(kopf)
        haupt.addWidget(unter)
        haupt.addSpacing(8)
        haupt.addWidget(teiler, 1)
        haupt.addLayout(knoepfe)

        mitte = QWidget()
        mitte.setLayout(haupt)
        self.setCentralWidget(mitte)

        self._einlesen()

    # --- Daten ------------------------------------------------------------

    def _einlesen(self) -> None:
        self.liste.clear()
        self.spiele = steam.spiele_finden()
        for spiel in self.spiele:
            dreht = umgebung.platte_dreht(spiel.ordner)
            hat = profil.finden(steam_app_id=spiel.app_id) is not None
            zeichen = "●" if hat else "○"
            platte = " ⚠ dreht" if dreht else ""
            eintrag = QListWidgetItem(f"{zeichen}  {spiel.name}{platte}")
            if dreht:
                eintrag.setToolTip(
                    "Liegt auf einer drehenden Platte. Das kostet Ladezeit "
                    "und verursacht Nachladehänger – mehr als jede Einstellung."
                )
            self.liste.addItem(eintrag)

        if not self.spiele:
            self.befund.setHtml(
                "<p>Keine installierten Spiele gefunden.</p>"
                "<p>Gesucht wurde in Steams Bibliotheksdateien. Spiele außerhalb "
                "von Steam findet SPIELRaum noch nicht.</p>"
            )

    def _gewaehlt(self, zeile: int) -> None:
        if not 0 <= zeile < len(self.spiele):
            self.knopf_start.setEnabled(False)
            self.knopf_tasten.setEnabled(False)
            self.knopf_bilder.setEnabled(False)
            self.anzeige_ecke.setEnabled(False)
            self.anzeige_umfang.setEnabled(False)
            return
        spiel = self.spiele[zeile]
        self.knopf_start.setEnabled(True)
        # Der Tastenknopf gilt nur, wenn das Profil dieses Spiels überhaupt
        # eine Belegung mitbringt. Ein Knopf, der nichts tut, ist schlimmer
        # als keiner.
        p = profil.finden(steam_app_id=spiel.app_id)
        self.knopf_tasten.setEnabled(bool(p and p.tasten) or self.tasten_liegen)
        # Eine Messfahrt braucht mindestens zwei Varianten -- sonst gäbe es
        # nichts zu vergleichen.
        self.knopf_fahrt.setEnabled(bool(p and len(p.varianten) >= 2))

        # Die Stelle der Anzeige lässt sich nur verstellen, wenn es ein
        # Profil gibt, in das sie geschrieben werden kann -- und nur, wenn
        # MangoHud für dieses Spiel überhaupt eingeschaltet ist.
        # Eine Meldung zum vorigen Spiel darf hier nicht stehenbleiben.
        self.melden(self.unterzeile_ruhe)

        self._ecke_wird_gesetzt = True
        self.anzeige_ecke.setEnabled(bool(p and p.mangohud))
        gesucht = self.anzeige_ecke.findData(p.overlay_ecke if p else "top-left")
        self.anzeige_ecke.setCurrentIndex(max(0, gesucht))
        self.anzeige_umfang.setEnabled(bool(p and p.mangohud))
        gesucht = self.anzeige_umfang.findData(p.overlay_umfang if p else "voll")
        self.anzeige_umfang.setCurrentIndex(max(0, gesucht))
        self._ecke_wird_gesetzt = False

        self._aufnahme_anzeigen()

        # Die Anzahl gehört auf den Knopf: Ein Knopf, der ein leeres Fenster
        # öffnet, ist schlimmer als ein grauer. Steam legt den Ordner schon
        # beim ersten Spielstart an, also sagt »Ordner da« noch nichts.
        anzahl = steam.bilder_zaehlen(spiel.app_id)
        self.knopf_bilder.setEnabled(anzahl > 0)
        self.knopf_bilder.setText(
            f"Aufnahmen ({anzahl})" if anzahl else "Aufnahmen")
        self.knopf_bilder.setToolTip(
            "Öffnet den Ordner, in dem Steam die Aufnahmen aus diesem Spiel "
            "ablegt.\nMit F12 im Spiel entsteht eine."
            if anzahl else
            "Aus diesem Spiel liegt noch keine Aufnahme vor.\n"
            "Im Spiel macht F12 eine.")

        # Der Mod-Loader-Knopf gilt nur, wenn etwas Neueres bereitliegt.
        quelle, stand = self._modloader_lage(p, spiel)
        bereit = bool(stand and stand.veraltet and stand.bereit is not None)
        self.knopf_modloader.setEnabled(bereit)
        self.knopf_modloader.setText(
            f"Mod Loader {stand.neueste} einbauen" if bereit
            else "Mod Loader einbauen")

        self.befund.setHtml(self._bericht(spiel))

    def melden(self, satz: str) -> None:
        """Eine Rückmeldung in die Unterzeile, nicht in einen Dialog.

        Ein Hinweis, den man wegklicken muss, unterbricht -- und wer die
        Stelle der Anzeige durchprobiert, klickt sechsmal. Die Unterzeile
        steht ohnehin im Blick und kostet keinen Klick.
        """
        self.unterzeile.setText(satz)

    # --- Die Bildschirmaufnahme -------------------------------------------

    def _aufnahme_anzeigen(self) -> None:
        """Den Knopf auf den Stand von OBS bringen.

        Wird bei jedem Spielwechsel und nach jedem Klick gerufen. Fragt OBS
        über eine kurzlebige Verbindung -- bei zwei Sekunden Zeitgrenze und
        einer Gegenstelle auf demselben Rechner ist das keine Wartezeit,
        die jemand bemerkt.
        """
        try:
            jetzt = aufnahme.stand()
        except aufnahme.AufnahmeFehler as fehler:
            self.knopf_aufnahme.setEnabled(False)
            self.knopf_aufnahme.setText("Aufnahme")
            # Der Grund gehört in den Tooltip, nicht in eine Meldung: Wer
            # OBS gar nicht benutzt, soll bei jedem Klick auf ein Spiel
            # keinen Hinweis wegklicken müssen.
            self.knopf_aufnahme.setToolTip(str(fehler))
            return

        self.knopf_aufnahme.setEnabled(True)
        if jetzt.laeuft:
            self.knopf_aufnahme.setText(f"Aufnahme läuft ({jetzt.dauer_lesbar})")
            self.knopf_aufnahme.setToolTip(
                "OBS nimmt gerade auf. Ein Klick beendet die Aufnahme.")
        else:
            self.knopf_aufnahme.setText("Aufnahme starten")
            self.knopf_aufnahme.setToolTip(
                "Startet die Aufnahme in OBS.\nSPIELRaum nimmt nicht selbst "
                "auf, es sagt OBS Bescheid.")

    def _aufnahme_umschalten(self) -> None:
        """Aufnahme starten oder beenden, je nachdem, was gerade gilt."""
        try:
            if aufnahme.stand().laeuft:
                datei = aufnahme.anhalten()
                self.melden(f"Aufnahme beendet{f' – {datei}' if datei else ''}.")
            else:
                aufnahme.starten()
                self.melden("Aufnahme läuft.")
        except aufnahme.AufnahmeFehler as fehler:
            QMessageBox.warning(self, "Aufnahme", str(fehler))
        self._aufnahme_anzeigen()

    # --- Die Stelle der Anzeige -------------------------------------------

    def _ecke_gewaehlt(self, zeile: int) -> None:
        """Die gewählte Stelle ins Profil schreiben."""
        self._anzeige_schreiben(
            self.anzeige_ecke, zeile, profil.ecke_setzen,
            lambda p: p.overlay_ecke,
            lambda name, spiel: f"Anzeige steht künftig {name}")

    def _umfang_gewaehlt(self, zeile: int) -> None:
        """Den gewählten Umfang ins Profil schreiben."""
        def satz(name, spiel):
            if self.anzeige_umfang.itemData(zeile) == "fahrt":
                return ("Anzeige erscheint künftig nur bei einer Messfahrt, "
                        "gemessen wird weiter")
            if self.anzeige_umfang.itemData(zeile) == "aus":
                # Nicht nur melden, was gewählt wurde, sondern was es
                # bedeutet. Wer die Anzeige wegnimmt, verliert die Messung
                # mit -- und das steht sonst nirgends, wo er hinsieht.
                return "Anzeige bleibt aus, dann wird auch nicht gemessen"
            return f"Anzeige zeigt künftig {name}"

        self._anzeige_schreiben(
            self.anzeige_umfang, zeile, profil.umfang_setzen,
            lambda p: p.overlay_umfang, satz)

    def _anzeige_schreiben(self, feld, zeile, schreiber, lesen, satz) -> None:
        """Einen Wert aus einem der beiden Felder ins Profil schreiben.

        Geschrieben wird in die Profildatei und nicht nur im Arbeitsspeicher
        gemerkt: Das Spiel startet in einem eigenen Prozess, der das Profil
        neu liest. Eine Einstellung, die das Fenster nur für sich behält,
        käme beim Spiel nicht an.
        """
        if self._ecke_wird_gesetzt:
            return  # Wir befüllen gerade, der Anwender hat nichts gewählt.
        spiel_zeile = self.liste.currentRow()
        if not 0 <= spiel_zeile < len(self.spiele):
            return
        spiel = self.spiele[spiel_zeile]
        p = profil.finden(steam_app_id=spiel.app_id)
        if p is None:
            return
        try:
            schreiber(p.quelle, feld.itemData(zeile))
        except (profil.ProfilFehler, OSError) as fehler:
            QMessageBox.warning(
                self, "Geht nicht",
                f"Die Einstellung konnte nicht ins Profil geschrieben "
                f"werden.\n\n{fehler}")
            # Zurück auf den Wert, der in der Datei steht -- sonst zeigt das
            # Feld etwas an, was nirgends steht.
            self._ecke_wird_gesetzt = True
            feld.setCurrentIndex(max(0, feld.findData(lesen(p))))
            self._ecke_wird_gesetzt = False
            return

        self.melden(f"{satz(feld.itemText(zeile), spiel)} – wirkt beim "
                    f"nächsten Start von {spiel.name}.")
        self.befund.setHtml(self._bericht(spiel))

    # --- Aufnahmen --------------------------------------------------------

    def _bilder_oeffnen(self) -> None:
        """Den Ordner mit den Steam-Aufnahmen im Dateiverwalter öffnen.

        Über ``QDesktopServices``, nicht über einen festen Programmnamen:
        Unter KDE ist es Dolphin, unter GNOME Nautilus, und welcher
        Dateiverwalter eingerichtet ist, weiß der Schreibtisch besser als
        SPIELRaum. Dieselbe Entscheidung wie beim Tastenblatt am 05.11.2026.
        """
        zeile = self.liste.currentRow()
        if not 0 <= zeile < len(self.spiele):
            return
        spiel = self.spiele[zeile]
        ordner = steam.bilderordner(spiel.app_id)
        if not ordner:
            # Kann zwischen Anzeige und Klick passieren: Wer die Bilder in
            # der Zwischenzeit woanders hinräumt, soll keine Fehlermeldung
            # bekommen, sondern den Grund lesen.
            QMessageBox.information(
                self, "Keine Aufnahmen",
                f"Für {spiel.name} liegt keine Aufnahme vor.\n\n"
                f"Im Spiel macht F12 eine. Steam legt sie unter\n"
                f"userdata/<Konto>/760/remote/{spiel.app_id}/screenshots ab.")
            return

        # Mehrere Ordner heißt: mehrere Steam-Konten auf diesem Rechner.
        # Dann alle öffnen, statt sich für eines zu entscheiden.
        for einer in ordner:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(einer)))

    # --- Messfahrt --------------------------------------------------------

    def _messfahrt(self) -> None:
        """Eine Messfahrt beginnen, fortführen oder abschließen.

        Hier wird geführt, nicht in der Umhüllung: Die startet kein Spiel
        von selbst neu. Wer nach dem ersten Lauf keine Lust mehr hat, soll
        nicht gegen ein Spiel ankämpfen, das sich wieder öffnet.
        """
        zeile = self.liste.currentRow()
        if not 0 <= zeile < len(self.spiele):
            return
        spiel = self.spiele[zeile]
        p = profil.finden(steam_app_id=spiel.app_id)
        if p is None or len(p.varianten) < 2:
            return

        laufende = fahrt.lesen(spiel.app_id)

        if laufende is None:
            minuten = fahrt.MINDESTDAUER / 60
            # Was im Profil unter »messen.fahrt_varianten« steht, gilt auch
            # hier – siehe Profil.mess_varianten().
            namen = p.mess_varianten()
            anzahl = len(namen)
            antwort = QMessageBox.question(
                self, "Messfahrt beginnen",
                f"<b>{anzahl} Läufe zu je {minuten:.0f} Minuten.</b><br><br>"
                f"Du spielst normal, SPIELRaum stellt zwischendurch um. "
                f"Dauer insgesamt etwa {anzahl * minuten / 60:.1f} Stunden.<br><br>"
                f"Gemessen wird: {', '.join(namen)}<br><br>"
                f"Die Läufe müssen <b>getrennt</b> gespielt werden – ein Spiel "
                f"liest seine Einstellungen nur beim Start. Zwischen zwei "
                f"Läufen kann beliebig viel Zeit liegen.",
                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
            if antwort != QMessageBox.Yes:
                return
            import time as zeit
            laufende = fahrt.Fahrt(
                spiel=p.name, steam_app_id=spiel.app_id,
                varianten=namen, angelegt=zeit.time())
            fahrt.schreiben(laufende)
            self.befund.setHtml(self._bericht(spiel))
            QMessageBox.information(
                self, "Messfahrt begonnen",
                f"Starte {p.name} wie immer – SPIELRaum setzt die Variante "
                f"»{laufende.naechste}« beim nächsten Start selbst.")
            return

        if not laufende.fertig:
            # Mitten in der Fahrt: Stand zeigen, Abbruch anbieten.
            antwort = QMessageBox.question(
                self, "Messfahrt unterwegs",
                f"<b>{laufende.stand} Läufen erledigt.</b><br><br>"
                f"Als Nächstes: <b>{laufende.naechste}</b><br><br>"
                f"Starte das Spiel wie immer. Oder die Fahrt abbrechen und "
                f"den Ausgangszustand wiederherstellen?",
                QMessageBox.Close | QMessageBox.Discard, QMessageBox.Close)
            if antwort == QMessageBox.Discard:
                self._fahrt_abbrechen(p, spiel)
            return

        # Fertig: Ergebnis zeigen und zur Übernahme anbieten.
        beste = laufende.beste()
        tabelle = "<table cellpadding='4'>"
        tabelle += ("<tr><td><b>Variante</b></td><td><b>Mittel</b></td>"
                    "<td><b>1-%-Tief</b></td><td><b>CPU</b></td></tr>")
        for l in laufende.laeufe:
            if not l.zaehlt:
                continue
            fett = " style='font-weight:bold'" if beste and l is beste else ""
            last = f"{l.cpu_last:.0f} %" if l.cpu_last else "–"
            tabelle += (f"<tr{fett}><td>{l.variante}</td>"
                        f"<td>{l.mittel:.1f}</td><td>{l.tief_1:.1f}</td>"
                        f"<td>{last}</td></tr>")
        tabelle += "</table>"

        # Weichen die Laeufe in der CPU-Last stark ab, wurden nicht zwei
        # Varianten verglichen, sondern zwei Rechnerzustaende. Das gehoert
        # UEBER die Empfehlung -- darunter liest es keiner mehr.
        hinweis = laufende.mitlaeufer_hinweis()
        if hinweis:
            tabelle += (f"<p style='color:{farben.ROT}'><b>Achtung:</b> "
                        f"{hinweis}</p>")

        kasten = QMessageBox(self)
        kasten.setWindowTitle("Messfahrt abgeschlossen")
        kasten.setTextFormat(Qt.RichText)
        kasten.setText(
            f"{tabelle}<br>Am gleichmäßigsten lief <b>{beste.variante}</b>.<br><br>"
            f"<small>Bewertet wird nach dem 1-%-Tiefstwert, nicht nach dem "
            f"Mittel: Der sagt, wie schlecht es in den schlechtesten Momenten "
            f"wurde – und die nimmt man als Ruckeln wahr.</small>"
            if beste else f"{tabelle}<br>Kein Lauf hat gezählt.")
        uebernehmen = kasten.addButton(f"»{beste.variante}« übernehmen",
                                       QMessageBox.AcceptRole) if beste else None
        kasten.addButton("Verwerfen", QMessageBox.DestructiveRole)
        kasten.exec()

        if uebernehmen is not None and kasten.clickedButton() is uebernehmen:
            ordner, praefix = self._pfade(p)
            try:
                varianten.anwenden(p, beste.variante, ordner, praefix)
            except varianten.VariantenFehler as fehler:
                QMessageBox.warning(self, "Geht nicht", str(fehler))
                return
            laufende.abschliessen(beste.variante)
            fahrt.schreiben(laufende)
            QMessageBox.information(
                self, "Übernommen",
                f"»{beste.variante}« ist gesetzt. Es greift beim nächsten "
                f"Spielstart – ein laufendes Spiel liest seine Einstellungen "
                f"nicht neu.")
        else:
            self._fahrt_abbrechen(p, spiel)
        self.befund.setHtml(self._bericht(spiel))

    def _fahrt_abbrechen(self, p, spiel) -> None:
        """Fahrt beenden und auf den Ausgangszustand zurück."""
        ordner, praefix = self._pfade(p)
        try:
            bericht = varianten.zuruecksetzen(p, ordner, praefix)
        except Exception as fehler:  # noqa: BLE001
            bericht = [f"Zurücksetzen fehlgeschlagen: {fehler}"]
        laufende = fahrt.lesen(spiel.app_id)
        if laufende is not None:
            laufende.abschliessen()
            fahrt.schreiben(laufende)
        QMessageBox.information(self, "Messfahrt beendet",
                                "\n".join(bericht) or "Nichts zurückzusetzen.")
        self.befund.setHtml(self._bericht(spiel))

    @staticmethod
    def _pfade(p):
        from .. import starten as start_modul
        gefunden = start_modul.spiel_ermitteln(p)
        return (gefunden.ordner if gefunden else None,
                gefunden.proton_praefix if gefunden else None)

    # --- Tasten -----------------------------------------------------------

    def _tasten_umschalten(self) -> None:
        """Belegung setzen oder zurücknehmen – ein Knopf für beides.

        Zwei getrennte Knöpfe wären ehrlicher gewesen, aber einer von beiden
        ist immer der falsche: Man kann nicht zweimal setzen und nicht
        zurücknehmen, was nicht liegt. Der Umschalter zeigt stattdessen an,
        was gerade gilt.
        """
        if self.tasten_liegen:
            meldung = tasten.zuruecknehmen()
            self.tasten_liegen = False
            self.knopf_tasten.setText("Belegung jetzt setzen")
            QMessageBox.information(self, "Tasten", meldung)
            return

        zeile = self.liste.currentRow()
        if not 0 <= zeile < len(self.spiele):
            return
        p = profil.finden(steam_app_id=self.spiele[zeile].app_id)
        if p is None or not p.tasten:
            QMessageBox.information(
                self, "Tasten",
                "Für dieses Spiel ist im Profil keine Tastenbelegung hinterlegt.")
            return

        # Ein Journal, damit auch diese Belegung zurückgenommen wird, wenn
        # SPIELRaum abstürzt, während sie liegt. Dieselbe Zusage wie beim
        # Start über das Programm.
        journal = zustand.Journal(spiel=f"{p.name} (nur Tasten)", pid=os.getpid())
        try:
            getan = tasten.setzen(p.tasten, journal)
        except tasten.TastenFehler as fehler:
            QMessageBox.warning(self, "Tasten gehen nicht", str(fehler))
            return

        zustand.schreiben(journal)
        self.tasten_liegen = True
        self.knopf_tasten.setText("Belegung zurücknehmen")
        QMessageBox.information(
            self, "Tasten umgelegt",
            f"{len(getan)} Zuordnungen gesetzt:\n\n" + "\n".join(getan)
            + "\n\nZum Zurücknehmen denselben Knopf noch einmal drücken.")

    # --- Der Bericht ------------------------------------------------------

    def _modloader_einbauen(self) -> None:
        """Die bereitliegende Fassung übernehmen – nach einer Rückfrage.

        Gefragt wird, weil der Loader bei einem Fassungswechsel seinen
        Hook-Zwischenspeicher verwirft, seinen Zustand löscht und die
        ``override.cfg`` zurücksetzt. Das kann das Zusammenspiel mit den
        installierten Mods verändern. Wer darauf klickt, soll wissen, worauf.
        """
        from .. import modloader, stellschrauben

        zeile = self.liste.currentRow()
        if not 0 <= zeile < len(self.spiele):
            return
        spiel = self.spiele[zeile]
        p = profil.finden(steam_app_id=spiel.app_id)
        quelle, stand = self._modloader_lage(p, spiel)
        if stand is None or not stand.veraltet or stand.bereit is None:
            return

        antwort = QMessageBox.question(
            self, "Mod Loader einbauen",
            f"{quelle.name}\n\n"
            f"    installiert:  {stand.installiert}\n"
            f"    einbauen:     {stand.neueste}\n\n"
            "Die alte Fassung wird vorher gesichert; zurück geht es mit\n"
            f"  spielraum modloader {p.steam_app_id or p.name} --zurueck\n\n"
            "Der nächste Spielstart dauert länger: Der Loader verwirft bei "
            "einem Fassungswechsel seinen Zwischenspeicher und baut ihn neu "
            "auf. Läuft das Spiel gerade, behält es bis zum Neustart die "
            "alte Fassung.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if antwort != QMessageBox.Yes:
            return

        ziel = spiel.ordner / quelle.datei
        sicherungen = stellschrauben.sicherungsordner(p.steam_app_id, p.name)
        try:
            bericht = modloader.einbauen(quelle, ziel, stand.neueste, sicherungen)
        except (modloader.ModLoaderFehler, OSError) as fehler:
            QMessageBox.warning(self, "Geht nicht", str(fehler))
            return

        QMessageBox.information(self, "Eingebaut", "\n".join(bericht))
        # Neu zeichnen, sonst steht im Befund noch die alte Fassung.
        self._gewaehlt(zeile)

    def _modloader_lage(self, p, spiel: steam.Spiel):
        """Quelle und örtlicher Stand – oder zweimal ``None``.

        Ohne Netz. ``stand_lokal`` liest die installierte Fassung aus der
        Datei und sieht ins Zwischenlager; mehr braucht die Oberfläche
        nicht, und mehr darf sie sich auch nicht nehmen: Eine Netzabfrage
        beim Zeichnen eines Fensters friert es ein, bis die Antwort da ist.
        """
        from .. import modloader

        if p is None or not p.modloader:
            return None, None
        quelle = modloader.QUELLEN.get(p.modloader)
        if quelle is None:
            return None, None
        return quelle, modloader.stand_lokal(quelle, spiel.ordner / quelle.datei)

    def _modloader_abschnitt(self, p, spiel: steam.Spiel) -> list[str]:
        """Was im Befund über den Mod Loader steht."""
        quelle, stand = self._modloader_lage(p, spiel)
        if stand is None:
            return []

        teile = [f"<h3 style='color:{farben.GRAU_DUNKEL}'>Mod Loader</h3>"]
        if not stand.vorhanden:
            teile.append(
                f"<p>In diesem Spielordner liegt keine <code>{quelle.datei}</code>. "
                "SPIELRaum baut keinen Mod Loader von Null ein – dafür ist der "
                "Installer des Loaders da.</p>")
            return teile

        teile.append(f"<p>{quelle.name}, Fassung <b>{stand.installiert}</b></p>")

        if stand.veraltet and stand.bereit is not None:
            teile.append(
                f"<p style='background:#fff6e5;padding:8px;border-radius:5px'>"
                f"<b>Fassung {stand.neueste} liegt bereit.</b><br>"
                f"Heruntergeladen und geprüft – eingebaut ist sie noch nicht. "
                f"Der Knopf unten übernimmt sie.</p>")
        else:
            # Bewusst keine Behauptung »aktuell«: Geprüft wird beim
            # Spielstart, und wer lange nicht gespielt hat, hat lange nicht
            # geprüft. Eine Oberfläche, die hier »aktuell« schreibt, sagt
            # etwas, das sie nicht weiß.
            teile.append(
                f"<p style='color:{farben.GRAU_LEISE}'>Nichts Neueres "
                f"heruntergeladen. Geprüft wird beim Spielstart; von Hand "
                f"nachsehen mit <code>spielraum modloader "
                f"{p.steam_app_id or p.name}</code>.</p>")
        return teile

    def _bericht(self, spiel: steam.Spiel) -> str:
        p = profil.finden(steam_app_id=spiel.app_id)
        dreht = umgebung.platte_dreht(spiel.ordner)
        umg = umgebung.ermitteln()

        teile = [f"<h2 style='color:{farben.GRAU_DUNKEL}'>{spiel.name}</h2>"]

        # --- Was vorliegt
        zeilen = [
            ("Größe", spiel.groesse_lesbar),
            ("Start", "Windows-Spiel unter Proton" if spiel.laeuft_unter_proton
                      else "nativ für Linux"),
            ("Datenträger", "<b style='color:#b4690e'>drehende Platte</b>" if dreht
                            else ("SSD" if dreht is False else "nicht feststellbar")),
            ("Ordner", f"<code>{spiel.ordner}</code>"),
        ]
        teile.append("<table cellpadding='3'>")
        for name, wert in zeilen:
            teile.append(f"<tr><td style='color:{farben.GRAU_LEISE}'>{name}</td>"
                         f"<td>{wert}</td></tr>")
        teile.append("</table>")

        if dreht:
            teile.append(
                f"<p style='background:#fff6e5;padding:8px;border-radius:5px'>"
                f"<b>Das ist der wahrscheinlichste Engpass.</b> Bei Road to Vostok "
                f"fiel die Ladezeit durch einen Umzug auf eine SSD von 23,8 auf "
                f"6,6 Sekunden, und die Nachladehänger verschwanden. Keine "
                f"Einstellung erreicht das.</p>"
            )

        # --- Das Profil
        teile.append(f"<h3 style='color:{farben.GRAU_DUNKEL}'>Profil</h3>")
        if p is None:
            teile.append(
                "<p>Für dieses Spiel gibt es noch kein Profil. SPIELRaum würde es "
                "unverändert starten.</p>"
            )
        else:
            was = []
            if p.nicht_stoeren and umg.hat("systemd-inhibit"):
                was.append("Bildschirmschoner und Ruhezustand bleiben weg")
            if p.gamemode and umg.hat("gamemoderun"):
                was.append("GameMode wird gerufen")
            if p.argumente:
                was.append("Startargumente: <code>" + " ".join(p.argumente) + "</code>")
            if p.variablen:
                was.append(f"{len(p.variablen)} Umgebungsvariable(n)")
            if p.mangohud and umg.hat("mangohud"):
                # Die Stelle gehört dazu: Sie ist die eine Zeile, die das
                # Auswahlfeld unten verstellt, und ohne sie sieht man nach
                # dem Umschalten nicht, dass etwas passiert ist.
                stelle = dict(OVERLAY_NAMEN).get(p.overlay_ecke, p.overlay_ecke)
                if p.overlay_umfang == "aus":
                    # Die wichtigste Zeile dieses Abschnitts: Ohne Anzeige
                    # schreibt MangoHud auch nicht mit. Hier darf nicht
                    # »jeder Lauf wird gemessen« stehen, denn das stimmt dann
                    # nicht mehr.
                    was.append("<b>es wird nicht gemessen</b> – die Anzeige "
                               "steht auf »nichts«, und ohne sie schreibt "
                               "MangoHud nicht mit")
                elif p.overlay_umfang == "fahrt":
                    was.append("jeder Lauf wird gemessen – zu sehen ist die "
                               "Anzeige aber nur während einer Messfahrt")
                elif p.overlay_umfang == "klein":
                    was.append(f"jeder Lauf wird gemessen – Anzeige {stelle}, "
                               f"nur Bilder/s")
                else:
                    was.append(f"jeder Lauf wird gemessen – Anzeige {stelle}, "
                               f"Deckkraft {p.overlay_deckkraft:.0%}")
            teile.append("<ul>" + "".join(f"<li>{z}</li>" for z in was) + "</ul>")
            for warnung in p.warnungen():
                teile.append(f"<p style='color:#b4690e'>{warnung}</p>")

            # --- Die Tastenbelegung dieses Spiels
            #
            # Steht hier und nicht hinter einem Knopf, weil es die Änderung
            # ist, die man beim Spielen tatsächlich merkt. Am 23.10.2026
            # zeigte der Befund alles -- Bildschirmschoner, GameMode,
            # Messung -- nur die elf Tastenzuordnungen nicht. Gefragt wurde
            # dann nach dem Knopf, nicht nach der Belegung.
            if p.tasten:
                teile.append(f"<h3 style='color:{farben.GRAU_DUNKEL}'>Tastenbelegung</h3>")
                bereit, grund = tasten.verfuegbar()
                teile.append(
                    "<p>Gilt nur, solange das Spiel läuft. Links steht, was du "
                    "drückst, rechts, was das Spiel sieht.</p>"
                )
                teile.append("<table cellpadding='3'>")
                for taste, ziel in p.tasten.items():
                    teile.append(
                        f"<tr><td style='color:{farben.GRAU_LEISE}'>"
                        f"<code>{_tastenname(taste)}</code></td>"
                        f"<td style='color:{farben.GRAU_LEISE}'>→</td>"
                        f"<td><code>{_tastenname(ziel)}</code></td></tr>"
                    )
                teile.append("</table>")
                if not bereit:
                    teile.append(
                        f"<p style='background:#fff6e5;padding:8px;border-radius:5px'>"
                        f"<b>Diese Belegung greift gerade nicht.</b><br>{grund}</p>"
                    )

                blatt = _tastenblatt(spiel)
                if blatt is not None:
                    # Über QUrl zusammengesetzt, nicht von Hand: Der Pfad
                    # zum Repository enthält hier ein Leerzeichen (»eigene
                    # Daten«), und ein unkodiertes Leerzeichen macht aus
                    # der Adresse eine ungültige. ``fromLocalFile`` setzt
                    # auch die richtige Zahl Schrägstriche.
                    # ``toString()`` ohne Angabe gibt die *hübsche* Form
                    # zurück und dekodiert das Leerzeichen wieder – damit
                    # wäre nichts gewonnen. FullyEncoded liefert die Form,
                    # die in ein href gehört.
                    ziel = QUrl.fromLocalFile(str(blatt)).toString(
                        QUrl.ComponentFormattingOption.FullyEncoded)
                    teile.append(
                        f"<p>📄 <a href='{ziel}'>Tastenblatt öffnen</a> "
                        f"<span style='color:{farben.GRAU_LEISE}'>– die ganze "
                        f"Belegung samt Maus, zum Ausdrucken</span></p>"
                    )

            # --- Der Mod Loader
            #
            # Gelesen wird ausschließlich örtlich: installierte Fassung und
            # Zwischenlager. Eine Netzabfrage beim Aufbau des Befundes würde
            # das Fenster für die Dauer der Antwort einfrieren -- und bei
            # einer abgelehnten Verbindung bis zur Zeitgrenze. Geholt wird
            # beim Spielstart im Hintergrund, siehe starten.py.
            if p.modloader:
                teile.extend(self._modloader_abschnitt(p, spiel))

        # --- Läuft eine Messfahrt?
        #
        # Steht vor den Messungen, weil es das Dringendere ist: Wer nach drei
        # Wochen wieder spielt, erinnert sich nicht an eine halb gelaufene
        # Messfahrt und wundert sich sonst über fremde Grafikeinstellungen.
        laufende = fahrt.lesen(spiel.app_id)
        if laufende is not None:
            teile.append(f"<h3 style='color:{farben.GRAU_DUNKEL}'>Messfahrt</h3>")
            teile.append(f"<p>{laufende.stand} Läufen erledigt.</p>")
            teile.append("<table cellpadding='3'>")
            erledigt = {l.variante: l for l in laufende.laeufe}
            for name in laufende.varianten:
                l = erledigt.get(name)
                if l and l.zaehlt:
                    wert = (f"<b>{l.mittel:.1f}</b> Bilder, "
                            f"1-%-Tief {l.tief_1:.1f}")
                    zeichen = "✓"
                elif name == laufende.naechste:
                    wert = f"<i style='color:{farben.GRAU_LEISE}'>als Nächstes</i>"
                    zeichen = "←"
                else:
                    wert = f"<span style='color:{farben.GRAU_LEISE}'>—</span>"
                    zeichen = ""
                teile.append(f"<tr><td>{zeichen}</td><td>{name}</td>"
                             f"<td>{wert}</td></tr>")
                if l and not l.zaehlt:
                    teile.append(f"<tr><td></td><td colspan='2' "
                                 f"style='color:#b4690e'>{l.verworfen}</td></tr>")
            teile.append("</table>")
            if laufende.fertig:
                teile.append("<p><b>Alle Läufe erledigt.</b> Der Knopf "
                             "»Messfahrt« zeigt das Ergebnis.</p>")

        # --- Die Messungen
        teile.append(f"<h3 style='color:{farben.GRAU_DUNKEL}'>Messungen</h3>")
        ordner = stellschrauben.messordner() / str(spiel.app_id)
        laeufe = messen.laeufe(ordner)
        if not laeufe:
            teile.append(
                "<p>Noch nichts gemessen. Sobald das Spiel über SPIELRaum läuft, "
                "entsteht je Sitzung ein Protokoll.</p>"
            )
        else:
            teile.append("<table cellpadding='4'>")
            teile.append(f"<tr style='color:{farben.GRAU_LEISE}'><td>Lauf</td>"
                         "<td>Mittel</td><td>1-%-Tief</td><td>Laden</td>"
                         "<td>CPU</td></tr>")
            gezeigt = []
            for lauf in laeufe[-6:]:
                k = messen.auswerten(lauf)
                if k is None:
                    teile.append(f"<tr><td>{lauf.name[4:14]}</td>"
                                 "<td colspan='4'>zu kurz für eine Aussage</td></tr>")
                    continue
                gezeigt.append(k)
                teile.append(
                    f"<tr><td>{lauf.name[4:]}</td><td><b>{k.mittel:.1f}</b></td>"
                    f"<td>{k.tief_1:.1f}</td><td>{k.ladezeit:.0f} s</td>"
                    f"<td>{k.cpu_last:.0f} %</td></tr>"
                    if k.cpu_last else
                    f"<tr><td>{lauf.name[4:]}</td><td><b>{k.mittel:.1f}</b></td>"
                    f"<td>{k.tief_1:.1f}</td><td>{k.ladezeit:.0f} s</td>"
                    f"<td>–</td></tr>"
                )
            teile.append("</table>")

            # Gewarnt wird über die beiden JÜNGSTEN Läufe, nicht über die
            # Spanne aller sechs -- und zwar nach einem Fehlalarm am
            # 12.11.2026: Bei Enshrouded liegen die sauberen Läufe von 39
            # bis 53 Prozent auseinander, bei Road to Vostok innerhalb von
            # 2,9. Ein Höchst-gegen-Tiefst über sechs Läufe schlägt bei
            # einem prozessorhungrigen Spiel also immer an, und eine
            # Warnung, die immer kommt, liest nach der dritten keiner mehr.
            #
            # »Vergleich« heißt zwei Läufe. Dieselbe Entscheidung wie auf
            # der Kommandozeile, die auch die letzten beiden nimmt. Die
            # CPU-Last der älteren steht in der Tabelle darüber -- sichtbar
            # bleibt sie, nur behauptet wird nichts über sie.
            brauchbar = [k for k in gezeigt if k.cpu_last
                         and k.dauer - k.ladezeit >= messen.MITLAEUFER_MINDESTZEIT]
            warnung = (messen.mitlaeufer_verdacht(brauchbar[-2], brauchbar[-1])
                       if len(brauchbar) >= 2 else None)
            if warnung:
                teile.append(f"<p style='color:{farben.ROT}'>{warnung}</p>")
            teile.append(
                f"<p style='color:{farben.GRAU_LEISE};font-size:9pt'>"
                "Bildraten schwanken stark danach, wo im Spiel gemessen wurde – "
                "in einem Lauf wurden 30,9 bis 53,8 gemessen. Verlässlich ist "
                "vor allem die Ladezeit.</p>"
            )

        return "".join(teile)

    # --- Starten ----------------------------------------------------------

    def _starten(self) -> None:
        """Das Spiel über Steam starten, nicht direkt.

        Direkt zu starten wäre falsch: Dann fehlten die Steam-Laufzeit, das
        Overlay und – entscheidend – die Startoption, in der ``spielraum
        starten %command%`` steht. Über ``steam://rungameid/`` nimmt Steam
        den eingetragenen Weg, und SPIELRaum hängt sich dort ein, wo es
        hingehört.
        """
        zeile = self.liste.currentRow()
        if not 0 <= zeile < len(self.spiele):
            return
        spiel = self.spiele[zeile]

        if not umgebung.ermitteln().werkzeuge.get("steam") and not _steam_da():
            QMessageBox.warning(self, "Steam fehlt",
                                "Steam wurde nicht gefunden.")
            return

        p = profil.finden(steam_app_id=spiel.app_id)
        if p is None:
            antwort = QMessageBox.question(
                self, "Kein Profil",
                f"Für »{spiel.name}« gibt es kein Profil.\n\n"
                "Das Spiel startet dann unverändert. Trotzdem starten?",
            )
            if antwort != QMessageBox.Yes:
                return

        subprocess.Popen(["steam", f"steam://rungameid/{spiel.app_id}"],
                         start_new_session=True)


def _steam_da() -> bool:
    import shutil
    return shutil.which("steam") is not None


def main() -> int:
    anwendung = QApplication([])
    anwendung.setApplicationName("SPIELRaum")
    fenster = Fenster()
    fenster.show()
    return anwendung.exec()


if __name__ == "__main__":
    raise SystemExit(main())
