#!/usr/bin/env python3
"""fleck_stoerung.py - STOERUNG JE FINDER-FLECK + zweite Summe 'Schwere Modellfehler' (14.12.2026, Planschritt S03, Zweig fleck-stoerung-1214). Ohne GPU.
Synonyme: Stoerfleck, Malerei, Fremdobjekt, Fahne, Baum, Nachbardach, verwackelt, unscharf, Modellfehler-Summe, Schwere Modellfehler, farb_probe blind,
Teilfleck erbt Probe, Stoermaske Naehe, stoer_probe, Tiefenprobe Recall.

WARUM (Lauf stein1212, Finder-Liste 129 Eintraege, Summe 61,19; Bilder b001-b008 angesehen): die Schwere zaehlt Malerei (#1 Figuren im Vorbau-Wandbild),
Fahne (#2), kahlen Baum (#6), Nachbardach (#7) als Modellfehler. Ursachen (belegt an Code + JSON, Doku/projekt/kanten-messen/fleck_stoerung_1214.md):
  U1 STOERMASKE ENTFERNT DEN STOERER VOR DEM FLECK: abweichungsfinder.foto_messen bildet Fotokanten nur auf '~stoer' (SegFormer-Stoerklassen, 7x7 gedehnt, Kabel,
     Nachbar-LoD2, zeitveraenderlich). Was als Fleck uebrig bleibt, sind die Reste AUSSERHALB der Maske (duenne Aeste, Fahne am Pfosten) - ihre Pixelklasse ist
     'building' (foto_klassen building 0,98-1,0), bild_klasse() (Stoerer >= 50 % der Fleckpixel) kann bei Aesten/Fahne nie feuern. Neu: Naehe der Fleckpixel zur
     Stoermaske (stoer_probe), Anteil der Fleckfotos mit Naehe.
  U2 farb_probe BELEGT NUR 'FLACHE MALEREI' UND NUR FUER fehlt_kante-GRUPPEN: ja nur bei >= FARB_ANTEIL 0,8 ebenen Punkten UND eben >= 30 % ALLER Punkte; ein
     Mischfleck (#1: eben 38, Relief 29, unklar 533 von 600) faellt durch, ein Stoerer (Baum: Relief vor der Wand) ist KEINE Malerei und bleibt unklar.
     Die Probe weiss nichts vom Stoerer, sie kann nur 'flach' belegen.
  U3 TEILFLECKEN ERBEN DIE GRUPPEN-PROBEN: teilflecken() kopiert dict(b); #6 (Sued) und #7 (Nord) tragen dieselbe farbkante_probe (600 Punkte, eben 177) des
     Sammelflecks S5 - die Probe beschreibt 29,7 m Kante auf zwei Waenden, nicht den Teilfleck. -> probe_geerbt, Probe zaehlt dann nicht als Beleg.
  U4 fremd_anteil JE FOTO MISST ETWAS ANDERES: Anteil der Modellpixel auf Himmel/Boden (Kamera-Tor 2, max 0,10 im Lauf) - Kameraregistrierung, kein Stoerer.
  U5 VERWACKELT GAB ES NIE ALS MESSGROESSE: kamerarauschen_px des verwackelten Fotos (IMG_..._164135) = 3,0 (Median aller Fotos 2,0): Registrierung, nicht Schaerfe.
     Neu: foto_unschaerfe (Gradient p95 nach/vor Weichzeichnung, nahe 1 = schon unscharf), robuste Grenze median + UNSCHARF_K x 1,4826 MAD je Objekt.
BEWEIS/GRENZEN: Doku. Schwere/Art/Zahl der Flecken bleiben unveraendert (nur Spalten + zweite Summe); alte Summe = Modellfehler + Stoerung (Erhaltung, Test).

SPALTEN je Befund: stoerung (malerei|fremdobjekt|verwackelt|keine), stoerung_anteil 0..1, stoerung_beleg (Text mit Zahlen). Kopf: schwere_summe (alt),
schwere_modellfehler = Summe schwere x (1 - stoerung_anteil), schwere_stoerung = Rest, je Art der Stoerung.
Aufruf: python3 -I tools/fleck_stoerung.py LISTE.json [--aus OUT.json]   (Kopie; Quelle bleibt unveraendert)
Test: tools/test_fleck_stoerung.py (Attrappen aus #1/#2/#6/#7 echte Werte, Nullpaar, Erhaltung)."""
import os, sys, json, math
import numpy as np

STOER_NAH_PX = 12          # B Fleckpixel zaehlen als stoerer-nah, wenn die Stoermaske des Fotos <= so viele Pixel (Arbeitsbreite 1280) entfernt ist
STOER_NAH_ANTEIL = 0.5     # B ein Foto ist stoerer-nah, wenn >= dieser Anteil seiner Fleckpixel stoerer-nah ist
STOER_FOTO_ANTEIL = 0.3    # B Fleck = fremdobjekt, wenn >= dieser Anteil der Fleckfotos stoerer-nah ist (Stoerer steht nur in einem Teil der Ansichten)
MALEREI_ANTEIL = 0.2       # B Fleck (nicht geerbte Probe) = malerei, wenn der Malerei-Anteil (anteil_eben x verortet/VERORTET_VOLL) >= dieser Zahl ist
VERORTET_VOLL = 0.25       # B Anteil verorteter Probenpunkte (eben + Relief an allen), ab dem anteil_eben voll zaehlt; darunter anteilig (die Probe loest in allen Flecken
                           #   des Laufs stein1212 nur 4-28 % der Punkte auf, 'eben 90 % der verorteten' aus 5 % der Punkte ist kein Beleg fuer 90 % Malerei)
MALEREI_FOTOS = 3          # A mindestens so viele Fotos tragen die ebenen Punkte (wie MIN_FOTOS im Finder)
UNSCHARF_K = 3.0           # A Vielfaches der robusten Streuung (1,4826 MAD) ueber dem Median der Unschaerfemasse aller Fotos des Objekts (3 Sigma, wie KT_K)
UNSCHARF_FOTO_ANTEIL = 0.5  # B Fleck = verwackelt, wenn >= dieser Anteil seiner Fotos unscharf ist
UNSCHARF_SIGMA_PX = 1.5    # B Weichzeichnung (Gauss) fuer das Unschaerfemass bei Arbeitsbreite 1280


# ------------------------------------------------------------------------------------------------ Messgroessen je Foto
def foto_unschaerfe(gray, sigma=None):
    """Unschaerfemass eines Graubilds (Arbeitsbreite): Quotient p95 des Gradientenbetrags NACH / VOR einer Weichzeichnung (UNSCHARF_SIGMA_PX).
    Ein scharfes Bild verliert beim Weichzeichnen viel Gradient (Quotient klein, gemessen 0,44-0,66), ein verwackeltes ist schon weich (0,68-0,88; Attrappe aus
    echtem Foto: Bewegungsunschaerfe 15 px 0,68-0,77, Gauss 3 px 0,74-0,88). Unabhaengig vom Bildinhalt besser als die absolute Gradientstaerke (gemessen
    Streuung 127-560 zwischen Fotos). Kein Foto -> None."""
    import cv2
    if gray is None or gray.size == 0: return None
    g = gray.astype(np.float32)
    def p95(x):
        gx = cv2.Sobel(x, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(x, cv2.CV_32F, 0, 1, ksize=3)
        return float(np.percentile(np.sqrt(gx * gx + gy * gy), 95))
    a = p95(g)
    if a < 1e-6: return None
    return float(p95(cv2.GaussianBlur(g, (0, 0), UNSCHARF_SIGMA_PX if sigma is None else sigma)) / a)


def unscharf_grenze(werte):
    """Robuste Grenze: Median + UNSCHARF_K x 1,4826 MAD ueber alle Unschaerfemasse des Objekts (None bei < 5 Werten). -> (grenze, median, streu)."""
    v = np.array([w for w in (werte.values() if isinstance(werte, dict) else werte) if w is not None], float)
    if len(v) < 5: return None, None, None
    med = float(np.median(v)); s = 1.4826 * float(np.median(np.abs(v - med)))
    return med + UNSCHARF_K * max(s, 1e-3), med, s


def unscharf_probe(fotos, werte, grenze):
    """Anteil der Fleckfotos mit Unschaerfemass > grenze. -> dict(fotos, gemessen, unscharf, anteil, namen) oder None (ohne Grenze/Werte)."""
    if grenze is None: return None
    g = [(nr, werte.get(nr)) for nr in fotos if werte.get(nr) is not None]
    if not g: return None
    u = [nr for nr, w in g if w > grenze]
    return dict(fotos=len(fotos), gemessen=len(g), unscharf=len(u), anteil=round(len(u) / len(g), 2), namen=u[:6], grenze=round(float(grenze), 3))


def stoer_naehe(stoer_dt, yy, xx, px=None):
    """Anteil der Fleckpixel (yy, xx), deren Abstand zur Stoermaske <= px ist. stoer_dt = cv2.distanceTransform(~stoer) (0 IN der Maske) oder None (keine Maske)."""
    if stoer_dt is None or len(yy) == 0: return 0.0
    return float((stoer_dt[yy, xx] <= (STOER_NAH_PX if px is None else px)).mean())


def stoer_probe(flecken):
    """Je Foto (nr) gewichtetes Mittel der Fleck-'stoer_nah' (Gewicht n_px); Foto stoerer-nah ab STOER_NAH_ANTEIL. flecken = Liste dict(nr, stoer_nah, n_px).
    -> dict(fotos, nahe, anteil, median) oder None, wenn kein Fleck 'stoer_nah' traegt (alter Lauf)."""
    je = {}
    for x in flecken:
        if x.get("stoer_nah") is None: continue
        s = je.setdefault(x["nr"], [0.0, 0.0]); w = float(x.get("n_px") or 1); s[0] += float(x["stoer_nah"]) * w; s[1] += w
    if not je: return None
    p = {nr: a / max(b, 1e-9) for nr, (a, b) in je.items()}; nahe = [nr for nr, v in p.items() if v >= STOER_NAH_ANTEIL]
    return dict(fotos=len(p), nahe=len(nahe), anteil=round(len(nahe) / len(p), 2), median=round(float(np.median(list(p.values()))), 2), namen=sorted(nahe)[:6])


# ------------------------------------------------------------------------------------------------ Urteil je Befund
def stoerung_urteil(b):
    """-> (stoerung, anteil 0..1, beleg). Reihenfolge: (1) Finder-Klasse mit Beleg (fremd_umriss, bildfest, Wolken/Foto-Malerei, Stoerer-Klasse) = 1,0;
    (2) stoer_probe: Anteil stoerer-naher Fleckfotos >= STOER_FOTO_ANTEIL -> fremdobjekt; (3) Malerei aus farb_probe NUR wenn die Probe dem Fleck gehoert
    (nicht probe_geerbt/teil_von) und fotos_eben >= MALEREI_FOTOS: Anteil = anteil_eben x min(1, verortet/VERORTET_VOLL) (Mischfleck anteilig); (4) unscharf_probe >= UNSCHARF_FOTO_ANTEIL -> verwackelt;
    sonst keine. Maximal EIN Grund (der staerkste Anteil gewinnt), alle weiteren stehen im Beleg."""
    k = b.get("klasse")
    if k == "fremdobjekt": return "fremdobjekt", 1.0, f"Finder-Klasse: {b.get('klasse_grund')}"
    if k == "malerei": return "malerei", 1.0, f"Finder-Klasse: {b.get('klasse_grund')}"
    kand, notiz = [], []
    sp = b.get("stoer_probe")
    if sp:
        if sp["anteil"] >= STOER_FOTO_ANTEIL: kand.append(("fremdobjekt", float(sp["anteil"]), f"{sp['nahe']}/{sp['fotos']} Fleckfotos mit Fleckpixeln <= {STOER_NAH_PX} px an der Stoermaske (Median {sp['median']})"))
        else: notiz.append(f"stoer_probe {sp['nahe']}/{sp['fotos']} Fotos stoerer-nah (< {STOER_FOTO_ANTEIL})")
    fp = b.get("farbkante_probe")
    if fp:
        if b.get("probe_geerbt") or b.get("teil_von"): notiz.append("farb_probe geerbt vom Sammelfleck (zaehlt nicht)")
        else:
            ver = (fp.get("eben", 0) + fp.get("relief", 0)) / max(1, fp.get("punkte", 0)); ma = float(fp.get("anteil_eben", 0)) * min(1.0, ver / VERORTET_VOLL)
            if ma >= MALEREI_ANTEIL and fp.get("fotos_eben", 0) >= MALEREI_FOTOS:
                kand.append(("malerei", round(ma, 2), f"farb_probe eben {fp['eben']} / Relief {fp['relief']} (Anteil eben {fp['anteil_eben']}, verortet {ver:.0%}, {fp['fotos_eben']} Fotos, {fp['unklar']} unklar von {fp['punkte']})"))
            else: notiz.append(f"farb_probe eben {fp.get('eben')} Relief {fp.get('relief')} Anteil eben {fp.get('anteil_eben')}, verortet {ver:.0%}: Malerei-Anteil {ma:.2f} < {MALEREI_ANTEIL} oder < {MALEREI_FOTOS} Fotos")
    up = b.get("unscharf_probe")
    if up:
        if up["anteil"] >= UNSCHARF_FOTO_ANTEIL: kand.append(("verwackelt", float(up["anteil"]), f"{up['unscharf']}/{up['gemessen']} Fleckfotos unscharf (Mass > {up['grenze']})"))
        else: notiz.append(f"unscharf {up['unscharf']}/{up['gemessen']} Fotos")
    if not kand: return "keine", 0.0, ("kein Stoerbeleg" + (": " + "; ".join(notiz) if notiz else " (keine Probe an diesem Fleck verfuegbar)"))
    s, a, t = max(kand, key=lambda c: c[1])
    return s, round(min(1.0, a), 2), t + (" | " + "; ".join(notiz) if notiz else "")


def summen(befunde):
    """Alte Summe bleibt: schwere_summe. Zweite Summe: schwere_modellfehler = Summe schwere x (1 - stoerung_anteil); schwere_stoerung = Rest, je Art."""
    alt = sum(float(b["schwere"]) for b in befunde)
    sto = {}; mf = 0.0
    for b in befunde:
        a = float(b.get("stoerung_anteil", 0.0)); s = float(b["schwere"]); mf += s * (1 - a)
        if a > 0: sto[b["stoerung"]] = sto.get(b["stoerung"], 0.0) + s * a
    return dict(schwere_summe=round(alt, 3), schwere_modellfehler=round(mf, 3), schwere_stoerung=round(sum(sto.values()), 3),
                schwere_stoerung_je_art={k: round(v, 3) for k, v in sorted(sto.items())},
                n_je_stoerung={k: sum(1 for b in befunde if b.get("stoerung") == k) for k in sorted({b.get("stoerung") for b in befunde})})


def annotieren(befunde):
    """Setzt stoerung/stoerung_anteil/stoerung_beleg an jeden Befund (ausser ungeprueft: keine Schwere) und liefert summen(). Schwere/Art bleiben."""
    for b in befunde:
        if b.get("art") == "ungeprueft": b["stoerung"], b["stoerung_anteil"], b["stoerung_beleg"] = "keine", 0.0, "ungeprueft (keine Schwere)"; continue
        b["stoerung"], b["stoerung_anteil"], b["stoerung_beleg"] = stoerung_urteil(b)
    return summen(befunde)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("liste"); ap.add_argument("--aus")
    a = ap.parse_args(argv)
    d = json.load(open(a.liste)); S = annotieren(d["befunde"]); d["stoerung_summen"] = S
    print("STOERUNG", json.dumps(S, ensure_ascii=False))
    if a.aus: json.dump(d, open(a.aus, "w"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
