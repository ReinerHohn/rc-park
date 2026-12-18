#!/usr/bin/env python3
"""test_wahl_messzone.py - fester Test (16.12.2026, Planschritt P-N), < 5 s, nur CPU.
Befund: Zonen-Stellen der Wahl-Datei (abweichung_wahl_v3, stelle_art zone: z. B. zone:uhr_f00_z298-349 fehlt+form, zone:fenster_f00_u22_z235-254 lage)
hatten in der Kette keinen Abnehmer (gelesen nur von orientierung_messen/finder_fehlalarme).
  1 abweichung_wahl.zonen_pruefauftraege: je Zonen-Element EIN Auftrag, Klassen -> Pruefungen (Daten), Bauteil-ids aus zone_befunde vereinigt, Klickfotos als
    Beleg; 'ok' (Finder-Befund) ergibt KEINEN Auftrag; Fleck-Stellen bleiben aussen vor.
  2 endmodell_tor.wahl_anhaengen: Auftrag haengt an der gleichnamigen Messzone; Zone BELEGT + Nutzer-Fehler = WIDERSPRUCH; Auftrag ohne Zone = ohne_zone;
    Urteile bleiben unveraendert (keine neue Annahme).
  3 echte Wahl-Datei modelle/schwabentor-1122/wahlen/abweichung_wahl.json (falls vorhanden): uhr_f00 (fehlt+form, Befund 30) und fenster_f00_u22 (lage, Befund 35).
Rote Probe: vor dem Fix fehlen beide Funktionen (AttributeError -> FEHLER).
"""
import os, sys, json
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import abweichung_wahl as AW, endmodell_tor as ET

F = 0


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text); F += not ok


def w(el, klasse, befunde, foto=None, art="zone"):
    return dict(fleck=f"zone:{el}" if art == "zone" else 7, klasse=klasse, stelle_art=art, element=el if art == "zone" else None, zone_befunde=befunde, seite="Nord",
                kasten=[[0, 0, 0], [1, 1, 1]], foto=foto, pixel=[10, 20] if foto else None)


def main():
    D = dict(format=AW.FORMAT, wahlen=[w("uhr_f00_z298-349", "fehlt", [30], "fa"), w("uhr_f00_z298-349", "form", [30, 31], "fb"), w("fenster_f00_u22_z235-254", "lage", [35], "fc"),
                                       w("ortsteine_f01_z266-356", "ok", [14]), w("x", "fehlt", [1], "fd", art="fleck")])
    print("1 zonen_pruefauftraege")
    try: A = AW.zonen_pruefauftraege(D)
    except AttributeError as x: pruef(False, f"fehlt: {x}"); A = []
    Z = {a["zone"]: a for a in A}
    pruef(set(Z) == {"uhr_f00_z298-349", "fenster_f00_u22_z235-254"}, f"Auftraege nur fuer Modellbefunde an Zonen: {sorted(Z)}")
    u = Z.get("uhr_f00_z298-349") or {}
    pruef(u.get("klassen") == ["fehlt", "form"] and [p["art"] for p in u.get("pruefungen", [])] == ["zone_fehlt", "zone_form"], f"Uhr: Klassen {u.get('klassen')} -> {[p['art'] for p in u.get('pruefungen', [])]}")
    pruef(u.get("bauteil_ids") == [30, 31] and len(u.get("belege", [])) == 2, f"Uhr: Bauteil-ids {u.get('bauteil_ids')}, Belege {len(u.get('belege', []))}")
    pruef("nie Gestalt" in str(u.get("quelle")), "Quelle sagt: nur Ort + Pruefauftrag, nie Gestalt")
    print("2 wahl_anhaengen")
    p = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"test_wahl_messzone_{os.getpid()}.json"); json.dump(dict(zonen_pruefauftraege=A), open(p, "w"))
    zon = {"fenster_f00_u22_z235-254": dict(urteil="BELEGT", f1=0.8), "uhr_f00_z298-349_anders": dict(urteil="NICHT BELEGT")}
    try: R = ET.wahl_anhaengen(zon, p)
    except AttributeError as x: pruef(False, f"fehlt: {x}"); R = dict(angehaengt=[], widerspruch=[], ohne_zone=[])
    finally: os.remove(p)
    pruef(R["angehaengt"] == ["fenster_f00_u22_z235-254"] and "wahl" in zon["fenster_f00_u22_z235-254"], f"angehaengt {R['angehaengt']}")
    pruef(R["widerspruch"] == ["fenster_f00_u22_z235-254"], f"BELEGT + Nutzer 'lage' = Widerspruch: {R['widerspruch']}")
    pruef(R["ohne_zone"] == ["uhr_f00_z298-349"], f"Auftrag ohne Zone laut: {R['ohne_zone']}")
    pruef(zon["fenster_f00_u22_z235-254"]["urteil"] == "BELEGT", "Urteil unveraendert")
    print("3 echte Wahl-Datei")
    q = os.path.join(os.path.dirname(H_), "modelle", "schwabentor-1122", "wahlen", "abweichung_wahl.json")
    if os.path.exists(q):
        Z = {a["zone"]: a for a in AW.zonen_pruefauftraege(json.load(open(q)))}
        pruef("uhr_f00_z298-349" in Z and set(Z["uhr_f00_z298-349"]["klassen"]) >= {"fehlt", "form"} and 30 in Z["uhr_f00_z298-349"]["bauteil_ids"], f"uhr_f00: {Z.get('uhr_f00_z298-349', {}).get('klassen')}")
        pruef("fenster_f00_u22_z235-254" in Z and Z["fenster_f00_u22_z235-254"]["klassen"] == ["lage"], f"fenster_f00_u22: {Z.get('fenster_f00_u22_z235-254', {}).get('klassen')}")
        pruef("ortsteine_f01_z266-356" not in Z, "ortsteine_f01 (ok) ohne Auftrag")
    else: print("  (uebersprungen: Wahl-Datei fehlt)")
    print(f"{'ROT' if F else 'GRUEN'}: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
