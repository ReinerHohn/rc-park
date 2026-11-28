#!/usr/bin/env python3
"""test_seiten_luecken_stand.py - seiten_luecken UEBERSPRINGEN bei unveraenderten Eingaben + 'kein messbarer Gewinn' im Vorlauf (tools/seiten_luecken_stand.py;
1122zb/zd/ze/zf: 280 min, immer rc 3, 0-1 neue Kamera). Verwandt/Vorlaeufer: tools/test_seiten_wiederholung.py, tools/test_code_stand.py.
Synthetisch (objekt.json, Fotoordner, SfM-*.bin, fassaden.json, tools-Kopie): gleicher Stand + kein Gewinn -> uebersprungen, Bericht des Vorlaufs zurueck.
Rote Proben (muss NEU rechnen): Foto dazu, Buendel geaendert, Wand verschoben, Werkzeug geaendert (Code-Stand), Vorlauf MIT Gewinn, Download-Frische abgelaufen,
SEITEN_NEU=1, RCPARK_DOWNLOAD_FRISCH_H=0, Code-Staende per ketten_probe marken verstellt (Szenario 2 des Probelaufs). Standard der Frische = seiten_luecken.py.
Kette (Quelltext): uebersprungen -> kein lauf(seiten_luecken), keine seiten_wiederholen, Zeile 'uebersprungen: Eingaben unveraendert' ins Log."""
import os, re, sys, json, time, shutil, tempfile
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import seiten_luecken_stand as SLS
F_ = 0
def pruef(b, t):
    global F_
    print(("  ok   " if b else "  FEHLER ") + t)
    if not b: F_ += 1
for k in ("SEITEN_NEU", "RCPARK_DOWNLOAD_FRISCH_H"): os.environ.pop(k, None)
td = __import__("pfade").temp_ordner(prefix="slstand_"); W = os.path.join(td, "tools"); os.makedirs(W)
for n in ("code_stand.py",): shutil.copy(os.path.join(HIER, n), W)
open(os.path.join(W, "seiten_luecken.py"), "w").write('NACHHOL_WERKZEUGE = ("seiten_luecken.py", "nachholen.py")\n')
for n in ("nachholen.py",) + SLS.GEWINN_WERKZEUGE: open(os.path.join(W, n), "w").write("X = 1\n")
fd = os.path.join(td, "daten", "o", "fotos"); os.makedirs(fd); sp = os.path.join(td, "sparse"); os.makedirs(sp); fo = os.path.join(td, "fassade"); os.makedirs(fo)
for i in range(3): open(os.path.join(fd, f"b{i}.jpg"), "wb").write(b"x" * (10 + i))
for n in ("cameras.bin", "images.bin", "points3D.bin"): open(os.path.join(sp, n), "wb").write(n.encode() * 10)
fj = lambda dz: json.dump(dict(fassaden=[dict(id="f00", n=[1, 0], d=[0, 1], o=[0, 0], u=[-5, 5], z=[0, 20 + dz], fotos={})]), open(os.path.join(fo, "fassaden.json"), "w"))
fj(0); OJ = os.path.join(td, "objekt.json"); json.dump(dict(fotos_dir="daten/o/fotos", rahmen=dict(x=1), name="Tor"), open(OJ, "w"))
ST = os.path.join(td, "seiten_luecken_stand.json"); BER = dict(waende=[dict(nr=2, abdeckung=0.4)], ungesehen=[], teilweise=[2], _rc=3)
E = lambda: SLS.eingaben(OJ, fo, sp, root=td, wurzel=W)

e0 = E(); SLS.merken(ST, e0, e0, 3, BER, True)
u, g, b = SLS.entscheiden(ST, E()); pruef(u and b == BER and g.startswith("uebersprungen: Eingaben unveraendert"), f"gruen: gleiche Eingaben + kein Gewinn -> uebersprungen, Bericht zurueck ({g[:70]})")
def rot(aendern, zurueck, text, teil):
    aendern(); u, g, _ = SLS.entscheiden(ST, E()); zurueck()
    pruef(not u and teil in g, f"rot: {text} -> neu ({g[:90]})")
rot(lambda: open(os.path.join(fd, "neu.jpg"), "wb").write(b"y"), lambda: os.remove(os.path.join(fd, "neu.jpg")), "Foto dazu", "fotos")
rot(lambda: open(os.path.join(sp, "images.bin"), "ab").write(b"z"), lambda: open(os.path.join(sp, "images.bin"), "wb").write(b"images.bin" * 10), "Buendel geaendert", "buendel")
rot(lambda: fj(0.5), lambda: fj(0), "Wand verschoben", "waende")
rot(lambda: open(os.path.join(W, "nachholen.py"), "w").write("X = 2\n"), lambda: open(os.path.join(W, "nachholen.py"), "w").write("X = 1\n"), "Nachhol-Werkzeug geaendert", "code")
rot(lambda: open(os.path.join(W, "seiten_wiederholung.py"), "w").write("X = 2\n"), lambda: open(os.path.join(W, "seiten_wiederholung.py"), "w").write("X = 1\n"), "Gewinn-Werkzeug geaendert", "code")
u, _, _ = SLS.entscheiden(ST, E()); pruef(u, "nach dem Zuruecksetzen wieder uebersprungen (Teil-Hashes stabil)")
os.environ["SEITEN_NEU"] = "1"; u, g, _ = SLS.entscheiden(ST, E()); os.environ.pop("SEITEN_NEU"); pruef(not u and "SEITEN_NEU" in g, "rot: SEITEN_NEU=1 erzwingt")
os.environ["RCPARK_DOWNLOAD_FRISCH_H"] = "0"; u, g, _ = SLS.entscheiden(ST, E()); os.environ.pop("RCPARK_DOWNLOAD_FRISCH_H"); pruef(not u and "Frische" in g, "rot: RCPARK_DOWNLOAD_FRISCH_H=0 -> immer neu")
u, g, _ = SLS.entscheiden(ST, E(), jetzt=time.time() + 25 * 3600); pruef(not u and "Frische 24 h" in g, f"rot: Vorlauf 25 h alt >= Download-Frische -> neu ({g[:60]})")
SLS.merken(ST, e0, e0, 3, BER, False); u, g, _ = SLS.entscheiden(ST, E()); pruef(not u and "kein messbarer Gewinn" in g, "rot: Vorlauf ohne Urteil 'kein Gewinn' (z. B. Gewinn/Wiederholung) -> neu")
# Stand nach dem Lauf (z. B. neue K-Dateien) zaehlt auch: schluessel_nach
SLS.merken(ST, dict(schluessel="vorher", teile={}), e0, 3, BER, True); u, _, _ = SLS.entscheiden(ST, E()); pruef(u, "gleich dem Stand NACH dem Vorlauf -> uebersprungen")
# Probelauf Szenario 2: marken verstellt alle Hex-Staende einer *stand.json -> neu
SLS.merken(ST, e0, e0, 3, BER, True); import ketten_probe as KP
S = json.load(open(ST)); w_ = []; json.dump(KP._verstellen(S, w_, alle=True), open(ST, "w")); u, g, _ = SLS.entscheiden(ST, E())
pruef(w_ and not u, f"rot: ketten_probe marken verstellt den Stand ({len(w_)} Werte) -> neu rechnen")
# Standard der Frische = seiten_luecken.py
q = open(os.path.join(HIER, "seiten_luecken.py")).read(); m = re.search(r"RCPARK_DOWNLOAD_FRISCH_H:-(\d+)", q)
pruef(m and float(m.group(1)) == SLS.frisch_h(), f"Download-Frische {SLS.frisch_h():g} h = Standard in seiten_luecken.py ({m and m.group(1)})")
pruef(set(SLS.nachhol_werkzeuge(HIER)) >= {"seiten_luecken.py", "zusatzfotos_registrieren.py"}, "NACHHOL_WERKZEUGE aus seiten_luecken.py gelesen (ohne Import)")
# Kette (Quelltext)
s = open(os.path.join(HIER, "gesamtkette.py")).read(); i = s.find("SLS.entscheiden(sls_"); j = s.find('lauf(B, "seiten_luecken"', i); k = s.find("if ueb_:", i)
pruef(0 < i < k < j and "uebersprungen=grund_sl" in s[k:j] and "L_.write" in s[k:j], "gesamtkette: Entscheid vor dem Lauf, uebersprungen -> Notiz + Logzeile statt lauf()")
pruef("not ueb_ and not TEILLAUF and seiten_wiederholen(" in s and "SLS.merken(sls_" in s, "gesamtkette: uebersprungen -> keine Gewinn-Probe; nach echtem Lauf Stand gemerkt")
pruef('"uebersprungen: Eingaben unveraendert' in open(os.path.join(HIER, "seiten_luecken_stand.py")).read(), "Logzeile 'uebersprungen: Eingaben unveraendert'")
shutil.rmtree(td, ignore_errors=True)
print(f"test_seiten_luecken_stand: {F_} Fehler"); sys.exit(1 if F_ else 0)
