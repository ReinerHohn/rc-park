#!/usr/bin/env python3
"""grenze.py - GRENZABSTAND eines Tor-Urteils (25.11.2026, Befund "Schwelle an der Grenze": Konsole Breite 0,1499999 gegen 0,15, Torbogen 33 % gegen 40 %,
Verwandt/Vorlaeufer: tools/messung_pruefen.py, tools/massstab_hoehe_tor.py (Messung/Urteil mit Grenzabstand).
Teil 1 1,8-2,3 % gegen 2 % - ein fester Vergleich `wert > schwelle` entscheidet dort per Rauschen, und niemand sieht, dass es knapp war).

  urteil(wert, schwelle, unsicherheit, k=1.0) -> "JA" | "NEIN" | "UNENTSCHIEDEN"
      "JA"            wert liegt SICHER ueber der Schwelle:  wert - k * unsicherheit >  schwelle
      "NEIN"          wert liegt SICHER darunter (oder auf): wert + k * unsicherheit <= schwelle
      "UNENTSCHIEDEN" das Band wert +- k * unsicherheit enthaelt die Schwelle (oder wert ist NaN/None)
  gruen(urteil_, gruen_bei) -> True NUR bei genau dem gruenen Urteil. UNENTSCHIEDEN ist NIE gruen (Regel: ein Grenzfall darf ein Tor nie bestehen lassen).
  abstand(wert, schwelle, unsicherheit) -> Grenzabstand in Unsicherheiten ((wert - schwelle) / unsicherheit), fuer Berichte.

Die Unsicherheit liefert der Aufrufer (schon berechnet, z. B. MAD/sqrt(n), Streuung je Foto); sie ist nie 0 per Annahme: None/negativ/NaN = ValueError.
Opt-in: das Werkzeug aendert kein bestehendes Urteil von selbst. Einsatzbeispiel: tools/hoehe_gegen_dom1.py (Block 'grenze', nur Bericht, rc unveraendert).
Test: tools/test_grenze.py.
"""
import math

JA, NEIN, UNENTSCHIEDEN = "JA", "NEIN", "UNENTSCHIEDEN"


def _zahl(x):
    try: x = float(x)
    except (TypeError, ValueError): return None
    return None if math.isnan(x) else x


def urteil(wert, schwelle, unsicherheit, k=1.0):
    """Liegt wert ueber schwelle? JA / NEIN / UNENTSCHIEDEN (Band wert +- k * unsicherheit beruehrt die Schwelle)."""
    u = _zahl(unsicherheit)
    if u is None or u < 0 or math.isinf(u): raise ValueError(f"grenze.urteil: Unsicherheit muss eine Zahl >= 0 sein (nicht {unsicherheit!r}) - nie stillschweigend 0 annehmen")
    s = _zahl(schwelle)
    if s is None: raise ValueError(f"grenze.urteil: Schwelle {schwelle!r} ist keine Zahl")
    w = _zahl(wert)
    if w is None: return UNENTSCHIEDEN
    if w - k * u > s: return JA
    if w + k * u <= s: return NEIN
    return UNENTSCHIEDEN


def gruen(urteil_, gruen_bei):
    """True nur, wenn das Urteil genau das gruene ist (gruen_bei 'JA' oder 'NEIN'); UNENTSCHIEDEN ist nie gruen."""
    if gruen_bei not in (JA, NEIN): raise ValueError("gruen_bei muss 'JA' oder 'NEIN' sein")
    return urteil_ == gruen_bei


def abstand(wert, schwelle, unsicherheit):
    """Grenzabstand in Unsicherheiten; inf bei Unsicherheit 0 und wert != schwelle, None ohne Wert."""
    w, s, u = _zahl(wert), _zahl(schwelle), _zahl(unsicherheit)
    if w is None or s is None or u is None: return None
    if u == 0: return 0.0 if w == s else math.copysign(math.inf, w - s)
    return (w - s) / u
