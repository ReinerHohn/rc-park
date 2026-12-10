#!/usr/bin/env python3
"""umgang_eckbeleg.py - Kettenstufe bauplan_umgang_eckbeleg (10.12.2026, TOR132 Fortsetzung): FOTOBELEG JE UMGANG-ECKE fuer den Eckpfeiler.

WARUM: bauteile.umgang baut an einer Ecke den Eckpfeiler (Frontschicht, Gang dahinter offen) nur, wenn eck_beleg[i] >= MIN_FOTOS Fotos die Schliessung zeigen
(Guard eckfeld_geschlossen, TOR132 Nachbesserung 09.12.). Niemand erzeugte eck_beleg -> alle Ecken offen; Kurzkette kurz_20261210_004631: neue rote Regionen
an zwei Umgang-Ecken (58 m / 49 m, main 0 m), Fotos zeigen vorne Eckquader bis unter die Traufe.
LOESUNG (Messung, keine Gestalt-Quelle): je Ecke das Eckpfeiler-Prisma (bauteile.umgang_eckpfeiler, genau der Raum, den umgang(eck_beleg=) fuellt) und zur
Auskunft das Eckfeld-Prisma (umgang_eckfelder) im VORLAUF-STL mit dem Erfindungs-Tor (tools/erfindung_tor.py, art 'auto': gefuellt -> Gegenvariante nimmt
weg, offen -> Gegenvariante fuellt) gepaart je Foto mit dem Finder-Lineal abstimmen. Stimmen fuer GESCHLOSSEN = 'fuer' (gebaut voll) bzw. 'gegen' (gebaut leer).
eck_beleg[i] = Zahl dieser Fotos, wenn >= MIN_FOTOS und Anteil >= QUOTE (Regeln des Tors), sonst 0 (offen). Ohne Vorlauf-STL/Kameras: kein Urteil, alle offen.
Geometrie (Ecken/Tiefen/Hoehen) aus bauteile.umgang_plan = derselbe Weg wie der Generator. Ergebnis in EIGENER Datei audit/umgang_eckbeleg.json (nicht
umgang_auto.json anreichern: TOR103 verlorene Anreicherung); bauteile.eck_beleg_lesen nutzt sie nur, wenn ihre Ecken zum Bauplan passen (<= 5 cm).
Aufruf: tools/py seg tools/umgang_eckbeleg.py modelle/<obj>/objekt.json [--stl X.stl] [--aus audit/umgang_eckbeleg.json] [--mess DIR] [--max_kam 16] [--wolke aus]
rc 0 = gemessen (Datei geschrieben, auch wenn alle Ecken offen), 3 = kein Urteil (kein Umgang/STL/Kameras; Datei mit grund, alle offen).
Verwandt: tools/erfindung_tor.py (Abstimmung, hier wiederverwendet), tools/umgang_aus_fotos.py (Umgang-Zone), tools/traufband_kanten.py (Tiefen), bauteile.umgang_plan.
Test: tools/test_umgang_eckbeleg.py."""
import os, sys, json, time, argparse
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import erfindung_tor as ET


def ecke_auswerten(e):
    """Tor-Eintrag (erfindung_tor.json, art voll|leer nach 'auto') -> dict(zu, offen, n_gesehen, beleg): Stimmen fuer GESCHLOSSEN/OFFEN je Foto
    (|fuer - gegen| > STIMME_M), beleg = zu wenn >= MIN_FOTOS und Anteil >= QUOTE, sonst 0."""
    F = e.get("fotos") or []
    fu = sum(1 for f in F if f["fuer_m"] - f["gegen_m"] > ET.STIMME_M); ge = sum(1 for f in F if f["gegen_m"] - f["fuer_m"] > ET.STIMME_M)
    zu, of = (fu, ge) if e.get("art") == "voll" else (ge, fu)
    st = zu + of; ok = zu >= ET.MIN_FOTOS and st and zu / st >= ET.QUOTE
    return dict(zu=zu, offen=of, n_gesehen=len(F), beleg=int(zu) if ok else 0, art_im_stl=e.get("art"), bild=e.get("bild"))


def schreiben(aus, D):
    os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True); json.dump(D, open(aus, "w"), indent=1, ensure_ascii=False)


def main(argv=None):
    import bauteile as BT
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--stl"); ap.add_argument("--aus"); ap.add_argument("--mess")
    ap.add_argument("--max_kam", type=int, default=ET.MAX_KAM); ap.add_argument("--wolke", default=None)
    a = ap.parse_args(argv); t0 = time.time()
    objp = os.path.abspath(a.objekt); Z = os.path.dirname(objp); obj = json.load(open(objp))
    datei = os.path.join(Z, "audit", "umgang_auto.json"); aus = a.aus or os.path.join(Z, "audit", BT.ECKBELEG_DATEI)
    rep = os.path.dirname(os.path.dirname(Z)); stl = a.stl or os.path.join(rep, obj.get("stl") or f"modelle/stl/{os.path.basename(Z)}_1-87.stl")
    mess = a.mess or os.path.join(Z, "audit", "umgang_eckbeleg")
    D = dict(werkzeug="tools/umgang_eckbeleg.py", stl=os.path.abspath(stl), umgang=datei, ecken=None, eck_beleg=None, je_ecke=[],
             regel=f"Eckpfeiler nur bei >= {ET.MIN_FOTOS} Fotos fuer GESCHLOSSEN und Anteil >= {ET.QUOTE:.0%} (erfindung_tor, Finder-Lineal), sonst offen")
    P = BT.umgang_plan(datei)
    if not P["ok"]:
        D["grund"] = "kein Umgang im Bauplan (" + "; ".join(str(b.get("hinweis") or b.get("element")) for b in P["belege"])[:200] + ")"
        schreiben(aus, D); print(f"UMGANG-ECKBELEG KEIN URTEIL: {D['grund']}"); return 3
    D["ecken"] = [[round(float(x), 3) for x in e[:2]] for e in P["ecken"]]; n = len(P["ecken"])
    if not os.path.isfile(stl):
        D["grund"] = f"Vorlauf-STL {stl} fehlt (erster Lauf) - alle Ecken offen"; schreiben(aus, D); print(f"UMGANG-ECKBELEG KEIN URTEIL: {D['grund']}"); return 3
    orte = BT.umgang_eck_messorte(P); reg = []
    for o in orte:
        for typ in ("pfeiler", "eckfeld"):
            reg.append(dict(element=f"Umgang Ecke {o['i']} {typ} (Messung eck_beleg)", zweig=f"Schliessung Ecke {o['i']} belegt?", kaesten=[o[typ]], art="auto",
                            kennung=f"ecke{o['i']}_{typ}", schritt="umgang_eckbeleg"))
    os.makedirs(mess, exist_ok=True); rp = os.path.join(mess, "eck_register.json")
    json.dump(dict(schritte=dict(umgang_eckbeleg=reg)), open(rp, "w"), indent=1, ensure_ascii=False)
    rc = ET.pruefen(argparse.Namespace(objekt=objp, stl=stl, register=rp, elemente=None, aus=mess, max_kam=a.max_kam, nur=None, wolke=a.wolke))
    T = json.load(open(os.path.join(mess, "erfindung_tor.json"))) if os.path.exists(os.path.join(mess, "erfindung_tor.json")) else {}
    E = {e.get("kennung"): e for e in T.get("eintraege") or []}
    if rc == 2 or not E:
        D["grund"] = f"Erfindungs-Tor ohne Urteil (rc {rc}: keine Kameras/STL) - alle Ecken offen"; schreiben(aus, D); print(f"UMGANG-ECKBELEG KEIN URTEIL: {D['grund']}"); return 3
    eb = [0] * n
    for o in orte:
        i = o["i"]; pf = ecke_auswerten(E[f"ecke{i}_pfeiler"]) if f"ecke{i}_pfeiler" in E else None
        ef = ecke_auswerten(E[f"ecke{i}_eckfeld"]) if f"ecke{i}_eckfeld" in E else None
        eb[i] = pf["beleg"] if pf else 0
        D["je_ecke"].append(dict(ecke=i, pfeiler=pf, eckfeld_auskunft=ef))
        print(f"UMGANG-ECKBELEG Ecke {i}: {'PFEILER BELEGT' if eb[i] else 'offen'} - Pfeiler {pf['zu'] if pf else '-'} Fotos geschlossen / {pf['offen'] if pf else '-'} offen "
              f"von {pf['n_gesehen'] if pf else 0} (im STL {pf['art_im_stl'] if pf else '-'}); Eckfeld-Auskunft {ef['zu'] if ef else '-'}/{ef['offen'] if ef else '-'}"
              + (f" -> {pf['bild']}" if pf and pf.get("bild") else ""), flush=True)
    D.update(eck_beleg=eb, laufzeit_s=round(time.time() - t0, 1), tor=os.path.join(mess, "erfindung_tor.json"))
    schreiben(aus, D)
    print(f"ERGEBNIS umgang_eckbeleg: eck_beleg {eb} (Pfeiler bei >= {ET.MIN_FOTOS}) -> {aus}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
