#!/usr/bin/env python3
"""test_uhr_variante.py - fester synthetischer Test (29.11.2026, Nutzerentscheid 17:10 "Baukasten erlaubt mit Rueckprojektion"; Befund Stand 1129 032940
neben_detail_uhr_f00.jpg: Raster-Uhr zerrissen) fuer den VEKTOR-BAUKASTEN der Turmuhr und das Rueckprojektions-Tor:
  1 vektor_mass misst aus einer Zeichenmaske Drehsinn (+1 und gespiegelt -1), Zeigerwinkel (Stunde/Sonne, Minute/Pfeil), Mond, Zifferhoehe, Strichbreite
  2 bauteile.zifferblatt_vektor_flaeche: Striche >= d_min, druckbar (keine Insel, Stege < UHR_STEG_ANTEIL, Zeiger EIN Teil); koerper_uhr(G=...) = EIN Koerper
  3 ROT: Raster mit zerrissenem Zeiger (Stuecke), Kruemel (Insel < 1 mm^2) und Haarstrich (Steg < 0,8 mm) faellt in druck_pruefung durch
  4 Tor-Regel (uhr_variante.entscheiden): Vektor nur bei F1 >= Raster - 0,01 UND druckbar; ohne Messung Raster; f1_gepaart nur gemeinsame Fotos
  5 (wenn vorhanden) echter Stand 1129 032940: Raster f00/f01 ROT, Vektor gruen
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_uhr_variante.py   (CPU, < 5 s)
"""
import os, sys, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import cv2
import uhren_wandbild as UW, uhr_variante as UV, bauteile as BT, relief_einsatz as RE

F = 0
D_MIN = 0.8 * 87 / 1000.0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def soll_v(richtung=1, h=340.0, m=190.0):
    """Bekannte Uhr wie Schwabentor f00 (Masse aus vektor_mass am Stand 1129): ra 2,51, ri 1,61."""
    return dict(richtung=richtung, ra=2.51, ri=1.61, band=dict(rand_aussen=0.09, rand_innen=0.05),
                ziffer=dict(r0=1.77, r1=2.36, b=0.09, wv=0.25, s=0.07),
                zeiger=dict(stunde_w=h, sonne_r=0.2, sonne_abstand=1.3, sonne_strahlen=0, sonne_r_strahl=0.2, minute_w=m, minute_r=1.5, gegen_r=0.9,
                            pfeil_b=0.32, pfeil_l=0.4, schaft_b=0.08, nabe_r=0.13,
                            mond=dict(x=float(np.sin(np.radians(h + 180)) * 0.95), y=float(np.cos(np.radians(h + 180)) * 0.95), r=0.3, hoehlung="innen")))


def npz_aus_maske(maske, px, ra, ri, pfad, polys=None):
    N = maske.shape[0]; g = (np.arange(N) + 0.5) * px - 0.5 * N * px; X, Y = np.meshgrid(g, -g); rr = np.hypot(X, Y)
    rel = np.where(rr > ri, 0.10, 0.06) + 0.07 * maske; rel[rr > ra] = 0.0
    if polys is None: polys = UW.konturen_aus_maske(maske, px, 0.02)
    np.savez_compressed(pfad, rel=rel.astype(np.float32), a=np.zeros(2), t=np.array([1.0, 0.0]), n=np.array([0.0, -1.0]), u0=-0.5 * N * px, z0=30.0 - 0.5 * N * px, px=px,
                        d_aussen=2 * ra, d_innen=2 * ri, gold_anteil=float(maske[rr <= ra].mean()), w_ring=0.10, w_feld=0.06, hoch=0.07, wulst_innen=True, d_min=D_MIN,
                        toleranz=0.02, kontur_xy=np.vstack(polys).astype(np.float32), kontur_n=np.array([len(p) for p in polys], np.int32))


def maske_von(V, px):
    ra = V["ra"]; N = int(np.ceil(2 * (ra + 0.06) / px)); G = BT.zifferblatt_vektor_flaeche(V, D_MIN)
    return UW.konturen_raster([np.asarray(p, float) for p in G.to_polygons()], N, px), G


def ab(a, b): return abs((a - b + 180) % 360 - 180)


def main():
    d = tempfile.mkdtemp(prefix="test_uhr_variante_"); px = 0.0232
    print("1 vektor_mass: Drehsinn, Zeiger, Ziffern aus einer Zeichenmaske")
    for rich in (1, -1):
        V = soll_v(rich); M, _ = maske_von(V, px); p = os.path.join(d, f"s{rich}.npz"); npz_aus_maske(M, px, V["ra"], V["ri"], p)
        W = UW.vektor_mass(p)
        pruef(W is not None and W["richtung"] == rich, f"Drehsinn {rich}: gemessen {W and W['richtung']} (Korrelation {W and W['richtung_korrelation']})")
        if not W: continue
        z = W["zeiger"]
        pruef(ab(z["stunde_w"], 340) < 4, f"Stunde (Sonne) {z['stunde_w']:.1f} Grad (Soll 340)")
        pruef(ab(z["minute_w"], 190) < 4, f"Minute (Pfeil) {z['minute_w']:.1f} Grad (Soll 190)")
        pruef(z["mond"] is not None and ab(z["mond"]["w"], 160) < 8 and z["mond"]["hoehlung"] == "innen", f"Mond {z['mond'] and round(z['mond']['w'], 1)} Grad, Hoehlung {z['mond'] and z['mond']['hoehlung']} (Soll 160, innen)")
        pruef(abs(W["ziffer"]["hoehe"] - 0.59) < 0.08, f"Zifferhoehe {W['ziffer']['hoehe']:.3f} m (Soll 0,59)")
        pruef(abs(max(W["ziffer"]["b"], D_MIN) - 0.09) < 0.03, f"Strichbreite {W['ziffer']['b']:.3f} m (Soll 0,09)")
    print("2 Vektor-Flaeche druckbar + ein Koerper")
    V = soll_v(); M, G = maske_von(V, 0.01); D = UW.druck_pruefung(M, 0.01, D_MIN, ri=V["ri"])
    pruef(D["ok"] and D["inseln"] == 0 and D["zeiger_teile"] == 1, f"Vektor druckbar: {D}")
    p = os.path.join(d, "s1.npz"); k = RE.koerper_uhr(p, tiefe=0.05, G=G)
    pruef(k is not None and len(k.decompose()) == 1 and k.genus() == 0, f"koerper_uhr(G=Vektor): {k and len(k.decompose())} Koerper, Geschlecht {k and k.genus()}")
    print("3 ROT: zerrissene Raster-Uhr")
    Mz = M.copy(); N = Mz.shape[0]; g = (np.arange(N) + 0.5) * 0.01 - 0.5 * N * 0.01; X, Y = np.meshgrid(g, -g); rr = np.hypot(X, Y); th = np.degrees(np.arctan2(X, Y)) % 360
    Mz[(ab(th, 190) < 8) & (((rr * 10).astype(int) % 2) == 0) & (rr > 0.35) & (rr < 1.0)] = False        # Minutenzeiger in Stuecke
    D1 = UW.druck_pruefung(Mz, 0.01, D_MIN, ri=V["ri"]); pruef(not D1["ok"] and D1["zeiger_teile"] > 1, f"zerrissener Zeiger ROT: {D1['grund']}")
    Mk = M.copy(); Mk[N // 2 + 40, N // 2 + 40] = True; Mk[N // 2 + 41, N // 2 + 40] = True
    D2 = UW.druck_pruefung(Mk, 0.01, D_MIN, ri=V["ri"]); pruef(not D2["ok"] and D2["inseln"] >= 1, f"Kruemel ROT: {D2['grund']}")
    Mh = M.copy()
    for a in range(0, 360, 15): Mh[(ab(th, a) < 0.6) & (rr > 1.75) & (rr < 2.35)] = True                # Haarstriche (2-3 cm) im Ziffernring
    D3 = UW.druck_pruefung(Mh, 0.01, D_MIN, ri=V["ri"]); pruef(not D3["ok"] and D3["steg_anteil"] > UW.UHR_STEG_ANTEIL, f"Haarstriche ROT: {D3['grund']}")
    print("4 Tor-Regel")
    ok_ = dict(ok=True)
    pruef(UV.entscheiden(0.300, 0.305, ok_)[0] == "vektor", "F1 Vektor 0,300 vs Raster 0,305 (Toleranz 0,01), druckbar -> vektor")
    pruef(UV.entscheiden(0.280, 0.300, ok_)[0] == "raster", "F1 Vektor 0,280 vs Raster 0,300 -> raster")
    pruef(UV.entscheiden(0.400, 0.300, dict(ok=False, grund="x"))[0] == "raster", "Vektor nicht druckbar -> raster")
    pruef(UV.entscheiden(None, 0.300, ok_)[0] == "raster", "ohne Messung -> raster (kein Baukasten ohne Tor)")
    E = dict(zonen=dict(uhr_f00=dict(modelle=dict(vektor=dict(f1_je_foto=dict(a=0.4, b=0.2, c=0.9)), raster=dict(f1_je_foto=dict(a=0.3, b=0.3))))))
    g_ = UV.f1_gepaart(E, "uhr_f00", "vektor", "raster"); pruef(g_ is not None and g_[2] == 2 and abs(g_[0] - 0.3) < 1e-9, f"f1_gepaart nur gemeinsame Fotos: {g_}")
    print("5 echter Stand 1129 032940 (falls vorhanden)")
    A = "/media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/stand_20261129_032940/repo/modelle/schwabentor-1122/audit"
    for f in ("uhr_f00_0", "uhr_f01_0"):
        p = os.path.join(A, f + ".npz")
        if not os.path.exists(p): print(f"    (uebersprungen: {p} fehlt)"); continue
        W = UW.vektor_mass(p); B_ = UV.druck_beide(p, W)
        pruef(not B_["raster"]["ok"], f"{f} Raster ROT: {B_['raster']['grund']}")
        pruef(B_["vektor"]["ok"], f"{f} Vektor gruen: Inseln {B_['vektor']['inseln']}, Stege {B_['vektor']['steg_anteil']}, Zeigerteile {B_['vektor']['zeiger_teile']}")
        pruef(W["richtung"] == 1 and ab(W["zeiger"]["stunde_w"], 348) < 5, f"{f} Drehsinn {W['richtung']}, Stunde {W['zeiger']['stunde_w']:.0f} Grad (Foto: Sonne kurz vor XII)")
    import shutil; shutil.rmtree(d, True)
    print("ERGEBNIS: " + ("alles gruen" if F == 0 else f"{F} FEHLER")); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
