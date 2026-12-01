#!/usr/bin/env python3
"""test_familien_ausreisser.py - Praezision je Zone nur ueber Fotos MIT Modellkante + Familien-Ausreisser-Tor (tools/versuche/dreiervergleich_1128/dreiervergleich.py,
29.11.2026), < 2 s, nur CPU, synthetisch.

Anlass (Dreiervergleich 1128i, 71 Fotos, Doku/projekt/kanten-messen/vergleich-am-foto.md Punkt 3): fenster_f03/_2 der Kette galten mit 'Praezision 0,31/0,23' als
ERFUNDENE Form (Familien-Ausreisser). Nachgemessen: in 15 bzw. 14 von 27/23 Fotos hat das Modell in der Zone GAR KEINE groben Kanten (mk_px 0: Schlitz 0,12 m,
7-cm-Gewaende unter der Knick-/Sprungschwelle von foto_diff.normalenkanten) - diese Fotos zaehlten als Praezision 0. Ueber die Fotos mit Modellkante: 0,69/0,58.
Teile:
  A praezision_zone: 10 Fotos, 6 ohne Modellkante, 4 mit P 0,8 -> praez 0,80 (alt 0,32 = ROT-Probe), pixelgewichtet, n_mit_kante 4.
  B familien_ausreisser: fuenf Fenster-Zonen P 0,85-0,92, eine Zone P 0,30 in 6 Fotos (echt erfunden) -> AUSREISSER; die Zone aus A (P 0,80 mit Kante) -> passt;
    eine Zone mit Modellkanten in nur 2 Fotos -> 'nicht belegt' (kein Urteil). ROT-Probe: mit der alten Praezision waere die A-Zone AUSREISSER.
  C familie_von: Zonennamen -> Familie.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "versuche", "dreiervergleich_1128"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dreiervergleich as DV

F = 0


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


def je(praez_mk):
    """[(praez, mk_px)] -> teil_fotoform-artige Eintraege je Foto."""
    return {f"foto{i}": dict(praez=p, recall=0.2, mk_px=m) for i, (p, m) in enumerate(praez_mk)}


def main():
    print("A) Praezision nur ueber Fotos mit Modellkante")
    a = je([(0.0, 0)] * 6 + [(0.8, 500), (0.8, 300), (0.7, 100), (0.9, 100)])
    P = DV.praezision_zone(a, sorted(a))
    pruef(abs(P["praez"] - 0.80) < 1e-6 and P["n_mit_kante"] == 4, f"praez {P['praez']} ueber {P['n_mit_kante']} Fotos mit Kante (soll 0,80 / 4)")
    pruef(abs(P["praez_alle"] - 0.32) < 1e-6, f"ROT-Probe alte Definition (Mittel ueber alle Fotos, mk_px 0 = 0): {P['praez_alle']} - sah aus wie erfundene Form")
    pruef(abs(P["praez_pixel"] - (0.8 * 800 + 0.7 * 100 + 0.9 * 100) / 1000) < 1e-3, f"pixelgewichtet {P['praez_pixel']}")
    alt = {k: {kk: vv for kk, vv in v.items() if kk != "mk_px"} for k, v in a.items()}
    pruef(DV.praezision_zone(alt, sorted(alt))["praez"] == P["praez_alle"], "ohne mk_px (alter Bericht) wie bisher: jedes Foto zaehlt")

    print("B) Familien-Ausreisser")
    def zone(p_list):
        j = je(p_list); Q = DV.praezision_zone(j, sorted(j)); return dict(modelle={"k": dict(Q)})
    Z = {f"fenster_f0{i}": zone([(0.85 + 0.015 * i + 0.01 * (j % 2), 400) for j in range(8)]) for i in range(5)}
    Z["fenster_f05"] = zone([(0.3 + 0.02 * (j % 3), 400) for j in range(6)])              # echt erfunden: Kanten da, aber nicht am Foto
    Z["fenster_f06"] = dict(modelle={"k": dict(DV.praezision_zone(a, sorted(a)))})          # Fall A
    Z["fenster_f07"] = zone([(0.0, 0)] * 8 + [(0.9, 50), (0.9, 50)])                       # kaum sichtbar
    Z["uhr_f00"] = zone([(0.2, 400)] * 5)                                                   # andere Familie, allein
    A = DV.familien_ausreisser(Z, "k")
    pruef(A["fenster_f05"]["urteil"] == "AUSREISSER", f"echt erfundene Form: {A['fenster_f05']}")
    pruef(A["fenster_f06"]["urteil"] == "passt", f"Zone mit vielen Fotos ohne Modellkante, aber P 0,80 wo sichtbar: {A['fenster_f06']['urteil']}")
    pruef(A["fenster_f07"]["urteil"] == "nicht belegt", f"Modellkanten nur in 2 Fotos: {A['fenster_f07']}")
    pruef(all(A[f"fenster_f0{i}"]["urteil"] == "passt" for i in range(5)), "Familie selbst passt")
    pruef(A["uhr_f00"]["urteil"] == "kein Urteil", f"Familie mit einer Zone: kein Urteil ({A['uhr_f00'].get('grund')})")
    Zalt = dict(Z); Zalt["fenster_f06"] = dict(modelle={"k": dict(praez=P["praez_alle"], praez_se=0.12, n_mit_kante=10)})
    pruef(DV.familien_ausreisser(Zalt, "k")["fenster_f06"]["urteil"] == "AUSREISSER", "ROT-Probe: mit der alten Praezision (0,32) waere die Zone ein Ausreisser")

    print("C) Familie aus dem Zonennamen")
    pruef([DV.familie_von(z) for z in ("fenster_f03_2", "fenster_tuer_f04", "uhr_f00", "linien_band_f03", "dachflaeche")] ==
          ["fenster", "fenster_tuer", "uhr", "linien_band", "dachflaeche"], "fenster_f03_2 -> fenster, fenster_tuer_f04 -> fenster_tuer, ...")
    print(f"test_familien_ausreisser: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
