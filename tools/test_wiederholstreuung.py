#!/usr/bin/env python3
"""test_wiederholstreuung.py - Urteil "besser / GLEICH (im Rauschen) / schlechter" nur ueber der gemessenen Streuung (tools/wiederholstreuung.py,
Einbau tools/konvergenz.py; Analyse 25.11.2026 Laeufe 1122zd/ze/zf).
ROTE PROBEN (alte Regel muss hier versagen): (1) Hoehensitz streut bei GLEICHEM STL je Seite bis 0,05, dann +0,03 -> alte feste Schwelle 2 pp sagt
'steigt', neue Regel GLEICH (im Rauschen). (2) Reihe zd -> ze (gleicher Stand) -> zf flach: alte Reihe zaehlt drei Laeufe und sagt PLATEAU, neue fasst
den gleichen Stand zusammen -> 'Reihe zu kurz'. (3) Bauteil mit 2 Fotos und -0,14: alte Regel 'faellt', neue 'nicht messbar'. (4) grobes F1 ohne
Abstand zu seiner Nullkontrolle wird im naechsten Lauf uebersprungen (Status 'uebersprungen', Grund in grob_zeile), --grob an erzwingt, Nachpruefung.
Kein Rechenlauf (--lesen/--fein-json, STL fehlt), CPU < 20 s. Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_wiederholstreuung.py
"""
import sys, os, json, io, contextlib, math
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner
import wiederholstreuung as WS
import konvergenz as KV

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


print("1. k, Bootstrap, Vergleich")
pruef(WS.k_faktor(4) == 2.776 and WS.k_faktor(11) == 2.228 and WS.k_faktor(500) == 1.96 and WS.k_faktor(0) is None, "k = t-Quantil 0,975 (df 4 -> 2,776; Zwischenwert -> kleinerer df)")
d = [0.01, -0.02, 0.03, 0.0, -0.01]
pruef(WS.bootstrap_se(d) == WS.bootstrap_se(d) and WS.bootstrap_se(d) > 0 and WS.bootstrap_se([0.1]) is None, "Bootstrap reproduzierbar (fester Seed), < 2 Werte -> None")
# Wiederholstreuung wie 1122 Hoehensitz: gleicher STL, Seiten 0,0004 / 0,0385 / 0,0506 / 0,0325 auseinander
rep = [dict(lauf="zd", stl_sha="A", seiten={g: dict(hoehensitz=v) for g, v in zip("abcd", (0.3287, 0.2744, 0.2602, 0.1268))}),
       dict(lauf="ze", stl_sha="A", seiten={g: dict(hoehensitz=v) for g, v in zip("abcd", (0.3283, 0.2359, 0.2096, 0.1593))})]
W = WS.streuung_wiederholung(rep, KV.auszug_seite("hoehensitz"))
pruef(W and W["m"] == 4 and abs(W["sigma"] - 0.0357) < 5e-4, f"Wiederholstreuung gepoolt ueber 4 Seiten = 0,036 ({W and W['sigma']})")
v = WS.vergleich(0.3283, 0.3578, W)
alt_steigt = (0.3578 - 0.3283) > KV.SCHWELLE                       # alte Regel: fester Gewinn 2 pp
pruef(alt_steigt and v["urteil"] == WS.GLEICH, f"ROT alt: Hoehensitz +0,03 'steigt' (2 pp); neu GLEICH (im Rauschen) (Schwelle {v.get('schwelle')})")
pruef(WS.vergleich(0.30, 0.45, W)["urteil"] == WS.BESSER and WS.vergleich(0.30, 0.15, W)["urteil"] == WS.SCHLECHTER, "+-0,15 > k x Streuung -> besser / schlechter")
pruef(WS.vergleich(0.30, 0.45, None)["urteil"] == WS.NICHT, "ohne Paar gleichen Stands und ohne Einzelwerte: nicht messbar (kein Urteil ohne Rauschen)")
a = (0.6, {"p": 0.60, "q": 0.52}); b = (0.458, {"p": 0.46, "q": 0.38})
v2 = WS.vergleich(a, b, dict(sigma=0.0003, m=16), pflicht_n=True)
pruef(v2["urteil"] == WS.NICHT and "2 gemeinsame Fotos" in v2["grund"], f"ROT alt: Sued fein 0,60 -> 0,46 aus 2 Fotos 'faellt'; neu nicht messbar ({v2})")
a5 = (0.5, {k: 0.5 + 0.01 * i for i, k in enumerate("pqrst")}); b5 = (0.6, {k: 0.6 + 0.01 * i for i, k in enumerate("pqrst")})
v3 = WS.vergleich(a5, b5, None)
pruef(v3["urteil"] == WS.BESSER and "bootstrap" in v3["quelle"], f"ohne gleichen Stand: Bootstrap ueber 5 Fotos traegt (+0,10 gleichmaessig -> besser, {v3['quelle']})")
zl, zz = WS.zusammenfassen({"x": v3, "y": v, "z": v2})
pruef(zl == "KONVERGENZ: 1 besser, 1 gleich (Rauschen), 0 schlechter von 2 messbaren Bauteilen; 1 nicht messbar", f"Ergebniszeile ({zl})")

print("2. Reihe: gleicher Stand ist EIN Stand")
Z3 = [dict(lauf=l, stl_sha=s, seiten={"g": dict(formsitz=v, fotos_formsitz={"p": v, "q": v, "r": v})}) for l, s, v in (("zd", "A", 0.4798), ("ze", "A", 0.4795), ("zf", "B", 0.4782))]
r_neu = KV.reihe(Z3, "g", "formsitz")
r_alt = [(z["seiten"]["g"]["formsitz"], z["seiten"]["g"]["fotos_formsitz"]) for z in Z3]
pruef(KV.status_reihe(r_alt, KV.SCHWELLE) == KV.PLATEAU and KV.status_reihe(r_neu, KV.SCHWELLE) == KV.KURZ and len(r_neu) == 2 and r_neu[0][0] == 0.4795,
      f"ROT alt: zd/ze/zf -> PLATEAU; neu zd+ze zusammengefasst (neuerer zaehlt) -> Reihe zu kurz ({KV.status_reihe(r_neu, KV.SCHWELLE)})")
Z4 = [dict(lauf=l, stl_sha=s, seiten={"g": dict(f1=v)}) for l, s, v in (("1", None, 0.5), ("2", None, 0.6), ("3", None, 0.7))]
pruef(len(KV.reihe(Z4, "g", "f1")) == 3, "ohne STL-Hash keine Zusammenfassung")
fn = KV.schwelle_rauschen(0.02, dict(sigma=0.05, m=4))
pruef(abs(fn((0.5, {}), (0.53, {})) - 2.776 * 0.05) < 1e-9 and KV.schwelle_rauschen(0.02, None)((0.5, {}), (0.53, {})) == 0.02, "Schwelle je Schritt = max(2 pp, k x Streuung)")

print("3. Hauptmass feines F1 je Bauteil an allen belastbaren Fotos")
tf = {"teile": {"uhr": {"a": dict(f1_f=0.7, mkf_px=500, fkf_px=500, tol_px=3.0), "b": dict(f1_f=0.6, mkf_px=100, fkf_px=500, tol_px=3.0),
                        "c": dict(f1_f=0.5, mkf_px=500, fkf_px=500, tol_px=0.5), "_gesamt": {}}}}
bf = KV.bauteile_fotos(tf, {"a": 1.0, "c": 1.0})
pruef(bf == {"uhr": {"a": 0.7}}, f"Feinkanten < {KV.FEIN_MIN_PX} px und ferne Aufnahme (3 cm = 0,5 px -> 12 cm) zaehlen nicht ({bf})")

print("4. grobes F1 gegen seine Nullkontrolle, Ueberspringen im Kettenlauf")
nullw = dict(schwellen=dict(guete_min=0.1), seiten={"+x": dict(fotos={f"f{i}": dict(m=0.40 + 0.01 * (i % 2), m0=0.40) for i in range(5)}),
                                                    "-x": dict(fotos={f"g{i}": dict(m=0.60 + 0.02 * i, m0=0.30) for i in range(5)})})
gn = KV.grob_nullkontrolle(nullw)
pruef(not gn["+x"]["signifikant"] and gn["-x"]["signifikant"], f"Seite 0,004 ueber Zufall traegt nicht, 0,34 ueber Zufall traegt ({gn['+x']['ueber_zufall']} / {gn['-x']['ueber_zufall']})")
zn = [dict(lauf="L0", grob_null={"+x": dict(signifikant=False)}, grob_signifikant=False)]
pruef(KV.grob_entscheid(zn, "auto")[0] is False and KV.grob_entscheid(zn, "an")[0] is True and KV.grob_entscheid([], "auto")[0] is True,
      "auto: uebersprungen, wenn der letzte gemessene Lauf nicht traegt; --grob an erzwingt; ohne Vorlauf messen")
pruef(KV.grob_entscheid(zn + [{}] * (KV.GROB_NACHPRUEFEN - 1), "auto")[0] is True, f"Nachpruefung nach {KV.GROB_NACHPRUEFEN - 1} Laeufen ohne Messung")


def kam(C, ziel, f=1200.0, W=1500, H=1000):
    C = np.asarray(C, float); fw = np.asarray(ziel, float) - C; fw /= np.linalg.norm(fw)
    rt = np.cross(fw, [0, 0, 1.0]); rt /= np.linalg.norm(rt); dn = np.cross(fw, rt); R = np.vstack([rt, dn, fw]); t = -R @ C
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=t.tolist(), f_px=f, cx=W / 2, cy=H / 2, bild=[W, H], rms_px=1.0, standort_xyz=C.tolist(), sfm_guete=dict(klasse="gut"))


R0 = temp_ordner("test_wied_"); OD = os.path.join(R0, "modelle", "probe"); MP = os.path.join(OD, "messprotokoll"); AU = os.path.join(OD, "audit")
FD = os.path.join(R0, "daten", "probe", "fotos"); DA = os.path.join(R0, "daten_kette"); EIN = os.path.join(R0, "ein")
for d_ in (MP, AU, FD, DA, EIN): os.makedirs(d_, exist_ok=True)
obj = dict(name="probe", stl="modelle/stl/fehlt.stl", stl_massstab=87, audit="modelle/probe/audit", fotos_dir="daten/probe/fotos",
           seiten_konvention={"+x": "Sued", "-x": "Nord", "+y": "Ost", "-y": "West"}, rahmen_wand=dict(u0=-5, u1=5, v0=-4, v1=4), hoehe_m=10.0)
OJ = os.path.join(OD, "objekt.json"); json.dump(obj, open(OJ, "w")); rng = np.random.default_rng(0); SATZ = []
for ax, m, n in (("+x", [5, 0, 5], [1, 0, 0]), ("-x", [-5, 0, 5], [-1, 0, 0]), ("+y", [0, 4, 5], [0, 1, 0]), ("-y", [0, -4, 5], [0, -1, 0])):
    m, n = np.array(m, float), np.array(n, float); q = np.array([-n[1], n[0], 0.0])
    for i, s in enumerate((-8, 0, 8)):
        nr = f"{ax[1]}{'p' if ax[0] == '+' else 'm'}{i}"; json.dump(dict(foto=nr, kamera=kam(m + 30 * n + s * q, m)), open(os.path.join(MP, f"K-{nr}.json"), "w"))
        cv2.imwrite(os.path.join(FD, nr + ".jpg"), (rng.random((150, 200)) * 255).astype(np.uint8)); SATZ.append(nr)
        json.dump(dict(foto=nr, anteil_modellkanten_ohne_foto=0.5, anteil_fotokanten_ohne_modell=0.5, beurteilbar=True), open(os.path.join(EIN, f"foto_diff_{nr}.json"), "w"))
# Nullkontrolle wie Ost 1122zf: Modell-F1 0,001 ueber der verschobenen Kantenkarte -> grobes F1 traegt nicht
W_ = {"schwellen": dict(guete_min=0.1), "seiten": {}}
for ax in ("+x", "-x", "+y", "-y"):
    W_["seiten"][ax] = dict(fotos={nr: dict(m=0.40, m0=0.399) for nr in SATZ if nr[0] == ax[1] and nr[1] == ("p" if ax[0] == "+" else "m")})
json.dump(W_, open(os.path.join(EIN, "konvergenz_wolke.json"), "w"))


def lauf(lid, *arg):
    out = io.StringIO()
    with contextlib.redirect_stdout(out): rc = KV.main([OJ, "--lauf", lid, "--daten", DA, "--k", "3", "--ohne-formsitz", "--ohne-hoehe", "--ohne-fein"] + list(arg))
    return rc, out.getvalue(), json.loads(open(os.path.join(AU, "konvergenz.jsonl")).read().splitlines()[-1])


rc1, t1, z1 = lauf("L1", "--lesen", EIN)
pruef(z1.get("grob_signifikant") is False and z1["grob"]["gemessen"] and "Nord nein" in z1.get("grob_zeile", ""), f"Lauf 1 misst grob + Nullkontrolle: traegt nicht ({z1.get('grob_zeile')})")
pruef(z1.get("konvergenz_zeile", "").startswith("KONVERGENZ: 0 besser, 0 gleich (Rauschen), 0 schlechter von 0 messbaren Bauteilen"), f"Zeile auch ohne Bauteile ({z1.get('konvergenz_zeile')})")
rc2, t2, z2 = lauf("L2")
e2 = z2["seiten"]["+x"]
pruef(not z2["grob"]["gemessen"] and e2["status_grob"] == KV.GROB_AUS and "uebersprungen" in z2["grob_zeile"] and "GROBES F1 UEBERSPRUNGEN" in t2,
      f"Lauf 2 (auto): grob + Wolkenvergleich uebersprungen, Status '{e2['status_grob']}', Grund in grob_zeile")
pruef(e2["status"] != KV.KEIN and not e2["nicht_gemessen"] and z2["gemessen"] and all(str(q).startswith(KV.UEBERSPRUNGEN) for q in e2["fotos_grund"].values()),
      f"uebersprungen ist weder 'kein Beleg (Fotoauftrag)' noch Messfehler ({e2['status']})")
rc3, t3, z3 = lauf("L3", "--grob", "an")
pruef(z3["grob"]["gemessen"] and "erzwungen" in z3["grob"]["grund"], "--grob an misst trotzdem")
pruef(os.path.exists(os.path.join(AU, "wiederholstreuung.json")), "audit/wiederholstreuung.json geschrieben")

print(f"{F} Fehler")
sys.exit(1 if F else 0)
