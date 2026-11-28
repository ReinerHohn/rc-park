#!/usr/bin/env python3
"""foto_nutzung_bilanz.py <objekt.json> --ausrichtung A.json --kanten KANTEN_DIR [--aus audit/foto_nutzung.json] [--streng]

NUTZUNGSBILANZ registrierter Zusatzfotos (28.11.2026, schwabentor-1122): 327 + 72 Handyfotos waren registriert (Erfolgszahl "eingeordnet 48 %"), gingen aber
nur in die dichte Wolke - die Kantenstufe (Form aus Fotokanten) las nur die 903 Kameras der Ausrichtung. Niemand merkte es, weil jede Stufe fuer sich "gruen"
war und keine Stelle zaehlte, wie viele der registrierten Fotos eine Form-Stufe WIRKLICH bekam. Diese Pruefung zaehlt je Zusatzordner (objekt.json 'zusatzfotos'):
  registriert   Bilder mit status 'registriert' in <ordner>/registrierung.json
  verfuegbar    davon als Kamera in der Ausrichtung, die der Kantenstufe uebergeben wurde (--ausrichtung)
  gewaehlt      davon in <KANTEN_DIR>/kam_wahl.json (die Kantenstufe waehlt nur max_fotos aus; Rang nach Sichtanteil / Wurzel Abstand)
rc 3 (FEHLER) = ein Zusatzordner hat registrierte Fotos, aber 0 davon liegen der Kantenstufe vor (der Fehler vom 28.11.); mit --streng auch bei verfuegbar > 0 und
gewaehlt == 0 (Auswahl bevorzugt andere). Sonst rc 0; "gewaehlt == 0" und "verfuegbar < 90 % von registriert" stehen als WARNUNG im Bericht (kein stilles Weiter).
Ohne 'zusatzfotos' im Objekt: rc 0 (nichts zu pruefen). Reine JSON-Auswertung (kein pycolmap, < 1 s).
Verwandt: tools/ausrichtung_zusatz.py (haengt die Zusatzkameras an die Ausrichtung), tools/kameras_zusatz.py (K-Dateien fuer Foto-Tor/Wandbild/F1),
tools/kantenstufe.py (waehlen = Kameraauswahl, kam_wahl.json), tools/abdeckung_meldung.py (Zonen-Abdeckung der Zusatzfotos, zaehlt nicht die Nutzung).
Vorlaeufer: keiner - die Abdeckungsmeldung sah Zonen, nicht ob eine Formstufe die Fotos bekam."""
import os, sys, json, argparse


def stamm(n):
    return os.path.splitext(os.path.basename(str(n)))[0]


def kamerastaemme(A):
    k = A.get("kameras") or {}
    return {stamm(n) for n in (k if isinstance(k, dict) else [x.get("name", "") for x in k])}


def ordner_liste(obj):
    z = obj.get("zusatzfotos") or []
    return [z] if isinstance(z, str) else list(z)


def bilanz(obj, A, KD, streng=False):
    """-> (dict(ordner=[...], warnungen=[...], fehler=[...]), rc)."""
    kam = kamerastaemme(A); wahl = set()
    pw = os.path.join(KD, "kam_wahl.json")
    if os.path.exists(pw):
        try: wahl = {stamm(n) for n in json.load(open(pw))}
        except (OSError, ValueError): pass
    out = dict(ordner=[], warnungen=[], fehler=[]); rc = 0
    for o in ordner_liste(obj):
        pr = next((p for p in (os.path.join(o, "registrierung.json"), os.path.join(o, "lg", "registrierung.json")) if os.path.isfile(p)), None)
        if not pr: out["fehler"].append(f"{o}: keine registrierung.json"); rc = 3; continue
        reg = {stamm(n) for n, v in json.load(open(pr)).get("bilder", {}).items() if v.get("status") == "registriert"}
        verf = reg & kam; gew = reg & wahl
        e = dict(ordner=o, registriert=len(reg), verfuegbar=len(verf), gewaehlt=len(gew), kantenstufe_kameras=len(kam), gewaehlt_gesamt=len(wahl))
        out["ordner"].append(e)
        if reg and not verf:
            out["fehler"].append(f"{o}: {len(reg)} registrierte Fotos, aber 0 liegen der Kantenstufe vor (Ausrichtung ohne Zusatzkameras) - sie wirken nur in der dichten Wolke"); rc = 3
        else:
            if reg and len(verf) < 0.9 * len(reg): out["warnungen"].append(f"{o}: nur {len(verf)} von {len(reg)} registrierten Fotos liegen der Kantenstufe vor (Rest verworfen: Rahmen-Tor/Plausibilitaet/kein Bild)")
            if verf and not gew:
                (out["fehler"] if streng else out["warnungen"]).append(f"{o}: {len(verf)} Fotos verfuegbar, aber KEINS unter den {len(wahl)} gewaehlten (Auswahl nach Sichtanteil/Abstand bevorzugt andere)")
                if streng: rc = 3
    return out, rc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("objekt"); ap.add_argument("--ausrichtung", required=True); ap.add_argument("--kanten", required=True)
    ap.add_argument("--aus", default=""); ap.add_argument("--streng", action="store_true")
    a = ap.parse_args(argv)
    obj = json.load(open(a.objekt)); A = json.load(open(a.ausrichtung))
    if not ordner_liste(obj): print("foto_nutzung: kein 'zusatzfotos' im Objekt - nichts zu pruefen"); return 0
    b, rc = bilanz(obj, A, a.kanten, a.streng)
    for e in b["ordner"]: print(f"  {e['ordner']}: registriert {e['registriert']}, der Kantenstufe uebergeben {e['verfuegbar']}, gewaehlt {e['gewaehlt']} (von {e['gewaehlt_gesamt']})")
    for w in b["warnungen"]: print("  WARNUNG", w)
    for f in b["fehler"]: print("  FEHLER", f)
    if a.aus:
        os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True); json.dump(b, open(a.aus, "w"), indent=1, ensure_ascii=False)
    print("foto_nutzung:", "OK" if rc == 0 else "FEHLER (Zusatzfotos erreichen die Formstufen nicht)")
    return rc


if __name__ == "__main__":
    sys.exit(main())
