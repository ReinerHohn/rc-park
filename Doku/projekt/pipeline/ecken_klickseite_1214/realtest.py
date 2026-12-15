"""Realtest Klickseite Ecken (14.12.2026): rechte Traufe R, Codex-Marken als SIMULIERTE Klicks; Tore T1-T3 aus regel_klick.md.
Aufruf: tools/py Doku/projekt/pipeline/ecken_klickseite_1214/realtest.py   (schreibt Seiten nach /media/oem/rcdaten/tmp/klickseite_1214/, Ergebnis realtest_ergebnis.json)
Verwandt: tools/ecken_klickseite.py, tools/ecken_wahl_lesen.py"""
import sys, os, json, hashlib, math
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); WT = os.path.abspath(os.path.join(HIER, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(WT, "tools"))
import ecken_klickseite as KS, ecken_wahl_lesen as WL

AUS = "/media/oem/rcdaten/tmp/klickseite_1214"; os.makedirs(AUS, exist_ok=True)
KETTE = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261213_003812/repo/modelle/schwabentor-1122"
MP = os.path.join(KETTE, "messprotokoll"); N = "/media/oem/rcdaten/tmp/anschlussdach_1213/ecken_peilung/n_R08.json"
M = json.load(open(os.path.join(HIER, "marken_R.json")))["R"]["kameras"]; RICHTIG = 1   # 0-basiert: Kandidat 2 = zweite Hypothese, 14 Stimmen

ks = KS.kandidaten_lesen(N, "R"); e = ks["R"]; fd = os.path.join(os.path.dirname(os.path.dirname(KETTE)), "daten/schwabentor-1122/fotos")
fotos = KS.fotos_aus_namen(MP, fd, [m["foto"] for m in M])
kopf = dict(stimmen=[k["stimmen"] for k in e["kandidaten"]], kamera_sha_gleich_codex=[f["kamera_sha256"] == m["kameradatei_sha256"] for f, m in zip(fotos, M)])
seite = os.path.join(AUS, "R.html"); r = KS.seite_bauen([dict(name="R", kandidaten=e["kandidaten"], fotos=fotos)], seite, "kurz_20261213_003812")
D = r["daten"]["ecken"][0]; UV = [f["uv"] for f in D["fotos"]]; diag = [f["diag"] for f in D["fotos"]]
kopf.update(seite_bytes=r["bytes"], ausschnitt_px=[(f["w_aus"], f["h_aus"]) for f in D["fotos"]], seite_id=r["seite_id"])

# T1 Einzelklicks
t1 = []
for fi, m in enumerate(M):
    i, ab = KS.naechster(m["markiert_px"], UV[fi]); o = np.sort(ab)
    t1.append(dict(foto=m["foto"], gewaehlt=None if i is None else i + 1, abstand_gewaehlt_px=round(float(o[0]), 2), zweitbester_px=round(float(o[1]), 2), unklar=KS.ist_unklar(ab),
                   abstand_richtig_zur_marke_px=round(float(ab[RICHTIG]), 2)))
med = float(np.median([t["abstand_richtig_zur_marke_px"] for t in t1])); ok_wahl = sum(1 for t in t1 if t["gewaehlt"] == RICHTIG + 1)
T1 = dict(richtig=f"{ok_wahl} von {len(t1)}", median_abstand_px=round(med, 2), bestanden=bool(ok_wahl == 4 and med <= 10.0), je_foto=t1)

# Zwei-Klick (erzwungen wie Codex)
zw = []
for fi, m in enumerate(M):
    _, ab = KS.naechster(m["markiert_px"], UV[fi]); o = np.argsort(ab); j = KS.zweites_foto(UV, diag, fi, int(o[0]), int(o[1]))
    zw.append(dict(erstes=fi + 1, zweites=j + 1, wahl=None if (w := KS.paarwahl(UV, diag, [(fi, M[fi]["markiert_px"]), (j, M[j]["markiert_px"])])) is None else w + 1))
ZWEI = dict(je_paar=zw, alle_gleich=bool(all(z["wahl"] == RICHTIG + 1 for z in zw)))

# T2 Zufallsklicks: im Ausschnitt gleichverteilt, >= 30 px von jedem Kandidaten (Originalpixel)
rng = np.random.RandomState(1214); zuf = []
while len(zuf) < 20:
    fi = int(rng.randint(len(D["fotos"]))); f = D["fotos"][fi]; px = np.array([f["x0"] + rng.rand() * f["w"], f["y0"] + rng.rand() * f["h"]])
    if np.linalg.norm(np.array(UV[fi]) - px, axis=1).min() < 30: continue
    i, ab = KS.naechster(px, UV[fi]); zuf.append(dict(foto=fi + 1, px=[round(float(px[0]), 1), round(float(px[1]), 1)], gewaehlt=None if i is None else i + 1, naechster_px=round(float(ab.min()), 1)))
T2 = dict(n=len(zuf), gewaehlt=sum(1 for z in zuf if z["gewaehlt"] is not None), bestanden=bool(all(z["gewaehlt"] is None for z in zuf)), kleinster_abstand_px=min(z["naechster_px"] for z in zuf))

# T3 Export (Python-Spiegel der Browser-Exportstruktur) -> Rueck-Werkzeug
kl = [dict(foto=D["fotos"][fi]["name"], pixel_orig=M[fi]["markiert_px"], foto_sha256=D["fotos"][fi]["foto_sha256"], kamera_sha256=D["fotos"][fi]["kamera_sha256"], abstand_px=t1[fi]["abstand_richtig_zur_marke_px"]) for fi in range(1)]
exp = dict(format=KS.EXPORT_FORMAT, kamera_bezug="kurz_20261213_003812", seite_id=r["seite_id"], zeit="simuliert", keine_wahl=[],
           wahlen=[dict(ecke="R", kandidat=RICHTIG + 1, punkt_m=e["kandidaten"][RICHTIG]["punkt"], verfahren="einzelklick", zeit="simuliert", klicks=kl)])
ep = os.path.join(AUS, "export_R_simuliert.json"); json.dump(exp, open(ep, "w"), indent=1); rc = WL.main([ep, "--aus", os.path.join(AUS, "ecken_gewaehlt_R.json")])
G = json.load(open(os.path.join(AUS, "ecken_gewaehlt_R.json")))
T3 = dict(rc=rc, bestanden=bool(rc == 0 and G["ecken"]["R"]["gewaehlt"] is True and G["ecken"]["R"]["punkt"] == e["kandidaten"][RICHTIG]["punkt"]))

# Selbsttest-Seite fuer den Browser: dieselben 4 Marken + Zwei-Klick-Fall + Fernklick
st = [dict(name=f"Einzelklick Foto {fi+1}", ecke="R", klicks=[dict(foto=fi, px=m["markiert_px"])]) for fi, m in enumerate(M)]
st.append(dict(name="Zwei-Klick (erzwungen) Foto 1+Folgefoto", ecke="R", erzwinge=True, klicks=[dict(foto=0, px=M[0]["markiert_px"]), dict(foto=zw[0]["zweites"] - 1, px=M[zw[0]["zweites"] - 1]["markiert_px"])]))
st.append(dict(name="Fernklick (Zufallsstelle)", ecke="R", klicks=[dict(foto=zuf[0]["foto"] - 1, px=zuf[0]["px"])]))
KS.seite_bauen([dict(name="R", kandidaten=e["kandidaten"], fotos=fotos)], os.path.join(AUS, "R_selbsttest.html"), "kurz_20261213_003812", st)
KS.seite_bauen([dict(name="R", kandidaten=e["kandidaten"], fotos=fotos)], os.path.join(AUS, "R_vorschau.html"), "kurz_20261213_003812", [dict(name="Vorschau: Tipp in Foto 3", ecke="R", zeige=True, klicks=[dict(foto=2, px=M[2]["markiert_px"])])])
ergebnis = dict(kopf=kopf, T1=T1, zweiklick=ZWEI, T2=T2, T3=T3)
json.dump(ergebnis, open(os.path.join(HIER, "realtest_ergebnis.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps(dict(kopf=kopf, T1={k: v for k, v in T1.items() if k != "je_foto"}, ZWEI=ZWEI["alle_gleich"], T2=T2, T3=T3), ensure_ascii=False))
for t in t1: print(t)
