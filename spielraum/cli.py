"""Die Kommandozeile von SPIELRaum.

Der Befehl, um den es geht, ist ``starten``. Er gehört in die Startoptionen
eines Steam-Spiels::

    spielraum starten %command%

Die übrigen Befehle sind zum Nachsehen: was auf dem Rechner liegt
(``umgebung``, ``spiele``), was eingerichtet ist (``profile``, ``pruefen``)
und was ein Absturz hinterlassen hat (``aufraeumen``).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

from . import __version__, profil, stellschrauben, umgebung


def _umgebung_zeigen() -> int:
    umg = umgebung.ermitteln()
    print(f"System:  {umg.name}")
    print(f"Familie: {umg.familie}")
    print()
    print("Werkzeuge:")
    for name in sorted(umgebung.PAKETE):
        pfad = umg.pfad(name)
        if pfad:
            print(f"  [ja]    {name:18} {pfad}")
        else:
            print(f"  [fehlt] {name:18} {umg.fehlt_hinweis(name)}")
    print()
    print(f"Profile:   {profil.profil_verzeichnis()}")
    print(f"Messungen: {umgebung.daten_verzeichnis() / 'messungen'}")
    print(f"Journal:   {umgebung.laufzeit_verzeichnis()}")
    return 0


def _profile_zeigen() -> int:
    verzeichnis = profil.profil_verzeichnis()
    if not verzeichnis.is_dir():
        print(f"Noch keine Profile. Sie gehören nach {verzeichnis}.")
        return 0

    dateien = sorted(verzeichnis.glob("*.toml"))
    if not dateien:
        print(f"{verzeichnis} ist leer.")
        return 0

    for datei in dateien:
        try:
            p = profil.laden(datei)
        except profil.ProfilFehler as fehler:
            print(f"  [kaputt] {datei.name}: {fehler}")
            continue
        kennung = f"Steam {p.steam_app_id}" if p.steam_app_id else "ohne Steam-ID"
        print(f"  {p.name}  ({kennung}, {datei.name})")
        for warnung in p.warnungen():
            print(f"      Hinweis: {warnung}")
    return 0


def _spiele_zeigen(alle: bool = False) -> int:
    """Was ist auf diesem Rechner installiert?

    Die Spalte »Platte« ist der Grund, warum diese Liste mehr ist als eine
    Aufzählung: Ein Spiel auf einer drehenden Platte ruckelt beim Nachladen,
    und dagegen hilft keine Einstellung – nur ein Umzug.
    """
    from . import steam

    spiele = steam.spiele_finden(mit_werkzeugen=alle)
    if not spiele:
        print("Keine installierten Spiele gefunden.")
        print("Gesucht wurde in:")
        for pfad in steam.bibliotheken():
            print(f"  {pfad}")
        return 0

    print(f"{'Spiel':30} {'App-ID':>8} {'Größe':>9}  {'Start':7} {'Platte':8} Profil")
    print("-" * 78)
    for spiel in spiele:
        dreht = umgebung.platte_dreht(spiel.ordner)
        platte = "dreht" if dreht else ("SSD" if dreht is False else "?")
        art = "Proton" if spiel.laeuft_unter_proton else "nativ"
        hat_profil = profil.finden(steam_app_id=spiel.app_id) is not None
        print(
            f"{spiel.name[:30]:30} {spiel.app_id:>8} {spiel.groesse_lesbar:>9}  "
            f"{art:7} {platte:8} {'ja' if hat_profil else '–'}"
        )

    # Profile, deren Spiel gerade nicht installiert ist. Sie gehören in die
    # Übersicht, nicht in den Papierkorb: Wer ein Spiel deinstalliert, um
    # Platz zu schaffen, und es in drei Monaten neu lädt, will seine
    # Einstellungen wiederhaben - nicht noch einmal messen.
    installiert = {s.app_id for s in spiele}
    verwaist = [
        p for p in _alle_profile()
        if p.steam_app_id is not None and p.steam_app_id not in installiert
    ]
    for p in verwaist:
        print(
            f"{p.name[:30]:30} {p.steam_app_id:>8} {'–':>9}  "
            f"{'–':7} {'–':8} ja (nicht installiert)"
        )

    ohne = [s for s in spiele if profil.finden(steam_app_id=s.app_id) is None]
    if ohne:
        print()
        print(f"{len(ohne)} Spiel(e) ohne Profil.")
    if verwaist:
        print(f"{len(verwaist)} Profil(e) warten auf ihr Spiel.")
    return 0


def _alle_profile() -> list[profil.Profil]:
    verzeichnis = profil.profil_verzeichnis()
    if not verzeichnis.is_dir():
        return []
    gefunden = []
    for datei in sorted(verzeichnis.glob("*.toml")):
        try:
            gefunden.append(profil.laden(datei))
        except profil.ProfilFehler:
            continue
    return gefunden


def _pruefen(datei: str) -> int:
    from pathlib import Path

    pfad = Path(datei)
    if not pfad.exists():
        gefunden = profil.profil_verzeichnis() / datei
        pfad = gefunden if gefunden.exists() else pfad

    try:
        p = profil.laden(pfad)
    except profil.ProfilFehler as fehler:
        print(f"Nicht in Ordnung: {fehler}", file=sys.stderr)
        return 1

    print(f"In Ordnung: {p.name}")
    if p.steam_app_id:
        print(f"  Steam-App-ID:   {p.steam_app_id}")
    if p.engine:
        print(f"  Engine:         {p.engine}")
    print(f"  GameMode:       {'ja' if p.gamemode else 'nein'}")
    print(f"  MangoHud:       {'ja' if p.mangohud else 'nein'}")
    if p.mangohud and p.overlay_umfang == "aus":
        # Der wichtigste Satz dieses Befehls, wenn er zutrifft: Ohne Anzeige
        # schreibt MangoHud auch nicht mit, nachgemessen am 12.11.2026.
        # »MangoHud: ja« steht eine Zeile darüber und stimmt trotzdem nicht
        # mehr -- das darf die Kommandozeile nicht verschweigen.
        #
        # Stelle und Deckkraft stehen hier bewusst NICHT: Sie beschreiben
        # etwas, das niemand sieht.
        print("  Anzeige:        nichts – und damit wird auch nicht gemessen")
    elif p.mangohud and p.overlay_umfang == "fahrt":
        print(f"  Anzeige:        {p.overlay_ecke}, nur während einer "
              f"Messfahrt zu sehen")
        print("                  gemessen wird trotzdem jeder Lauf")
    elif p.mangohud:
        umfang = "nur Bilder/s" if p.overlay_umfang == "klein" else "alles"
        print(f"  Anzeige:        {p.overlay_ecke}, {umfang}, "
              f"Deckkraft {p.overlay_deckkraft:.0%}")
        # Hier stand am 12.11.2026 kurz, man könne die Anzeige im Spiel mit
        # Shift rechts + F11 verschieben. MangoHud kennt die Option, aber
        # sie wirkte auf diesem Rechner nicht, und warum, ist ungeklärt --
        # siehe den offenen Punkt in TODO.md. Nachgesehen war die
        # Schreibweise der Option, nicht ob sie etwas tut. Deshalb steht
        # hier nur der Weg, der nachweislich greift.
        print("                  umstellbar in der Oberfläche oder über "
              "»ecke«/»umfang«")
        print("                  im Profil – wirkt beim nächsten Start")
    if p.variablen:
        print(f"  Umgebung:       {len(p.variablen)} Variable(n)")
        for name, wert in p.variablen.items():
            print(f"      {name}={wert}")
    if p.argumente:
        print(f"  Argumente:      {' '.join(p.argumente)}")
    if p.tasten:
        print(f"  Tasten:         {len(p.tasten)} Zuordnung(en)")
    if p.modloader:
        print(f"  Mod Loader:     {p.modloader} (prüft, baut nicht von selbst ein)")
    if p.aufnahme:
        wann = ("beginnt und endet mit dem Spiel" if p.aufnahme_automatisch
                else "nur auf Knopfdruck")
        print(f"  Aufnahme:       {p.aufnahme} – {wann}")
    for kennung, aenderung in p.dateien.items():
        art = "zusammenführen" if aenderung.zusammenfuehren else "ERSETZEN"
        print(f"  Datei {kennung}: {aenderung.pfad} ({art})")

    for warnung in p.warnungen():
        print(f"  Hinweis: {warnung}")
    return 0


def _messungen_zeigen(welches: str | None) -> int:
    """Die Läufe eines Spiels auflisten und die letzten beiden vergleichen."""
    from . import messen, stellschrauben

    wurzel = stellschrauben.messordner()
    if not wurzel.is_dir():
        print(f"Noch nichts gemessen. Messungen entstehen unter {wurzel},")
        print("sobald ein Spiel über »spielraum starten« läuft.")
        return 0

    ordner = sorted(p for p in wurzel.iterdir() if p.is_dir())
    if welches:
        ordner = [p for p in ordner if welches.casefold() in p.name.casefold()]
    if not ordner:
        print("Keine Messungen gefunden.")
        return 0

    for spielordner in ordner:
        laeufe = messen.laeufe(spielordner)
        if not laeufe:
            continue

        name = spielordner.name
        if name.isdigit():
            gefunden = profil.finden(steam_app_id=int(name))
            if gefunden:
                name = f"{gefunden.name} ({name})"
        print(f"\n{name}")
        print("-" * len(name))

        ausgewertet = []
        for lauf in laeufe:
            kennzahlen = messen.auswerten(lauf)
            if kennzahlen is None:
                print(f"  {lauf.name}: zu kurz für eine Aussage")
                continue
            regler = f", Taktregler {lauf.taktregler}" if lauf.taktregler else ""
            print(f"  {lauf.name}{regler}")
            print(f"      {kennzahlen}")
            ausgewertet.append((lauf, kennzahlen))

        if len(ausgewertet) >= 2:
            (alt_lauf, alt), (neu_lauf, neu) = ausgewertet[-2], ausgewertet[-1]
            print(f"\n  Vergleich {alt_lauf.name}  ->  {neu_lauf.name}")
            for zeile in messen.vergleichen(alt, neu):
                print(zeile)
            if alt_lauf.taktregler != neu_lauf.taktregler:
                print(f"  Achtung: verschiedene Taktregler "
                      f"({alt_lauf.taktregler} / {neu_lauf.taktregler})")
    return 0


def _starten(args) -> int:
    """Ein Spiel mit seinem Profil starten.

    Das Profil wird in dieser Reihenfolge gesucht: was ``--profil`` sagt,
    sonst die ``SteamAppId`` aus der Umgebung. Letzteres ist der Normalfall –
    Steam setzt sie, wenn das Spiel über die Bibliothek gestartet wird, und
    sie stimmt auch dann noch, wenn das Spiel längst auf einer anderen Platte
    liegt.
    """
    from . import starten as start_modul

    # argparse.REMAINDER reicht ein trennendes »--« mit durch. Bliebe es
    # stehen, bekäme gamemoderun es als erstes Argument und stolperte
    # darüber. Steam schickt kein »--«, von Hand tippt man es aber.
    if args.befehl and args.befehl[0] == "--":
        args.befehl = args.befehl[1:]

    gefunden = None
    if args.profil:
        from pathlib import Path

        pfad = Path(args.profil)
        if not pfad.exists():
            pfad = profil.profil_verzeichnis() / args.profil
        try:
            gefunden = profil.laden(pfad)
        except profil.ProfilFehler as fehler:
            print(f"Profil unbrauchbar: {fehler}", file=sys.stderr)
            return 1
    else:
        roh = os.environ.get("SteamAppId") or os.environ.get("SteamGameId")
        if roh and roh.isdigit():
            gefunden = profil.finden(steam_app_id=int(roh))

    if gefunden is None:
        # Kein Profil ist kein Fehler: Das Spiel soll trotzdem starten.
        # Alles andere wäre eine Falle - wer SPIELRaum in die Startoptionen
        # einträgt und später das Profil löscht, käme sonst nicht mehr ins
        # Spiel und suchte den Fehler überall, nur nicht hier.
        if not args.befehl:
            print("Weder Profil noch Startbefehl. Nichts zu tun.", file=sys.stderr)
            return 2

        # Gemessen wird trotzdem – seit dem 23.10.2026 auf ausdrücklichen
        # Wunsch. Ein Spiel ohne Profil ist genau das, über das man noch
        # nichts weiß; ohne Zahlen bleibt das so, und ein Profil entsteht
        # nie, weil die Grundlage dafür fehlt.
        #
        # Die Messung ist dabei der einzige Eingriff. GameMode, Umgebung und
        # Spieldateien bleiben unberührt: Dafür braucht es ein Profil, das
        # jemand bewusst angelegt hat.
        roh = os.environ.get("SteamAppId") or os.environ.get("SteamGameId")
        app_id = int(roh) if roh and roh.isdigit() else None
        gefunden = profil.Profil(
            name=f"Spiel {app_id}" if app_id else "Unbekanntes Spiel",
            quelle=profil.profil_verzeichnis() / "(ohne Profil)",
            steam_app_id=app_id,
            gamemode=False,
            nicht_stoeren=False,
            mangohud=True,
        )
        print("Kein Profil für dieses Spiel – es startet unverändert, "
              "wird aber gemessen.", file=sys.stderr)

    return start_modul.starten(gefunden, args.befehl, trocken=args.trocken,
                               minuten=args.minuten)


def _spiel_und_pfade(p):
    """Wo liegt das Spiel zu diesem Profil gerade?"""
    from . import starten as start_modul

    spiel = start_modul.spiel_ermitteln(p)
    return (spiel.ordner if spiel else None,
            spiel.proton_praefix if spiel else None)


def _variante(args) -> int:
    """Eine Variante setzen oder den Ausgangszustand wiederherstellen."""
    from . import varianten

    p = profil.finden(name=args.spiel) or profil.finden(
        steam_app_id=int(args.spiel) if args.spiel.isdigit() else None)
    if p is None:
        print(f"Kein Profil für »{args.spiel}« gefunden.", file=sys.stderr)
        return 1

    ordner, praefix = _spiel_und_pfade(p)
    try:
        if args.zurueck:
            for zeile in varianten.zuruecksetzen(p, ordner, praefix):
                print(zeile)
            return 0

        if not args.name:
            jetzt = varianten.aktuelle(p, ordner, praefix)
            print(f"{p.name} – Varianten:")
            for name, v in p.varianten.items():
                zeichen = "*" if name == jetzt else " "
                print(f"  {zeichen} {name:14} {v.beschreibung}")
            if jetzt is None:
                print("\n  Die Werte passen zu keiner Variante – vermutlich")
                print("  von Hand im Spielmenü eingestellt.")
            return 0

        for zeile in varianten.anwenden(p, args.name, ordner, praefix):
            print(zeile)
        print()
        print("Die Einstellung greift beim nächsten Spielstart – ein laufendes")
        print("Spiel liest seine Einstellungen nicht neu.")
        return 0
    except (varianten.VariantenFehler, FileNotFoundError) as fehler:
        print(f"Geht nicht: {fehler}", file=sys.stderr)
        return 1


def _modloader(args) -> int:
    """Den Mod Loader ansehen, einbauen oder zurücknehmen.

    Ohne weitere Angabe wird geprüft und, falls es etwas Neueres gibt, auch
    schon heruntergeladen – aber **nicht** eingebaut. Herunterladen ändert am
    Spiel nichts; Einbauen lässt den Loader seinen Hook-Zwischenspeicher
    verwerfen und kann das Zusammenspiel mit den Mods verändern. Deshalb ein
    eigener Schritt und keine Nebenwirkung.
    """
    from . import modloader as modloader_modul

    p = profil.finden(name=args.spiel) or profil.finden(
        steam_app_id=int(args.spiel) if args.spiel.isdigit() else None)
    if p is None:
        print(f"Kein Profil für »{args.spiel}« gefunden.", file=sys.stderr)
        return 1
    if not p.modloader:
        print(f"Für {p.name} ist kein Mod Loader im Profil eingetragen.")
        print("\nDazu gehört in die Profildatei:\n")
        print("  [modloader]")
        print(f'  quelle = "{sorted(modloader_modul.QUELLEN)[0]}"')
        return 1

    quelle = modloader_modul.QUELLEN[p.modloader]
    ordner, _ = _spiel_und_pfade(p)
    if ordner is None:
        print(f"{p.name} ist gerade nicht zu finden – liegt es noch auf der "
              "Platte?", file=sys.stderr)
        return 1
    ziel = ordner / quelle.datei
    sicherungen = stellschrauben.sicherungsordner(p.steam_app_id, p.name)

    try:
        if args.zurueck:
            for zeile in modloader_modul.zuruecknehmen(quelle, ziel, sicherungen):
                print(zeile)
            print("\nDer nächste Start dauert länger – der Loader baut seinen")
            print("Zwischenspeicher neu auf.")
            return 0

        stand = modloader_modul.pruefen(quelle, ziel, laden=not args.nur_pruefen)

        print(quelle.name)
        print(f"  installiert:  {stand.installiert or 'nicht gefunden'}")
        print(f"  neueste:      {stand.neueste or 'nicht geprüft'}")
        if stand.grund:
            print(f"  nicht geprüft: {stand.grund}")

        if not stand.vorhanden:
            print(f"\nIn {ordner} liegt keine {quelle.datei}. SPIELRaum baut")
            print("keinen Mod Loader von Null ein – dafür ist der Installer da.")
            return 1
        if not stand.neueste:
            return 0
        if not stand.veraltet:
            print("\nAktuell, nichts zu tun.")
            return 0

        if args.einbauen:
            for zeile in modloader_modul.einbauen(
                    quelle, ziel, stand.neueste, sicherungen):
                print(zeile)
            print("\nDer nächste Start dauert länger: Der Loader verwirft bei")
            print("einem Fassungswechsel seinen Zwischenspeicher und baut ihn")
            print("neu auf. Zurück geht es mit")
            print(f"  spielraum modloader {args.spiel} --zurueck")
            return 0

        if stand.bereit:
            print(f"\nFassung {stand.neueste} liegt bereit. Einbauen mit")
            print(f"  spielraum modloader {args.spiel} --einbauen")
            print("\nDas Spiel sollte dabei geschlossen sein. Die alte Fassung")
            print("wird gesichert, zurück geht es mit --zurueck.")
        return 0
    except modloader_modul.ModLoaderFehler as fehler:
        print(f"Geht nicht: {fehler}", file=sys.stderr)
        return 1


def _messfahrt(args) -> int:
    """Eine Messfahrt beginnen, ansehen, abbrechen oder abschließen.

    Geführt wird hier und in der Oberfläche – nicht in der Umhüllung. Wer
    nach dem ersten Lauf keine Lust mehr hat, soll nicht gegen ein Spiel
    ankämpfen, das sich von selbst wieder öffnet.
    """
    from . import fahrt as fahrt_modul
    from . import varianten

    # Ohne Spielangabe: alle liegenden Akten zeigen.
    if not args.spiel:
        offen = fahrt_modul.alle()
        if not offen:
            print("Keine Messfahrt unterwegs.")
            print()
            print("Eine beginnen:  spielraum messfahrt <spiel> --starten")
            return 0
        for f in offen:
            print(f"{f.spiel} ({f.steam_app_id}) – {f.stand} Läufen erledigt")
        return 0

    p = profil.finden(name=args.spiel) or profil.finden(
        steam_app_id=int(args.spiel) if args.spiel.isdigit() else None)
    if p is None:
        print(f"Kein Profil für »{args.spiel}« gefunden.", file=sys.stderr)
        return 1
    if p.steam_app_id is None:
        print("Eine Messfahrt braucht ein Profil mit Steam-App-ID.", file=sys.stderr)
        return 1

    ordner, praefix = _spiel_und_pfade(p)
    laufende = fahrt_modul.lesen(p.steam_app_id)

    # --- Abbrechen
    if args.abbrechen:
        if laufende is None:
            print("Für dieses Spiel läuft keine Messfahrt.")
            return 0
        for zeile in varianten.zuruecksetzen(p, ordner, praefix):
            print(zeile)
        laufende.abschliessen()
        fahrt_modul.schreiben(laufende)
        print("Messfahrt abgebrochen, Ausgangszustand wiederhergestellt.")
        return 0

    # --- Eine Variante übernehmen und abschließen
    if args.uebernehmen:
        try:
            for zeile in varianten.anwenden(p, args.uebernehmen, ordner, praefix):
                print(zeile)
        except varianten.VariantenFehler as fehler:
            print(f"Geht nicht: {fehler}", file=sys.stderr)
            return 1
        if laufende is not None:
            laufende.abschliessen(args.uebernehmen)
            fahrt_modul.schreiben(laufende)
        print(f"»{args.uebernehmen}« übernommen, Messfahrt abgeschlossen.")
        return 0

    # --- Neu beginnen
    if args.starten:
        # Was im Profil unter »messen.fahrt_varianten« steht, gilt auch
        # hier -- nicht nur für die Fahrt, die von selbst beginnt. »--nur«
        # sticht es für diesen einen Aufruf.
        namen = p.mess_varianten()
        if args.nur:
            gewuenscht = [n.strip() for n in args.nur.split(",") if n.strip()]
            unbekannt = [n for n in gewuenscht if n not in p.varianten]
            if unbekannt:
                print(f"Unbekannte Variante(n): {', '.join(unbekannt)}",
                      file=sys.stderr)
                print(f"Vorhanden: {', '.join(p.varianten)}", file=sys.stderr)
                return 1
            namen = gewuenscht
        if len(namen) < 2:
            print("Dieses Profil hat weniger als zwei Varianten – es gäbe",
                  file=sys.stderr)
            print("nichts zu vergleichen.", file=sys.stderr)
            return 1
        # Der Ausgangszustand gehört in die Akte, nicht nur ins Journal:
        # Bricht jemand nach dem zweiten Lauf ab, kennt das Journal des
        # zweiten Laufs nur den Zustand von Lauf eins.
        import time as zeit_modul
        neu = fahrt_modul.Fahrt(
            spiel=p.name, steam_app_id=p.steam_app_id, varianten=namen,
            angelegt=zeit_modul.time(),
        )
        fahrt_modul.schreiben(neu)
        laufende = neu
        print(f"Messfahrt für {p.name} begonnen.")
        print(f"{len(namen)} Läufe zu je {fahrt_modul.MINDESTDAUER / 60:.0f} Minuten: "
              + ", ".join(namen))
        print()

    if laufende is None:
        print("Für dieses Spiel läuft keine Messfahrt.")
        print()
        print(f"Eine beginnen:  spielraum messfahrt {args.spiel} --starten")
        return 0

    # --- Stand zeigen
    print(f"Messfahrt {laufende.spiel}          {laufende.stand} Läufen erledigt")
    print()
    erledigt = {l.variante: l for l in laufende.laeufe}
    naechste = laufende.naechste
    for name in laufende.varianten:
        l = erledigt.get(name)
        if l and l.zaehlt:
            zeile = (f"  {name:14}  {l.mittel:5.1f} Bilder    "
                     f"1-%-Tief {l.tief_1:4.1f}    ✓")
            if l.cpu_last:
                zeile += f"    CPU {l.cpu_last:.0f} %"
        elif name == naechste:
            zeile = f"  {name:14}  {'—':>5}                        ← als Nächstes"
        else:
            zeile = f"  {name:14}  {'—':>5}"
        print(zeile)
        if l and not l.zaehlt:
            print(f"      verworfen: {l.verworfen}")

    print()
    if naechste:
        print("Starte das Spiel wie immer – SPIELRaum setzt die Variante selbst.")
    else:
        beste = laufende.beste()
        if beste:
            print(f"Alle Läufe erledigt. Am gleichmäßigsten lief »{beste.variante}« "
                  f"({beste.mittel:.1f} Bilder, 1-%-Tief {beste.tief_1:.1f}).")
            # Der Hinweis steht VOR der Empfehlung, nicht danach. Was ein
            # Ergebnis entwertet, liest sonst keiner mehr.
            hinweis = laufende.mitlaeufer_hinweis()
            if hinweis:
                print()
                print(f"Achtung: {hinweis}")
            print()
            print(f"Übernehmen:  spielraum messfahrt {args.spiel} "
                  f"--uebernehmen {beste.variante}")
            print(f"Verwerfen:   spielraum messfahrt {args.spiel} --abbrechen")
    return 0


def _messlauf(args) -> int:
    """Den nächsten Spielstart als Messlauf markieren."""
    from . import starten as start_modul

    p = profil.finden(name=args.spiel) or profil.finden(
        steam_app_id=int(args.spiel) if args.spiel.isdigit() else None)
    if p is None:
        print(f"Kein Profil für »{args.spiel}« gefunden.", file=sys.stderr)
        return 1

    ordner, praefix = _spiel_und_pfade(p)
    from . import varianten

    jetzt = varianten.aktuelle(p, ordner, praefix)
    start_modul.marke_setzen(p, args.minuten)
    print(f"Der nächste Start von {p.name} ist ein Messlauf.")
    print(f"  Variante:  {jetzt or 'eigene Einstellung (zu keiner passend)'}")
    print(f"  Dauer:     {args.minuten:.0f} Minuten, wird im Spiel eingeblendet")
    print()
    print("Die Marke gilt für einen Start und wird dabei verbraucht.")
    return 0


def _oberflaeche() -> int:
    """Die grafische Oberflaeche starten.

    Der Import steht absichtlich hier und nicht oben: Die Kommandozeile
    muss ohne PySide6 vollstaendig funktionieren - auf einem Server, in
    der CI, in einer Textkonsole.
    """
    from . import ui

    ok, meldung = ui.verfuegbar()
    if not ok:
        print(meldung, file=sys.stderr)
        return 1
    from .ui.fenster import main as fenster_main
    return fenster_main()


def _aufraeumen(nur_zeigen: bool) -> int:
    from . import starten as start_modul

    return start_modul.aufraeumen(nur_zeigen=nur_zeigen)


def main(argv: list[str] | None = None) -> int:
    zerleger = argparse.ArgumentParser(
        prog="spielraum",
        description="Spiele starten, das System dafür herrichten, hinterher aufräumen.",
    )
    zerleger.add_argument("--version", action="version", version=f"SPIELRaum {__version__}")
    unterbefehle = zerleger.add_subparsers(dest="aktion")

    unterbefehle.add_parser("umgebung", help="Was findet SPIELRaum auf diesem Rechner vor?")
    unterbefehle.add_parser("profile", help="Welche Spielprofile sind eingerichtet?")
    spiele = unterbefehle.add_parser("spiele", help="Welche Spiele sind installiert?")
    spiele.add_argument(
        "--alle", action="store_true",
        help="auch Proton und die Steam-Laufzeiten aufführen",
    )
    pruefen = unterbefehle.add_parser("pruefen", help="Eine Profildatei auf Fehler prüfen")
    pruefen.add_argument("datei", help="Pfad oder Dateiname im Profilverzeichnis")
    variante = unterbefehle.add_parser(
        "variante", help="Zwischen Optik, Ausgeglichen und Leistung umschalten"
    )
    variante.add_argument("spiel", help="Name oder Steam-App-ID")
    variante.add_argument("name", nargs="?", help="ohne Angabe: auflisten")
    variante.add_argument(
        "--zurueck", action="store_true",
        help="den Zustand vor der ersten Umstellung wiederherstellen",
    )

    messlauf = unterbefehle.add_parser(
        "messlauf", help="Den nächsten Start als Messlauf markieren"
    )
    messlauf.add_argument("spiel", help="Name oder Steam-App-ID")
    messlauf.add_argument("minuten", type=float, nargs="?", default=10.0)

    unterbefehle.add_parser(
        "oberflaeche", help="Die grafische Oberflaeche starten"
    )
    messungen = unterbefehle.add_parser(
        "messungen", help="Was bisher gemessen wurde – und was es gebracht hat"
    )
    messungen.add_argument(
        "spiel", nargs="?", help="auf ein Spiel einschränken (Teil des Namens genügt)"
    )

    messfahrt = unterbefehle.add_parser(
        "messfahrt",
        help="Varianten gegeneinander messen – drei Läufe zu je zehn Minuten",
        description="Ohne weitere Angabe: Stand der laufenden Fahrt zeigen.",
    )
    messfahrt.add_argument("spiel", nargs="?", help="Name oder Steam-App-ID")
    messfahrt.add_argument(
        "--starten", action="store_true",
        help="eine neue Fahrt beginnen (bestehende wird verworfen)",
    )
    messfahrt.add_argument(
        "--abbrechen", action="store_true",
        help="die Fahrt beenden und den Ausgangszustand wiederherstellen",
    )
    messfahrt.add_argument(
        "--nur", metavar="A,B",
        help="nur diese Varianten messen statt aller – jede kostet zehn Minuten",
    )
    messfahrt.add_argument(
        "--uebernehmen", metavar="VARIANTE",
        help="eine Variante dauerhaft setzen und die Fahrt abschließen",
    )

    aufraeumen = unterbefehle.add_parser(
        "aufraeumen", help="Nach einem Absturz Liegengebliebenes zurücksetzen"
    )
    aufraeumen.add_argument(
        "--zeigen", action="store_true",
        help="nur anzeigen, was zurückgesetzt würde",
    )

    modlader = unterbefehle.add_parser(
        "modloader",
        help="Den Mod Loader prüfen, einbauen oder zurücknehmen",
        description="Prüft und lädt von selbst. Eingebaut wird nur auf "
                    "Verlangen: Ein Fassungswechsel lässt den Loader seinen "
                    "Zwischenspeicher verwerfen.",
    )
    modlader.add_argument("spiel", help="Name oder Steam-App-ID")
    modlader.add_argument(
        "--einbauen", action="store_true",
        help="die bereitliegende Fassung in den Spielordner übernehmen",
    )
    modlader.add_argument(
        "--zurueck", action="store_true",
        help="die zuletzt gesicherte Fassung wieder einbauen",
    )
    modlader.add_argument(
        "--nur-pruefen", dest="nur_pruefen", action="store_true",
        help="nur die Fassungen vergleichen, nichts herunterladen",
    )

    start = unterbefehle.add_parser(
        "starten",
        help="Ein Spiel mit seinem Profil starten",
        description="In den Steam-Startoptionen eines Spiels: "
                    "spielraum starten %%command%%",
    )
    start.add_argument("--profil", help="Profil erzwingen statt über die Steam-App-ID")
    start.add_argument(
        "--minuten", type=float, metavar="N",
        help="Restzeit für N Minuten im Spiel einblenden (für Messläufe)",
    )
    start.add_argument(
        "--trocken", action="store_true",
        help="nur zeigen, was geschähe – nichts ändern, nichts starten",
    )
    start.add_argument(
        "befehl", nargs=argparse.REMAINDER,
        help="der Startbefehl des Spiels (bei Steam: %%command%%)",
    )

    args = zerleger.parse_args(argv)

    if args.aktion == "messfahrt":
        return _messfahrt(args)
    if args.aktion == "umgebung":
        return _umgebung_zeigen()
    if args.aktion == "profile":
        return _profile_zeigen()
    if args.aktion == "spiele":
        return _spiele_zeigen(alle=args.alle)
    if args.aktion == "pruefen":
        return _pruefen(args.datei)
    if args.aktion == "variante":
        return _variante(args)
    if args.aktion == "modloader":
        return _modloader(args)
    if args.aktion == "messlauf":
        return _messlauf(args)
    if args.aktion == "oberflaeche":
        return _oberflaeche()
    if args.aktion == "messungen":
        return _messungen_zeigen(args.spiel)
    if args.aktion == "aufraeumen":
        return _aufraeumen(nur_zeigen=args.zeigen)
    if args.aktion == "starten":
        return _starten(args)

    zerleger.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
