#!/usr/bin/env python3
"""eingabe_verlust_tor.py - Tor 'stille-eingabe-verlust': liest NUR <audit>/eingabe_zaehlung.json (geschrieben von tools/eingabe_zaehlung.lade an den
Ladestellen fuer Kameras/Fotos/Masken/Vorfilter) und meldet jede Stelle, die mehr als ihre Schwelle ihrer Eingaben verloren hat (08.12.2026, TOR78 Kranz).
Verwandt: tools/eingabe_zaehlung.py (schreibt die Zaehlung), tools/verlustbilanz.py (Verlust je Stufe rein/raus), tools/methoden_messpruefer.py (Klasse eingabe_verlust); Vorlaeufer: keiner.

Aufruf: python3 -I tools/eingabe_verlust_tor.py <objekt.json | audit-ordner | eingabe_zaehlung.json> [--seit "JJJJ-MM-TT HH:MM:SS"] [--json AUS]
  --seit: nur Eintraege dieses Laufs (aeltere stammen aus einem kopierten Stand und werden als 'alt' gezaehlt, nicht gewertet).
rc 0 = keine Stelle rot, 1 = mind. eine Stelle rot (Zeilen 'EINGABEVERLUST ROT ...'), 2 = kein Urteil (keine Zaehl-JSON / keine Eintraege seit --seit).
Test: tools/test_eingabe_zaehlung.py."""
import os, sys, json, argparse


def datei(arg):
    if arg.endswith(".json") and os.path.basename(arg) != "objekt.json": return arg
    if os.path.basename(arg) == "objekt.json": return os.path.join(os.path.dirname(os.path.abspath(arg)), "audit", "eingabe_zaehlung.json")
    return os.path.join(arg, "eingabe_zaehlung.json")


def pruefen(p, seit=None):
    """-> (rc, zeilen, zusammenfassung dict)."""
    try: d = json.load(open(p))
    except (OSError, ValueError) as e: return 2, [f"TOR stille-eingabe-verlust: KEIN URTEIL - {p} nicht lesbar ({type(e).__name__})"], {}
    st = list((d.get("stellen") or {}).values()); alt = [e for e in st if seit and str(e.get("zeit", "")) < seit]; st = [e for e in st if e not in alt]
    if not st: return 2, [f"TOR stille-eingabe-verlust: KEIN URTEIL - keine Eintraege{' seit ' + seit if seit else ''} ({len(alt)} alte) in {p}"], {}
    rot = sorted((e for e in st if e.get("rot")), key=lambda e: -float(e.get("anteil") or 0))
    gelb = [e for e in st if not e.get("rot") and e.get("verlust")]
    z = []
    for e in rot:
        wie = (f"keine {e.get('was', '')} gefunden (erwartet 0 - Eingabe fehlt ganz)" if not e.get("erwartet") else
               f"{e['verlust']} von {e['erwartet']} {e.get('was', '')} fehlen ({100 * float(e['anteil']):.1f} % > {100 * float(e['schwelle']):.0f} %)")
        z.append(f"EINGABEVERLUST ROT {e['name']} ({e.get('art', 'verlust')}): {wie} {e.get('grund', '')}; z. B. {', '.join(e.get('beispiele') or [])[:160]}")
    for e in gelb:
        z.append(f"  gelb {e['name']}: {e['verlust']} von {e['erwartet']} {e.get('was', '')} fehlen ({100 * float(e['anteil']):.1f} %) {e.get('grund', '')}")
    zus = dict(stellen=len(st), rot=len(rot), gelb=len(gelb), alt=len(alt), rot_namen=[e["name"] for e in rot])
    z.insert(0, f"TOR stille-eingabe-verlust: {len(st)} Ladestellen gezaehlt, {len(rot)} ROT, {len(gelb)} mit kleinem Verlust" + (f", {len(alt)} alte ignoriert" if alt else ""))
    return (1 if rot else 0), z, zus


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("quelle"); ap.add_argument("--seit"); ap.add_argument("--json")
    a = ap.parse_args()
    rc, z, zus = pruefen(datei(a.quelle), a.seit)
    print("\n".join(z))
    if a.json: json.dump(dict(rc=rc, rot=rc == 1, **zus, zeilen=z), open(a.json, "w"), indent=1, ensure_ascii=False)
    return rc


if __name__ == "__main__":
    sys.exit(main())
