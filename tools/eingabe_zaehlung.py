#!/usr/bin/env python3
"""eingabe_zaehlung.py - STILLER EINGABEVERLUST laut machen (08.12.2026, Klasse aus TOR78 Kranz: kameras_laden verlor im Worktree still 893 von 1319
Kameras; rund_aus_umriss warf per top-120 nach Pixelradius 506 von 626 Kandidaten weg und sah nur steile Blicke).
Verwandt: tools/eingabe_verlust_tor.py (Tor, liest audit/eingabe_zaehlung.json), tools/verlustbilanz.py (Verlust je Stufe), tools/kurzkette.py (Einbau als WARNUNG); Vorlaeufer: keiner.

Jede Ladestelle (Kameras, Fotos, Masken, Himmel, Elemente) ruft nach dem Laden
    import eingabe_zaehlung as EZ
    EZ.lade(erwartet, gefunden, "werkzeug.funktion", schwelle=0.05, audit=<objektordner>/audit, was="Kameras", grund="ohne Bild")
erwartet/gefunden = Anzahl oder Sammlung (Namen; dann stehen fehlende Namen als Beispiel im Bericht). Verlust > 0 -> WARNUNG auf stderr;
Verlust-Anteil > schwelle (oder erwartet == 0 bei leer_rot) -> ROT. Jeder Aufruf (auch ohne Verlust) wird in <audit>/eingabe_zaehlung.json
eingetragen (Schluessel = name, letzter Aufruf gilt, Dateisperre gegen parallele Stufen); das Tor tools/eingabe_verlust_tor.py liest nur diese JSON.
Wirft nie (Zaehlen darf keinen Lauf abbrechen); Ausgaben der Werkzeuge bleiben bitgleich.
Umgebung: RCPARK_EINGABE_ZAEHLUNG=<pfad.json> ersetzt <audit>/eingabe_zaehlung.json (Tests, Kette).
RCPARK_EINGABE_ZAEHLUNG_NEBEN=<pfad.json> (16.12.2026, tools/vorziehen.py): vorgezogene Stufe zaehlt in diese eigene JSON, jeder Eintrag merkt sein
eigentliches Ziel ('ziel'); neben_einspielen() traegt sie an der alten Stelle dort ein (sonst verwarf das Vorziehen die Stufe, weil der Hauptfaden dieselbe
<audit>/eingabe_zaehlung.json(.sperre) schrieb).
Schwellen: 0,05 Standard (B: abgeleitet - TOR78-Verlust 68 % und Masken 47 % liegen weit darueber, ausgelagerte Altfotos 2,4 % darunter = nur WARNUNG).
Test: tools/test_eingabe_zaehlung.py."""
import os, sys, json, time

DATEI = "eingabe_zaehlung.json"


def _menge(x):
    if isinstance(x, int): return x, None
    try: s = list(x)
    except TypeError: return int(x), None
    return len(s), s


def lade(erwartet, gefunden, name, schwelle=0.05, audit=None, was="Eingaben", grund="", leer_rot=True, art="verlust"):
    """-> dict(name, erwartet, gefunden, verlust, anteil, rot, ...). art 'verlust' (Datei/Pfad fehlt) oder 'vorfilter' (top-N/Schwelle)."""
    try:
        ne, le = _menge(erwartet); ng, lg = _menge(gefunden)
        verlust = max(ne - ng, 0); anteil = verlust / ne if ne else (1.0 if leer_rot else 0.0)
        bsp = []
        if le is not None and lg is not None:
            g = set(map(str, lg)); bsp = [str(n) for n in le if str(n) not in g][:5]
        rot = bool(anteil > schwelle) or (ne == 0 and leer_rot)
        e = dict(name=name, art=art, was=was, erwartet=ne, gefunden=ng, verlust=verlust, anteil=round(anteil, 4), schwelle=schwelle, rot=rot,
                 grund=grund, beispiele=bsp, zeit=time.strftime("%Y-%m-%d %H:%M:%S"), pid=os.getpid(), argv=" ".join(sys.argv[:3])[:200])
        if verlust or ne == 0 and leer_rot:
            txt = (f"keine {was} (erwartet 0)" if ne == 0 else f"{verlust} von {ne} {was} fehlen ({100 * anteil:.1f} %)")
            print(f"WARNUNG EINGABEVERLUST {name}: {txt}{' - ' + grund if grund else ''}{'; z. B. ' + ', '.join(bsp[:3]) if bsp else ''}"
                  f"{f' - ROT (> {100 * schwelle:.0f} %)' if rot else ''}", file=sys.stderr, flush=True)
        _schreiben(e, audit)
        return e
    except Exception as ex:                                              # Zaehlen bricht nie den Lauf ab - aber laut
        print(f"WARNUNG eingabe_zaehlung.lade({name}) gescheitert: {ex!r}", file=sys.stderr, flush=True)
        return dict(name=name, rot=False, fehler=repr(ex))


def pfad(audit=None):
    return os.environ.get("RCPARK_EINGABE_ZAEHLUNG") or (os.path.join(audit, DATEI) if audit else None)


def _schreiben(e, audit):
    p = pfad(audit)
    if not p: return
    if os.environ.get("RCPARK_EINGABE_ZAEHLUNG_NEBEN"):                    # vorgezogene Stufe: eigene Datei, Ziel merken (neben_einspielen)
        e = dict(e, ziel=os.path.abspath(p)); p = os.environ["RCPARK_EINGABE_ZAEHLUNG_NEBEN"]
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    import fcntl
    with open(p + ".sperre", "w") as sp:
        fcntl.flock(sp, fcntl.LOCK_EX)
        try: d = json.load(open(p))
        except (OSError, ValueError): d = {}
        d.setdefault("stellen", {})[e["name"]] = e
        tmp = p + f".{os.getpid()}.tmp"; json.dump(d, open(tmp, "w"), indent=1, ensure_ascii=False); os.replace(tmp, p)


def einspielen(quelle, ziel, jetzt=False):
    """10.12.2026 Plan B1 (tools/kurzkette.stufe_laufen): Stellen einer stufeneigenen Zaehl-JSON (Stufe lief mit RCPARK_EINGABE_ZAEHLUNG=<aus>/...) in die
    Ziel-JSON uebernehmen (gleiche Sperre wie _schreiben). jetzt=True (Ergebnis aus einem Vorlauf uebernommen): zeit = jetzt + 'uebernommen', damit das Tor
    (--seit Laufstart) die Zaehlung als Teil DIESES Laufs wertet. -> Anzahl Stellen (0 = Quelle fehlt/leer)."""
    try: st = (json.load(open(quelle)).get("stellen") or {})
    except (OSError, ValueError): return 0
    if not st or not ziel: return 0
    z = time.strftime("%Y-%m-%d %H:%M:%S")
    os.makedirs(os.path.dirname(os.path.abspath(ziel)), exist_ok=True)
    import fcntl
    with open(ziel + ".sperre", "w") as sp:
        fcntl.flock(sp, fcntl.LOCK_EX)
        try: d = json.load(open(ziel))
        except (OSError, ValueError): d = {}
        for n, e in st.items():
            if jetzt: e = dict(e, zeit=z, uebernommen=True)
            d.setdefault("stellen", {})[n] = e
        tmp = ziel + f".{os.getpid()}.tmp"; json.dump(d, open(tmp, "w"), indent=1, ensure_ascii=False); os.replace(tmp, ziel)
    return len(st)


def neben_einspielen(quelle):
    """Eigene Zaehl-JSON einer vorgezogenen Stufe (RCPARK_EINGABE_ZAEHLUNG_NEBEN) je Eintrag in sein Ziel eintragen ('ziel' entfernt, zeit wie gezaehlt).
    -> Anzahl Stellen. Wirft nie (laut)."""
    try:
        st = json.load(open(quelle)).get("stellen") or {}
        je = {}
        for n, e in st.items():
            z = e.get("ziel")
            if z: je.setdefault(z, {})[n] = {k: v for k, v in e.items() if k != "ziel"}
        tmp = quelle + ".je_ziel.json"; k = 0
        for z, d in je.items():
            json.dump(dict(stellen=d), open(tmp, "w")); k += einspielen(tmp, z)
        if os.path.exists(tmp): os.remove(tmp)
        return k
    except Exception as ex:
        print(f"WARNUNG eingabe_zaehlung.neben_einspielen({quelle}) gescheitert: {ex!r}", file=sys.stderr, flush=True); return 0


if __name__ == "__main__":
    print(__doc__)
