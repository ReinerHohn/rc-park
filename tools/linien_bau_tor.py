#!/usr/bin/env python3
"""linien_bau_tor.py - BAU-TOR fuer Linien-Bauteile (Gesims, Band, Verdachung, Balkenkopf-Reihe) nach dem ersten Bau (17.12.2026, Planschritt P2-P Teil 2, MM94).
Synonyme: Bau-Tor Phantom, Phantom-Leiste, Phantom-Verdachung, gemalte Linie, Drachenbild, Buckelquader-Band, Gesims zu hoch, Teil nicht bauen, Fotoauftrag.

ANLASS: tools/teil_beleg.py (MM93) meldete in kurz_20261217_102929 Verdachung f01 z 9,7 (KET103-Phantom am Drachenbild, am 06.12. widerlegt, wieder da) und
Band f03 z 6,15 (Buckelquader-Lagen) als Teile ohne eigene Fotokante - sie wurden trotzdem gebaut: der Pruefer war reine Ausgabe, kein Tor. Gesims f01 z 26,85-28,06
(1,2 m) traegt oben ~0,8 m keine Fotokante (Nutzer: 'Gemaeuer-Gesims nicht V3-Niveau', V3: Kasten ~0,5 m).
REGEL (Muster tools/bau_tor.py, OBERSTE REGEL Gestalt nur aus Fotokanten): ein Linien-Teil bleibt nur gebaut, wenn seine Fotokanten es GEPAART tragen -
je Foto Teilkante gegen Zufall derselben Linie und Vorderkante gegen Wandebene/Zufall (Ausladungs-Sweep), >= 3 Fotos (teil_beleg.urteil_teil). Sonst:
  - 'nicht_bauen'  : Mehrheit der Teillaenge (>= PHANTOM_ANTEIL) ist Phantom-Kandidat (keine_fotokante / ausladung_ohne_vorderkante / ausladung_widerlegt /
                     schwebend / ungesehen) -> Teil bleibt in linien_auto.json, bekommt bau_tor.bauen = False; Eintrag in 'nicht_gebaut' + 'foto_auftrag' der Wand
                     (wie unbestimmte Kanten in linien_bauteile.unbestimmte_melden) und Befund 'teil_nicht_gebaut' (OFFEN, Fleck) in linien_bau_tor.json.
  - 'kuerzen'      : hoehe_ohne_beleg - Profil auf die belegte Hoehe (Umrisskanten + Hoehen-Scan) beschnitten, Rest als OFFEN gemeldet.
Nichts hartcodiert: kein Ort, keine Fassade, kein Teilname im Code; Ausnahmen nur ueber das Register von teil_beleg (teil_beleg_ausnahmen.json mit Beleg).
KETTE: gesamtkette Stufe 'bauplan_linien_bautor' direkt nach 'bauen_mit_bauplan'; rc 4 = linien_auto.json geaendert -> 'bauen_nach_linien_tor'.
Aufruf: tools/py tools/linien_bau_tor.py <objekt.json> --stl <stl> --linien <audit/linien_auto.json> --aus <dir> [--daten D] [--kameras_wie abweichungen.json]
        [--seg_dir S] [--teil_beleg <fertiges teil_beleg.json>] [--trocken]
rc 0 = alles belegt (nichts geaendert), 4 = geaendert, 3 = keine Linien-Teile, 2 = kein Urteil (teil_beleg ohne Kameras), 1 = Eingaben fehlen."""
import os, sys, json, argparse, hashlib, time

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

WERKZEUG = "linien_bauteile"   # gestalt_quelle.werkzeug der Teile, die dieses Tor prueft (die Stufe, deren JSON es zurueckschreibt)
PHANTOM_ANTEIL = 0.5           # B Teil wird nicht gebaut, wenn >= Haelfte seiner im STL sichtbaren Teillaenge Phantom-Kandidat ist (Mehrheit, wie KANTEN_OHNE_ANTEIL)
PHANTOM_GRUENDE = ("keine_fotokante", "ausladung_ohne_vorderkante", "ausladung_widerlegt", "schwebend", "ungesehen")
KUERZEN_GRUND = "hoehe_ohne_beleg"


def _gleich(B, t, fid):
    typ = B.get("typ") or "balkenkopf_reihe"
    return str(fid) == str(t.get("fassade")) and str(typ) == str(t.get("typ")) and abs(float(B["z0"]) - float(t["z0"])) <= 0.011


def entscheiden(t, dmin):
    """Teil aus teil_beleg.json -> dict(aktion 'bauen'|'nicht_bauen'|'kuerzen', grund, belegt_z). Reine Funktion (Test ohne Fotos)."""
    st = [s for s in t.get("stuecke") or [] if isinstance(s.get("urteil"), dict)]
    if not st:
        return dict(aktion="bauen", grund=None, hinweis="; ".join((t.get("urteil") or {}).get("gruende") or []) or "kein Stueck im STL gemessen")
    L = lambda s: max(1e-6, float(s["u_b"]) - float(s["u_a"]))
    sicht = [s for s in st if float(s.get("a_max") or 0) >= dmin] or st
    phantom = [s for s in sicht if s["urteil"].get("kandidat") and any(g.split(":")[0] in PHANTOM_GRUENDE for g in s["urteil"].get("gruende", []))]
    anteil = sum(L(s) for s in phantom) / sum(L(s) for s in sicht)
    if phantom and anteil >= PHANTOM_ANTEIL:
        g = sorted({g for s in phantom for g in s["urteil"]["gruende"] if g.split(":")[0] in PHANTOM_GRUENDE})
        return dict(aktion="nicht_bauen", anteil=round(anteil, 3), grund="; ".join(g))
    kurz = [s for s in sicht if s["urteil"].get("kandidat") and any(g.startswith(KUERZEN_GRUND) for g in s["urteil"].get("gruende", []))
            and (s["urteil"].get("hoehe") or {}).get("belegt_z")]
    if kurz:
        z0 = min(s["urteil"]["hoehe"]["belegt_z"][0] for s in kurz); z1 = max(s["urteil"]["hoehe"]["belegt_z"][1] for s in kurz)
        g = sorted({g for s in kurz for g in s["urteil"]["gruende"] if g.startswith(KUERZEN_GRUND)})
        if z1 - z0 >= dmin: return dict(aktion="kuerzen", belegt_z=[round(z0, 3), round(z1, 3)], grund="; ".join(g))
        return dict(aktion="nicht_bauen", grund="; ".join(g) + f" (belegte Hoehe {z1 - z0:.3f} m < Druckmass {dmin:.3f})")
    return dict(aktion="bauen", grund=None, anteil=round(anteil, 3))


def profil_kuerzen(profil, z0, z1):
    """Profil [(z, a)] auf z0..z1 beschneiden (Ausladung an den Schnittkanten linear). -> neues Profil (>= 2 Punkte) oder None."""
    P = sorted((float(z), float(a)) for z, a in profil)
    def a_bei(z):
        if z <= P[0][0]: return P[0][1]
        if z >= P[-1][0]: return P[-1][1]
        for (za, aa), (zb, ab) in zip(P[:-1], P[1:]):
            if za <= z <= zb: return aa + (ab - aa) * (z - za) / max(zb - za, 1e-9)
        return P[-1][1]
    z0, z1 = max(z0, P[0][0]), min(z1, P[-1][0])
    if z1 - z0 <= 1e-3: return None
    neu = [(round(z0, 3), round(a_bei(z0), 3))] + [(z, a) for z, a in P if z0 < z < z1] + [(round(z1, 3), round(a_bei(z1), 3))]
    return [list(x) for x in neu]


def anwenden(J, TB, dmin, quelle):
    """Urteile aus teil_beleg.json (TB) auf linien_auto.json (J) anwenden. -> (geaendert, zeilen, befunde)."""
    teile = [t for t in TB.get("teile", []) if t.get("werkzeug") == WERKZEUG]
    zeilen, befunde, n = [], [], 0
    for fid, W in (J.get("fassaden") or {}).items():
        for art, liste in (("bauteil", W.get("bauteile") or []), ("balkenkopf", W.get("balkenkoepfe") or [])):
            for B in liste:
                if (B.get("bau_tor") or {}).get("bauen") is False: continue        # frueherer Lauf hat es schon verworfen
                t = next((t for t in teile if _gleich(B, t, fid)), None)
                if t is None: continue
                e = entscheiden(t, dmin); typ = B.get("typ") or "balkenkopf_reihe"
                u0 = B.get("u0", min(B.get("u") or [0])); u1 = B.get("u1", max(B.get("u") or [0]))
                ort = f"{typ} {fid} z {float(B['z0']):.2f}-{float(B['z1']):.2f} u {float(u0):.2f}..{float(u1):.2f}"
                if e["aktion"] == "nicht_bauen":
                    B["bau_tor"] = dict(bauen=False, aktion="nicht_bauen", grund=e["grund"], quelle=quelle, regel="tools/linien_bau_tor.py (teil_beleg gepaart, MM94)")
                    fa = f"Fotoauftrag: {ort} schraeg von unten/seitlich (Vorderkante gegen Wandebene trennbar), Teil nur mit eigener Fotokante bauen"
                    W.setdefault("nicht_gebaut", []).append(dict(z=B["z0"], u0=u0, u1=u1, typ=typ, grund="BAU-TOR: " + e["grund"], bau_tor=True))
                    W.setdefault("foto_auftrag", []).append(fa)
                    befunde.append(dict(art="teil_nicht_gebaut", status="OFFEN", bauteil=ort, fassade=fid, z=[B["z0"], B["z1"]], u=[u0, u1], grund=e["grund"],
                                        foto_auftrag=fa, quelle="tools/linien_bau_tor.py"))
                    zeilen.append(f"BAU-TOR NICHT GEBAUT {ort} | {e['grund'][:220]}"); n += 1
                elif e["aktion"] == "kuerzen" and art == "bauteil" and B.get("profil"):
                    pk = profil_kuerzen(B["profil"], *e["belegt_z"])
                    if pk is None or len(pk) < 2: continue
                    alt = dict(z0=B["z0"], z1=B["z1"], profil=B["profil"])
                    B["profil"] = pk; B["z0"], B["z1"] = pk[0][0], pk[-1][0]; B["ausladung"] = round(max(a for _, a in pk), 3)
                    B["bau_tor"] = dict(bauen=True, aktion="gekuerzt", grund=e["grund"], vorher=alt, quelle=quelle, regel="tools/linien_bau_tor.py (Hoehe aus Fotokanten, MM94)")
                    B.setdefault("annahmen", []).append(f"BAU-TOR: Hoehe auf Fotokanten z {B['z0']:.2f}..{B['z1']:.2f} gekuerzt (vorher {alt['z0']:.2f}..{alt['z1']:.2f})")
                    befunde.append(dict(art="teil_hoehe_offen", status="OFFEN", bauteil=ort, fassade=fid, z=[alt["z0"], alt["z1"]], belegt_z=e["belegt_z"], grund=e["grund"],
                                        foto_auftrag=f"Fotoauftrag: {ort} Profil (Oberseite) nah/frontal", quelle="tools/linien_bau_tor.py"))
                    zeilen.append(f"BAU-TOR GEKUERZT {ort} -> z {B['z0']:.2f}-{B['z1']:.2f} | {e['grund'][:200]}"); n += 1
                else:
                    zeilen.append(f"BAU-TOR BELEGT {ort}" + (f" | {e.get('hinweis')}" if e.get("hinweis") else ""))
    return n > 0, zeilen, befunde


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("objekt"); ap.add_argument("--stl", required=True); ap.add_argument("--linien", required=True); ap.add_argument("--aus", required=True)
    ap.add_argument("--daten"); ap.add_argument("--kameras_wie"); ap.add_argument("--seg_dir"); ap.add_argument("--elemente")
    ap.add_argument("--teil_beleg", help="fertiges teil_beleg.json (sonst wird teil_beleg.py --nur_werkzeug linien_bauteile hier gerechnet)")
    ap.add_argument("--trocken", action="store_true", help="nur melden, linien_auto.json nicht schreiben")
    a = ap.parse_args(argv); t0 = time.time()
    if not os.path.exists(a.linien) or not os.path.exists(a.stl): print(f"LINIEN_BAU_TOR: Eingabe fehlt ({a.linien} / {a.stl})"); return 1
    J = json.load(open(a.linien))
    if not any((W.get("bauteile") or W.get("balkenkoepfe")) for W in (J.get("fassaden") or {}).values()): print("LINIEN_BAU_TOR: keine Linien-Teile"); return 3
    os.makedirs(a.aus, exist_ok=True)
    tbj = a.teil_beleg
    if not tbj:
        import teil_beleg
        arg = [a.objekt, "--stl", a.stl, "--aus", os.path.join(a.aus, "teil_beleg"), "--nur_werkzeug", WERKZEUG, "--bilder", "2"]
        for k in ("daten", "kameras_wie", "seg_dir", "elemente"):
            if getattr(a, k): arg += ["--" + k, getattr(a, k)]
        rc = teil_beleg.main(arg)
        if rc: print(f"LINIEN_BAU_TOR: KEIN URTEIL (teil_beleg rc {rc}) - Teile bleiben wie gebaut"); return 2
        tbj = os.path.join(a.aus, "teil_beleg", "teil_beleg.json")
    TB = json.load(open(tbj))
    stl_sha = hashlib.sha1(open(a.stl, "rb").read()).hexdigest()
    if TB.get("stl_sha1") and TB["stl_sha1"] != stl_sha: print(f"LINIEN_BAU_TOR: teil_beleg.json gehoert zu anderem STL ({TB['stl_sha1'][:12]} != {stl_sha[:12]}) - kein Urteil"); return 2
    dmin = float((TB.get("konstanten") or {}).get("DMIN_M") or 0.0696)
    quelle = dict(teil_beleg=os.path.abspath(tbj), stl_sha1=stl_sha)
    geaendert, zeilen, befunde = anwenden(J, TB, dmin, quelle)
    for z in zeilen: print(z, flush=True)
    if geaendert and not a.trocken:
        import shutil; shutil.copy2(a.linien, os.path.join(a.aus, "linien_auto_vor_bau_tor.json"))
        json.dump(J, open(a.linien, "w"), indent=1, ensure_ascii=False)
    json.dump(dict(werkzeug="linien_bau_tor", linien=os.path.abspath(a.linien), quelle=quelle, geaendert=geaendert, trocken=a.trocken, zeilen=zeilen, befunde=befunde,
                   konstanten=dict(PHANTOM_ANTEIL=PHANTOM_ANTEIL, PHANTOM_GRUENDE=list(PHANTOM_GRUENDE), DMIN_M=dmin)),
              open(os.path.join(a.aus, "linien_bau_tor.json"), "w"), indent=1, ensure_ascii=False)
    nb = sum(1 for b in befunde if b["art"] == "teil_nicht_gebaut"); nk = sum(1 for b in befunde if b["art"] == "teil_hoehe_offen")
    print(f"LINIEN_BAU_TOR: {nb} nicht gebaut, {nk} gekuerzt, {len(zeilen) - nb - nk} belegt{' (TROCKEN)' if a.trocken else ''}, {time.time() - t0:.0f} s", flush=True)
    return 4 if geaendert and not a.trocken else 0


if __name__ == "__main__":
    sys.exit(main())
