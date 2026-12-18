#!/usr/bin/env python3
"""rest_gepaart.py - GEPAARTE AUSWERTUNG des Restwerts je Foto, je TEIL getrennt (18.12.2026, Panel wf_3fca9a17 + Rohdatenpruefung).

Anlass: rest_m je Foto ist das Mittel aus chamfer_fehlt_m, chamfer_zuviel_m, umriss_xor_m. Befunde an baseline1218:
  - umriss_xor traegt ~70 % der Summe, 8 Fotos an der Kappe 4,0 m ~20 % des Mittels -> Bauten an Fenstern/Relief bewegen die Summe kaum.
  - bei 35 von 160 Fotos fehlt umriss_xor (None): rest_m mischt dort ein Mittel aus 2 statt 3 Teilen.
  - die 17 Fotos mit kamera_tor (Kamera vom Finder selbst verworfen) streuen bis 10x staerker und verdecken kleine Dosen
    (wand_2cm chamfer_zuviel: t 1,8 mit ihnen, 4,8 ohne).
  - das Band 0,031 m ist ein BAU-Band (2 Bau-Nullpaare x 1,5), kein Mass fuer gepaarte Messung auf identischem Fotosatz (dort exakt 0).
Dieses Werkzeug aendert das Messgeraet NICHT (liest nur abweichungen.json zweier Laeufe). Es ist eine Zusatzauswertung:
  je Teil die Differenz NACHHER - VORHER je Foto, nur Fotos, die in BEIDEN Laeufen gueltig sind (Wert vorhanden, kein kamera_tor),
  Mittel, Standardfehler GEBUENDELT je Standpunkt (Videobilder eines Clips sind nicht unabhaengig), t = Mittel / SE, Vorzeichenzahl.
PFLICHT: gleicher finder_version und gleiche Kamera (kam_hash) je Foto in beiden Laeufen, sonst rc 2 (Messgeraet gemischt).
GRENZE: die t-Schwelle ist bis zur Placebo-Dosis eine ANNAHME (Falsch-Positiv-Rate unbekannt); das Urteil heisst darum 'Hinweis', kein Tor.
Aufruf: python3 -I tools/rest_gepaart.py VORHER/abweichungen.json NACHHER/abweichungen.json [--t 3.0] [--k_dir .../messprotokoll] [--aus x.json]
Test: tools/test_rest_gepaart.py. Verwandt: tools/restkarte_vergleich.py (Flecken/Karte), tools/messnachweis.py (Dosen, Band)."""
import sys, os, re, json, math, argparse

TEILE = ("chamfer_fehlt_m", "chamfer_zuviel_m", "umriss_xor_m", "rest_m")


def buendel(nr, k_dir=None, raster_m=2.0):
    """Buendel-Schluessel eines Fotos: Videoclip (Name vor __vf_), sonst Standort im Raster raster_m (wenn K-Datei lesbar), sonst das Foto selbst."""
    m = re.match(r"(.*)__vf_\d+", nr)
    if m: return "clip:" + m.group(1)
    if k_dir:
        try:
            s = json.load(open(os.path.join(k_dir, f"K-{nr}.json")))["kamera"]["standort_xyz"]
            return "ort:" + ",".join(str(int(math.floor(float(v) / raster_m))) for v in s)
        except Exception: pass
    return "foto:" + nr


def teil_statistik(paare):
    """paare = [(buendel, differenz)] -> Mittel, gebuendelter Standardfehler, t, Vorzeichen. SE = sqrt(sum_b (sum_i (d_i - mittel))^2) / n (cluster-robust)."""
    n = len(paare)
    if n == 0: return dict(n=0, buendel=0, mittel=None, se=None, t=None, plus=0, minus=0)
    mittel = sum(d for _, d in paare) / n; B = {}
    for b, d in paare: B[b] = B.get(b, 0.0) + (d - mittel)
    g = len(B); korr = g / (g - 1) if g > 1 else 1.0
    se = math.sqrt(korr * sum(v * v for v in B.values())) / n
    t = mittel / se if se > 0 else (0.0 if mittel == 0 else math.copysign(float("inf"), mittel))
    return dict(n=n, buendel=g, mittel=mittel, se=se, t=t, plus=sum(1 for _, d in paare if d > 1e-9), minus=sum(1 for _, d in paare if d < -1e-9))


def vergleichen(vor, nach, t_grenze=3.0, k_dir=None):
    A, B = vor.get("rest_je_foto") or {}, nach.get("rest_je_foto") or {}
    fa, fb = vor.get("finder_version"), nach.get("finder_version")
    if fa != fb: return dict(fehler=f"Messgeraet gemischt: finder_version {fa} != {fb}")
    gemeinsam = [n for n in A if n in B]
    kam = [n for n in gemeinsam if A[n].get("kam_hash") != B[n].get("kam_hash")]
    if kam: return dict(fehler=f"Kamera gewechselt bei {len(kam)} Fotos (kam_hash), z. B. {kam[0]}")
    verworfen = [n for n in gemeinsam if A[n].get("kamera_tor") or B[n].get("kamera_tor")]
    gut = [n for n in gemeinsam if n not in set(verworfen)]
    erg = dict(finder_version=fa, fotos_vor=len(A), fotos_nach=len(B), gemeinsam=len(gemeinsam), ungepaart=len(A) + len(B) - 2 * len(gemeinsam),
               verworfen_kamera_tor=len(verworfen), t_grenze=t_grenze, t_grenze_herkunft="ANNAHME bis Placebo-Dosis", teile={})
    for teil in TEILE:
        p = [(buendel(n, k_dir), B[n][teil] - A[n][teil]) for n in gut if A[n].get(teil) is not None and B[n].get(teil) is not None]
        s = teil_statistik(p); s["ohne_wert"] = len(gut) - len(p)
        s["hinweis"] = "kein Nachweis" if s["t"] is None or abs(s["t"]) < t_grenze else ("schlechter" if s["t"] > 0 else "besser")
        erg["teile"][teil] = s
    return erg


def zeilen(e):
    if e.get("fehler"): return ["REST GEPAART: KEIN URTEIL - " + e["fehler"]]
    Z = [f"REST GEPAART (Finder {e['finder_version']}): {e['gemeinsam']} gemeinsame Fotos, {e['verworfen_kamera_tor']} mit kamera_tor ausgeschlossen, "
         f"{e['ungepaart']} ungepaart; t-Grenze {e['t_grenze']:g} ({e['t_grenze_herkunft']})"]
    for teil, s in e["teile"].items():
        if not s["n"]: Z.append(f"  {teil:17s} keine gueltigen Paare"); continue
        Z.append(f"  {teil:17s} n {s['n']:3d} ({s['buendel']} Buendel, {s['ohne_wert']} ohne Wert)  Mittel {s['mittel']:+.4f} m  SE {s['se']:.4f}  t {s['t']:+.1f}  "
                 f"{s['plus']} schlechter / {s['minus']} besser -> {s['hinweis']}")
    return Z


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("vorher"); ap.add_argument("nachher"); ap.add_argument("--t", type=float, default=3.0)
    ap.add_argument("--k_dir"); ap.add_argument("--aus"); a = ap.parse_args()
    e = vergleichen(json.load(open(a.vorher)), json.load(open(a.nachher)), a.t, a.k_dir)
    print("\n".join(zeilen(e)))
    if a.aus: json.dump(e, open(a.aus, "w"), indent=1)
    return 2 if e.get("fehler") else 0


if __name__ == "__main__":
    sys.exit(main())
