"""Die Bildschirmaufnahme von OBS steuern – starten, anhalten, nachsehen.

SPIELRaum nimmt nichts selbst auf. Es sagt OBS, wann es anfangen und wann es
aufhören soll. Das ist dieselbe Entscheidung wie bei GameMode: Ein fertiges
Programm, das seine Sache kann, wird gerufen und nicht nachgebaut.

## Warum das überhaupt nötig ist

Wer ein Spiel startet und erst dann an die Aufnahme denkt, hat den Anfang
verpasst; wer sie danach vergisst, füllt die Platte. Beides ist am
13.11.2026 passiert – eine 4,4-Sekunden-Datei mit nichts als dem
Schreibtisch darauf, und davor ein Mitschnitt, der eine Messfahrt um
17 Prozent verfälscht hat, weil niemand ihn bemerkte.

SPIELRaum weiß beides ohnehin: wann das Spiel anfängt und wann es endet.

## Der Weg dorthin

OBS bringt seit Fassung 28 ``obs-websocket`` mit, es ist also nichts
nachzuinstallieren. Gesprochen wird Fassung 5 des Protokolls:

    Hello (op 0)      OBS meldet sich, mit Aufgabe und Salz
    Identify (op 1)   wir antworten mit der Lösung
    Identified (op 2) OBS lässt uns herein
    Request (op 6)    StartRecord, StopRecord, GetRecordStatus
    Response (op 7)   die Antwort darauf

**Das Passwort bleibt bei OBS.** Es wird beim Verbinden aus OBS' eigener
Datei gelesen und nirgendwo sonst hingeschrieben – weder in ein Profil noch
in die Einstellungen von SPIELRaum. Ein Profil nennt nur ``quelle = "obs"``,
und das ist ein Wert aus einer festen Liste, keine Zugangsangabe.
"""

from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from . import umgebung

# Wie lange auf OBS gewartet wird, in Sekunden.
#
# Kurz, und das mit Absicht: Der Aufruf sitzt im Spielstart und in der
# Oberfläche. Ein OBS, das nicht antwortet, darf weder den Start verzögern
# noch das Fenster einfrieren. Lieber keine Aufnahme als ein Programm, das
# steht -- die Aufnahme ist Beiwerk, das Spielen nicht.
ZEITGRENZE = 2.0

# Welche Aufnahmeprogramme SPIELRaum kennt. Wie bei modloader.QUELLEN eine
# feste Liste: Ein Profil wählt daraus, es trägt keinen Befehl ein.
QUELLEN = ("obs",)


class AufnahmeFehler(Exception):
    """OBS war nicht erreichbar oder hat abgelehnt.

    Die Meldung sagt, was zu tun ist -- nicht, was schiefging.
    """


@dataclass
class Stand:
    """Was OBS gerade tut."""

    laeuft: bool
    pausiert: bool = False
    sekunden: float = 0.0
    datei: str = ""

    @property
    def dauer_lesbar(self) -> str:
        m, s = divmod(int(self.sekunden), 60)
        return f"{m}:{s:02d}"


def konfig_datei() -> Path:
    """Wo OBS die Einstellungen seines Websocket-Servers ablegt.

    Über ``umgebung.konfig_basis()``, nicht als ``~/.config`` fest
    verdrahtet: Unter Flatpak-OBS liegt das woanders, und das Programm soll
    auf beiden Zielsystemen laufen.
    """
    return (umgebung.konfig_basis() / "obs-studio" / "plugin_config"
            / "obs-websocket" / "config.json")


def zugang() -> tuple[int, str]:
    """Port und Passwort aus OBS' eigener Einstellung lesen.

    Wirft ``AufnahmeFehler`` mit dem Weg zur Abhilfe, wenn der Server aus
    ist -- das ist der häufigste Fall und keine Störung, sondern einfach
    noch nicht eingeschaltet.
    """
    pfad = konfig_datei()
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise AufnahmeFehler(
            "OBS hat noch keine Websocket-Einstellung angelegt. Einmal OBS "
            "starten und unter »Werkzeuge → WebSocket-Servereinstellungen« "
            "den Server einschalten."
        ) from None
    except (OSError, json.JSONDecodeError) as fehler:
        raise AufnahmeFehler(
            f"OBS' Websocket-Einstellung ist nicht lesbar: {fehler}"
        ) from None

    if not daten.get("server_enabled"):
        raise AufnahmeFehler(
            "Der Websocket-Server von OBS ist ausgeschaltet. In OBS unter "
            "»Werkzeuge → WebSocket-Servereinstellungen« einschalten."
        )
    return int(daten.get("server_port") or 4455), daten.get("server_password") or ""


def _antwort(passwort: str, aufgabe: str, salz: str) -> str:
    """Die Rechenaufgabe aus dem Hello lösen.

    Zweimal SHA-256 über Base64, so steht es im Protokoll von
    obs-websocket 5. Kein Geheimnis, nur Fleißarbeit::

        innen = base64(sha256(passwort + salz))
        aussen = base64(sha256(innen + aufgabe))
    """
    innen = base64.b64encode(
        hashlib.sha256((passwort + salz).encode("utf-8")).digest()
    ).decode()
    return base64.b64encode(
        hashlib.sha256((innen + aufgabe).encode("utf-8")).digest()
    ).decode()


def _rufen(anfrage: str, daten: dict | None = None) -> dict:
    """Eine Anfrage an OBS stellen und die Antwort zurückgeben.

    Verbindung auf, fragen, Verbindung zu. Kein Offenhalten: Die Aufrufe
    kommen einzeln und selten, und eine stehende Verbindung müsste über
    Spielstarts hinweg gepflegt werden -- das wäre Zustand, den niemand
    braucht.
    """
    try:
        from websockets.sync.client import connect
    except ImportError:
        raise AufnahmeFehler(
            "Das Python-Paket »websockets« fehlt. Nachinstallieren mit: "
            + ("sudo pacman -S python-websockets"
               if umgebung.ermitteln().familie == "arch"
               else "sudo apt install python3-websockets")
        ) from None

    port, passwort = zugang()
    try:
        with connect(f"ws://127.0.0.1:{port}", open_timeout=ZEITGRENZE,
                     close_timeout=ZEITGRENZE) as draht:
            hallo = json.loads(draht.recv(timeout=ZEITGRENZE))
            kennung: dict = {"rpcVersion": 1}
            pruefung = (hallo.get("d") or {}).get("authentication")
            if pruefung:
                kennung["authentication"] = _antwort(
                    passwort, pruefung["challenge"], pruefung["salt"])
            draht.send(json.dumps({"op": 1, "d": kennung}))

            willkommen = json.loads(draht.recv(timeout=ZEITGRENZE))
            if willkommen.get("op") != 2:
                raise AufnahmeFehler(
                    "OBS hat die Anmeldung abgelehnt. Stimmt das Passwort in "
                    "»Werkzeuge → WebSocket-Servereinstellungen« noch?")

            draht.send(json.dumps({"op": 6, "d": {
                "requestType": anfrage, "requestId": "spielraum",
                "requestData": daten or {}}}))
            # Ereignisse können dazwischenfunken -- auf die Antwort warten,
            # nicht auf das nächste Paket.
            for _ in range(10):
                paket = json.loads(draht.recv(timeout=ZEITGRENZE))
                if paket.get("op") == 7:
                    return paket.get("d") or {}
            raise AufnahmeFehler("OBS hat nicht auf die Anfrage geantwortet.")
    except AufnahmeFehler:
        raise
    except (OSError, TimeoutError):
        raise AufnahmeFehler(
            "OBS antwortet nicht. Läuft es, und ist der Websocket-Server "
            "eingeschaltet?") from None
    except Exception as fehler:  # pragma: no cover - unerwartete Protokollfehler
        raise AufnahmeFehler(f"OBS meldet: {fehler}") from None


def stand() -> Stand:
    """Nimmt OBS gerade auf?"""
    d = _rufen("GetRecordStatus").get("responseData") or {}
    return Stand(
        laeuft=bool(d.get("outputActive")),
        pausiert=bool(d.get("outputPaused")),
        sekunden=(d.get("outputDuration") or 0) / 1000,
    )


def starten() -> Stand:
    """Aufnahme beginnen. Läuft schon eine, bleibt es dabei.

    Kein Fehler, wenn schon aufgenommen wird: Der Aufruf kommt aus dem
    Spielstart, und wer vorher von Hand gestartet hat, soll seine laufende
    Aufnahme nicht abgewürgt bekommen.
    """
    jetzt = stand()
    if jetzt.laeuft:
        return jetzt
    _rufen("StartRecord")
    return stand()


def anhalten() -> str:
    """Aufnahme beenden und den Dateinamen zurückgeben.

    Leerer Name, wenn gar keine lief -- auch das ist kein Fehler. Beim
    Spielende wird blind angehalten, ohne vorher zu fragen.
    """
    if not stand().laeuft:
        return ""
    antwort = _rufen("StopRecord").get("responseData") or {}
    return antwort.get("outputPath") or ""


# Wie lange auf ein frisch gestartetes OBS gewartet wird, in Sekunden.
#
# OBS laedt Szenen, Quellen und seine Vulkan-Schicht, bevor der
# Websocket-Server horcht; auf diesem Rechner dauert das wenige Sekunden.
# Zwanzig sind reichlich bemessen und trotzdem eine Grenze -- ein Spielstart
# darf nicht an einem haengenden OBS verhungern.
STARTGRENZE = 20.0


def obs_starten(zeitgrenze: float = STARTGRENZE) -> bool:
    """OBS starten und warten, bis es ansprechbar ist.

    Nur fuer den Fall, dass die Aufnahme automatisch laufen soll und OBS
    nicht offen ist. Gibt zurueck, ob es geklappt hat.

    **Ohne ``--startrecording``**, obwohl OBS das koennte. Sonst liefe die
    Aufnahme schon, bevor SPIELRaum sie startet -- und SPIELRaum haelt am
    Ende nur an, was es selbst begonnen hat. Die Aufnahme bliebe also nach
    dem Spiel weiterlaufen. Erst starten, dann ueber den Websocket
    aufnehmen: ein Weg, eine Verantwortung.

    ``--minimize-to-tray``, damit OBS dem startenden Spiel nicht den Fokus
    nimmt. Das ist nur vertretbar, weil OBS ein Leistensymbol anlegt
    (``SysTrayEnabled``); ohne das waere das Fenster verschwunden.

    Der Programmname kommt aus ``umgebung``, nicht aus einem Profil -- ein
    Profil nennt Werte aus fester Liste, keine Befehle.
    """
    import subprocess
    import time

    umg = umgebung.ermitteln()
    pfad = umg.pfad("obs")
    if not pfad:
        raise AufnahmeFehler(umg.fehlt_hinweis("obs"))

    # Erst nachsehen, ob der Server ueberhaupt eingeschaltet ist. Ist er es
    # nicht, hilft ein gestartetes OBS nichts -- und ein Programm zu oeffnen,
    # das danach doch nicht antwortet, ist schlimmer als die klare Meldung.
    zugang()

    try:
        subprocess.Popen(
            [pfad, "--minimize-to-tray"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as fehler:
        raise AufnahmeFehler(f"OBS liess sich nicht starten: {fehler}") from None

    ende = time.monotonic() + zeitgrenze
    while time.monotonic() < ende:
        if erreichbar():
            return True
        time.sleep(0.5)
    raise AufnahmeFehler(
        f"OBS gestartet, aber nach {zeitgrenze:.0f} Sekunden noch nicht "
        f"ansprechbar. Laeuft es, und ist der Websocket-Server eingeschaltet?")


def erreichbar() -> bool:
    """Ist OBS ansprechbar? Für die Oberfläche, die nur Knöpfe grau macht.

    Schluckt den Fehler bewusst: Diese Frage wird bei jedem Spielwechsel
    gestellt, und eine Meldung an dieser Stelle wäre Lärm.
    """
    try:
        stand()
        return True
    except AufnahmeFehler:
        return False
