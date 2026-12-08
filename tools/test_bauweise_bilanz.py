#!/usr/bin/env python3
"""Test tools/bauweise_bilanz.py (30.11.2026, Irrfahrt-Bericht 2 A; synthetisch, < 2 s).
  A Klassen je Element: gueltige gestalt_quelle -> vektor_fotomass; Raster-Werkzeug -> raster; rolle basis -> lod2; OWLv2 -> katalog; Wolke -> huelle;
    NICHT GEBAUT -> nicht_gebaut; Vorgang (entlueften, bericht) nicht in N.
  B ROT-Probe (bewusst kaputt): Text "aus Fotos gemessen" OHNE Feld gestalt_quelle zaehlt NICHT als Vektor (Text ist kein Beleg).
  C ROT-Probe: x sinkt gegen den Vorlauf (Element verliert gestalt_quelle) -> rc 5 + Zeile 'BAUWEISE ROT'; gleich/steigt -> rc 0.
  D Bestand: --fortschreiben nur bei hoeherem x; Bestand geht vor Vorlauf.  E keine Bauteile -> rc 3 (nie stilles Gruen).
  F Kette: gesamtkette.py ruft bauweise_bilanz vor der ERGEBNIS-Zeile auf und haengt B['bauweise_zeile'] an; rc 5 -> rote Notiz."""
import os, sys, json, io, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bauweise_bilanz as BB, gestalt_quelle as GQ
from pfade import temp_ordner

F = 0


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


def gq(w, n=4):
    return GQ.messung(w, fotos=[f"f{i}.jpg" for i in range(n)])


def objekt(d, elemente, haufen=None):
    os.makedirs(os.path.join(d, "audit"), exist_ok=True)
    json.dump(elemente, open(os.path.join(d, "elemente.json"), "w"))
    if haufen is not None: json.dump(dict(haufen=haufen), open(os.path.join(d, "audit", "koerper_auto.json"), "w"))
    return d


GRUND = [dict(seite="f00", element="Wand f00 (Ebene aus Fotokanten)", quelle="tools/wandlage_fotokanten.py", gestalt_quelle=gq("wandlage_fotokanten")),
         dict(seite="f00", element="Zeltdach Vektor", quelle="tools/dach_punkte.py", gestalt_quelle=gq("dach_punkte")),
         dict(seite="f00", element="Putz Fassade w00", quelle="tools/putz_wandbild.py", gestalt_quelle=gq("putz_wandbild")),
         dict(seite="wand", element="Teil 0: Wand bis Traufe", quelle="dach_bauen.gebaeude_aus_lod2", rolle="basis"),
         dict(seite="f01", element="5 Fenster Fassade f01 (automatisch erkannt)", quelle="OWLv2 auf dem Mehrfoto-Ortho"),
         dict(seite="f02", element="Relief Fassade w02 (Fassaden-Kette)", quelle="Netz der dichten Wolke (Hoehenbild 5 cm)"),
         dict(seite="wand", element="Dach aus Sichthuelle", quelle="tools/dach_profil_wolke.py dichte Wolke"),
         dict(seite="wand", element="NICHT GEBAUT: Spitze Teil 0 (DOM1-Pixel)", quelle="gestalt_quelle.nicht_bauen", rolle="nicht_gebaut"),
         dict(seite="wand", element="Hohlraum bleibt geschlossen", quelle="bauteile.entlueften"),
         dict(seite="wand", element="LoD2-Grundkoerper nicht aufgerufen", quelle="tools/turm_vektor.py", rolle="bericht")]


def lauf(*a):
    out = io.StringIO()
    with contextlib.redirect_stdout(out): rc = BB.main(list(a))
    return rc, out.getvalue()


def main():
    d0 = temp_ordner("test_bauweise_")
    # A Klassen
    d = objekt(os.path.join(d0, "a"), GRUND, haufen=[dict(id="kasten0", form="kasten", angenommen=True), dict(id="rund0", form="rund", angenommen=True)])
    B = BB.bilanz(d); k = [e["klasse"] for e in B["elemente"]]
    pruef(k[:9] == ["vektor_fotomass", "vektor_fotomass", "raster", "lod2", "katalog", "raster", "huelle", "nicht_gebaut", "vorgang"] and k[9] == "vorgang",
          f"A Klassen je Element {k}")
    pruef(B["x"] == 2 and B["N"] == 9 and B["klassen"]["huelle"] == 2, f"A x/N {B['x']}/{B['N']} (soll 2/9: kasten0 = Huelle, rund0 nicht doppelt), huelle {B['klassen']['huelle']}")
    # B kaputte Probe: Text behauptet Fotomass, Feld fehlt / ungueltig
    kaputt = [dict(element="Gesims f00 (aus Fotos gemessen, Vektor)", quelle="tools/linien_bauteile.py: Fotokanten"),
              dict(element="Wand f00", quelle="tools/wandlage_fotokanten.py", gestalt_quelle=gq("wandlage_fotokanten", n=2)),
              dict(element="Dach", quelle="x", gestalt_quelle=gq("lod2"))]
    Bk = BB.bilanz(objekt(os.path.join(d0, "b"), kaputt))
    pruef(Bk["x"] == 0 and [e["klasse"] for e in Bk["elemente"]] == ["ungemessen", "ungemessen", "lod2"],
          f"B ROT-Probe Text ohne Feld / 2 Fotos / Werkzeug lod2 zaehlt nicht als Vektor: x {Bk['x']}, {[e['klasse'] for e in Bk['elemente']]}")
    rcb, tb = lauf(os.path.join(d0, "b")); pruef(rcb == BB.RC_ROT and "UNGEMESSEN ROT: 2" in tb, f"B ungemessen ist ROT (nicht still): rc {rcb}")
    # G Raster als Oberflaeche nur AUF dem Vektorkoerper (stein_max-Bericht bzw. Feld bauweise), sonst Raster als Gestalt
    rel = dict(seite="wand", element="Relief Fassade w00 auf der gemessenen Koerperflaeche", quelle="fassaden_kette.flaeche_relief (Stab-Sonde)")
    sm = dict(seite="wand", element="Relief nur Steinoberflaeche", quelle="tools/turm_vektor.stein_max + relief_einsatz.koerper(stein_max)", rolle="bericht")
    Bo = BB.bilanz(objekt(os.path.join(d0, "g1"), [GRUND[0], sm, rel])); Br = BB.bilanz(objekt(os.path.join(d0, "g2"), [GRUND[0], rel]))
    Bf = BB.bilanz(objekt(os.path.join(d0, "g3"), [GRUND[0], dict(rel, bauweise="raster_oberflaeche"), dict(rel, bauweise="raster")]))
    pruef(Bo["N"] == 1 and Bo["n_oberflaeche"] == 1 and Br["N"] == 2 and Br["klassen"]["raster"] == 1 and Bf["n_oberflaeche"] == 1 and Bf["klassen"]["raster"] == 1,
          f"G Raster: mit stein_max Oberflaeche (N {Bo['N']}), ohne = Gestalt (raster {Br['klassen']['raster']}), Feld bauweise gilt ({Bf['n_oberflaeche']}/{Bf['klassen']['raster']})")
    T = os.path.dirname(os.path.abspath(__file__)); fk = open(os.path.join(T, "fassaden_kette.py")).read()
    fehlt = [q for q in BB.ANBAUEN_QUELLEN + (BB.STEIN_MAX_BERICHT,) if q not in fk]
    pruef(not fehlt and 'b_.setdefault("bauweise", "raster_oberflaeche" if sm_ is not None else "raster")' in fk, f"G Herkunftsliste steht im Quelltext von fassaden_kette.py (fehlt: {fehlt})")
    bt = open(os.path.join(T, "bauteile.py")).read()
    pruef(all(t in bt for t in ('GQ.messung("linien_bauteile"', 'GQ.messung("sohlbank_aus_fotos"', 'GQ.messung("umgang_aus_fotos"', 'KM_["gestalt_quelle"]', "gm_.append(f)"))
          and 'messung("ebenen_masse"' in open(os.path.join(T, "ebenen_masse.py")).read(), "H Messwerkzeuge setzen gestalt_quelle beim Schreiben (Linien, Balkenkopf, Sohlbank, Umgang, Vorbau, Fenster mit oeffnung_bauart)")
    # I (08.12.2026 TOR78, OBERSTE REGEL): ein Foto-Bauteil, von dem ein TEILMASS aus der Wolke stammt, zaehlt NICHT als Vektor aus Fotomass - generisch ueber
    #   gestalt_quelle.teilquellen; alte elemente.json ohne Feld: Teilquellen aus dem Haufen (koerper_auto.json, Bloecke mit quelle_* = Veto-Quelle)
    pruef(GQ.teilquellen_veto(dict(gq("rund_aus_umriss"), teilquellen=dict(kranz_unterkante="wolke"))) == [("kranz_unterkante", "wolke")]
          and not GQ.teilquellen_veto(dict(gq("rund_aus_umriss"), teilquellen=dict(kranz_unterkante="foto_sweep")))
          and GQ.gueltig(dict(gq("rund_aus_umriss"), teilquellen=dict(kranz_unterkante="wolke")))[0],
          "I teilquellen_veto: Teilmass aus der Wolke erkannt, aus Fotos nicht; Bau-Gueltigkeit bleibt (kein Zuruecknehmen des Rundturms)")
    rund_el = dict(seite="wand", element="Rundkoerper rund0", quelle="FOTO-UMRISS (tools/rund_aus_umriss.py)", gestalt_quelle=dict(gq("rund_aus_umriss"), haufen="rund0"))
    H_w = dict(id="rund0", form="rund", angenommen=True, mass_quelle="foto_umriss", umriss=dict(gueltig=True, kranz=dict(gueltig=True, quelle_oberkante="kanten", quelle_unterkante="wolke")))
    H_f = dict(H_w, umriss=dict(gueltig=True, kranz=dict(gueltig=True, quelle_oberkante="kanten", quelle_unterkante="foto_sweep")))
    Bw = BB.bilanz(objekt(os.path.join(d0, "i1"), [GRUND[0], rund_el], haufen=[H_w])); Bf_ = BB.bilanz(objekt(os.path.join(d0, "i2"), [GRUND[0], rund_el], haufen=[H_f]))
    pruef(Bw["x"] == 1 and Bw["elemente"][1]["klasse"] == "huelle" and "wolke" in Bw["elemente"][1]["grund"] and Bf_["x"] == 2,
          f"I Rundkoerper mit Kranz-Unterkante aus der Wolke = huelle (x {Bw['x']}, {Bw['elemente'][1]['klasse']}: {Bw['elemente'][1]['grund'][:80]}), aus Fotos = Vektor (x {Bf_['x']})")
    pruef(GQ.gestalt_aus_rund(H_w).get("teilquellen", {}).get("kranz_unterkante") == "wolke", "I gestalt_aus_rund traegt die Teilquellen des Kranzes")
    # J Steinoberflaeche mit Hoehe aus dem Scan-Relief (Wolke): ehrlich ausgewiesen (Feld hoehe_quelle bzw. Herkunft), nicht stillschweigend 'erlaubt'
    Bj = BB.bilanz(objekt(os.path.join(d0, "j"), [GRUND[0], sm, dict(GRUND[5], bauweise="raster_oberflaeche"), dict(rel, bauweise="raster_oberflaeche"),
                                                  dict(rel, bauweise="raster_oberflaeche", hoehe_quelle="wolke")]))
    rc_j, t_j = lauf(os.path.join(d0, "j"), "--ohne_vergleich")
    pruef(Bj["n_oberflaeche"] == 3 and Bj.get("n_oberflaeche_wolke") == 2 and "Scan-Relief" in t_j and "Fotoauftrag" in t_j,
          f"J Steinoberflaeche aus Wolke ausgewiesen: {Bj.get('n_oberflaeche_wolke')} von {Bj['n_oberflaeche']}, Zeile: {t_j.strip()[:160]}")
    pruef('hoehe_quelle="wolke"' in fk, "J fassaden_kette setzt hoehe_quelle an den Scan-Relief-Platten")
    # C Vorlauf-Vergleich
    dc = objekt(os.path.join(d0, "c"), GRUND)
    rc1, t1 = lauf(dc); pruef(rc1 == 0 and "BAUWEISE: 2/8 Vektor aus Fotomass" in t1, f"C erster Lauf rc {rc1}: {t1.strip()[:80]}")
    schlecht = [dict(e) for e in GRUND]; schlecht[1].pop("gestalt_quelle")
    objekt(dc, schlecht); rc2, t2 = lauf(dc)
    pruef(rc2 == BB.RC_ROT and "BAUWEISE ROT: 1/8" in t2 and "Vorlauf" in t2, f"C ROT-Probe x sinkt 2 -> 1: rc {rc2}")
    objekt(dc, GRUND); rc3, _ = lauf(dc); pruef(rc3 == 0, f"C x steigt wieder 1 -> 2: rc {rc3}")
    # D Bestand
    dd = objekt(os.path.join(d0, "d"), GRUND); rc4, t4 = lauf(dd, "--fortschreiben")
    bp = os.path.join(dd, "bestand", "bauweise_bilanz.json")
    pruef(rc4 == 0 and os.path.exists(bp) and json.load(open(bp))["x"] == 2, "D Bestand angelegt (x 2)")
    objekt(dd, schlecht); rc5, t5 = lauf(dd, "--fortschreiben")
    pruef(rc5 == BB.RC_ROT and "Bestand" in t5 and json.load(open(bp))["x"] == 2, f"D x 1 gegen Bestand 2 -> rc {rc5}, Bestand bleibt 2")
    rc6, t6 = lauf(dd, "--vergleich", bp); pruef(rc6 == BB.RC_ROT, f"D --vergleich Datei: rc {rc6}")
    # E nichts zu pruefen
    de = objekt(os.path.join(d0, "e"), [dict(element="Hohlraum", quelle="bauteile.entlueften")]); rc7, t7 = lauf(de)
    pruef(rc7 == BB.RC_NICHT_GEPRUEFT and "NICHT GEPRUEFT" in t7, f"E nur Vorgaenge -> rc {rc7}")
    # F Kette
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gesamtkette.py")).read()
    i_bw = src.find("tools/bauweise_bilanz.py"); i_erg = src.find('print(f"ERGEBNIS DES')
    pruef(0 < i_bw < i_erg and "bauweise_zeile" in src[i_erg:i_erg + 3000], "F gesamtkette: Stufe bauweise_bilanz vor der ERGEBNIS-Zeile, Zeile angehaengt")
    print(f"test_bauweise_bilanz: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
