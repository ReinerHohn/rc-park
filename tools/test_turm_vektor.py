#!/usr/bin/env python3
"""Test tools/turm_vektor.py (30.11.2026): Turmkoerper nach dem V3-Rezept aus Foto-Messungen, synthetisch (10 x 12 m Turm, Wand bis 30 m, Zeltdach mit Knick).
  A Massliste: 4 belastbare Wandebenen -> Ecken = Ebenenschnitt (auf 1 mm), Wandkopf = Umgang z1, gueltig, jede Wand mit gestalt_quelle (gueltig, >= 3 Fotos).
  B ROT-Probe: Wand mit 50 Sweep-Punkten (nicht belastbar) -> gueltig=false + Fotoauftrag, KEIN Rueckfall-Wert.
  C Laser rot (dach_punkte.laser.rot): bleibt gueltig, Veto 'hoehe' in der Liste (formt nicht um) - Invariante 2.
  D Bau: dach_bauen.gebaeude_aus_lod2 delegiert und ruft den LoD2-Weg NICHT auf (_gebaeude_aus_lod2 wirft); Wandprisma = 1 Koerper, Volumen = Flaeche x Wandkopf;
    jede Wand-Beleg-Zeile hat gueltige gestalt_quelle (Quellen-Waechter gruen); Dach: Turm + Traufkasten + Ringe = 1 wasserdichter Koerper, Traufe ueber der Wand.
  E RCPARK_TURM_ALT=1 -> aktiv() None (Vergleichsschalter).
  H Paket A 06.12.2026 (Abweichungsfinder Flecken 1/6 Ost, ABW69 "dicker Traufkasten"): Umgang-Zeilenkante z1 0,93 m unter der Traufunterkante (Schwabentor 36,91 gegen
    37,75) -> KEIN schraeger Keil Wandkopf->Stirn mehr: Wandkopf = Untersicht (Traufecken - Stirn), umgang_oben traegt sie fuer bauteile.umgang_aus_json, Traufkasten an der
    halben Ausladung hoechstens Stirn + 1 cm dick (ROT-Probe alter Weg: Keil ~0,5 m). Luecke <= Stirn -> Wandkopf bleibt z1 (kein Eingriff).
  I Paket A2 06.12.2026: Stirnhoehe aus tools/traufband_kanten.py (Traufecke minus tiefste belegte Unterkante vor der Wand, Median >= 3 Waende), Untersicht = Median
    der Unterkanten (ROT-Probe ohne Datei: ANNAHME Druckmass 0,07); < 3 Waende -> ANNAHME bleibt.
  J Paket A3 06.12.2026: Dachfuss-Knick (turm_vektor.dachfuss_aus_kanten) nur aus >= 3 Waenden mit eindeutiger Lage neben der Dachgeraden UND zustimmenden
    Gratsilhouetten; ROT-Proben: Grat gerade / Tiefe mehrdeutig (Kante kann auf der geraden Flaeche liegen) -> kein Knick.
  K Paket A3: Laufgang-Rueckwand/Decke aus traufband_kanten -> massliste 'laufgang', dach_teile spart den Traufkasten hinter den Pfosten bis zur Decke aus.
  L P-A 11.12.2026 (ABW69): Stirn-Unterkante je Wand AN der Traufkante (|w - Traufring| <= STIRN_W_TOL, staerkste Stuetze, ohne Phasenzweifel) statt der
    tiefsten Kante; Traufkasten-Unterkante je Wand (ROT-Probe alter Weg: Phantom w 1,5 + ein Median fuer alle Waende); 1 Koerper.
rc 0 = alle bestanden."""
import os, sys, json, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import turm_vektor as TV, gestalt_quelle as GQ

F = 0


def pruef(ok, text):
    global F
    print(("OK   " if ok else "FEHL ") + text); F += 0 if ok else 1


def anlegen(d, punkte_f03=200000, laser_rot=False):
    A = os.path.join(d, "audit"); os.makedirs(A, exist_ok=True)
    # Turm x -5..5, y 0..12; Fassadenebenen 0,3 m ausserhalb, Fotokanten w = -0,3 (wie Schwabentor f00)
    E = [dict(id="f00_wand", art="wand", fassade="f00", o=[5.3, 6.0], n=[1.0, 0.0], zone=[-6, 6, 0, 30], kameras_aus_wahl=20),
         dict(id="f01_wand", art="wand", fassade="f01", o=[-5.3, 6.0], n=[-1.0, 0.0], zone=[-6, 6, 0, 30], kameras_aus_wahl=20),
         dict(id="f02_wand", art="wand", fassade="f02", o=[0.0, -0.3], n=[0.0, -1.0], zone=[-5, 5, 0, 30], kameras_aus_wahl=20),
         dict(id="f03_wand", art="wand", fassade="f03", o=[0.0, 12.3], n=[0.0, 1.0], zone=[-5, 5, 0, 30], kameras_aus_wahl=20)]
    json.dump(dict(ebenen=E), open(os.path.join(d, "ebenen.json"), "w"))
    W = [dict(id=e["id"], fassade=e["fassade"], alt_w=0.0, neu_w=-0.3, beleg=dict(w_fotokanten=-0.3, punkte=(punkte_f03 if e["fassade"] == "f03" else 150000), auf_ebene_anteil=0.8,
                                                                                    streuung=0.05, w_wolke=-0.3)) for e in E]
    json.dump(dict(waende=W), open(os.path.join(A, "wandlage_fotokanten.json"), "w"))
    ec = [[-6.0, -1.0, 31.0], [6.0, -1.0, 31.0], [6.0, 13.0, 31.0], [-6.0, 13.0, 31.0]]; ac = np.array([0.0, 6.0])
    ring = lambda s, z: [[ac[0] + s * (p[0] - ac[0]), ac[1] + s * (p[1] - ac[1]), z] for p in ec]
    PF = dict(gueltig=True, ecken=[dict(P=p, gueltig=True, fotos=[f"f{i}" for i in range(12)], rest_px=1.5) for p in ec], ringe=[ec, ring(0.66, 33.0), ring(0.3, 38.0)],
              profil=dict(knoten=[[1.0, 31.0], [0.66, 33.0], [0.3, 38.0]], modell="ein_knick"), rueckprojektion=dict(punktedach_m=0.6, bisher_m=1.3),
              laser=dict(median_m=1.2 if laser_rot else 0.1, tol_m=0.5, rot=laser_rot), wandecken=[])
    json.dump(dict(punkte_foto=PF), open(os.path.join(A, "dach_profil.json"), "w"))
    json.dump(dict(gefunden=True, z1_foto=30.0, fotos_gut=10, waende=[]), open(os.path.join(A, "umgang_auto.json"), "w"))
    oj = os.path.join(d, "objekt.json"); json.dump(dict(lod2=dict(id="X")), open(oj, "w")); return oj


def main():
    with tempfile.TemporaryDirectory() as d:
        oj = anlegen(d); T = TV.massliste(oj, os.path.join(d, "ebenen.json"))
        pruef(T["gueltig"], f"A gueltig ({T['grund']})")
        P = np.array(T.get("ecken") or [[0, 0]]); soll = np.array([[-5, 0], [5, 0], [5, 12], [-5, 12]], float)
        d_ = max(min(np.linalg.norm(P - q, axis=1)) for q in soll) if len(P) == 4 else 99
        pruef(d_ < 1e-3, f"A Ecken = Ebenenschnitt (max. Abweichung {d_:.4f} m)")
        pruef(abs(T["wandkopf"]["z"] - (31.0 - TV._druck_min())) < 1e-3 and abs((T.get("umgang_oben") or {}).get("z", 0) - T["wandkopf"]["z"]) < 1e-9
              and abs((T.get("umgang_oben") or {}).get("z1_foto", 0) - 30.0) < 1e-9,
              f"A/H Wandkopf = Untersicht der Traufe {T['wandkopf']['z']} (Umgang-Zeilenkante 30,0 liegt 0,93 m darunter), umgang_oben {T.get('umgang_oben')}")
        pruef(all(GQ.gueltig(w["gestalt_quelle"])[0] for w in T["waende"]), "A jede Wand mit gueltiger gestalt_quelle")
        pruef(not T["veto"], "A kein Veto bei Wolke = Fotokanten")
        json.dump(T, open(os.path.join(d, "audit", TV.DATEI), "w"))
        # D Bau
        import dach_bauen as DB
        alt = DB._gebaeude_aus_lod2
        def _verboten(*a, **k): raise AssertionError("LoD2-Weg aufgerufen")
        DB._gebaeude_aus_lod2 = _verboten
        try:
            k, bel, haupt = DB.gebaeude_aus_lod2(oj); ok_l = True
        except AssertionError: ok_l = False; k = None
        DB._gebaeude_aus_lod2 = alt
        pruef(ok_l, "D gebaeude_aus_lod2 delegiert, LoD2-Weg NICHT aufgerufen")
        if k is not None:
            vs = 10 * 12 * T["wandkopf"]["z"]
            pruef(len(k.decompose()) == 1 and abs(k.volume() - vs) < 0.5, f"D Wandprisma 1 Koerper, Volumen {k.volume():.1f} (soll {vs:.1f} = Flaeche x Wandkopf)")
            import quellen_waechter as QW
            rot = [b for b in bel if QW.pruefe_feld(b)]
            pruef(not rot, f"D Quellen-Waechter: Turm-Belege gruen ({[b['element'][:50] for b in rot]})")
            teile, rg, zo, bd = TV.dach_teile(T)
            from manifold3d import Manifold as M, OpType
            ganz = M.batch_boolean([k] + teile, OpType.Add)
            pruef(len(ganz.decompose()) == 1 and ganz.status().name == "NoError", f"D Turm + Traufkasten + Dach = 1 Koerper ({len(ganz.decompose())}), Status {ganz.status().name}")
            pruef(abs(zo - 38.0) < 1e-6 and all(GQ.gueltig(b["gestalt_quelle"])[0] for b in bd), f"D Dach oben z {zo}, Dach-Beleg mit gestalt_quelle")
            # H Traufkasten-Dicke an der halben Ausladung (Wand y 0, Traufe y -1): Schnitt x 0, y -0,5
            kas = teile[0]; sl = kas ^ M.cube((0.02, 0.02, 100.0)).translate((-0.01, -0.51, -10.0))
            dick = (sl.bounding_box()[5] - sl.bounding_box()[2]) if not sl.is_empty() else 0.0
            pruef(0 < dick <= TV._druck_min() + 0.01 + 1e-6, f"H Traufkasten an halber Ausladung {dick:.3f} m dick (<= Stirn {TV._druck_min():.2f} + 0,01; alter Keil Wandkopf->Stirn ~0,5 m)")
        os.environ["RCPARK_TURM_ALT"] = "1"; pruef(TV.aktiv(d) is None, "E RCPARK_TURM_ALT=1 -> alter Weg"); del os.environ["RCPARK_TURM_ALT"]
        pruef(TV.aktiv(d) is not None, "E ohne Schalter aktiv")
    with tempfile.TemporaryDirectory() as d:            # H Gegenprobe: Umgang-Oberkante liegt knapp (< Stirn) unter der Traufunterkante -> Wandkopf bleibt z1
        oj = anlegen(d); json.dump(dict(gefunden=True, z1_foto=30.9, fotos_gut=10, waende=[]), open(os.path.join(d, "audit", "umgang_auto.json"), "w"))
        T = TV.massliste(oj, os.path.join(d, "ebenen.json"))
        pruef(abs(T["wandkopf"]["z"] - 30.9) < 1e-9 and not T.get("umgang_oben"), f"H Luecke 0,03 m <= Stirn: Wandkopf = Umgang z1 {T['wandkopf']['z']}, kein umgang_oben")
    with tempfile.TemporaryDirectory() as d:            # I Paket A2: Stirn aus traufband_kanten (Traufecken 31,0; Stirn-Unterkante 30,75 an 3 Waenden, eine verrauscht 30,5)
        oj = anlegen(d); T0 = TV.massliste(oj, os.path.join(d, "ebenen.json"))
        kn = lambda z, w, v=-1, n=30: dict(z=z, w=w, vorzeichen=v, n_kam=n, belegt=True, sz=0.01)
        wd = [dict(seite="-y", o=[-5.0, 0.0], d=[1.0, 0.0], L=10.0, kameras=40, kanten=[kn(30.9, 0.8), kn(30.75, 0.95), kn(30.3, 0.1)]),
              dict(seite="+x", o=[5.0, 0.0], d=[0.0, 1.0], L=12.0, kameras=40, kanten=[kn(30.75, 1.0), kn(30.95, 1.2, v=1)]),
              dict(seite="+y", o=[5.0, 12.0], d=[-1.0, 0.0], L=10.0, kameras=12, kanten=[kn(30.5, 1.1, n=12)]),
              dict(seite="-x", o=[-5.0, 12.0], d=[0.0, -1.0], L=12.0, kameras=40, kanten=[kn(30.75, 0.9), kn(30.6, 0.2)])]
        json.dump(dict(waende=wd), open(os.path.join(d, "audit", "traufband_kanten.json"), "w")); T = TV.massliste(oj, os.path.join(d, "ebenen.json"))
        pruef(abs(T0["stirn_m"]["wert"] - TV._druck_min()) < 1e-3 and "ANNAHME" in T0["stirn_m"]["quelle"], f"I ROT-Probe ohne traufband_kanten: Stirn {T0['stirn_m']['wert']} ANNAHME")
        pruef(abs(T["stirn_m"]["wert"] - 0.25) < 1e-6 and abs(T["wandkopf"]["z"] - 30.75) < 1e-6 and abs(T["umgang_oben"]["z"] - 30.75) < 1e-6 and GQ.gueltig(T["stirn_m"]["gestalt_quelle"])[0],
              f"I Stirn aus Fotokanten {T['stirn_m']['wert']} (Soll 0,25 = Median 4 Waende), Wandkopf/Untersicht {T['wandkopf']['z']} (Soll 30,75), Quelle {T['stirn_m']['quelle'][:90]}")
        json.dump(dict(waende=wd[:2]), open(os.path.join(d, "audit", "traufband_kanten.json"), "w")); T2 = TV.massliste(oj, os.path.join(d, "ebenen.json"))
        pruef(abs(T2["stirn_m"]["wert"] - TV._druck_min()) < 1e-3 and "< 3" in T2["stirn_m"]["quelle"], f"I nur 2 Waende -> ANNAHME bleibt ({T2['stirn_m']['quelle'][:120]})")
    with tempfile.TemporaryDirectory() as d:            # L P-A 11.12.2026 (ABW69 dicker Traufkasten, Finder Ost #10/#12/#14, Nord #15/#16): Stirn je Wand aus der
        # Kante AN der Traufkante (|w - Traufring| <= STIRN_W_TOL, staerkste Rueckprojektions-Stuetze), nicht die tiefste: Schwabentor Nord nahm 37,67 bei w 1,50
        # (0,55 m VOR der Traufe, Stuetze 0,5) statt 37,89 bei w 0,94 (Stuetze 11,8) -> Median 0,31 m Stirn; Fotos (M-IMG_20261128_115723-002..004): Ost Traufkante
        # 37,69-37,78 ohne sichtbares Stirnbrett. Traufkasten-Unterkante je Ecke aus den angrenzenden Waenden.
        oj = anlegen(d)
        kn = lambda z, w, n=30, st=None, **kw: dict(z=z, w=w, vorzeichen=-1, n_kam=n, belegt=True, sz=0.01, sw=0.02, **(dict(stuetze=st) if st is not None else {}), **kw)
        wd = [dict(seite="-y", o=[-5.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], L=10.0, kameras=40, kanten=[kn(30.75, 0.97, st=12.0), kn(30.62, 1.52, st=0.5)]),
              dict(seite="+x", o=[5.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], L=12.0, kameras=40, kanten=[kn(30.93, 0.95, st=11.0), kn(30.66, 1.5, st=0.6)]),
              dict(seite="+y", o=[5.0, 12.0], d=[-1.0, 0.0], n=[0.0, 1.0], L=10.0, kameras=40, kanten=[kn(30.75, 1.0, st=5.0), kn(30.5, 1.05, st=1.0, phasen_instabil=True)]),
              dict(seite="-x", o=[-5.0, 12.0], d=[0.0, -1.0], n=[-1.0, 0.0], L=12.0, kameras=40, kanten=[kn(30.75, 0.95, st=4.0), kn(30.6, 1.04, st=1.4, tiefe_phasen_uneinig=True)])]
        json.dump(dict(waende=wd), open(os.path.join(d, "audit", "traufband_kanten.json"), "w")); T = TV.massliste(oj, os.path.join(d, "ebenen.json"))
        je = T["stirn_m"]["je_wand"]
        pruef(abs(je.get("-y", {}).get("z_unterkante", 0) - 30.75) < 1e-6 and abs(je.get("+x", {}).get("z_unterkante", 0) - 30.93) < 1e-6
              and abs(je.get("+y", {}).get("z_unterkante", 0) - 30.75) < 1e-6 and abs(je.get("-x", {}).get("z_unterkante", 0) - 30.75) < 1e-6,
              f"L Stirn-Unterkante je Wand an der Traufkante (Soll -y/+y/-x 30,75, +x 30,93; Phantome vor der Traufe / instabil / Tiefe uneinig verworfen): "
              f"{ {s_: v.get('z_unterkante') for s_, v in je.items()} }")
        from manifold3d import Manifold as M
        kas = TV.dach_teile(T)[0][0]
        def unterkante(x, y):
            sl = kas ^ M.cube((0.04, 0.04, 100.0)).translate((x - 0.02, y - 0.02, -10.0))
            return sl.bounding_box()[2] if not sl.is_empty() else None
        zu_px, zu_my = unterkante(5.9, 6.0), unterkante(0.0, -0.9)          # +x Wandmitte bzw. -y Wandmitte, knapp hinter der Stirn (Ausladung 1,0)
        pruef(zu_px is not None and zu_my is not None and zu_px > zu_my + 0.08 and zu_px >= 30.80 and abs(zu_my - 30.75) <= 0.06,
              f"L Traufkasten-Unterkante je Wand: +x {zu_px} (Foto 30,93, ROT alter Weg 30,75 = Median ueberall), -y {zu_my} (Foto 30,75)")
        from manifold3d import OpType
        tl = TV.dach_teile(T)[0]; ganz = M.batch_boolean([TV.wand_teil(T)] + tl, OpType.Add)
        pruef(len(ganz.decompose()) == 1 and ganz.status().name == "NoError", f"L Turm + Traufkasten je Wand + Dach = 1 Koerper ({len(ganz.decompose())})")
    with tempfile.TemporaryDirectory() as d:            # J Paket A3: Dachfuss-Knick (s 0,9, z 31,40 = 0,19 m unter der Geraden Traufe->Ring 1) aus traufband_kanten + Gratfaechern
        oj = anlegen(d); A_ = os.path.join(d, "audit"); DPJ = json.load(open(os.path.join(A_, "dach_profil.json")))
        kn = lambda z, w, n=36, **kw: dict(z=z, w=w, vorzeichen=-1, n_kam=n, belegt=True, sz=0.01, sw=0.02, **kw)
        wd = lambda k_y, k_px, k_mx: [dict(seite="-y", o=[-5.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], L=10.0, kameras=40, kanten=k_y),
                                      dict(seite="+x", o=[5.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], L=12.0, kameras=40, kanten=k_px),
                                      dict(seite="-x", o=[-5.0, 12.0], d=[0.0, -1.0], n=[-1.0, 0.0], L=12.0, kameras=40, kanten=k_mx)]
        knick = wd([kn(31.40, 0.3)], [kn(31.40, 0.4)], [kn(31.40, 0.4)])
        fa_knick = [[s_, float(np.interp(s_, [0.66, 0.9, 1.0], [33.0, 31.40, 31.0])), 100, 0.2] for s_ in np.arange(0.66, 1.0001, 0.025)]
        fa_gerade = [[s_, float(np.interp(s_, [0.66, 1.0], [33.0, 31.0])), 100, 0.2] for s_ in np.arange(0.66, 1.0001, 0.025)]
        def lauf(waende, faecher):
            DPJ["punkte_foto"]["profil"]["faecher"] = faecher; json.dump(DPJ, open(os.path.join(A_, "dach_profil.json"), "w"))
            json.dump(dict(waende=waende), open(os.path.join(A_, "traufband_kanten.json"), "w")); return TV.massliste(oj, os.path.join(d, "ebenen.json"))
        T = lauf(knick, fa_knick); R = T["dach"]["ringe"]
        pruef(len(R) == 4 and abs(R[1][0][2] - 31.40) < 1e-6 and abs(T["dachfuss"]["knick"][0] - 0.9) < 0.02 and T["gueltig"],
              f"J Dachfuss-Knick aus 3 Waenden + Grat: Ringe {len(R)}, Knick {T['dachfuss'].get('knick')} (Soll s 0,9 z 31,40) - {T['dachfuss'].get('grund')}")
        from manifold3d import Manifold as M, OpType
        teile, rg, zo, bd = TV.dach_teile(T); ganz = M.batch_boolean([TV.wand_teil(T)] + teile, OpType.Add)
        pruef(len(ganz.decompose()) == 1 and len(rg) == 4, f"J Dach mit Fussknick = 1 Koerper ({len(ganz.decompose())}), Ringe {len(rg)}")
        T = lauf(knick, fa_gerade)
        pruef(len(T["dach"]["ringe"]) == 3 and T["dachfuss"]["knick"] is None and "Gratprofil" in (T["dachfuss"].get("grund") or ""),
              f"J ROT-Probe Gratsilhouetten gerade -> kein Knick ({T['dachfuss'].get('grund')})")
        mehr = wd([kn(31.40, 0.3, w_bereich=[-0.2, 0.9], tiefe_mehrdeutig=True)], [kn(31.40, 0.4, w_bereich=[-0.4, 0.45], tiefe_mehrdeutig=True)], [kn(31.40, 0.4)])
        T = lauf(mehr, fa_knick)
        pruef(T["dachfuss"]["knick"] is None and T["dachfuss"]["je_wand"]["-y"]["beleg"] is False,
              f"J ROT-Probe Tiefe mehrdeutig (Kante kann auf der Geraden liegen, Schwabentor Ost 38,35 w -0,13..0,93) -> kein Knick ({T['dachfuss'].get('grund', '')[:100]})")
    with tempfile.TemporaryDirectory() as d:            # K Paket A3: Laufgang-Decke ueber dem Wandkopf (Rueckwand-Kante w -1,2 bis z 31,0) -> Traufkasten hinter den Pfosten ausgespart
        oj = anlegen(d); A_ = os.path.join(d, "audit"); json.dump(dict(gefunden=True, z0=29.0, z1_foto=30.0, fotos_gut=10, waende=[]), open(os.path.join(A_, "umgang_auto.json"), "w"))
        kn = lambda z, w, v=-1, n=30: dict(z=z, w=w, vorzeichen=v, n_kam=n, belegt=True, sz=0.01, sw=0.02)
        def wd(rueck): return [dict(seite=s_, o=o_, d=d_, L=L_, kameras=40, kanten=[kn(30.75, 0.95)] + ([kn(31.0, -1.2, v=1)] if rueck else []))
                               for s_, o_, d_, L_ in (("-y", [-5.0, 0.0], [1.0, 0.0], 10.0), ("+x", [5.0, 0.0], [0.0, 1.0], 12.0), ("+y", [5.0, 12.0], [-1.0, 0.0], 10.0), ("-x", [-5.0, 12.0], [0.0, -1.0], 12.0))]
        from manifold3d import Manifold as M
        def kasten(rueck):
            json.dump(dict(waende=wd(rueck)), open(os.path.join(A_, "traufband_kanten.json"), "w")); T = TV.massliste(oj, os.path.join(d, "ebenen.json"))
            tl_ = TV.dach_teile(T)[0]; k_ = tl_[0]
            for q in tl_[1:]: k_ = k_ + q
            return T, k_
        voll = lambda k, x, y, z: (k ^ M.cube((0.04, 0.04, 0.04)).translate((x - 0.02, y - 0.02, z - 0.02))).volume() > 1e-6
        T0, k0 = kasten(False); T1, k1 = kasten(True)
        pruef(voll(k0, 0.0, 0.8, 30.9) and not T0.get("laufgang"), "K ROT-Probe ohne Rueckwand-Kante: Traufkasten voll bis zum Wandkopf (Decke = Untersicht)")
        pruef(T1.get("laufgang") and not voll(k1, 0.0, 0.8, 30.9) and voll(k1, 0.0, 1.5, 30.9) and voll(k1, 0.0, 0.1, 30.9) and voll(k1, 0.0, 0.8, 31.1),
              f"K Laufgang-Decke 31,0 hinter den Pfosten ausgespart (w -1,2..-0,3), Balken ueber den Pfosten und Kasten darueber bleiben ({(T1.get('laufgang') or {}).get('tiefe')})")
    with tempfile.TemporaryDirectory() as d:
        oj = anlegen(d, punkte_f03=50); T = TV.massliste(oj, os.path.join(d, "ebenen.json"))
        pruef(not T["gueltig"] and any("f03" in f for f in T["fotoauftrag"]), f"B ROT-Probe: Wand f03 nicht belastbar -> ungueltig + Fotoauftrag ({T['grund']})")
    with tempfile.TemporaryDirectory() as d:
        oj = anlegen(d, laser_rot=True); T = TV.massliste(oj, os.path.join(d, "ebenen.json"))
        pruef(T["gueltig"] and any(v["art"] == "hoehe" for v in T["veto"]), "C Laser rot -> Veto rot, Dach bleibt gueltig (formt nicht, entscheidet nicht)")
    # F Relief nur Steinoberflaeche: Platte mit 0,5-m-Sprung (Raster als Gestalt) wird mit stein_max auf Putz +- 0,07 m begrenzt
    with tempfile.TemporaryDirectory() as d:
        import relief_einsatz as RE
        rel = np.zeros((40, 40)); rel[10:30, 10:30] = 0.5; rel[5:8, 5:8] = 0.03
        p = os.path.join(d, "r.npz"); np.savez(p, rel=rel, a=np.array([0.0, 0.0]), t=np.array([1.0, 0.0]), n=np.array([0.0, -1.0]), u0=0.0, z0=0.0, px=0.1, putz_niveau_m=0.0)
        def tiefe_vor(m):
            V = np.asarray(m.to_mesh().vert_properties)[:, :3]; return float((-V[:, 1]).max())
        alt = tiefe_vor(RE.koerper(p, tiefe=0.2, rand_auslauf=False, kontur=False)); neu = tiefe_vor(RE.koerper(p, tiefe=0.2, rand_auslauf=False, kontur=False, stein_max=TV.stein_max()))
        pruef(alt > 0.45 and neu <= TV.stein_max() + 0.006, f"F Relief: Vorstand ohne Grenze {alt:.3f} m (ROT-Probe), mit stein_max {neu:.3f} m (<= {TV.stein_max():.3f} + Sockel)")
    # G Massstab-Probe (Schild k) mit Wolken-Gegenprobe im selben Rahmen
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "audit"))
        json.dump(dict(gueltig=True, klasse_eindeutig=True, k=0.97, k_unsicherheit=0.01, quelle="test"), open(os.path.join(d, "audit", "normteil_massstab.json"), "w"))
        def hg(foto, wolke): json.dump(dict(hoehen_laser=[40.0], tol_m=0.5, trennung=dict(text=f"Massstabprobe: Wolke {wolke:+.2f} m am Laser (belegt); reiner Hoehenversatz dz {foto:+.2f} m (Rest rms 0.1 m)")), open(os.path.join(d, "audit", "hoehe_gegen_dom1.json"), "w"))
        hg(1.2, 0.1); a = TV.massstab_probe(d, {})
        hg(0.0, 0.1); b = TV.massstab_probe(d, {})
        pruef(a["urteil"] == "schild" and a["befund_wolke"] and b["urteil"] != "schild" and "Normteil-Schild" in a["massstab_quelle"],
              f"G Massstab: Fotodach x k am Laser -> {a['urteil']} (Wolke nur Befund); Fotodach schon am Laser, k wuerde es 1,2 m senken (ROT-Probe) -> {b['urteil']}")
    print("ERGEBNIS:", "alle bestanden" if F == 0 else f"{F} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
