"""Realismus-Eichung der Synthetik an der Realitaet (02.12.2026, Nutzer: "Synthetiktests an der Realitaet testen ... in der Realitaet merken, was in der
Synthetik noch fehlt, so zurueckspielen und so eine richtige Verbesserungsloop bauen").

IDEE: An einem (weitgehend) RICHTIGEN Modell sind die Messwerte der Kantenmessung reine Stoerung. Dieselben Kennzahlen werden gemessen
  echt   : V3 im Pruefsatz (teil_fotoform-Bericht mess_v3_a.json, Feld 'groesse' je Zone und Foto = kante_signiert.messen),
  synth  : richtige Modelle im Simulator (tests/synth_szene.py), glatt und mit Mauerwerk.
Ist die Synthetik in einer Kennzahl deutlich sauberer als die Realitaet (p90 synth < LUECKE_FAKTOR x p90 echt), fehlt ihr ein Phaenomen
-> Eintrag 'Synthetik-Luecke' (Kennzahl, Zahlen) -> Simulator ergaenzen, bis die Kennzahl passt -> erst dann Methode aendern (beide Welten gruen).
ANNAHME: V3 ist nicht fehlerfrei (Nutzer: V3 nicht Wahrheit) - echte Kennzahlen sind eine OBERGRENZE der Stoerung; der Pruefsatz zaehlt V3-Meldungen
trotzdem als Falschmeldung (Coordinator 29.11.).

Kennzahlen je Foto und Zone (alle in Pixeln, damit Massstab-unabhaengig):
  richtung_px : |Median-Versatz je Kantenrichtung| / m_je_px       (Grundlage Richtungsurteil)
  stueck_px   : |Versatz schlechtestes Kantenstueck| / m_je_px      (Grundlage Stueckurteil, 02.12. an echten Fotos 5 Fehlalarme)
  form_c_px   : |Formwert c| je Foto                                (Grundlage Formurteil, Tuermchen c -12..+20 px)
Aufruf: python synth_realismus.py [mess_v3_a.json] [--aus J]  -> Exit 0 (immer; Bericht), Luecken stehen im Bericht."""
import sys, os, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import synth_szene as S
import synth_3d_befund as B
import kante_signiert as KS

ECHT_STANDARD = "/media/oem/rcdaten/tmp/synth_echt_0212/dv_r3k/mess_v3_a.json"
LUECKE_FAKTOR = 0.5
KENN = ("richtung_px", "stueck_px", "form_c_px")
# Welten der Synthetik (Schleife: jede gefundene Luecke = ein Phaenomen mehr): (Name, Textur, Kamera-Lagefehler Std [Grad])
# Runde 1 (02.12.): Mauerwerk erklaert stueck_px + form_c_px; Runde 2: richtung_px 1 px gegen echt 7 px -> Kamera-Lagefehler
WELTEN = [("synth glatt", None, 0.0), ("synth Mauerwerk", True, 0.0), ("synth Mauerwerk+Lage 0,1", True, 0.1), ("synth Mauerwerk+Lage 0,25", True, 0.25)]


def kennzahlen(g):
    """g = kante_signiert.messen-Ergebnis eines Fotos -> {kennzahl: [werte]}."""
    out = {k: [] for k in KENN}
    if not isinstance(g, dict) or not g.get("m_je_px"): return out
    m = float(g["m_je_px"])
    for r in (g.get("je_richtung") or {}).values():
        if isinstance(r, dict) and r.get("d_m") is not None: out["richtung_px"].append(abs(r["d_m"]) / m)
    for r in (g.get("je_richtung_stueck") or {}).values():
        if isinstance(r, dict) and r.get("d_m") is not None: out["stueck_px"].append(abs(r["d_m"]) / m)
    if g.get("form_c_px") is not None: out["form_c_px"].append(abs(float(g["form_c_px"])))
    return out


def sammeln(liste):
    out = {k: [] for k in KENN}
    for g in liste:
        for k, v in kennzahlen(g).items(): out[k] += v
    return out


def echt(pfad):
    T = json.load(open(pfad))["teile"]
    return sammeln([v.get("groesse") for e in T.values() for v in e.values() if isinstance(v, dict)])


def szenen():
    """Richtige Modelle (Foto-Szene == Modell-Szene): Kuppel mit Fremdkante, Fenster mit Laibung, Rahmen, Rundbogen; 5 Standpunkte."""
    ring = B.kuppel_poly(1.3, 160, 160, "ring", z=B.Z0 + 3.0, x0=0.2, x1=2.8)
    yield "kuppel", B.kuppel_poly(1.0, 160, 220, "kuppel") + ring, "kuppel", (1.5, 2.0, B.Z0)
    yield "fenster_wand", B.fenster(0.35), "wand", (0.0, 0.0, B.Z0)
    yield "fenster_laibung", B.fenster(0.35), "laibung", (0.0, 0.0, B.Z0)
    yield "gewaende", B.fenster(0.35, gewaende=0.10), "gewaende", (0.0, 0.0, B.Z0)
    yield "bogen_wand", B.fenster(0.35, bogen=40), "wand", (0.0, 0.3, B.Z0)


def synth(textur, staende=B.STAND5, pose_grad=0.0):
    gs, urt = [], {}
    for name, P, teil, ziel in szenen():
        fp = S.mit_textur(P, nur=None if textur is True else textur) if textur else P
        je = {}
        for i, X in enumerate(staende):
            kam = S.Kamera(C=(X, 0.0, 0.0), ziel=ziel)
            g = S.messen(fp, P, kam, teil, seed=i, pose_grad=pose_grad); je[f"f{i}"] = g; gs.append(g)
        alt = KS.STUECK_BEFUND
        try:
            KS.STUECK_BEFUND = False; u0 = KS.urteil({f: g for f, g in je.items() if g})
            KS.STUECK_BEFUND = True; u1 = KS.urteil({f: g for f, g in je.items() if g})
        finally:
            KS.STUECK_BEFUND = alt
        urt[name] = dict(standard=u0.get("urteil"), stueck_befund=u1.get("urteil"))
    return sammeln(gs), urt


def q(v, p):
    return round(float(np.percentile(v, p)), 2) if len(v) else None


def main(argv):
    aus = argv[argv.index("--aus") + 1] if "--aus" in argv else None
    pfad = next((a for a in argv if a.endswith(".json") and not a.startswith("--") and a != aus), ECHT_STANDARD)
    E = echt(pfad)
    welten = {"echt (V3)": E}
    urteile = {}
    for lab, tx, pg in WELTEN:
        welten[lab], urteile[lab] = synth(tx, pose_grad=pg)
    bericht = dict(echt_quelle=pfad, kennzahlen={}, luecken=[], urteile_richtige_modelle=urteile)
    print(f"REALISMUS-EICHUNG (echt: {pfad})")
    for k in KENN:
        z = {w: dict(n=len(v[k]), p50=q(v[k], 50), p90=q(v[k], 90)) for w, v in welten.items()}
        bericht["kennzahlen"][k] = z
        print(f"  {k}: " + " | ".join(f"{w} n={d['n']} p50={d['p50']} p90={d['p90']}" for w, d in z.items()))
        pe = z["echt (V3)"]["p90"]
        for w in [w for w, _, _ in WELTEN]:
            ps = z[w]["p90"]
            if pe and ps is not None and ps < LUECKE_FAKTOR * pe:
                bericht["luecken"].append(dict(kennzahl=k, welt=w, p90_synth=ps, p90_echt=pe))
    print("  Urteile an RICHTIGEN synthetischen Modellen (soll 'passt'/'kein Urteil'/'kante fehlt', nie zu klein/zu gross):")
    for w, u in urteile.items(): print(f"    {w}: {u}")
    print("SYNTHETIK-LUECKEN (p90 synth < %.1f x p90 echt):" % LUECKE_FAKTOR)
    for l in bericht["luecken"]: print(f"    {l['welt']}: {l['kennzahl']} synth {l['p90_synth']} px gegen echt {l['p90_echt']} px")
    if not bericht["luecken"]: print("    keine")
    if aus: json.dump(bericht, open(aus, "w"), indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
