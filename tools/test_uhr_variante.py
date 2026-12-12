#!/usr/bin/env python3
"""test_uhr_variante.py - fester synthetischer Test (29.11.2026, Nutzerentscheid 17:10 "Baukasten erlaubt mit Rueckprojektion"; Befund Stand 1129 032940
neben_detail_uhr_f00.jpg: Raster-Uhr zerrissen) fuer den VEKTOR-BAUKASTEN der Turmuhr und das Rueckprojektions-Tor:
  1 vektor_mass misst aus einer Zeichenmaske Drehsinn (+1 und gespiegelt -1), Zeigerwinkel (Stunde/Sonne, Minute/Pfeil), Mond, Zifferhoehe, Strichbreite
  2 bauteile.zifferblatt_vektor_flaeche: Striche >= d_min, druckbar (keine Insel, Stege < UHR_STEG_ANTEIL, Zeiger EIN Teil); koerper_uhr(G=...) = EIN Koerper
  3 ROT: Raster mit zerrissenem Zeiger (Stuecke), Kruemel (Insel < 1 mm^2) und Haarstrich (Steg < 0,8 mm) faellt in druck_pruefung durch
  4 Tor-Regel (uhr_variante.entscheiden): Vektor nur bei F1 >= Raster - 0,01 UND druckbar; ohne Messung Raster; f1_gepaart nur gemeinsame Fotos
  5 (wenn vorhanden) echter Stand 1129 032940: Raster f00/f01 ROT, Vektor gruen
  6 (Nutzer 29.11. abends am V3-Druck: "Zeiger viel kleiner, roemische Zahlen viel zu klein") Ziffern, die den Wulst beruehren, und eine Pfeilspitze, die in den
    Ziffernring reicht: gemessene Zifferhoehe und Zeigerlaenge hoechstens 10 % unter dem Sollmass (alt: Kreisausschluss schnitt die Ziffernenden ab, Zeigersuche
    nur r < 0,98 ri)
  7 punkte_mass: Masse als Punkte aus 3 Fotos verschiedener Uhrzeit (Zeiger gedreht) -> Mehrheit; Spitze ueber einer Ziffer = verdeckt (zaehlt nicht)
  10 (M2 10.12.) Endstand ohne Neubau, wenn der letzte Messbau (Variante auf der Platte) die Entscheidung ist; f1 in den Beleg; Gegenproben gemischt/raster/Schalter
  8 echte Zeichenmasken je Foto (tools/testdaten/uhr_fotos_f00/f01.npz = Stand 1129 032940, 13 bzw. 5 Einzelfotos): Vektor-Zifferhoehe und Pfeilspitze nicht
    mehr als 10 % unter dem Fotomass (Median der guten Fotos); Pfeilspitze im Ziffernring (> ri), Vektor druckbar. Alt (Stand-Code): 0,59 statt 0,80 m, 1,52 statt 1,90 m
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_uhr_variante.py   (CPU, ~15 s: Teil 8 misst 18 echte Fotomasken)
"""
import os, sys
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import cv2
import uhren_wandbild as UW, uhr_variante as UV, bauteile as BT, relief_einsatz as RE
from pfade import temp_ordner

F = 0
D_MIN = 0.8 * 87 / 1000.0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def soll_v(richtung=1, h=340.0, m=190.0, hoehlung="innen"):
    """Bekannte Uhr wie Schwabentor f00 (Masse aus vektor_mass am Stand 1129): ra 2,51, ri 1,61."""
    return dict(richtung=richtung, ra=2.51, ri=1.61, band=dict(rand_aussen=0.09, rand_innen=0.05),
                ziffer=dict(r0=1.77, r1=2.36, b=0.09, wv=0.25, s=0.07),
                zeiger=dict(stunde_w=h, sonne_r=0.2, sonne_abstand=1.3, sonne_strahlen=0, sonne_r_strahl=0.2, minute_w=m, minute_r=1.5, gegen_r=0.9,
                            pfeil_b=0.32, pfeil_l=0.4, schaft_b=0.08, nabe_r=0.13,
                            mond=dict(x=float(np.sin(np.radians(h + 180)) * 0.95), y=float(np.cos(np.radians(h + 180)) * 0.95), r=0.3, hoehlung=hoehlung)))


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
    d = temp_ordner("test_uhr_variante_"); px = 0.0232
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
    print("1b Mond: Hoehlung aussen UND innen, Mitte folgt der Hoehlung (Nutzerfund 12.12.2026: Sichel im Modell nach innen offen, im Foto nach aussen)")
    for hoeh in ("aussen", "innen"):
        V = soll_v(1, hoehlung=hoeh); M, _ = maske_von(V, px); p = os.path.join(d, f"h_{hoeh}.npz"); npz_aus_maske(M, px, V["ra"], V["ri"], p)
        mo = (UW.vektor_mass(p) or {}).get("zeiger", {}).get("mond")
        soll = V["zeiger"]["mond"]; ab_ = lambda a, b: float(np.hypot(a["x"] - b["x"], a["y"] - b["y"]))
        pruef(mo is not None and mo["hoehlung"] == hoeh, f"Hoehlung {hoeh}: gemessen {mo and mo['hoehlung']}")
        pruef(mo is not None and ab_(mo, soll) < 0.12, f"Mondmitte {hoeh}: Abstand zur Soll-Mitte {mo and round(ab_(mo, soll), 3)} m (< 0,12)")
    for n in ("uhr_fotos_f00", "uhr_fotos_f01"):      # echte Masken (Nord/Sued), Foto zeigt die Sichel nach aussen offen (Nutzer 12.12.2026)
        mo = (UW.vektor_mass(os.path.join(HIER, "testdaten", n + ".npz")) or {}).get("zeiger", {}).get("mond")
        pruef(mo is not None and mo["hoehlung"] == "aussen", f"{n}: Hoehlung {mo and mo['hoehlung']} (Foto: aussen)")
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
    print("6 Ziffern bis an den Wulst, Pfeilspitze im Ziffernring (<= 10 % unter Soll)")
    V6 = soll_v(m=192.0); V6["ziffer"].update(r0=1.61 + 0.05, r1=2.51 - 0.09); V6["zeiger"].update(minute_r=1.95, pfeil_l=0.45, gegen_r=0.9)
    M6, _ = maske_von(V6, 0.01); p6 = os.path.join(d, "s6.npz"); npz_aus_maske(M6, 0.01, V6["ra"], V6["ri"], p6); W6 = UW.vektor_mass(p6)
    h_soll = V6["ziffer"]["r1"] - V6["ziffer"]["r0"]
    pruef(W6 is not None and W6["ziffer"]["hoehe"] >= 0.9 * h_soll, f"Zifferhoehe {W6 and W6['ziffer']['hoehe']} m >= 90 % von {h_soll:.2f} (Ziffern beruehren den Wulst)")
    pruef(W6 is not None and W6["zeiger"]["minute_r"] >= 0.9 * 1.95, f"Pfeilspitze {W6 and W6['zeiger']['minute_r']} m >= 90 % von 1,95 (reicht in den Ziffernring, ri 1,61)")
    print("7 punkte_mass: 3 Fotos verschiedener Uhrzeit + 1 Foto mit Spitze ueber einer Ziffer")
    fot = []
    for h_, m_ in ((340.0, 192.0), (40.0, 100.0), (250.0, 285.0), (20.0, 180.0)):
        Vk = soll_v(h=h_, m=m_); Vk["ziffer"].update(r0=1.66, r1=2.42); Vk["zeiger"].update(minute_r=1.95, pfeil_l=0.45, gegen_r=0.9); fot.append(maske_von(Vk, 0.01)[0])
    p7 = os.path.join(d, "s7.npz"); npz_aus_maske(fot[0], 0.01, 2.51, 1.61, p7); Z7 = dict(np.load(p7)); Nf = fot[0].shape[0]
    Z7.update(fotos_gold=np.packbits(np.array(fot, bool)), fotos_deckung=np.packbits(np.ones((len(fot), Nf, Nf), bool)), fotos_n=len(fot), fotos_N=Nf, fotos_px=0.01)
    np.savez_compressed(p7, **Z7); W7 = UW.vektor_mass(p7); P7 = (W7 or {}).get("punkte") or {}; w7 = (P7.get("werte") or {}).get("zeiger.minute_r") or {}
    pruef(len(P7.get("fotos_gut", [])) == 4, f"4 gute Fotos: {[g['foto'] for g in P7.get('fotos_gut', [])]}")
    pruef(w7.get("n", 0) >= 3 and abs((w7.get("wert") or 0) - 1.95) < 0.1, f"Pfeilspitze als Mehrheit: {w7.get('wert')} m aus {w7.get('n')} Fotos (Soll 1,95; je Foto {w7.get('je_foto')})")
    wz = (P7.get("werte") or {}).get("ziffer.r1") or {}
    pruef(wz.get("n", 0) >= 3 and abs((wz.get("wert") or 0) - 2.42) < 0.05, f"Ziffern-Aussenende als Mehrheit: {wz.get('wert')} m aus {wz.get('n')} Fotos (Soll 2,42)")
    print("8 echte Masken je Foto (Stand 1129 032940)")
    for f in ("f00", "f01"):
        p = os.path.join(HIER, "testdaten", f"uhr_fotos_{f}.npz"); W8 = UW.vektor_mass(p); P8 = (W8 or {}).get("punkte") or {}; we = P8.get("werte") or {}
        je = lambda k: [x for x in (we.get(k) or {}).get("je_foto", [])]
        h_f = float(np.median(je("ziffer.r1"))) - float(np.median(je("ziffer.r0"))) if je("ziffer.r1") else float("nan")
        pruef(W8 is not None and W8["ziffer"]["hoehe"] >= 0.9 * h_f, f"{f} Zifferhoehe Vektor {W8 and W8['ziffer']['hoehe']} m vs Fotomass {h_f:.3f} m ({len(P8.get('fotos_gut', []))} gute Fotos)")
        sp_ = we.get("zeiger.minute_r") or {}
        pruef(W8 is not None and sp_.get("wert") and W8["zeiger"]["minute_r"] >= 0.9 * sp_["wert"] and W8["zeiger"]["minute_r"] > W8["ri"],
              f"{f} Pfeilspitze Vektor {W8 and W8['zeiger']['minute_r']} m vs Fotomass {sp_.get('wert')} ({sp_.get('grund', '') or str(sp_.get('n')) + ' Fotos'}), ri {W8 and W8['ri']}")
        M8, _ = maske_von(W8, 0.01); D8 = UW.druck_pruefung(M8, 0.01, D_MIN, ri=W8["ri"]); pruef(D8["ok"], f"{f} Vektor neu druckbar: Inseln {D8['inseln']}, Stege {D8['steg_anteil']}, Zeigerteile {D8['zeiger_teile']}")
    print("8b Zeigerlaenge zeitunabhaengig (Nutzerbefund 11.12.2026: Zeiger viel zu klein; Kettenfotos Sued, 4 von 5 Fotos Spitze verdeckt/gekappt bei 1,56 m, 1 Foto frei 2,04 m)")
    W8b = UW.vektor_mass(os.path.join(HIER, "testdaten", "uhr_kette1211_f01.npz"))
    pruef(W8b is not None and W8b["zeiger"]["minute_r"] >= 1.95 and W8b["zeiger"]["minute_r"] > W8b["ri"] + 0.3, f"Sued Minutenzeiger {W8b and W8b['zeiger']['minute_r']} m >= 1,95 (laengster Fotowert statt gekappter Mehrheit 1,56), ri {W8b and W8b['ri']}")
    pruef(W8b is not None and W8b["zeiger"]["gegen_r"] >= 1.4, f"Sued Gegenzeiger {W8b and W8b['zeiger']['gegen_r']} m >= 1,4 (Fotos bis 1,57 m; Massliste-Tor 12.12.: Modell 0,0)")
    print("8c Mond-Messpfad (12.12.2026, Massliste-Tor 'Mond 0 Werte aus 0 Fotos' obwohl punkte_mass 3 Werte hatte): jeder Fotowert kommt mit Foto-ID beim Tor an")
    P8c = (W8b or {}).get("punkte") or {}; lu = {k_: (w_.get("n"), len(w_.get("je_foto_daten") or [])) for k_, w_ in (P8c.get("werte") or {}).items() if (w_.get("n") or 0) > len(w_.get("je_foto_daten") or [])}
    pruef(P8c.get("werte") and not lu, f"KLASSE stiller Eingabeverlust Messung -> Tor: kein Mass mit n > Zahl der je_foto_daten (Luecken {lu})")
    pruef(not P8c.get("messpfad_luecken"), f"punkte_mass meldet keine Messpfad-Luecke ({P8c.get('messpfad_luecken')})")
    import shutil; shutil.rmtree(d, True)
    print("9 Laufzeit (Befund LZ1 30.11.): Raster-Messbau aus dem frischen Stand statt dritter Generatorlauf")
    pruef(UV.alle_raster({"f0": {"uhren": [{}, {"variante": "raster"}]}}) and not UV.alle_raster({"f0": {"uhren": [{"variante": "vektor"}]}}),
          "alle_raster: fehlend/raster -> ja, eine Vektor-Uhr -> nein (Stand ist dann nicht der Raster-Bau)")
    import json; t9 = temp_ordner("uhr_lz1_")
    if True:
        od = os.path.join(t9, "modelle", "obj"); os.makedirs(od); stl = os.path.join(t9, "modelle", "stl", "obj.stl"); os.makedirs(os.path.dirname(stl))
        open(stl, "wb").write(b"STAND-RASTER")
        gen = f"echo x >> {t9}/aufrufe; printf \"BAU-$UHR_VARIANTE\" > {stl}"
        json.dump(dict(stl=stl, generator=gen), open(os.path.join(od, "objekt.json"), "w"))
        UV.messbauten(os.path.join(od, "objekt.json"), os.path.join(t9, "aus"), py="/bin/false", direkt=True, stand_ist_raster=True)
        n9 = len(open(os.path.join(t9, "aufrufe")).read().split()) if os.path.exists(os.path.join(t9, "aufrufe")) else 0
        r9 = open(os.path.join(t9, "aus", "raster.stl"), "rb").read() if os.path.exists(os.path.join(t9, "aus", "raster.stl")) else b""
        v9 = open(os.path.join(t9, "aus", "vektor.stl"), "rb").read() if os.path.exists(os.path.join(t9, "aus", "vektor.stl")) else b""
        pruef(n9 == 1 and r9 == b"STAND-RASTER" and v9 == b"BAU-vektor", f"stand_ist_raster: 1 Generatorlauf (war 2: {n9}), raster.stl = Stand ({r9!r}), vektor.stl gebaut ({v9!r})")
        os.remove(os.path.join(t9, "aufrufe")); open(stl, "wb").write(b"STAND-RASTER")
        UV.messbauten(os.path.join(od, "objekt.json"), os.path.join(t9, "aus2"), py="/bin/false", direkt=True)
        n9b = len(open(os.path.join(t9, "aufrufe")).read().split())
        pruef(n9b == 2 and open(os.path.join(t9, "aus2", "raster.stl"), "rb").read() == b"BAU-raster", f"ohne Schalter wie bisher: 2 Generatorlaeufe ({n9b}), Raster neu gebaut")
    print("10 Laufzeit (M2 10.12.: Stufe 149 s, Neubau ~37 s = derselbe Bau wie der Vektor-Messbau): kein Neubau, wenn der letzte Messbau der Endstand ist")
    if not hasattr(UV, "endstand"): pruef(False, "uhr_variante.endstand fehlt (alter Weg: Neubau nach jedem Vektor-Sieg)")
    else:
        t10 = temp_ordner("uhr_m2_"); od = os.path.join(t10, "modelle", "obj"); os.makedirs(od); os.makedirs(os.path.join(t10, "tools")); stl = os.path.join(t10, "modelle", "stl", "obj.stl")
        os.makedirs(os.path.dirname(stl)); open(stl, "wb").write(b"STAND-RASTER"); json.dump(dict(stl=stl, generator="false"), open(os.path.join(od, "objekt.json"), "w"))
        open(os.path.join(t10, "tools", "bauen_abnehmen.sh"), "w").write(f'echo "$UHR_VARIANTE" >> {t10}/aufrufe; printf "BAU-$UHR_VARIANTE" > {stl}\n')   # Generator-Attrappe (Kette: ohne --direkt)
        mi = {}; UV.messbauten(os.path.join(od, "objekt.json"), os.path.join(t10, "aus"), py="/bin/false", stand_ist_raster=True, info=mi)
        pruef(mi.get("zuletzt") == "vektor" and open(stl, "rb").read() == b"BAU-vektor", f"messbauten meldet die Variante auf der Platte: {mi.get('zuletzt')}")
        E0 = [dict(element="Uhr f0 (Durchmesser 5.00 m): Zifferblatt", variante="vektor", f1_vektor=None, f1_raster=None, d_aussen=5.0), dict(element="Uhr f9 x", f1_vektor=0.5), dict(element="Tor", u=1.5)]
        ej = os.path.join(od, "elemente.json"); json.dump(E0, open(ej, "w"), indent=1, ensure_ascii=False)
        neu_ = []; UV_neubau = UV.neubau; UV.neubau = lambda o: neu_.append(o) or 0
        try:
            Jv = {"f0": {"uhren": [{"variante": "vektor", "f1_vektor": 0.33, "f1_raster": 0.30}]}}
            r1 = UV.endstand(Jv, os.path.join(od, "objekt.json"), "vektor", True); E1 = json.load(open(ej))
            pruef(r1 == "kein_neubau" and not neu_ and E1[0]["f1_vektor"] == 0.33 and E1[0]["f1_raster"] == 0.30 and E1[1]["f1_vektor"] == 0.5 and E1[2] == E0[2],
                  f"Vektor gewinnt, Vektor-Messbau liegt auf der Platte -> KEIN Neubau ({r1}, Neubauten {len(neu_)}), f1 in den Uhr-Beleg (nur Uhr f0)")
            Jg = {"f0": {"uhren": [{"variante": "vektor"}]}, "f1": {"uhren": [{"variante": "raster"}]}}
            pruef(UV.endstand(Jg, os.path.join(od, "objekt.json"), "vektor", True) == "neubau" and len(neu_) == 1, "Gegenprobe gemischt (vektor + raster) -> Neubau")
            Jr = {"f0": {"uhren": [{"variante": "raster"}]}}
            pruef(UV.endstand(Jr, os.path.join(od, "objekt.json"), "vektor", True) == "neubau" and len(neu_) == 2, "Gegenprobe Raster gewinnt, Vektor lag zuletzt -> Neubau")
            pruef(UV.endstand(Jr, os.path.join(od, "objekt.json"), "raster", False) == "kein_neubau" and len(neu_) == 2, "Raster gewinnt, Raster-Messbau lag zuletzt -> kein Neubau (wie bisher)")
            os.environ["RCPARK_UHR_NEUBAU_IMMER"] = "1"
            pruef(UV.endstand(Jv, os.path.join(od, "objekt.json"), "vektor", True) == "neubau" and len(neu_) == 3, "RCPARK_UHR_NEUBAU_IMMER=1 -> alter Weg (Neubau)")
        finally: UV.neubau = UV_neubau; os.environ.pop("RCPARK_UHR_NEUBAU_IMMER", None)
        shutil.rmtree(t10, True)
    print("ERGEBNIS: " + ("alles gruen" if F == 0 else f"{F} FEHLER")); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
