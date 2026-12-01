#!/usr/bin/env python3
"""sweep_aufloesung.py - AUFLOESUNG des Ebenen-Sweeps bei Tiefen-DIFFERENZEN (30.11.2026, Blindpruefung wand1 Schwabentor, Befunde 5 und 11).

ANLASS: Der Ebenen-Sweep (fassade/tiefe_<fid>.npz, Feld w) prueft Ebenen im Abstand einer STUFE (Schwabentor 0,05 m). Werkzeuge bildeten Tiefen-Differenzen
als Median(A) - Median(B) und nahmen das Ergebnis als Mass:
  - Fenster Sued z 23,6 (schlitze_wandbild.eintrag -> loch_gewaende.sweep_werte): Lochtiefe 0,050 m = genau EINE Stufe -> im Modell ein Strich (0,57 mm),
    im Foto ein dunkles Fenster mit Leibung; dieselbe Kette misst die Rueckwand an 3 Fenstern per Parallaxe mit 0,15-0,22 m.
  - Ortsteine (ortsteine.vorsprung_messen): Stein gegen Putz 0,000 / 0,050 m - nur ganze Stufen, 6 von 9 Kanten 'ausserhalb Guard' -> ANNAHME Druckmass.
KLASSE: Mass unterhalb der Messaufloesung als Messwert genommen (Median quantisierter Werte springt um ganze Stufen).
REGEL: (1) stufe(w) = Ebenenabstand aus den Werten selbst (haeufigster Abstand benachbarter Werte), nichts eingetragen.
       (2) Eine Differenz ist nur dann ein Mass, wenn sie mehr als AUFLOESUNG_FAKTOR Stufen betraegt (aufgeloest); sonst 'unter der Aufloesung' -> der Aufrufer
           nimmt seinen Fallback (ANNAHME/Formfamilie) statt einer Scheingenauigkeit.
       (3) teilstufen_differenz(a, b): Differenz der getrimmten Mittel (Rauschen verteilt die Werte ueber mehrere Stufen = Dither) mit Standardfehler; gilt nur,
           wenn beide Seiten ueber >= 2 Stufen streuen (sonst kein Dither, Mittel = Stufe) und die Differenz > 2 Standardfehler ist.
Nur numpy. Konstanten in tools/schwellen_register.json.
Verwandt: tools/schlitze_wandbild.py, tools/ortsteine.py (andere Sweep-Nutzer) - hier nur Aufloesungs-Messung des Kanten-Tiefen-Sweeps, kein Bau
"""
import numpy as np

AUFLOESUNG_FAKTOR = 1.5   # Differenz muss > 1,5 Sweep-Stufen sein, um als Mass zu gelten (eine Stufe = Quantisierung; 30.11.2026, Fenster Sued 0,050 = 1 Stufe)
TRIMM = 0.1               # getrimmtes Mittel: je 10 % oben/unten weg (Ausreisser der Mehrdeutigkeit auf glattem Putz)


def stufe(w, gut=None):
    """Ebenenabstand des Sweeps aus den Werten: haeufigster positiver Abstand benachbarter eindeutiger Werte (auf 0,1 mm gerundet). None ohne >= 3 Werte."""
    v = np.asarray(w, float)
    if gut is not None: v = v[np.asarray(gut, bool)]
    v = np.unique(np.round(v[np.isfinite(v)], 4))
    if len(v) < 3: return None
    d = np.round(np.diff(v), 4); d = d[d > 1e-4]
    if not len(d): return None
    werte, n = np.unique(d, return_counts=True)
    return float(werte[np.argmax(n)])


def aufgeloest(d, s, faktor=AUFLOESUNG_FAKTOR):
    """True, wenn die Differenz d (m) groesser als faktor x Stufe s ist (s None = Aufloesung unbekannt -> True, altes Verhalten)."""
    return s is None or abs(float(d)) > faktor * float(s)


def _getrimmt(x, q=TRIMM):
    x = np.sort(np.asarray(x, float)); k = int(len(x) * q); x = x[k:len(x) - k] if len(x) - 2 * k >= 3 else x
    return float(x.mean()), float(x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 1 else float("inf")


def teilstufen_differenz(a, b, s, min_n=20):
    """Differenz mean(a) - mean(b) unter der Stufe s (Dither). Liefert (d, standardfehler, grund) - d None, wenn nicht belastbar."""
    a = np.asarray(a, float); b = np.asarray(b, float)
    if len(a) < min_n or len(b) < min_n: return None, None, f"zu wenig Werte ({len(a)}/{len(b)} < {min_n})"
    if s is not None:
        for nm, x in (("A", a), ("B", b)):
            if len(np.unique(np.round(x, 4))) < 2 or np.percentile(x, 90) - np.percentile(x, 10) < 2 * s - 1e-6:
                return None, None, f"Seite {nm} streut ueber weniger als 2 Stufen - kein Dither, Mittel nicht unter der Stufe aufgeloest"
    ma, sa = _getrimmt(a); mb, sb = _getrimmt(b); d = ma - mb; se = float(np.hypot(sa, sb))
    if abs(d) <= 2 * se: return None, round(se, 4), f"Differenz {d:+.4f} nicht ueber 2 Standardfehler ({se:.4f})"
    return round(d, 4), round(se, 4), f"Teilstufen-Mittel (getrimmt {int(TRIMM * 100)} %): {d:+.4f} +- {se:.4f} m bei Stufe {s} m"
