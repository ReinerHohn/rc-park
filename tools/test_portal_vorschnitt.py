#!/usr/bin/env python3
"""test_portal_vorschnitt.py - P-W 16.12.2026 (Kurzkette kurz_20261216_170815: BAUWEISE 64/67 rot, #110 '1 Fenster Fassade f04 (automatisch erkannt)' = katalog).

KLASSE: fenster_aus_json schneidet die Tuer f04 zuerst als Wandbild-Loch in der Ebene (Eintrag ohne gestalt_quelle -> Sammel-Beleg 'N Fenster ... (automatisch
erkannt)', Herkunft OWLv2 = katalog). loch_gewaende_spaet FUELLT diesen Schnitt danach und baut das Portal mit Profil aus triangulierten Fotokanten (eigenes Element,
gestalt_quelle portal_profil, vektor_fotomass). Der Vorschnitt ist damit ein VORGANG, kein Bauteil - er wurde aber als eigenes Katalog-Bauteil gezaehlt.
Fix (bauteile.fenster_aus_json): Eintraege mit gueltigem Portal-Profil (portal_profil_gueltig) -> eigener Beleg rolle 'vorgang', nicht im Sammel-Beleg.
Ohne gueltiges Profil (gestalt_quelle fehlt) bleibt die Tuer im Sammel-Beleg (katalog) - nichts wird schoengerechnet.
Aufruf: tools/py tools/test_portal_vorschnitt.py   rc 0 = gruen."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["RCPARK_GEWAENDE_BAUART"] = "erhaben"
from pfade import temp_ordner
import test_portal_profil as TP

F = 0


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


def lauf(profil):
    from bauteile import fenster_aus_json, loch_gewaende_spaet
    from bauweise_bilanz import klasse
    from manifold3d import Manifold as M
    f5 = TP.tuer_json(temp_ordner("test_portal_vs_"), profil)
    wand = M.cube((8.0, 3.0, 8.0)).translate((-4.0, -3.0, 0.0)); kf, b1 = fenster_aus_json(wand, f5)
    _, b2 = loch_gewaende_spaet(kf, f5)
    return [(klasse(x)[0], str(x.get("element"))) for x in b1 + b2]


def main():
    K = lauf(TP.profil_eintrag())
    kat = [k for k in K if k[0] in ("katalog", "ungemessen")]
    pruef(not kat, f"Profil gueltig: kein Katalog-/ungemessenes Element (Vorschnitt = Vorgang) -> {kat}")
    pruef(any(k[0] == "vorgang" and "Vorschnitt" in k[1] for k in K), f"Vorschnitt als Vorgang belegt -> {[k for k in K if k[0] == 'vorgang']}")
    pruef(any(k[0] == "vektor_fotomass" and "Portal mit Profil" in k[1] for k in K), "Portal mit Profil bleibt Vektor-Element")
    K0 = lauf(TP.profil_eintrag(gq=False))
    pruef(any(k[0] == "katalog" and "automatisch erkannt" in k[1] for k in K0), f"Profil ohne gestalt_quelle: Tuer bleibt Katalog (kein Schoenrechnen) -> {K0}")
    print(f"test_portal_vorschnitt: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
