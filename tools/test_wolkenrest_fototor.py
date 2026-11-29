#!/usr/bin/env python3
"""test_wolkenrest_fototor.py - Foto-Annahmeregel fuer Wolkenrest-Koerper (tools/wolkenrest_fotobeleg.py, bauteile.wolkenrest_koerper/fotokoerper_aus_wolkenlage,
tools/objekt_anlegen.py-Vorlage), 28.11.2026, < 20 s, nur CPU.

Synthetisch: Turm 8 x 8 x 20 m, Fassade f00 an x = 8 (o (8,0), d (0,1), n (1,0)). Wolken-Haufen (Masse absichtlich FALSCH gegenueber den Fotos):
  T1 Band z 10..10,5 Ausladung 0,6 ohne Foto-Bauteil              -> NICHT gebaut ('kein Fotomass'); GEGENPROBE alter Code (foto_tor=False, ohne Gestalt-Pflicht) baut es;
     T1b (29.11.2026 Quelle als Feld): mit Gestalt-Pflicht baut auch foto_tor=False nichts (Schritt zurueck, nicht_gebaut)
  T2 Band z 14,1..14,9 mit Foto-Gesims z 14..15 (5 Fotos)         -> 'ersetzt' (Foto-Bauteil baut linien_aus_json), Wolkenkoerper nicht gebaut
  T3 Band in der Ausschlusszone 'Vorbau'                         -> 'ausschluss'; Foto-Bauteil mit nur 2 Fotos zaehlt nicht
  T4 Kasten: Wolke y 2..5,3 / Front 2,4 / oben 6,3; Fotokante z 6,0 u 2..5 Ausladung 2,0 (5 Fotos) -> gebaut mit FOTOMASS (Front 2,0, oben 6,0), nicht Wolkenmass
  T5 Kasten ohne Fotokante (nur 2 Fotos / ausgeschlossene Kante) -> nicht gebaut; Gegenprobe alter Code baut ihn
  T6 Stab                                                        -> nie gebaut ('kein Fotomass'); Gegenprobe alter Code baut ihn
  T7 ohne linien_auto.json                                       -> nichts gebaut (Stufe fehlt)
  T8 Vorlage objekt_anlegen: neuer Generator ohne wolkenrest_koerper/dach_aus_profil, mit fotokoerper_aus_wolkenlage (gebaeude_aus_lod2 OFFEN, nur Hinweis)
  T9 Echtdaten Schwabentor-1122 (wenn vorhanden, nur lesend): die 6 angenommenen Baender + kasten0 haben KEIN Fotomass; band2 liegt an f00 (Nord), nicht an f01.
Aufruf: ~/.venvs/rcpark/bin/python -I tools/test_wolkenrest_fototor.py
"""
import sys, os, json, subprocess, shutil, copy
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from pfade import temp_ordner
import wolkenrest_fotobeleg as FB

F = []
def ok(b, t):
    if not b: F.append(t)

LIN = dict(fassaden=dict(f00=dict(o=[8, 0], d=[0, 1], n=[1, 0], zone=[0, 8, 0, 20], ausschluss=[[0.0, 8.0, 16.0, 19.0, "Vorbau mit Konsolen darunter (vorbauten_auto)"]],
           kanten=[dict(z=6.0, u0=2.0, u1=5.0, ausladung=2.0, fotos=5, aus=None), dict(z=3.0, u0=6.0, u1=7.5, ausladung=1.0, fotos=2, aus=None), dict(z=3.0, u0=6.0, u1=7.5, ausladung=1.0, fotos=9, aus="Ortsteine")],
           bauteile=[dict(typ="gesims", u0=0.0, u1=8.0, z0=14.0, z1=15.0, ausladung=0.8, fotos=5), dict(typ="band", u0=0.0, u1=8.0, z0=17.0, z1=17.4, ausladung=0.3, fotos=2)])))
def band(i, z0, z1, a): return dict(id=f"band{i}", form="band", punkte=500, angenommen=True, mass=dict(z0=z0, z1=z1, ausladung=a, c=[4, 4], grenzen=[8.0, 1.0, 8.0 + a, 7.0], rest=0.02))
def kasten(i, u0, u1, w1, z1): return dict(id=f"kasten{i}", form="kasten", punkte=300, angenommen=True, mass=dict(o=[8, 0], d=[0, 1], n=[1, 0], u0=u0, u1=u1, w0=0.0, w1=w1, z0=1.0, z1=z1, bis_boden=True, rest=0.01))
STAB = dict(id="stab0", form="stab", punkte=200, angenommen=True, mass=dict(x=4, y=4, z0=20, z1=24, r=0.15, profil=[[20, 0.15, 0], [24, 0.15, 0]], rest=0.01))


def main():
    L = LIN["fassaden"]
    b = FB.beleg(band(1, 10, 10.5, 0.6), L); ok(b["art"] == "kein" and "kein Fotomass" in b["grund"], f"T1 Band ohne Foto-Bauteil: {b}")
    b = FB.beleg(band(2, 14.1, 14.9, 0.5), L); ok(b["art"] == "ersetzt" and "gesims" in b["grund"], f"T2 Band mit Foto-Gesims: {b}")
    b = FB.beleg(band(3, 17.0, 17.4, 0.5), L); ok(b["art"] == "ausschluss" and "Vorbau" in b["grund"], f"T3 Band in Ausschlusszone / 2-Foto-Band zaehlt nicht: {b}")
    b = FB.beleg(kasten(0, 2.0, 5.3, 2.4, 6.3), L); q = b.get("mass") or {}
    ok(b["art"] == "foto" and abs(q.get("w1", 0) - 2.0) < 1e-6 and abs(q.get("z1", 0) - 6.0) < 1e-6 and abs(q.get("u1", 0) - 5.0) < 1e-6, f"T4 Kastenmass nicht aus der Fotokante: {b}")
    b = FB.beleg(kasten(1, 6.0, 7.5, 1.0, 3.0), L); ok(b["art"] == "kein", f"T5 Kasten mit 2-Foto-/ausgeschlossener Kante angenommen: {b}")
    b = FB.beleg(STAB, L); ok(b["art"] == "kein", f"T6 Stab: {b}")
    b = FB.beleg(band(1, 10, 10.5, 0.6), None); ok(b["art"] == "kein" and "fehlt" in b["grund"], f"T7 ohne linien_auto: {b}")
    # --- Bau (manifold) + Gegenprobe alter Code ---
    try:
        from manifold3d import Manifold as M
        import bauteile as BT
    except Exception as e:
        F.append(f"manifold/bauteile nicht importierbar ({e}) - mit ~/.venvs/rcpark/bin/python starten"); M = None
    T = temp_ordner("wr_fototor_")
    try:
        if M is not None:
            turm = M.cube((8, 8, 20)); v0 = turm.volume()
            def bau(haufen, lin=True, foto_tor=True, pflicht=None):
                # 29.11.2026 Quelle als Feld: GEGENPROBE alter Code = foto_tor=False OHNE die Gestalt-Pflicht (bauteile.GESTALT_SCHRITTE, __wrapped__)
                for f_ in ("koerper_auto.json", "linien_auto.json"):
                    if os.path.exists(os.path.join(T, f_)): os.remove(os.path.join(T, f_))
                json.dump(dict(haufen=haufen), open(os.path.join(T, "koerper_auto.json"), "w"))
                if lin: json.dump(LIN, open(os.path.join(T, "linien_auto.json"), "w"))
                f_ = BT.wolkenrest_koerper if (pflicht if pflicht is not None else foto_tor) else BT.wolkenrest_koerper.__wrapped__
                k, bel = f_(turm, os.path.join(T, "koerper_auto.json"), foto_tor=foto_tor); return k.volume() - v0, bel
            dv, bel = bau([band(1, 10, 10.5, 0.6)]); ok(abs(dv) < 1e-6 and "NICHT GEBAUT" in bel[0]["element"].upper(), f"T1 Bau: Band ohne Fotomass gebaut (dV {dv:.3f})")
            dv, bel = bau([band(1, 10, 10.5, 0.6)], foto_tor=False, pflicht=True)
            ok(abs(dv) < 1e-6 and any(b_.get("rolle") == "nicht_gebaut" for b_ in bel), f"T1b Gestalt-Pflicht: auch der alte Wolkenpfad (foto_tor=False) baut das Band NICHT (dV {dv:.3f}), Schritt zurueckgenommen")
            dv, _ = bau([band(1, 10, 10.5, 0.6)], foto_tor=False); ok(dv > 0.5, f"T1 GEGENPROBE alter Code baut das Wolkenband nicht (dV {dv:.3f}) - Test waere blind")
            dv, bel = bau([band(2, 14.1, 14.9, 0.5)]); ok(abs(dv) < 1e-6 and "ersetzt" in bel[0]["element"], f"T2 Bau: Wolkenband trotz Foto-Bauteil gebaut (dV {dv:.3f}) {bel}")
            dv, bel = bau([kasten(0, 2.0, 5.3, 2.4, 6.3)]); ok(abs(dv - 3.0 * 2.0 * 6.0) < 0.05 and "Fotokanten" in bel[0]["quelle"], f"T4 Bau: Kastenvolumen {dv:.3f} statt Fotomass 3 x 2 x 6 = 36 (Einbindung 5 cm liegt im Turm) {bel}")
            dv_alt, _ = bau([kasten(0, 2.0, 5.3, 2.4, 6.3)], foto_tor=False); ok(abs(dv_alt - dv) > 0.5, f"T4 GEGENPROBE: alter Code baut dasselbe Volumen ({dv_alt:.2f}) - Fotomass nicht unterscheidbar")
            dv, _ = bau([kasten(1, 6.0, 7.5, 1.0, 3.0)]); ok(abs(dv) < 1e-6, f"T5 Bau: Kasten ohne Fotokante gebaut (dV {dv:.3f})")
            dv, _ = bau([kasten(1, 6.0, 7.5, 1.0, 3.0)], foto_tor=False); ok(dv > 0.5, f"T5 GEGENPROBE alter Code baut den Kasten nicht (dV {dv:.3f})")
            dv, _ = bau([STAB]); ok(abs(dv) < 1e-6, f"T6 Bau: Stab gebaut (dV {dv:.3f})")
            dv, _ = bau([STAB], foto_tor=False); ok(dv > 0.05, f"T6 GEGENPROBE alter Code baut den Stab nicht (dV {dv:.3f})")
            dv, _ = bau([band(2, 14.1, 14.9, 0.5), kasten(0, 2.0, 5.3, 2.4, 6.3)], lin=False); ok(abs(dv) < 1e-6, f"T7 Bau ohne linien_auto.json: dV {dv:.3f}")
        # --- T8 Vorlage ---
        R = os.path.join(T, "repo"); os.makedirs(os.path.join(R, "tools")); shutil.copy(os.path.join(HIER, "objekt_anlegen.py"), os.path.join(R, "tools"))
        r = subprocess.run([sys.executable, "-I", os.path.join(R, "tools", "objekt_anlegen.py"), "testobj"], capture_output=True, text=True, cwd=R)
        g = open(os.path.join(R, "modelle", "testobj_gen.py")).read() if os.path.exists(os.path.join(R, "modelle", "testobj_gen.py")) else ""
        ok(r.returncode == 0 and g, f"T8 objekt_anlegen laeuft nicht: {r.stderr[-300:]}")
        ok("wolkenrest_koerper" not in g and "dach_aus_profil(" not in g and "fotokoerper_aus_wolkenlage" in g, "T8 Vorlage erbt noch Wolkengestalt (wolkenrest_koerper/dach_aus_profil) oder ruft die Foto-Regel nicht")
        if "gebaeude_aus_lod2(" in g: print("HINWEIS T8 OFFEN: Vorlage baut den Grundkoerper noch aus LoD2 (gebaeude_aus_lod2) - kein Grundkoerper aus Fotokanten vorhanden (Invariante 5 teilweise)")
    finally: shutil.rmtree(T, ignore_errors=True)
    # --- T9 Echtdaten (nur lesend) ---
    A = os.path.join(os.path.dirname(HIER), "modelle", "schwabentor-1122", "audit")
    if not os.path.exists(os.path.join(A, "linien_auto.json")): A = "/home/oem/git/rc-park/modelle/schwabentor-1122/audit"
    if os.path.exists(os.path.join(A, "koerper_auto.json")) and os.path.exists(os.path.join(A, "linien_auto.json")):
        L = FB.linien_laden(os.path.join(A, "linien_auto.json")); HH = {H["id"]: H for H in json.load(open(os.path.join(A, "koerper_auto.json")))["haufen"]}
        for i in ("band0", "band1", "band2", "band3", "band4", "band9", "kasten0"):
            if i in HH: b = FB.beleg(HH[i], L); ok(b["art"] in ("kein", "ausschluss"), f"T9 {i}: Fotomass gefunden? {b}")
        if "band2" in HH: F_ = FB.fassade_fuer(HH["band2"], L); ok(F_ and F_[0] == "f00", f"T9 band2 liegt nicht an f00: {F_}")
    else: print("HINWEIS T9: keine Schwabentor-1122-Daten - Echtdatenteil uebersprungen")
    for f in F: print("FEHLER", f)
    print(f"test_wolkenrest_fototor: {len(F)} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
