"""Beweis Verkuerzung T1 vorher/nachher (03.12.2026, Synthetik-Befund T1, tests/synth_3d_befund.py T1, kante_signiert.verkuerzung).

EINE Messung je Fall (KS.messen liefert d_m UND d_m_3d), zwei Urteile: RCPARK_VERKUERZUNG=aus (Bildebene, Stand bis 03.12.) und an (Modellflaeche).
Raster wie fall_T1: Kontrast 210/150 und 160/150 x Modell richtig/+0,10/+0,30/-0,30 x f exakt / f je Foto 1,2 % + Lage 0,1 Grad / f fest +3 %
x Baender 12/20/28/36 m x 5 Standpunkte.
Befund = KS.urteil 'zu klein'/'zu gross' UND |d_m| >= rueckprojektion.DRUCK_MIN_M (Regel von rueckprojektion.bauteil; Nullniveau nicht abgezogen,
weil turm(d) ALLE Baender gleich verschiebt - ein Median ueber die Zonen wuerde den eingepflanzten Fehler selbst abziehen).
Trefferquote = eingepflanzte Faelle (Modell != richtig) mit Befund in erwarteter Richtung / alle eingepflanzten Faelle;
Falschquote = Faelle am richtigen Modell mit Befund / alle Faelle am richtigen Modell.
Aufruf: python beweis_verkuerzung_t1.py <ausgabe.json> [--nur-urteil]   (BEWEIS_PROZESSE=n parallel, Standard 3)"""
import sys, os, json
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, "..", "tools"))
import synth_szene as S
import synth_3d_befund as B
import kante_signiert as KS
import rueckprojektion as RP

STAND = (-6.0, -3.0, 0.0, 3.0, 6.0)
KONTRAST = (("210/150", 210), ("160/150", 160))
MODELL = (("richtig", 0.0), ("+0,10", 0.10), ("+0,30", 0.30), ("-0,30", -0.30))
FVAR = (("f exakt", 0.0, 0.0), ("f je Foto 1,2 % + Lage 0,1 Grad", 0.012, 0.1), ("f fest +3 %", [0.03], 0.0))


def _fall(a):
    kl, gb, ml, d, fl, fr, pg = a
    fp, mod = B.turm(grau_band=gb), B.turm(d, grau_band=gb)
    dz = float(np.hypot(B.T_ZIEL[1] - 1.5, B.T_ZIEL[2])); out = {}
    for i, X in enumerate(STAND):
        kam = S.Kamera(C=(X, 1.5, 0.0), ziel=B.T_ZIEL)
        g = S.foto_entzerrt(fp, kam, seed=i, pose_grad=pg)
        for h in B.T_HOEHEN:
            out.setdefault(str(int(h)), {})[f"f{i}"] = S.messen(fp, mod, kam, f"band{int(h)}", seed=i, pose_grad=pg, f_rel=fr, ziel_abstand=dz, g=g)
    return dict(kontrast=kl, modell=ml, d=d, fvar=fl, je=out)


def messen_alle(n_proc):
    auftraege = [(kl, gb, ml, d, fl, fr, pg) for kl, gb in KONTRAST for ml, d in MODELL for fl, fr, pg in FVAR]
    if n_proc > 1:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(n_proc) as ex: return list(ex.map(_fall, auftraege))
    return [_fall(a) for a in auftraege]


def urteilen(daten, modus):
    alt = KS.VERKUERZUNG; KS.VERKUERZUNG = modus
    try:
        R = []
        for e in daten:
            for h, je in e["je"].items():
                u = KS.urteil(je); dm = u.get("d_m")
                bef = u["urteil"] if u["urteil"] in ("zu klein", "zu gross") and abs(dm or 0.0) >= RP.DRUCK_MIN_M else None
                R.append(dict(kontrast=e["kontrast"], modell=e["modell"], d=e["d"], fvar=e["fvar"], hoehe=int(h), urteil=u["urteil"], d_m=dm, befund=bef))
        return R
    finally: KS.VERKUERZUNG = alt


def quoten(R, sel=lambda r: True):
    ein = [r for r in R if r["d"] and sel(r)]; ref = [r for r in R if not r["d"] and sel(r)]
    tr = sum(1 for r in ein if r["befund"] == ("zu gross" if r["d"] > 0 else "zu klein"))
    fa = sum(1 for r in ref if r["befund"])
    return dict(treffer=tr, n_ein=len(ein), falsch=fa, n_ref=len(ref), treffer_pct=round(100.0 * tr / max(1, len(ein)), 1), falsch_pct=round(100.0 * fa / max(1, len(ref)), 1))


def main(argv):
    aus = argv[0]
    if "--nur-urteil" in argv: daten = json.load(open(aus))["daten"]
    else: daten = messen_alle(int(os.environ.get("BEWEIS_PROZESSE", "3")))
    E = {m: urteilen(daten, m) for m in ("aus", "an")}
    for m in ("aus", "an"):
        print(f"=== RCPARK_VERKUERZUNG={m} ({'vorher: Bildebene' if m == 'aus' else 'nachher: Modellflaeche'})")
        for kl, _ in KONTRAST:
            for ml, _ in MODELL:
                for fl, _, _ in FVAR:
                    z = [r for r in E[m] if r["kontrast"] == kl and r["modell"] == ml and r["fvar"] == fl]
                    z.sort(key=lambda r: r["hoehe"])
                    print(f"  {kl} {ml:7s} {fl:31s}: " + " | ".join(f"{r['hoehe']}m:{r['urteil']}" + (f" {r['d_m']}" if r["d_m"] is not None else "")
                                                                    + (" *" if r["befund"] else "") for r in z))
    print("(* = Befund: Urteil zu klein/zu gross UND |d_m| >= Druckmass %.4f m)" % RP.DRUCK_MIN_M)
    Q = {}
    for m in ("aus", "an"):
        Q[m] = dict(gesamt=quoten(E[m]),
                    je_kontrast={kl: quoten(E[m], lambda r, k=kl: r["kontrast"] == k) for kl, _ in KONTRAST},
                    je_modell={ml: quoten(E[m], lambda r, k=ml: r["modell"] in (k, "richtig")) for ml, _ in MODELL if ml != "richtig"},
                    je_hoehe={str(int(h)): quoten(E[m], lambda r, k=int(h): r["hoehe"] == k) for h in B.T_HOEHEN},
                    je_f={fl: quoten(E[m], lambda r, k=fl: r["fvar"] == k) for fl, _, _ in FVAR})
    print("TREFFERQUOTE eingepflanzter Fehler (synthetisch, T1)")
    for m in ("aus", "an"):
        g = Q[m]["gesamt"]
        print(f"  {m:3s}: Treffer {g['treffer']}/{g['n_ein']} = {g['treffer_pct']} %  Falsch (richtiges Modell) {g['falsch']}/{g['n_ref']} = {g['falsch_pct']} %")
        for k in ("je_kontrast", "je_modell", "je_hoehe", "je_f"):
            print("     " + k + ": " + "; ".join(f"{a} {b['treffer']}/{b['n_ein']} F {b['falsch']}/{b['n_ref']}" for a, b in Q[m][k].items()))
    # Betrag gegen Wahrheit (nur f exakt, beide Kontraste): gemessen / wahr je Hoehe
    print("BETRAG gemessen/wahr (f exakt, Modell +-0,30, Kontrast 210/150):")
    for m in ("aus", "an"):
        z = [r for r in E[m] if r["fvar"] == "f exakt" and abs(r["d"]) == 0.30 and r["kontrast"] == "210/150" and r["d_m"] is not None]
        print(f"  {m}: " + " ".join(f"{r['hoehe']}m {r['modell']} {r['d_m'] / r['d']:.2f}" for r in sorted(z, key=lambda r: (r["modell"], r["hoehe"]))))
    if "--nur-urteil" not in argv:
        json.dump(dict(daten=daten, urteile=E, quoten=Q), open(aus, "w"), indent=0, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
