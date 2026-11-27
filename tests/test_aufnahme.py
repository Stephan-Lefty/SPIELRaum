"""Prüft die Steuerung der OBS-Aufnahme.

Gesprochen wird mit einem **nachgebauten OBS** – einem kleinen
Websocket-Server, der sich wie obs-websocket 5 verhält. Damit lässt sich der
ganze Weg prüfen, ohne dass OBS laufen muss: Anmeldung, Anfrage, Antwort,
und vor allem das Verhalten, wenn etwas fehlt.

**Was hier NICHT geprüft wird:** ob der Anmelde-Hash stimmt. Dafür bräuchte
es einen Prüfwert aus fremder Quelle, und den aus dem Gedächtnis
hinzuschreiben wäre genau der Fehler, der am 12.11.2026 zweimal Zeit
gekostet hat. Geprüft wird hier nur, *dass* eine Anmeldung mitgeschickt
wird; *ob* sie richtig gerechnet ist, zeigt das echte OBS.
"""

from __future__ import annotations

import importlib.util
import json
import threading

import pytest

from spielraum import aufnahme


# --- Ein OBS, das es nicht gibt --------------------------------------------


def konfig_schreiben(tmp_path, monkeypatch, **werte):
    """Eine obs-websocket-Einstellung an eine Stelle legen, die wir kennen."""
    ordner = tmp_path / "obs-studio" / "plugin_config" / "obs-websocket"
    ordner.mkdir(parents=True, exist_ok=True)
    daten = {"server_enabled": True, "server_port": 4455,
             "auth_required": False, "server_password": ""}
    daten.update(werte)
    (ordner / "config.json").write_text(json.dumps(daten), encoding="utf-8")
    monkeypatch.setattr(aufnahme.umgebung, "konfig_basis", lambda: tmp_path)
    return ordner / "config.json"


def test_ohne_einstellung_sagt_was_zu_tun_ist(tmp_path, monkeypatch):
    monkeypatch.setattr(aufnahme.umgebung, "konfig_basis", lambda: tmp_path)
    with pytest.raises(aufnahme.AufnahmeFehler, match="WebSocket-Server"):
        aufnahme.zugang()


def test_ausgeschalteter_server_ist_kein_absturz(tmp_path, monkeypatch):
    """Der häufigste Fall, und keine Störung – nur noch nicht eingeschaltet."""
    konfig_schreiben(tmp_path, monkeypatch, server_enabled=False)
    with pytest.raises(aufnahme.AufnahmeFehler, match="ausgeschaltet"):
        aufnahme.zugang()
    # Und die Oberfläche darf davon nichts merken außer einem grauen Knopf.
    assert aufnahme.erreichbar() is False


def test_port_und_passwort_kommen_aus_obs(tmp_path, monkeypatch):
    """Das Passwort bleibt bei OBS – SPIELRaum liest es, speichert es nicht."""
    konfig_schreiben(tmp_path, monkeypatch, server_port=4466,
                     server_password="geheim")
    assert aufnahme.zugang() == (4466, "geheim")


# --- Ein OBS, das es gibt ---------------------------------------------------


# Ohne »websockets« gibt es nichts nachzubauen. Das ist kein Fehlschlag,
# sondern derselbe Fall wie ein fehlendes MangoHud: Die Stellschraube faellt
# aus, das Programm laeuft weiter. Am 27.11.2026 fiel die CI genau darueber
# -- das Paket lag zufaellig in der venv des Arbeitsrechners.
#
# Die Sperre haengt an den EINZELNEN Tests, nicht am Modul. Ein
# ``importorskip`` ganz oben haette auch die drei Tests darueber
# uebersprungen, die nur eine Datei lesen und gar kein Netz brauchen --
# und damit genau die Pruefungen stillgelegt, die auf einem Rechner ohne
# websockets am meisten zaehlen.
braucht_ws = pytest.mark.skipif(
    importlib.util.find_spec("websockets") is None,
    reason="ohne websockets faellt die Aufnahmesteuerung aus")


class NachgebautesOBS:
    """Spricht so viel von obs-websocket 5, wie SPIELRaum braucht."""

    def __init__(self, passwort: str = "", aufnahme_laeuft: bool = False):
        self.passwort = passwort
        self.laeuft = aufnahme_laeuft
        self.anfragen: list[str] = []
        self.anmeldung_erhalten = None
        self.port = None
        self._server = None

    def __enter__(self):
        from websockets.sync.server import serve

        self._server = serve(self._bedienen, "127.0.0.1", 0)
        self.port = self._server.socket.getsockname()[1]
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_):
        self._server.shutdown()

    def _bedienen(self, draht):
        hallo = {"op": 0, "d": {"rpcVersion": 1}}
        if self.passwort:
            hallo["d"]["authentication"] = {"challenge": "aufgabe", "salt": "salz"}
        draht.send(json.dumps(hallo))

        kennung = json.loads(draht.recv())
        self.anmeldung_erhalten = (kennung.get("d") or {}).get("authentication")
        draht.send(json.dumps({"op": 2, "d": {"negotiatedRpcVersion": 1}}))

        for roh in draht:
            paket = json.loads(roh)
            if paket.get("op") != 6:
                continue
            art = paket["d"]["requestType"]
            self.anfragen.append(art)
            daten: dict = {}
            if art == "GetRecordStatus":
                daten = {"outputActive": self.laeuft, "outputPaused": False,
                         "outputDuration": 134000 if self.laeuft else 0}
            elif art == "StartRecord":
                self.laeuft = True
            elif art == "StopRecord":
                self.laeuft = False
                daten = {"outputPath": "/tmp/aufnahme.mkv"}
            draht.send(json.dumps({"op": 7, "d": {
                "requestType": art, "requestId": paket["d"]["requestId"],
                "requestStatus": {"result": True, "code": 100},
                "responseData": daten}}))


@braucht_ws
def test_stand_wird_gelesen(tmp_path, monkeypatch):
    with NachgebautesOBS(aufnahme_laeuft=True) as obs:
        konfig_schreiben(tmp_path, monkeypatch, server_port=obs.port)
        s = aufnahme.stand()
    assert s.laeuft is True
    assert s.sekunden == pytest.approx(134.0)
    assert s.dauer_lesbar == "2:14"


@braucht_ws
def test_starten_und_anhalten(tmp_path, monkeypatch):
    with NachgebautesOBS() as obs:
        konfig_schreiben(tmp_path, monkeypatch, server_port=obs.port)
        assert aufnahme.stand().laeuft is False
        assert aufnahme.starten().laeuft is True
        assert aufnahme.anhalten() == "/tmp/aufnahme.mkv"
        assert aufnahme.stand().laeuft is False
    assert "StartRecord" in obs.anfragen
    assert "StopRecord" in obs.anfragen


@braucht_ws
def test_starten_wuergt_eine_laufende_aufnahme_nicht_ab(tmp_path, monkeypatch):
    """Wer von Hand gestartet hat, soll beim Spielstart nicht neu anfangen.

    Sonst entstünde eine zweite Datei und die erste bräche mitten ab.
    """
    with NachgebautesOBS(aufnahme_laeuft=True) as obs:
        konfig_schreiben(tmp_path, monkeypatch, server_port=obs.port)
        aufnahme.starten()
    assert "StartRecord" not in obs.anfragen


@braucht_ws
def test_anhalten_ohne_laufende_aufnahme_ist_still(tmp_path, monkeypatch):
    """Beim Spielende wird blind angehalten – das darf nichts auslösen."""
    with NachgebautesOBS() as obs:
        konfig_schreiben(tmp_path, monkeypatch, server_port=obs.port)
        assert aufnahme.anhalten() == ""
    assert "StopRecord" not in obs.anfragen


@braucht_ws
def test_mit_passwort_wird_eine_anmeldung_mitgeschickt(tmp_path, monkeypatch):
    """Ob der Hash stimmt, zeigt das echte OBS – hier zählt nur, dass
    überhaupt eine Anmeldung gesendet wird, wenn OBS danach fragt."""
    with NachgebautesOBS(passwort="geheim") as obs:
        konfig_schreiben(tmp_path, monkeypatch, server_port=obs.port,
                         server_password="geheim")
        aufnahme.stand()
    assert obs.anmeldung_erhalten, "ohne Anmeldung kaeme OBS gar nicht weiter"
    assert isinstance(obs.anmeldung_erhalten, str)


@braucht_ws
def test_ohne_passwort_wird_keine_mitgeschickt(tmp_path, monkeypatch):
    with NachgebautesOBS() as obs:
        konfig_schreiben(tmp_path, monkeypatch, server_port=obs.port)
        aufnahme.stand()
    assert obs.anmeldung_erhalten is None


@braucht_ws
def test_geschlossener_port_meldet_verstaendlich(tmp_path, monkeypatch):
    """Kein Absturz, kein Stacktrace – ein Satz, der sagt, was zu tun ist.

    Braucht ``websockets``: Ohne das Paket kommt die Meldung ueber das
    fehlende Paket, und die ist dann auch die richtige.
    """
    konfig_schreiben(tmp_path, monkeypatch, server_port=1)
    with pytest.raises(aufnahme.AufnahmeFehler, match="antwortet nicht"):
        aufnahme.stand()
