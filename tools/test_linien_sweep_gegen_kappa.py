#!/usr/bin/env python3
"""test_linien_sweep_gegen_kappa.py - Sweep-Median gegen SICHERE Parallaxe derselben Kante (07.12.2026, Befund TOR127; verwandt TOR126 Region r06).
Aufruf: python3 -I tools/test_linien_sweep_gegen_kappa.py   (nur numpy, < 1 s). rc 0 = gruen, 1 = Fehler. LINIEN_PFAD=<alte Datei> prueft eine andere Fassung (rot-Probe).

Klasse: ausladung_entscheiden nahm den Sweep-Median (>= Druckmass, q25 >= 0), auch wenn die kappa-Triangulation DERSELBEN Kante je Einzelfoto sicher
(>= MIN_FOTOS, Spanne >= K_SPANNE, Residuen-MAD <= KAPPA_RESID_MAX) und viel kleiner war. Der Sweep zieht Schlagschatten/Nachbarkanten mit (Median ueber eine
Wolke von Tiefen), kappa misst die Kante selbst. Widerspruch = Sweep-q25 > kappa + KOPF_VETO_SIGMA x Streuung -> kappa entscheidet mit +-2 Sigma:
sicher vor (d - 2s >= Druckmass) -> kappa; sicher flach (d + 2s < Druckmass) -> flach; sonst unbestimmt (nicht bauen); kappa misst die Nachbarkante -> nachbar.

Echte Kanten (am Foto eingeordnet, Bilder im Bericht):
  Stand 1207 (rc-park_teilbau/.../stand_20261207_103053) f00 z 11,838: Sweep 0,465 (q25 0,135, 35 F.) vs kappa 0,074 +- 0,007 (28 F.) = Schlagschatten der Nord-Galerie
     (neben_detail_linien_band_f00_2.jpg) -> war Band 0,47 m. f00 z 27,47 Sweep 0,399 (4 F.) vs kappa 0,062 +- 0,020 -> duennes Gesims unter der Uhr.
     f00 z 27,307 Sweep 0,394 (8 F.), kappa misst Nachbarkante 27,52 (d 0,065) -> Gesims 0,39 m tief. f01 z 15,009 Sweep 0,095 (55 F.) vs kappa 0,026 +- 0,015 =
     gemaltes Georgsbild (neben_detail_linien_band_f01.jpg). f00 z 5,751 Sweep 0,079 vs kappa -0,103 = glatte Quader (TOR 29.11.).
  main1206d f01 z 5,966 Sweep 0,080 (q25 0,040) vs kappa -0,003 +- 0,007 = Bossenquader ohne Band (neben_detail_linien_band_f01.jpg 1206d).
  Gegenproben (unveraendert): f03 z 6,448 (Sweep 0,101 / kappa 0,076), f01 z 9,758 (0,073 / 0,088), f01 z 27,277 (0,298 / 0,192 +- 0,039, nur 7 F.)
  und ALLE anderen Sweep-entschiedenen Kanten beider Laeufe."""
import os, sys, json, re, copy, inspect, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("LINIEN_PFAD", os.path.join(HIER, "linien_bauteile.py"))
sp = importlib.util.spec_from_file_location("linien_sgk", pfad); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
DMIN = 0.0696; fehler = []


def kante(z, u0, u1, n, med, q25, q75, dw, s, nk, spanne, resid=0.011, d=None, dg=0.8):
    return dict(z=z, u0=u0, u1=u1, fotos=n, punkte=500, w_med=med, w_q25=q25, w_q75=q75, durchgang=dg, durchgang_fotos=nk,
                kappa=dict(d=dw if d is None else d, d_wand=dw, streuung=s, z=z, fotos=nk, spanne=spanne, resid_mad=resid))


def entscheide(K):
    K = copy.deepcopy(K)
    for x in ("zustand", "ausladung", "ausladung_aus"): K.pop(x, None)
    L.ausladung_entscheiden(K, DMIN); return K


# 1) echte Widerspruchs-Kanten (Werte aus den linien_auto.json, eingefroren - Dateien koennen ausgelagert werden)
FAELLE = [  # (Name, Kante, erlaubte Zustaende)
    ("1207 f00 z 11,838 Galerieschatten", kante(11.838, -6.02, -3.77, 35, 0.465, 0.135, 0.48, 0.074, 0.007, 28, 1.37, 0.011, d=0.046), {"unbestimmt", "flach"}),
    ("1207 f00 z 27,47 Gesims unter Uhr", kante(27.47, -1.77, 1.73, 4, 0.399, 0.179, 0.424, 0.062, 0.020, 17, 0.775, 0.011, d=0.068), {"unbestimmt", "flach"}),
    ("1207 f01 z 15,009 Georgsbild", kante(15.009, -2.3, 0.95, 55, 0.095, 0.062, 0.131, 0.026, 0.015, 25, 2.032, 0.033, d=-0.019), {"flach"}),
    ("1207 f00 z 5,751 glatte Quader", kante(5.751, -5.77, -3.52, 13, 0.079, 0.053, 0.146, -0.103, 0.049, 23, 0.762, 0.012, d=-0.131), {"flach"}),
    ("1206d f01 z 5,966 Bossenquader", kante(5.966, 1.7, 5.95, 26, 0.080, 0.040, 0.190, -0.003, 0.007, 24, 1.03, 0.007, d=-0.078), {"flach"}),
]
for name, K, ok in FAELLE:
    R = entscheide(K)
    if R["zustand"] not in ok: fehler.append(f"{name}: Zustand '{R['zustand']}' Ausladung {R.get('ausladung')} ({R.get('ausladung_aus')}) - erwartet {sorted(ok)}")

# 1b) kappa misst die Nachbarkante (z_fremd), deren Parallaxe widerspricht dem Sweep: f00 z 27,307 (Sweep 0,394 aus 8 Fotos) - fremde Messung = kappa von z 27,47
K = dict(z=27.307, u0=-1.02, u1=4.73, fotos=8, punkte=192, w_med=0.394, w_q25=0.232, w_q75=0.41,
         kappa=dict(fehler="kappa misst die Nachbarkante z 27.470", fotos=17, z_fremd=27.523, d_verworfen=0.065,
                    fremd=dict(d=0.068, d_wand=0.062, streuung=0.020, fotos=17, spanne=0.775, resid_mad=0.011)))
R = entscheide(K)
if R["zustand"] == "vor": fehler.append(f"1207 f00 z 27,307: Sweep 0,394 gebaut, obwohl die Einzelfotos dort nur eine Kante mit 0,062 +- 0,020 sehen ({R['ausladung_aus']})")

# 2) synthetisch: Widerspruch, kappa sicher VOR -> kappa-Ausladung; Widerspruch nicht sicher -> unbestimmt; kein Widerspruch -> Sweep wie bisher
R = entscheide(kante(8.0, 0.0, 3.0, 30, 0.40, 0.30, 0.45, 0.15, 0.01, 20, 1.0))
if R["zustand"] != "vor" or abs(float(R["ausladung"]) - 0.15) > 1e-6: fehler.append(f"synth kappa sicher vor 0,15 +- 0,01 gegen Sweep 0,40: {R['zustand']} {R.get('ausladung')} statt vor 0,15")
R = entscheide(kante(8.0, 0.0, 3.0, 30, 0.40, 0.30, 0.45, 0.08, 0.03, 20, 1.0))
if R["zustand"] != "unbestimmt": fehler.append(f"synth kappa 0,08 +- 0,03 gegen Sweep 0,40: {R['zustand']} statt unbestimmt")
R = entscheide(kante(8.0, 0.0, 3.0, 30, 0.40, 0.30, 0.45, 0.08, 0.03, 2, 1.0))   # kappa nur 2 Fotos = nicht sicher -> Sweep
if R["zustand"] != "vor" or abs(float(R["ausladung"]) - 0.40) > 1e-6: fehler.append(f"synth kappa unsicher (2 Fotos): Sweep muss bleiben, ist {R['zustand']} {R.get('ausladung')}")
R = entscheide(kante(8.0, 0.0, 3.0, 30, 0.40, 0.30, 0.45, 0.08, 0.03, 20, 1.0, resid=0.2))   # Residuen zu gross = nicht sicher
if R["zustand"] != "vor": fehler.append(f"synth kappa Residuen 0,2: Sweep muss bleiben, ist {R['zustand']}")
R = entscheide(kante(8.0, 0.0, 3.0, 30, 0.12, 0.09, 0.14, 0.08, 0.01, 20, 1.0))     # kein Widerspruch (q25 0,09 < 0,08 + 0,02)
if R["zustand"] != "vor" or abs(float(R["ausladung"]) - 0.12) > 1e-6: fehler.append(f"synth einig: Sweep 0,12 muss bleiben, ist {R['zustand']} {R.get('ausladung')}")
R = entscheide(dict(z=8.0, u0=0.0, u1=3.0, fotos=30, punkte=500, w_med=0.4, w_q25=0.3, w_q75=0.45, kappa=dict(fehler="2 Fotos mit Kante")))
if R["zustand"] != "vor": fehler.append(f"synth ohne kappa: Sweep muss bleiben, ist {R['zustand']}")

# 3) Gegenprobe echte kappa-bestaetigte Kanten: unveraendert (Sweep-Median)
for name, K, a in (("f03 z 6,448", kante(6.448, 1.15, 5.15, 30, 0.101, 0.081, 0.116, 0.076, 0.011, 26, 0.262, 0.003, d=0.087), 0.101),
                   ("f01 z 9,758", kante(9.758, 0.2, 1.95, 19, 0.073, 0.049, 0.094, 0.088, 0.012, 26, 1.556, 0.014, d=0.068), 0.073),
                   ("f01 z 27,277", kante(27.277, -5.8, 5.7, 28, 0.298, 0.188, 0.337, 0.192, 0.039, 7, 1.05, 0.022, d=0.087), 0.298)):
    R = entscheide(K)
    if R["zustand"] != "vor" or abs(float(R["ausladung"]) - a) > 1e-6: fehler.append(f"Gegenprobe {name}: {R['zustand']} {R.get('ausladung')} statt vor {a}")

# 4) Regression ueber die echten Dateien (falls vorhanden): jede Sweep-entschiedene Kante ohne Widerspruch bleibt gleich; nur die belegten aendern sich
DATEIEN = ["/media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/stand_20261207_103053/repo/modelle/schwabentor-1122/audit/linien_auto.json",
           "/media/oem/rcdaten/tmp/main1206d/audit/linien_auto.json"]
ERWARTET_GEAENDERT = {("f00", 5.751), ("f00", 11.838), ("f00", 27.47), ("f01", 15.009), ("f01", 5.966)}
n_alt = n_gleich = 0; geaendert = set()
for p in DATEIEN:
    if not os.path.exists(p): print(f"HINWEIS {p} fehlt - Regression dieser Datei uebersprungen"); continue
    for fid, F in json.load(open(p))["fassaden"].items():
        for K in F.get("kanten", []):
            if not str(K.get("ausladung_aus") or "").startswith("Sweep-Median"): continue
            n_alt += 1; R = entscheide(K)
            if R["zustand"] == K["zustand"] and R.get("ausladung") == K.get("ausladung"): n_gleich += 1
            else: geaendert.add((fid, round(float(K["z"]), 3)))
if geaendert - ERWARTET_GEAENDERT: fehler.append(f"unerwartet geaendert (Gegenprobe verletzt): {sorted(geaendert - ERWARTET_GEAENDERT)}")
print(f"Regression: {n_alt} Sweep-Kanten, {n_gleich} gleich, geaendert {sorted(geaendert)}")
if n_alt and not geaendert: fehler.append("keine einzige echte Widerspruchs-Kante geaendert")

# 4b) Folgefehler am Nord-Gesims (Kurzkopie kurz_20261207_175830, linien_bauteile mit Fix): ohne das 0,39-m-Phantom z 27,307 blieb das Gesims nur aus der
#     Einzelkante z 27,694 (0,099) -> 45-Grad-Unterseite -> stufe_statt_band verwarf es (Sweep darunter +0,192 = dieselbe Phantomzone) -> GANZES Nord-Gesims weg.
#     Die bestandsgeschuetzte Kante z 27,47 (Foto: dunkles Band 27,48..27,66, KET105) blieb draussen, weil bestand_nachwahl das Bauteil OHNE Veto als 'gebaut'
#     zaehlte. Klasse: bestand_nachwahl muss dieselben Vetos wie der Bau anwenden (veto=...), sonst gilt ein verworfenes Bauteil als Ersatz.
BEST_G = [dict(familie="linie_gesims", fassade="f00", seite="Nord", u0=-6.02, u1=5.98, z0=27.48, z1=27.66, ausladung=0.081, hoehe=0.18)]
def _gesims_kanten():
    K694 = kante(27.694, -6.02, 5.98, 42, 0.099, 0.026, 0.146, 0.073, 0.045, 15, 0.77, 0.02, d=0.081)
    K47 = kante(27.47, -1.77, 1.73, 4, 0.399, 0.179, 0.424, 0.062, 0.020, 17, 0.775, 0.011, d=0.068)
    K47["bestand_schutz"] = dict(bestand=BEST_G[0], uebergangen="nicht unter den 30 staerksten")
    for K_ in (K694, K47): L.ausladung_entscheiden(K_, DMIN)
    return K694, K47
K694, K47 = _gesims_kanten()
try:
    r_ = L.bestand_nachwahl([K694, K47], BEST_G, "f00", 12.0, [], DMIN, veto=lambda B: "Wandstufe statt Band (Test)" if len(B.get("kanten", [])) == 1 else None)
    if K47 not in r_: fehler.append("bestand_nachwahl mit Veto: Gesims aus Einzelkante z 27,694 wird verworfen, die geschuetzte Kante z 27,47 muss zaehlen")
    else:
        P_ = [P for P in L.profile_bilden(r_, DMIN) if any(abs(x["z"] - 27.694) < 1e-6 for x in P["vor"])]
        if not P_ or not any(abs(x["z"] - 27.47) < 1e-6 for x in P_[0]["unterkante"]): fehler.append("z 27,47 nicht als Unterkante der Stirn unter z 27,694")
except TypeError as e_: fehler.append(f"bestand_nachwahl kennt kein Veto: {e_}")
K694, K47 = _gesims_kanten()
if K47 in L.bestand_nachwahl([K694, K47], BEST_G, "f00", 12.0, [], DMIN): fehler.append("Nullkontrolle: ohne Veto ist das Gesims aus z 27,694 gebaut - geschuetzte Kante darf nicht umformen")

# 5) Quelltext: keine Einzelfall-Hoehen in ausladung_entscheiden (nur Code, ohne Kommentare)
src = "\n".join(l.split("#")[0] for l in inspect.getsource(L.ausladung_entscheiden).split("\n"))
src = re.sub(r'""".*?"""', "", src, flags=re.S)
lit = [x for x in re.findall(r"\b\d+\.\d+\b", src) if x not in ("0.5", "1e-3", "0.0")]
if lit: fehler.append(f"Zahlen-Literale in ausladung_entscheiden: {lit}")

for f in fehler: print("FEHLER", f)
print(f"test_linien_sweep_gegen_kappa: {len(fehler)} Fehler"); sys.exit(1 if fehler else 0)
