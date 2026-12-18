#!/usr/bin/env python3
"""bau_tor.py - BAU-TOR fuer gemessene Zusatzteile (17.12.2026, P-W Laterne-Rueckschritt kurz_20261217_021934: Glocke + Joch aus 'Mehrheit/MAD' gebaut, obwohl
2-4 von 4-10 Fotos je Zeile Himmel an der Achse sahen -> Bestenliste RUECKSCHRITT z 47,89, gestapelte Modellkanten ohne Fotokante).
Regel (wie Fuss/Anlauf aus Silhouetten, P-W 17.12.): ein Teil wird nur gebaut, wenn es GEPAART auf denselben Beobachtungen (Foto x Zeile, mit Teil gegen ohne Teil)
belegt besser ist:
  - je Foto Delta = Punktzahl mit Teil - Punktzahl ohne Teil (0..1-Skala); besser ab +DELTA_MIN, schlechter ab -DELTA_MIN,
  - Mittel der Deltas >= DELTA_MIN, besser > VERHAELTNIS * schlechter und mindestens MIN_FOTOS Fotos besser.
Sonst: nicht bauen, Fleck + Fotoauftrag (der Aufrufer meldet den Grund). Mehrheit allein reicht nicht: uneinige Fotos = Ursache klaeren oder Teil nicht bauen
(OBERSTE REGEL, Gestalt nur aus Fotokanten).
Aufruf als Bibliothek: bau_tor.urteil({foto: (punkte_ohne, punkte_mit)}) -> dict(bauen, n, n_besser, n_schlechter, delta_mittel, grund)."""

DELTA_MIN = 0.05     # wie fuss_aus_silhouette.gepaart (Anteil +-0,05 auf der normierten Kantenskala); kleiner = Rauschen eines Fotos
VERHAELTNIS = 1.2    # besser > schlechter + 20 % (Auftrag P-W 17.12.; bei 5 schlechter muessen > 6 besser sein)
MIN_FOTOS = 3        # Formfamilie/Teil aus >= 3 Fotos (KERNMETHODE)


def urteil(je_foto, delta_min=DELTA_MIN, verhaeltnis=VERHAELTNIS, min_fotos=MIN_FOTOS):
    """je_foto {foto: (ohne, mit)} -> Urteil. Fotos ohne Wert (None) zaehlen nicht."""
    d = {k: float(v[1]) - float(v[0]) for k, v in (je_foto or {}).items() if v is not None and v[0] is not None and v[1] is not None}
    nb = sum(1 for x in d.values() if x >= delta_min); ns = sum(1 for x in d.values() if x <= -delta_min)
    dm = sum(d.values()) / len(d) if d else 0.0
    grund = []
    if len(d) < min_fotos: grund.append(f"nur {len(d)} Fotos gepaart messbar (verlangt {min_fotos})")
    if dm < delta_min: grund.append(f"Mittel gepaart {dm:+.3f} < +{delta_min}")
    if not nb > verhaeltnis * ns: grund.append(f"besser {nb} nicht > {verhaeltnis:g} x schlechter {ns}")
    if nb < min_fotos: grund.append(f"nur {nb} Fotos besser (verlangt {min_fotos})")
    return dict(bauen=not grund, n=len(d), n_besser=nb, n_schlechter=ns, delta_mittel=round(dm, 3),
                je_foto={k: round(v, 3) for k, v in sorted(d.items())}, grund="; ".join(grund) or None,
                regel=f"gepaart Mittel >= +{delta_min}, besser > {verhaeltnis:g} x schlechter, >= {min_fotos} Fotos besser (tools/bau_tor.py)")
