#!/usr/bin/env python3
"""test_bauweise_ungemessen.py - UNGEMESSEN-Luecke der Bauweise-Bilanz (01.12.2026, Befund Kettenlauf 1130d Schwabentor: 'ungemessen 27').
Aufruf: ~/.venvs/rcpark/bin/python -I tools/test_bauweise_ungemessen.py   (synthetisch, manifold3d, < 10 s). rc 0 = alle Pruefungen gruen, 1 = Fehler.
Regel (tools/bauweise_bilanz.py): ein gebautes Bauteil ohne Feld gestalt_quelle ist 'ungemessen' (ROT) - das MESSWERKZEUG muss das Feld beim Schreiben setzen.
  A ROT-Basis: Belege in der Form des Laufs 1130d (Ortsteine, Loch/Gewaende nachgezogen, Gesims, Balkenkopf, Turmwand als Vektor) OHNE Feld -> ungemessen.
  B Ortsteine (tools/ortsteine.ortsteine_bauen): gebaute Kante traegt gestalt_quelle 'ortsteine' mit n_fotos = fotos_bestaetigt -> vektor_fotomass;
    Gegenprobe 2 Fotos -> nicht gebaut (kein Vektor).
  C Schlitze (tools/schlitze_wandbild.eintrag): Eintrag der Fensterliste traegt gestalt_quelle 'schlitze_wandbild' (n = bestaetigende Einzelfotos).
  D Loch/Gewaende spaet (bauteile.loch_gewaende_spaet): reicht die Foto-Messung des Eintrags durch; ein Eintrag OHNE Messung -> kein Feld (ehrlich ungemessen).
  E Ehrliche Rest-Befunde bleiben rot: Rueckwand (Tiefe von 3 Fenstern auf alle uebertragen) ohne Feld. Gewaende-Band (04.12.2026, BAUWEISE #151): der Bau
    erzeugt NIE selbst eine Messung - er reicht nur die Einzelfoto-Mehrheit der Bandbreite (bogen_gewaende.band_einzeln_messen, G) bzw. des Steinrings (BS) durch;
    funktional geprueft in tests/test_bogen_gewaende.py Teil 4 (Mosaik allein -> ungemessen).
"""
import os, sys, json
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np
from manifold3d import Manifold as M
import bauweise_bilanz as BB, gestalt_quelle as GQ
from pfade import temp_ordner

F = 0


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


def klassen(belege, d):
    os.makedirs(d, exist_ok=True); json.dump(belege, open(os.path.join(d, "elemente.json"), "w"), default=str)
    return [e["klasse"] for e in BB.bilanz(d)["elemente"]]


def kante(fotos, ende="anfang"):
    st = [dict(z0=3.0 + 0.5 * i, z1=3.5 + 0.5 * i, b=(1.0 if i % 2 == 0 else 0.6)) for i in range(8)]
    return dict(ende=ende, richtung=1, u_kante=0.0, u_stein=0.0, steine=st, fotos_bestaetigt=fotos, tor=dict(bestanden=True, iou=0.8, deckung=0.9),
                vorsprung_m=None, vorsprung_quelle="Sweep-Differenz ausserhalb", z0=3.0, z1=7.0, lang_m=1.0, kurz_m=0.6, zahnung=0.9)


def main():
    d0 = temp_ordner("test_bauweise_ungem_")
    # A ROT-Basis (Form der Belege aus 1130d, Feld fehlt)
    alt = [dict(seite="wand", element="Ortsteine/Eckverzahnung Fassade f00 am Wandanfang: 38 Lagen", quelle="tools/ortsteine.py: Stein/Putz (Farbe) im feinen Wandbild"),
           dict(seite="wand", element="3 Loch/Gewaende auf der echten Oberflaeche nachgezogen", quelle="bauteile.loch_gewaende_spaet: Strahltreffer um das Gewaende"),
           dict(seite="wand", element="Gesims f00 z 27.70-27.98 m", quelle="tools/linien_bauteile.py: waagerechte Fotokanten (Ebenen-Sweep, 46 Fotos)"),
           dict(seite="wand", element="Turmkoerper als Vektor: 4 Ecken", quelle="tools/turm_vektor.py (Rezept V3: Ecken = Ebenenschnitt)")]
    k = klassen(alt, os.path.join(d0, "a"))
    pruef(k == ["ungemessen"] * 4, f"A ROT-Basis: Bauteile ohne Feld (auch Turm-Vektor, Text 'Fotokanten') = ungemessen {k}")
    # B Ortsteine
    import ortsteine as O
    koerper = M.cube((12.0, 8.0, 20.0))
    J = dict(fassaden=[dict(id="f00", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], mosaik_fotos=5, fotos=9, kanten=[kante(7)])])
    k2, bel = O.ortsteine_bauen(koerper, J)
    b_ = [b for b in bel if b["element"].startswith("Ortsteine/Eckverzahnung")]
    ok_, gr = GQ.gueltig(b_[0].get("gestalt_quelle")) if b_ else (False, "kein Beleg")
    pruef(k2.volume() > koerper.volume() and len(b_) == 1 and ok_ and b_[0]["gestalt_quelle"]["werkzeug"] == "ortsteine" and b_[0]["gestalt_quelle"]["n_fotos"] == 7
          and b_[0]["gestalt_quelle"]["vorsprung_gemessen"] is False, f"B Ortsteine gebaut mit gestalt_quelle ({gr})")
    pruef(klassen(b_, os.path.join(d0, "b")) == ["vektor_fotomass"], "B Ortsteine-Beleg zaehlt als Vektor aus Fotomass")
    J2 = dict(fassaden=[dict(J["fassaden"][0], kanten=[kante(2)])]); k3, bel3 = O.ortsteine_bauen(koerper, J2)
    pruef(abs(k3.volume() - koerper.volume()) < 1e-9 and not any(b.get("gestalt_quelle") for b in bel3), "B Gegenprobe: 2 Fotos -> nicht gebaut, kein Feld")
    # C Schlitze
    import schlitze_wandbild as SW
    e = SW.eintrag(dict(aufloesung_m=0.006, L=15.0, hintergrund_L=75.0, fuellung=0.9), 17, 27, [0.5, 0.6, 9.8, 10.5], [0.02, 0.02, 0.06, 0.05], None)
    ok_c, gr_c = GQ.gueltig(e.get("gestalt_quelle"))
    pruef(ok_c and e["gestalt_quelle"]["werkzeug"] == "schlitze_wandbild" and e["gestalt_quelle"]["n_fotos"] == 17, f"C Schlitz-Eintrag traegt gestalt_quelle ({gr_c})")
    # D Loch/Gewaende spaet: Loch im (geschlossenen) Koerper nachziehen
    import bauteile as BT
    def fj(name, mit_gq):
        f = dict(u0=5.0, u1=5.6, z0=8.0, z1=9.2, loch=dict(u0=5.0, u1=5.6, z0=8.0, z1=9.2), tiefe=0.12, bogen=dict(form="gerade", kaempfer=9.2, scheitel=9.2))
        if mit_gq: f["gestalt_quelle"] = e.get("gestalt_quelle") or GQ.messung("schlitze_wandbild", n_fotos=17)
        p = os.path.join(d0, name); json.dump(dict(f00=dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], fenster=[f])), open(p, "w")); return p
    kd, bd = BT.loch_gewaende_spaet(koerper, fj("mit.json", True))
    kn, bn = BT.loch_gewaende_spaet(koerper, fj("ohne.json", False))
    nm = lambda B: B[0]["masse"] if B else []
    pruef(len(nm(bd)) == 1 and kd.volume() < koerper.volume() and GQ.gueltig(bd[0].get("gestalt_quelle"))[0],
          f"D Loch nachgezogen, Foto-Messung des Eintrags durchgereicht ({(bd[0].get('gestalt_quelle') or {}).get('werkzeug') if bd else None})")
    pruef(len(nm(bn)) == 1 and "gestalt_quelle" not in bn[0] and klassen(bn, os.path.join(d0, "d")) == ["ungemessen"],
          "D Gegenprobe: Eintrag ohne Foto-Messung -> kein Feld, bleibt ehrlich ungemessen")
    # E ehrliche Rest-Befunde (kein Schoenfaerben): Quelltext setzt dort KEIN Feld
    bt = open(os.path.join(HIER, "bauteile.py")).read()
    i_r = bt.find("def rueckwaende("); i_b = bt.find("def bogen_gewaende_spaet(")
    seg_b = bt[i_b:bt.find("\ndef ", i_b + 10)]
    pruef("gestalt_quelle" not in bt[i_r:bt.find("\ndef ", i_r + 10)],
          "E Rueckwand (uebertragene Tiefe) setzt kein Feld - bleibt als Befund rot")
    pruef('BS.get("gestalt_quelle")' in seg_b and 'G.get("gestalt_quelle")' in seg_b and "GQ.messung(" not in seg_b and "messung(" not in seg_b,
          "E Gewaende-Band setzt das Feld NUR durchgereicht aus den Foto-Messungen (Bandbreite G / Steinring BS je Einzelfoto-Mehrheit), erzeugt nie selbst eine")
    print(f"test_bauweise_ungemessen: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
