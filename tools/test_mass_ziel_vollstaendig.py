#!/usr/bin/env python3
"""test_mass_ziel_vollstaendig.py - Waechter: MASS_ZIEL (tools/bauart_kanten.py) ist VOLLSTAENDIG (04.12.2026).

Aufruf: python3 tools/test_mass_ziel_vollstaendig.py   (rc 0 = alle Pruefungen gruen, 1 = Fehler; synthetisch, < 5 s, ohne GPU)

Anlass (echt lauf4 04.12.): fenster nische/z1 (Bogenscheitel) und Uhr-Mitte u/z hatten kein MASS_ZIEL bzw. keine Grundform -> 'kein Mass' in foto_suche,
die Elemente wurden nie vollstaendig gemessen, ohne dass ein Test rot war.
A. Jedes Feld, das eine Kantenfunktion (bauart_kanten.QUELLEN) aus einem VOLLEN Element liest (Aufzeichnung der Zugriffe), steht in MASS_ZIEL oder in
   MASS_AUSNAHMEN mit Grund (Bauart ganz: BAUART_AUSNAHMEN). Neues Feld in einem Baustein ohne Eintrag -> rot.
B. Jeder MASS_ZIEL-Eintrag liefert in foto_suche.erwartete_kanten mindestens eine Zielkante (Grundform der Suche) - Bogenscheitel rund UND gerade.
C. Ausnahmen/Ziele ohne Feld in einem Baustein = toter Eintrag -> rot.
Alter Stand (569419eb8): A rot (nische/z1 ohne Grundform, uhr u/z, vorbau u0.., MASS_AUSNAHMEN fehlt)."""
import os, sys, json, shutil

HIER = os.path.dirname(os.path.abspath(__file__))
if HIER not in sys.path: sys.path.insert(0, HIER)
import bauart_kanten as BA

FEHLER = []
# QUELLEN (Datei, Feld, Schluessel, Kantenfunktion) - aelterer Stand ohne QUELLEN: dieselbe Liste aus den Funktionsnamen (ALT-Vergleich)
QUELLEN = getattr(BA, "QUELLEN", None) or tuple(
    (d, f, s, getattr(BA, fn)) for d, f, s, fn in (("fenster_auto.json", "fenster", "fenster", "fenster_kanten"), ("oeffnungen_auto.json", "oeffnungen", "oeffnung", "oeffnung_kanten"),
                                                   ("uhren_auto.json", "uhren", "uhr", "uhr_kanten"), ("linien_auto.json", "bauteile", "band", "linien_kanten"),
                                                   ("ortsteine_auto.json", "kanten", "ortstein", "ortstein_kanten"), ("vorbauten_auto.json", "gruppen", "vorbau", "vorbau_kanten"))
    if hasattr(BA, fn))


def pruefe(ok, text):
    print(("  ok    " if ok else "  FEHLER ") + text)
    if not ok: FEHLER.append(text)


class Rec(dict):
    """dict, das jeden gelesenen Blattwert mit Pfad aufzeichnet (verschachtelte dicts -> Rec mit Praefix)."""
    def __init__(self, d, log, pre=""):
        super().__init__({k: (Rec(v, log, pre + k + "/") if isinstance(v, dict) else v) for k, v in d.items()}); self._log = log; self._pre = pre

    def _merk(self, k, v):
        if not isinstance(v, dict): self._log.add(self._pre + k)
        return v

    def __getitem__(self, k): return self._merk(k, dict.__getitem__(self, k))

    def get(self, k, d=None): return self._merk(k, dict.__getitem__(self, k)) if k in self else d


F = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0])
RUND = dict(form="rund", kaempfer=1.6, scheitel=2.0)
VOLL = {
    "fenster": [dict(u0=-0.4, u1=0.4, z0=0.5, z1=2.0, tiefe=0.3, bogen=dict(RUND),
                     nische=dict(u0=-1.0, u1=1.0, z0=0.0, z1=2.6, tiefe=0.1, bogen=dict(form="rund", kaempfer=1.6, scheitel=2.6)),
                     sohlbank=dict(u0=-0.5, u1=0.5, z0=0.4, z1=0.5, auskragung=0.05)),
                dict(u0=-0.4, u1=0.4, z0=0.5, z1=2.0, tiefe=0.3, bogen=dict(form="gerade", kaempfer=2.0, scheitel=2.0),
                     nische=dict(u0=-1.0, u1=1.0, z0=0.0, z1=2.6, tiefe=0.1))],
    "oeffnung": [dict(u=0.0, breite=3.0, kaempfer=2.5, scheitel=4.0, form="rund", unten=0.0, aussenmass=dict(breite=3.8, kaempfer=2.5, scheitel=4.4))],
    "uhr": [dict(u=0.0, z=10.0, d_aussen=2.0, d_innen=1.2, vektor=dict(ra=1.0, ri=0.6, band=dict(r_g0=0.8, r_g1=0.9), ziffer=dict(r0=0.65, r1=0.78))),
            dict(u=0.0, z=10.0, d_aussen=2.0, d_innen=1.2)],
    "band": [dict(u0=-3.0, u1=3.0, z0=5.0, z1=5.4, ausladung=0.15, art="gesims", profil=[[5.0, 0.0], [5.2, 0.1], [5.4, 0.15]])],
    "ortstein": [dict(u_kante=0.0, z0=0.0, z1=3.0, lagen=6, lang_m=0.6, kurz_m=0.4, richtung=1.0, vorsprung_m=0.02)],
    "vorbau": [dict(u0=-2.0, u1=2.0, z0=3.0, z1=6.0, kanten_mass=dict(ausladung=1.2)), dict(u0=-2.0, u1=2.0, z0=3.0, z1=6.0, ausladung=1.2)],
}


def gelesene_felder():
    """{schluessel: set(felder)} aus allen Kantenfunktionen mit den vollen Elementen."""
    out = {}
    for datei, feld, sl, fn in QUELLEN:
        log = set()
        for e in VOLL.get(sl, []):
            L = BA._Liste("f00", F); fn(L, Rec(e, log), 0)
        out[sl] = log
    return out


def main():
    print("A. jedes gelesene Feld hat MASS_ZIEL oder Ausnahme mit Grund")
    G = gelesene_felder()
    pruefe(set(G) == {q[2] for q in QUELLEN} and all(G[s] for s in G if s not in getattr(BA, "BAUART_AUSNAHMEN", {})),
           f"alle Bausteine aufgezeichnet ({', '.join(f'{s} {len(v)}' for s, v in G.items())})")
    for sl, felder in sorted(G.items()):
        if sl in getattr(BA, "BAUART_AUSNAHMEN", {}):
            pruefe(len(getattr(BA, "BAUART_AUSNAHMEN", {})[sl]) > 20, f"{sl}: ganze Bauart ausgenommen mit Grund"); continue
        for f in sorted(felder):
            z = BA.MASS_ZIEL.get((sl, f)); a = getattr(BA, "MASS_AUSNAHMEN", {}).get((sl, f))
            pruefe(z is not None or (isinstance(a, str) and len(a) > 20), f"{sl}/{f}: " + (f"MASS_ZIEL {z}" if z else (f"Ausnahme: {a[:70]}" if a else "WEDER MASS_ZIEL NOCH AUSNAHME")))
    print("C. keine toten Eintraege (Feld wird von keinem Baustein gelesen)")
    for (sl, f) in list(BA.MASS_ZIEL) + list(getattr(BA, "MASS_AUSNAHMEN", {})):
        if sl in G and f not in G[sl] and not (sl == "vorbau" and f == "ausladung") and not (sl == "uhr" and f in ("d_aussen", "d_innen")):
            pruefe(False, f"{sl}/{f}: Eintrag, aber kein Baustein liest das Feld")
    # vorbau/ausladung (ohne kanten_mass) und uhr d_aussen/d_innen (ohne vektor) liest der Baustein nur in der zweiten Variante - dort aufgezeichnet:
    pruefe("ausladung" in G["vorbau"] and "d_innen" in G["uhr"], "Varianten-Felder (vorbau ausladung ohne kanten_mass, uhr d_innen ohne vektor) aufgezeichnet")
    print("B. jeder MASS_ZIEL-Eintrag hat in foto_suche eine Zielkante (Grundform)")
    import foto_suche as FS
    import pfade as PF
    tmp = PF.temp_ordner("test_mass_ziel_")
    try:
        for datei, feld, sl, _ in QUELLEN:
            if sl in getattr(BA, "BAUART_AUSNAHMEN", {}): continue
            for i, e in enumerate(VOLL[sl]):
                J = {"f00": dict(F, **{feld: [e]})}
                json.dump(J, open(os.path.join(tmp, datei), "w"))
                for (s2, f), z in BA.MASS_ZIEL.items():
                    if s2 != sl: continue
                    teile = f.split("/"); x = e
                    for t in teile: x = x.get(t) if isinstance(x, dict) else None
                    if x is None: continue                                   # Feld in dieser Variante nicht vorhanden
                    pfad = f"f00/{feld}/0/{f}"
                    E, kasten, rechner = FS.erwartete_kanten(J, f"audit/{datei}", pfad, audit_dir=tmp)
                    zk = [q for q in (E or []) if q.get("ziel")]
                    pruefe(bool(zk), f"{sl}[{i}] {f} -> {z}: " + (f"{len(zk)} Zielkante(n) {sorted({q['art'] for q in zk})}" if zk else "KEINE Zielkante (kein Mass in foto_suche)"))
                os.remove(os.path.join(tmp, datei))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"ERGEBNIS: {len(FEHLER)} Fehler")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
