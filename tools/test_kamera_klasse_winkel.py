#!/usr/bin/env python3
"""test_kamera_klasse_winkel.py - Kameraklasse ohne stillen Eingabeverlust + Winkelfehler-Klasse (17.12.2026, Fund kleinfehler auswahl2/kamera2, P0-C).

Befund (Zaehlbericht Doku/projekt/pipeline/dichte_wolke_lohnt_1217.md, K-Dateien schwabentor-1122):
  (A) 86 Kameras aus tools/kamera_verfeinern.py hatten KEIN sfm_guete (nie bewertet, weder rms noch n_beob) -> in jedem Leser 'ohne Klasse'.
      Erwartet: Kennzeichnung 'ungeprueft' mit den Zahlen der Wandpunkt-Reprojektion (rms_px, n_beob, winkel_mrad, quelle) - KEINE gut/grob-Klasse,
      weil die Wandpunkte aus dem MODELL gehoben sind (Eigenbezug, Lehre L-KG1).
  (B) 'gut' = feste Pixelgrenze 1,0 px: hochaufgeloeste Fotos mit kleinerem Winkelfehler galten als 'grob'. Erwartet: Zusatzfeld winkel_mrad, klasse_px (alt),
      klasse_winkel (Grenze WINKEL_GUT_MRAD = P90 der Pixel-'gut' = 0,58 mrad, Register). Schalter RCPARK_KAMERA_KLASSE_WINKEL Standard AUS = bitgleich alt.
Ohne GPU, < 5 s. Echte K-Dateien nur gelesen (fehlen sie, wird der Teil uebersprungen und gemeldet).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_kamera_klasse_winkel.py"""
import os, sys, json, glob, tempfile, io, contextlib, shutil
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ.pop("RCPARK_KAMERA_KLASSE_WINKEL", None)
import kamera_sfm_guete as KG

F = []


def pruef(ok, t):
    print(("    ok   " if ok else "FEHLER  ") + t)
    if not ok: F.append(t)


def mit_schalter(wert, fn):
    alt = os.environ.get("RCPARK_KAMERA_KLASSE_WINKEL")
    os.environ["RCPARK_KAMERA_KLASSE_WINKEL"] = wert
    try: return fn()
    finally:
        if alt is None: os.environ.pop("RCPARK_KAMERA_KLASSE_WINKEL", None)
        else: os.environ["RCPARK_KAMERA_KLASSE_WINKEL"] = alt


# ---- (A) kamera_verfeinern-Kamera (so wie k_schreiben sie bis 17.12. schrieb: kein sfm_guete)
kv = dict(rvec=[0, 0, 0], t=[0, 0, 5], f_px=2838.0, cx=2000, cy=1500, rest_px_median=9.0, inlier_je_wand={"1": 756, "2": 417}, vertrauen=True,
          quelle="kamera_verfeinern.py: 1173 Inlier auf 2 Waenden")
pruef(KG.klasse(kv) == "ungeprueft", f"A1 verfeinerte Kamera ohne sfm_guete -> 'ungeprueft' (ist {KG.klasse(kv)!r})")
e = KG.eintrag_wandpunkte(kv["rest_px_median"], 1173, kv["f_px"])
pruef(e.get("klasse") == "ungeprueft" and e.get("n_beob") == 1173 and abs(e.get("rms_px", 0) - 9.0) < 1e-6 and abs(e.get("winkel_mrad", 0) - 3.171) < 0.01
      and "wandpunkt" in e.get("quelle", "") and "L-KG1" in e.get("grund", ""), f"A2 eintrag_wandpunkte traegt rms/n_beob/winkel/quelle/grund ({e})")
pruef(mit_schalter("1", lambda: KG.klasse(kv)) == "ungeprueft", "A3 Schalter AN hebt 'ungeprueft' NICHT zu gut/grob (Eigenbezug bleibt)")
pruef(KG.klasse(dict(rvec=[0, 0, 0], t=[0, 0, 1], f_px=1000)) is None, "A4 Kamera ganz ohne Bewertung und ohne Wandpunkte bleibt None (kein Erfinden)")
pruef(KG.klasse(dict(kv, sfm_guete=e)) == "ungeprueft", "A5 nachgetragener Eintrag wird gelesen")

# ---- (B) Klassen aus rms/f
kp = KG.klassen(n_beob=500, rms=1.5, f_px=4000.0)        # 0,375 mrad: Pixel grob, Winkel gut
pruef(kp["klasse_px"] == "grob" and kp["klasse_winkel"] == "gut" and abs(kp["winkel_mrad"] - 0.375) < 1e-3, f"B1 hochaufgeloest 1,5 px / f 4000: px grob, winkel gut ({kp})")
kq = KG.klassen(n_beob=500, rms=0.9, f_px=1000.0)        # 0,9 mrad: Pixel gut, Winkel grob
pruef(kq["klasse_px"] == "gut" and kq["klasse_winkel"] == "grob", f"B2 kleines Bild 0,9 px / f 1000: px gut, winkel grob ({kq})")
for nb, r in ((100, 0.5), (500, 2.5)):
    ks = KG.klassen(n_beob=nb, rms=r, f_px=4000.0)
    pruef(ks["klasse_px"] == ks["klasse_winkel"] == "schlecht", f"B3 schlecht bleibt schlecht (n_beob {nb}, rms {r}): {ks}")
pruef(KG.klassen(n_beob=500, rms=1.5, f_px=None)["klasse_winkel"] is None, "B4 ohne Brennweite keine Winkelklasse (kein Raten)")

bu = dict(rvec=[0, 0, 0], t=[0, 0, 5], f_px=4000.0, rms_px=1.5, sfm_guete=dict(klasse="grob", n_beob=500), quelle="kameras_aus_buendel.py aus x; SfM-Pixel x 1.0000")
zu = dict(rvec=[0, 0, 0], t=[0, 0, 5], f_px=4000.0, sfm_guete=dict(klasse="grob", n_beob=500, rms_px=0.75), quelle="zusatz:/h (kameras_zusatz.py ...); Bildpixel x 2.0000")
pruef(KG.klasse(bu) == "grob" and KG.klasse(zu) == "grob", "B5 Schalter AUS: gespeicherte Klasse unveraendert (rueckwaertskompatibel)")
pruef(mit_schalter("1", lambda: KG.klasse(bu)) == "gut", "B6 Schalter AN: Buendelkamera 1,5 px / f 4000 -> gut (Winkel aus kamera.rms_px)")
pruef(abs(KG.winkel_mrad(zu) - 0.375) < 1e-3, f"B7 Zusatzkamera: rms in Netzpixeln x Bildfaktor 2 / f_px (ist {KG.winkel_mrad(zu)})")
pruef(mit_schalter("0", lambda: KG.klasse(bu)) == "grob", "B8 Schalter '0' = AUS")

# ---- Herleitung der Grenze (Register tools/schwellen_register.json, herleitung kamera_sfm_guete.winkel_grenze_aus_daten)
syn = [dict(rvec=[0, 0, 0], t=[0, 0, 1], f_px=1000.0, rms_px=0.1 * i / 10, sfm_guete=dict(klasse="gut", n_beob=500)) for i in range(1, 101)]
g = KG.winkel_grenze_aus_daten(syn)
pruef(g is not None and abs(g - 0.901) < 0.002, f"H1 P90 der Pixel-'gut' (synthetisch 0,01..1,0 px / f 1000 -> 0,901 mrad): {g}")
pruef(KG.winkel_grenze_aus_daten(syn[:5]) is None, "H2 < 20 Kameras -> keine Herleitung (None)")

# ---- Finder-Kameraquelle: Schalter AN laesst Winkel-'gut' durch, AUS bitgleich
import fotokanten_tor as FK
with tempfile.TemporaryDirectory() as T:
    os.environ["RCPARK_EINGABE_ZAEHLUNG"] = os.path.join(T, "ez.json")
    od = os.path.join(T, "modelle", "obj"); mp = os.path.join(od, "messprotokoll"); fd = os.path.join(T, "fotos")
    for d in (mp, fd, os.path.join(od, "audit")): os.makedirs(d)
    obj = dict(fotos_dir="fotos"); objp = os.path.join(od, "objekt.json"); json.dump(obj, open(objp, "w"))
    for nm, kk in (("a_gut", dict(bu, rms_px=0.5, sfm_guete=dict(klasse="gut", n_beob=500))), ("b_grob_winkelgut", bu), ("c_verfeinert", kv)):
        json.dump(dict(kamera=kk), open(os.path.join(mp, f"K-{nm}.json"), "w")); open(os.path.join(fd, nm + ".jpg"), "wb").write(b"x")
    with contextlib.redirect_stderr(io.StringIO()):
        aus = sorted(c["nr"] for c in FK.kameras_waehlen(objp, obj, T, 100)[0])
        an = sorted(c["nr"] for c in mit_schalter("1", lambda: FK.kameras_waehlen(objp, obj, T, 100)[0]))
    pruef(aus == ["a_gut"], f"F1 Schalter AUS: nur Pixel-'gut' ({aus})")
    pruef(an == ["a_gut", "b_grob_winkelgut"], f"F2 Schalter AN: Winkel-'gut' dazu, 'ungeprueft' bleibt draussen ({an})")
    os.environ.pop("RCPARK_EINGABE_ZAEHLUNG", None)

# ---- Messgeraet-Kennung: Schalter und kamera_sfm_guete.py gehen in finder_version ein (sonst stiller Pool-Wechsel, MM70)
import abweichungsfinder as AF_
fv0 = AF_.finder_version(HIER); fv1 = mit_schalter("1", lambda: AF_.finder_version(HIER))
pruef(fv0 != fv1, f"F3 finder_version Schalter 0 {fv0} != Schalter 1 {fv1}")
import pfade as _pf; _t = _pf.temp_ordner("kkw_")
for n_ in ("abweichungsfinder.py", "fotokanten_tor.py", "kamera_sfm_guete.py"): shutil.copy(os.path.join(HIER, n_), _t)
fa = AF_.finder_version(_t); open(os.path.join(_t, "kamera_sfm_guete.py"), "a").write("\nX_TEST = 1\n")
pruef(AF_.finder_version(_t) != fa, "F4 Code-Aenderung in kamera_sfm_guete.py wechselt finder_version")
shutil.rmtree(_t, ignore_errors=True)

# ---- Echte K-Dateien (nur lesen): keine Kamera mehr ohne Klasse/Kennzeichnung
WURZEL = os.path.dirname(HIER)
# Lebender Bestand = Verzeichnis mit den meisten K-Dateien (im Worktree liegen nur 22 eingecheckte Altkopien, der Pool steht im Haupt-Checkout, nicht in git)
kands = sorted((p for p in (os.path.join(WURZEL, "modelle/schwabentor-1122/messprotokoll"), "/home/oem/git/rc-park/modelle/schwabentor-1122/messprotokoll") if os.path.isdir(p)),
               key=lambda p: -len(glob.glob(os.path.join(p, "K-*.json"))))
if kands:
    import collections
    alt, neu = collections.Counter(), collections.Counter()
    for p in glob.glob(os.path.join(kands[0], "K-*.json")):
        try: k = json.load(open(p)).get("kamera")
        except Exception: continue
        if not isinstance(k, dict) or "rvec" not in k: continue
        alt[(k.get("sfm_guete") or {}).get("klasse") or "ohne"] += 1; neu[KG.klasse(k) or "ohne"] += 1
    print(f"    echte K-Dateien {kands[0]}: gespeichert {dict(alt)} -> gelesen {dict(neu)}")
    pruef(neu.get("ohne", 0) == 0, f"R1 echte K-Dateien: 0 Kameras ohne Klasse/Kennzeichnung (ist {neu.get('ohne', 0)})")
    an = collections.Counter(mit_schalter("1", lambda: [KG.klasse(json.load(open(p)).get("kamera") or {}) or "ohne" for p in glob.glob(os.path.join(kands[0], "K-*.json"))]))
    print(f"    Schalter AN: {dict(an)}")
else: print("    (echte K-Dateien schwabentor-1122 fehlen - Teil R uebersprungen)")

print(f"{'ROT' if F else 'GRUEN'}: {len(F)} Fehler")
sys.exit(1 if F else 0)
