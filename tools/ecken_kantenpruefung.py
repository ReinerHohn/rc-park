#!/usr/bin/env python3
"""ecken_kantenpruefung.py - liegt ein Peil-Kandidat in den Seitenfotos der Klickseite an einer KANTE? (14.12.2026, Plan G1; Messgeraet, aendert nichts am Modell)
Warum: die Peilung kann einen Punkt auf Mauerwerk neben einem Rohr liefern (Uebersichtsbild L2), ohne dass es jemand merkt. Hier wird am projizierten (verzeichneten)
Kandidatenpunkt jedes Seitenfotos der Strukturtensor im 25-px-Fenster (Originalpixel der SfM-Kamera) gebildet: Kantenstaerke = Wurzel des groesseren Eigenwerts je Pixel
(mittlerer Grauwertgradient senkrecht zur Kante), Richtungskohaerenz = (l1-l2)/(l1+l2) (1 = eine Richtung = Kante, 0 = Putz/Rauschen). Zusaetzlich Z-Wert der Staerke
gegen Zufallspunkte im selben Ausschnitt (Seed 1214, >= 30 px von jedem Kandidaten). "Kante ja" je Foto: Z-Wert der Staerke >= Z_MIN und Kohaerenz >= KOH_MIN; je Kandidat: >= die
Haelfte der Fotos "ja". Schwellen: Arbeitswerte aus dem Vergleich Positiv (R Kandidat 2) gegen Zufallspunkte, Beleg tools/schwellen_register.json.
Aufruf: tools/py tools/ecken_kantenpruefung.py --seite <L3.html> --kandidaten <n_L.json> --ecke L --protokoll <messprotokoll> --fotos <fotos-dir> [--aus kantenpruefung.json] [--zufall 200]
        tools/py tools/ecken_kantenpruefung.py --schwelle ... (Vergleich Positiv/Negativ, siehe Doku)
rc 0 gemessen, 2 Eingabefehler.
Verwandt: tools/ecken_klickseite.py, tools/ecken_peilung.py, tools/schwellen_register.json, tools/test_ecken_beispiel.py, Doku/projekt/pipeline/ecken_klickseite_1214/kantenpruefung.json"""
import sys, os, re, json, math, argparse
import numpy as np, cv2

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

FENSTER_PX = 25      # Originalpixel; Fenster um den Kandidatenpunkt (Auftrag 14.12.); Arbeitswert (Register)
Z_MIN = 2.0          # Z-Wert der Kantenstaerke gegen Zufallspunkte desselben Ausschnitts (je Foto); Arbeitswert aus Vergleich Positiv R Kand. 2 gegen 200 Zufallspunkte (Register)
STAERKE_MIN = 6.0    # nur Rueckfall ohne Zufallsbezug (Test synthetisch): Grauwertgradient je Pixel; Arbeitswert (Register)
KOH_MIN = 0.35       # Richtungskohaerenz (l1-l2)/(l1+l2); Arbeitswert aus demselben Vergleich (Register)
ZUFALL_N = 200       # Zufallspunkte je Pruefung (Auftrag)
ZUFALL_SEED = 1214
ZUFALL_ABSTAND_PX = 30.0

# Relevanzmass der Fotowahl (14.12.2026, Plan G1, Doku regel_relevanz.md): liegt am projizierten Kandidatenpunkt eine helle, kontrastreiche Struktur mit Kante?
SKALEN_PX = (12, 25, 50)  # Fenster in Originalpixeln (mehrskalig: weiche Kanten grosser Fotos fallen bei 25 px allein durch); Arbeitswert (Register)
HELL_MIN = 60.0           # mittlere Helligkeit (0..255) des Ausschnitts; dunkles verwackeltes Foto L4#3 = 44, Positive >= 87; Arbeitswert (Register)
SPREIZ_MIN = 40.0         # Spreizung p95-p5 der Grauwerte; fast einfarbige Flaeche (L4#2 = 11, R5#5 = 28), Positive >= 95; Arbeitswert (Register)
KANTE_MIN = 2.5           # Kantenstaerke (sqrt l1 des Strukturtensors, Grauwert/Pixel) je Skala; Negative <= 2,0, Positive >= 3,2 (Messung 14.12.); Arbeitswert (Register)
KANTE_SKALEN_MIN = 2      # so viele der 3 Skalen muessen KANTE_MIN erreichen; Arbeitswert (Register)


def kantenmass(gray, u, v, fenster=FENSTER_PX):
    """Strukturtensor im quadratischen Fenster (Seite `fenster` Pixel des uebergebenen Bilds) um (u, v) -> dict(staerke, kohaerenz, richtung_grad)."""
    g = np.asarray(gray, np.float32); h = int(max(4, round(fenster / 2.0))); H, W = g.shape[:2]
    x0, x1, y0, y1 = int(round(u)) - h, int(round(u)) + h + 1, int(round(v)) - h, int(round(v)) + h + 1
    if x0 < 2 or y0 < 2 or x1 > W - 2 or y1 > H - 2: return dict(staerke=0.0, kohaerenz=0.0, richtung_grad=0.0, am_rand=True)
    p = cv2.GaussianBlur(g[y0 - 2:y1 + 2, x0 - 2:x1 + 2], (0, 0), 1.0)
    gx = cv2.Sobel(p, cv2.CV_32F, 1, 0, ksize=3)[2:-2, 2:-2] / 8.0; gy = cv2.Sobel(p, cv2.CV_32F, 0, 1, ksize=3)[2:-2, 2:-2] / 8.0
    jxx, jyy, jxy = float((gx * gx).mean()), float((gy * gy).mean()), float((gx * gy).mean())
    sp = jxx + jyy; d = math.sqrt(max((jxx - jyy) ** 2 + 4 * jxy * jxy, 0.0)); l1, l2 = (sp + d) / 2, (sp - d) / 2
    return dict(staerke=math.sqrt(max(l1, 0.0)), kohaerenz=(l1 - l2) / (l1 + l2) if sp > 1e-9 else 0.0, richtung_grad=math.degrees(0.5 * math.atan2(2 * jxy, jxx - jyy)), am_rand=False)


def relevanz_mass(gray, pts, sf=1.0, skalen=SKALEN_PX):
    """Relevanz eines Ausschnitts (Graubild) an den projizierten Kandidatenpunkten pts [(u, v) im Ausschnitt]; sf = Bildpixel je Kamerapixel (Fenster = skala * sf).
    -> dict(hell, spreizung, staerke{skala}, zweit{skala}, staerke_mittel, zweit_mittel, kante_skalen, rang). Zweit = sqrt(l2): zweite Richtung (Ecke statt nur Kante)."""
    g = np.asarray(gray, np.float32)
    if g.ndim == 3: g = cv2.cvtColor(g.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
    st, zw = {}, {}
    for s in skalen:
        r = [kantenmass(g, u, v, s * sf) for u, v in pts]; r = [x for x in r if not x.get("am_rand")]
        st[s] = float(np.mean([x["staerke"] for x in r])) if r else 0.0
        zw[s] = float(np.mean([x["staerke"] * math.sqrt((1 - x["kohaerenz"]) / (1 + x["kohaerenz"])) for x in r])) if r else 0.0
    sm, zm = float(np.mean(list(st.values()))), float(np.mean(list(zw.values())))
    return dict(hell=float(g.mean()), spreizung=float(np.percentile(g, 95) - np.percentile(g, 5)), staerke=st, zweit=zw, staerke_mittel=sm, zweit_mittel=zm,
                kante_skalen=sum(1 for v in st.values() if v >= KANTE_MIN), rang=sm + zm)


def relevanz_urteil(m):
    """-> (ok, Grund oder ''): zu dunkel / fast einfarbig / keine Kante am Kandidatenpunkt (auf >= KANTE_SKALEN_MIN Skalen). Reihenfolge = Grund-Prioritaet."""
    if m["hell"] < HELL_MIN: return False, f"zu dunkel (Helligkeit {m['hell']:.0f} < {HELL_MIN:.0f})"
    if m["spreizung"] < SPREIZ_MIN: return False, f"fast einfarbig (Spreizung {m['spreizung']:.0f} < {SPREIZ_MIN:.0f})"
    if m["kante_skalen"] < KANTE_SKALEN_MIN: return False, f"keine Kante am Kandidatenpunkt (Staerke {m['staerke_mittel']:.1f}, {m['kante_skalen']} von {len(m['staerke'])} Skalen >= {KANTE_MIN})"
    return True, ""


def ist_kante(m):
    """Kante ja: Kohaerenz >= KOH_MIN und (Z-Wert der Staerke >= Z_MIN, wenn m['z_staerke'] vorhanden, sonst Staerke >= STAERKE_MIN)."""
    st = (m["z_staerke"] >= Z_MIN) if "z_staerke" in m else (m["staerke"] >= STAERKE_MIN)
    return bool(st and m["kohaerenz"] >= KOH_MIN and not m.get("am_rand"))


def seitenfotos(html_pfad, ecke):
    """Namen + Ausschnitte (x0,y0,w,h in Kamera-Originalpixeln) der gewaehlten Fotos der Ecke aus einer Klickseite (eingebettete Daten)."""
    h = open(html_pfad, encoding="utf-8").read(); D = json.loads(re.search(r'id="daten">(.*?)</script>', h, re.S).group(1).replace("<\\/", "</"))
    e = [x for x in D["ecken"] if x["name"] == ecke][0]
    return [dict(name=f["name"], x0=f["x0"], y0=f["y0"], w=f["w"], h=f["h"]) for f in e["fotos"]], D.get("kamera_bezug", "")


def messe_foto(foto, K, pfad, P, zufall_n=ZUFALL_N, seed=ZUFALL_SEED):
    """P (N,3) Kandidaten -> (Mass je Kandidat in diesem Foto, Zufallsmasse im Ausschnitt). Pixel: verzeichnete Originalpixel der Kamera -> Bild (Skala sf)."""
    import ecken_klickseite as KS
    im = cv2.imread(pfad, cv2.IMREAD_GRAYSCALE)
    if im is None: raise FileNotFoundError(pfad)
    WK = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[0]; sf = im.shape[1] / float(WK); fen = max(9.0, FENSTER_PX * sf)
    uv = KS.projiziere(K, P); kand = [dict(uv=[float(a), float(b)], **kantenmass(im, a * sf, b * sf, fen)) for a, b in uv]
    rng = np.random.RandomState(seed); zuf = []; n = 0
    while len(zuf) < zufall_n and n < zufall_n * 200:
        n += 1; p = np.array([foto["x0"] + rng.rand() * foto["w"], foto["y0"] + rng.rand() * foto["h"]])
        if np.linalg.norm(uv - p, axis=1).min() < ZUFALL_ABSTAND_PX: continue
        m = kantenmass(im, p[0] * sf, p[1] * sf, fen)
        if not m.get("am_rand"): zuf.append(m)
    return kand, zuf


def pruefe_ecke(html, kandidaten_json, ecke, protokoll, fotos_dir, zufall_n=ZUFALL_N):
    import ecken_klickseite as KS
    fl, bezug = seitenfotos(html, ecke); ks = KS.kandidaten_lesen(kandidaten_json, ecke)[ecke]["kandidaten"]; P = np.array([k["punkt"] for k in ks], float)
    ff = KS.fotos_aus_namen(protokoll, fotos_dir, [f["name"] for f in fl]); n_foto = max(1, zufall_n // len(fl))
    je = [[] for _ in ks]; zuf_alle = []; fotos_info = []
    for f, ph in zip(fl, ff):
        kand, zuf = messe_foto(f, ph["K"], ph["pfad"], P, n_foto); s = np.array([z["staerke"] for z in zuf]); mu, sd = float(s.mean()), float(max(s.std(), 1e-6))
        for z in zuf: z["z_staerke"] = (z["staerke"] - mu) / sd
        zuf_alle += zuf; fotos_info.append(dict(foto=f["name"], zufall_staerke_mittel=round(mu, 2), zufall_staerke_std=round(sd, 2), n_zufall=len(zuf)))
        for i, m in enumerate(kand): m["z_staerke"] = (m["staerke"] - mu) / sd; m["foto"] = f["name"]; m["kante"] = ist_kante(m); je[i].append(m)
    erg = []
    for i, ms in enumerate(je):
        ja = sum(1 for m in ms if m["kante"])
        erg.append(dict(kandidat=i + 1, punkt=ks[i]["punkt"], stimmen=ks[i].get("stimmen"), kante_ja_fotos=f"{ja} von {len(ms)}", kante=bool(ja * 2 >= len(ms)),
                        je_foto=[dict(foto=m["foto"], staerke=round(m["staerke"], 2), kohaerenz=round(m["kohaerenz"], 3), z=round(m["z_staerke"], 2), kante=m["kante"], am_rand=bool(m.get("am_rand"))) for m in ms]))
    zk = [ist_kante(z) for z in zuf_alle]
    return dict(ecke=ecke, seite=os.path.basename(html), kamera_bezug=bezug, fotos=fotos_info, kandidaten=erg,
                zufall=dict(n=len(zuf_alle), seed=ZUFALL_SEED, anteil_ja=round(float(np.mean(zk)) if zk else 0.0, 3), staerke_p90=round(float(np.percentile([z["staerke"] for z in zuf_alle], 90)), 2),
                            kohaerenz_p90=round(float(np.percentile([z["kohaerenz"] for z in zuf_alle], 90)), 3)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("--seite", required=True); ap.add_argument("--kandidaten", required=True); ap.add_argument("--ecke", required=True)
    ap.add_argument("--protokoll", required=True); ap.add_argument("--fotos", required=True); ap.add_argument("--aus", default=None); ap.add_argument("--zufall", type=int, default=ZUFALL_N)
    a = ap.parse_args(argv)
    try: r = pruefe_ecke(a.seite, a.kandidaten, a.ecke, a.protokoll, a.fotos, a.zufall)
    except (OSError, ValueError, KeyError, IndexError, FileNotFoundError) as x: print("KANTENPRUEFUNG FEHLER:", x); return 2
    if a.aus: json.dump(r, open(a.aus, "w"), indent=1, ensure_ascii=False)
    for k in r["kandidaten"]: print(f"KANTENPRUEFUNG Ecke {a.ecke} Kandidat {k['kandidat']}: Kante {'JA' if k['kante'] else 'nein'} ({k['kante_ja_fotos']}); " + "; ".join(f"St {m['staerke']} Koh {m['kohaerenz']} z {m['z']}" for m in k["je_foto"]))
    print(f"KANTENPRUEFUNG Zufall n={r['zufall']['n']}: {r['zufall']['anteil_ja']*100:.1f} % ja"); return 0


if __name__ == "__main__":
    sys.exit(main())
