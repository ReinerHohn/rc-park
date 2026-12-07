#!/usr/bin/env python3
"""wolke_streu_tor.py - WOLKEN-TOR Streuanteil (07.12.2026): ist eine neue/vereinte dichte Wolke schlechter als die beste bekannte Wolke des Objekts?
Synonyme: Streu, Streupunkte, Ausreisser, Schwebepunkte, Phantom, Geisterflaeche, Wolkenqualitaet, Wolken-Bestenliste, Wolken-Tor.

ANLASS: Werkzeug-Messung 07.12. 19:00 (Hauptsitzung): vereinte Wolke 27.11. (wolke_anzeige/punkte_modell.npy, 26,8 Mio) 5,0 % Punkte ausserhalb des
Rahmens, Kettenwolke (16,2 Mio) 0,5 % - die vereinte Wolke war sichtbar verstreut (Bild wolke_alt_neu.jpg) und trug das Nord-Phantomdach (28.11.), und kein Tor
hat das gemeldet. Die dichte Wolke ist NUR Lage-Veto/Hoehe/Gegenprobe (CLAUDE.md OBERSTE REGEL) - dieses Tor macht das Veto verlaesslicher, nie Gestaltquelle.

MESSGROESSE streu = aussen + schwebend
  aussen    Anteil Punkte (Stichprobe --stichprobe) ausserhalb des OBJEKTRAHMENS. Rahmen NICHT aus der Wolke, sondern aus objekt.json:
            LoD2-Grundriss des Ziels (lod2.id) + angebaute LoD2-Grundrisse (Abstand <= ANGEBAUT_M zum Ziel; die Kamera sieht sie mit) + Pruefzonen aus
            modelle/<obj>/wolken.json (kreise, vom Nutzer benannte Objektteile) - ohne LoD2: rahmen_wand-Rechteck; alles + --rand m waagrecht;
            Hoehe z in [-rand, hoehe_m + rand] (Modellrahmen z = 0 Gelaende).
  schwebend Anteil Punkte, die tools/wolke_tiefen_freiraum.py als frei (DURCH > TRAEGT, zusammenhaengende Gebiete) meldet (--freiraum <bericht.json>, Feld anteil_weg).
            Ohne Bericht: nur aussen beurteilt (Zeile sagt 'schwebend ungemessen').
TOR (rc 3 = ROT, Wolke nicht verwenden):
  (1) streu > SCHWELLE_STREU (Herleitung unten), oder
  (2) schlechter als die BESTE BEKANNTE Wolke des Objekts (Register modelle/<obj>/wolke_streu_beste.json, wie die Bauteil-Bestenliste):
      je gemessener Teilgroesse g: g_neu > FAKTOR_BESTE * g_beste + MIN_DELTA (nur gleiche Rahmenparameter vergleichbar).
  --eintragen: gruene Wolke mit kleinerem streu wird neue Beste; jeder Lauf haengt eine Zeile an 'verlauf' (max. 50).
HERLEITUNG SCHWELLE_STREU (Register tools/schwellen_register.json): gemessen mit diesem Werkzeug am Schwabentor 07.12. (Rahmen wie oben, rand 6 m):
  gute Kettenwolke vs. verstreute vereinte Wolke 27.11. - Schwelle = geometrisches Mittel der beiden Werte (Faktorabstand zu beiden gleich), Zahlen im Register.
Rueckgabe: 0 gruen, 3 ROT, 2 Eingabe fehlt/kein Rahmen.
  tools/py tools/wolke_streu_tor.py modelle/<obj>/objekt.json --wolke W.npy [--freiraum frei.json] [--name N] [--eintragen] [--bericht B.json] [--rand 6]
Python: venv-seg (scipy + LoD2-Leser). Test: tools/test_wolke_streu_tor.py (synthetisch, rot bei Streuwolke, gruen bei sauberer Wolke, Bestenliste).
Verwandt: tools/wolke_grundriss_pruefen.py (Haufen auf der Strasse, nur Wandband), tools/wolke_tiefen_freiraum.py (schwebend), tools/bestenliste_tor.py (Modell-Bestenliste).
"""
import argparse, json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

RAND_M = 6.0            # B: waagrechter/senkrechter Rand um den Objektrahmen (wie Messung 07.12. 19:00; Empfindlichkeit 3/6/10 m im Register)
ANGEBAUT_M = 0.5        # B: LoD2-Grundriss gilt als angebaut, wenn er den Ziel-Grundriss bis auf diesen Abstand beruehrt (Kataster-Rundung)
SCHWELLE_STREU = 0.03   # B: geometr. Mittel gute (1,97 %) / verstreute (4,64 %) Wolke 07.12. = 3,0 % (Register tools/schwellen_register.json)
FAKTOR_BESTE = 1.5      # B: neue Wolke ROT, wenn Teilgroesse > 1,5 x beste ...
MIN_DELTA = 0.002       # B: ... + 0,2 Prozentpunkte (Stichprobenrauschen 1,5 Mio bei 0,5 % ~ 0,006 Pp; Grenze weit darueber)
ZELLE_M = 0.25          # A: Rasterweite der Rahmenmaske (Rechenraster)
STICHPROBE = 1_500_000


def _in_poly(X, poly):
    """Gerade-Ungerade-Regel, X (n,2), poly (m,2)."""
    x, y = X[:, 0], X[:, 1]; inn = np.zeros(len(X), bool); n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        c = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / ((y2 - y1) if y2 != y1 else 1e-12) + x1); inn ^= c
    return inn


def _abstand_poly(a, b):
    """kleinster Eckpunkt-zu-Kante-Abstand zweier Polygone (beide Richtungen)."""
    def pk(P, Q):
        d = np.inf
        for i in range(len(Q)):
            A = Q[i]; B = Q[(i + 1) % len(Q)]; AB = B - A; L = float(AB @ AB) or 1e-12
            t = np.clip(((P - A) @ AB) / L, 0, 1); d = min(d, float(np.min(np.linalg.norm(P - (A + t[:, None] * AB), axis=1))))
        return d
    return min(pk(a, b), pk(b, a))


def rahmen_teile(objekt):
    """-> (polygone, kreise, quelle_text) im Modellrahmen. Polygone: Ziel-LoD2 + angebaute; kreise: Pruefzonen (mitte, r)."""
    o = json.load(open(objekt)); polys = []; quelle = []
    zid = (o.get("lod2") or {}).get("id")
    if zid and (o.get("lod2") or {}).get("gml") or o.get("rahmen"):
        try:
            import wolke_grundriss_pruefen as WG
            B = WG.grundrisse(o, 150.0)
            ziel = [np.asarray(g, float) for b in B if b["id"] == zid for g in b["ground"] if len(g) >= 3]
            if ziel:
                polys += ziel; quelle.append(f"LoD2 {zid} ({len(ziel)} Flaechen)")
                an = [(b["id"], np.asarray(g, float)) for b in B if b["id"] != zid for g in b["ground"] if len(g) >= 3
                      and min(_abstand_poly(np.asarray(g, float), z) for z in ziel) <= ANGEBAUT_M]
                if an: polys += [g for _, g in an]; quelle.append("angebaut " + ", ".join(sorted({i for i, _ in an})))
        except SystemExit as ex: quelle.append(f"LoD2 nicht lesbar ({ex})")
    if not polys and o.get("rahmen_wand"):
        r = o["rahmen_wand"]; polys.append(np.array([[r["u0"], r["v0"]], [r["u1"], r["v0"]], [r["u1"], r["v1"]], [r["u0"], r["v1"]]], float)); quelle.append("rahmen_wand")
    kreise = []
    wj = os.path.join(os.path.dirname(os.path.abspath(objekt)), "wolken.json")
    if os.path.exists(wj):
        for z in json.load(open(wj)).get("pruefzonen", []):
            if z.get("art", "kreis") == "kreis": kreise.append((np.asarray(z["mitte"], float), float(z["r"])))
        if kreise: quelle.append(f"{len(kreise)} Pruefzonen (wolken.json)")
    return polys, kreise, float(o.get("hoehe_m") or 0.0), "; ".join(quelle)


class Rahmen:
    """Rastermaske (ZELLE_M) des Objektrahmens + Rand; innen(P) -> bool."""
    def __init__(self, polys, kreise, hoehe, rand=RAND_M, zelle=ZELLE_M, quelle=""):
        from scipy.ndimage import distance_transform_edt
        if not polys and not kreise: raise ValueError("kein Objektrahmen (weder LoD2 noch rahmen_wand noch Pruefzonen)")
        pts = [p for p in polys] + [np.array([c - r, c + r]) for c, r in kreise]; A = np.concatenate(pts)
        self.lo = A.min(0) - rand - 2 * zelle; hi = A.max(0) + rand + 2 * zelle; self.z = zelle
        nx, ny = (np.ceil((hi - self.lo) / zelle).astype(int) + 1)
        gx, gy = np.meshgrid(self.lo[0] + (np.arange(nx) + 0.5) * zelle, self.lo[1] + (np.arange(ny) + 0.5) * zelle, indexing="ij"); G = np.c_[gx.ravel(), gy.ravel()]
        inn = np.zeros(len(G), bool)
        for p in polys: inn |= _in_poly(G, p)
        for c, r in kreise: inn |= np.hypot(G[:, 0] - c[0], G[:, 1] - c[1]) <= r
        inn = inn.reshape(nx, ny); d = distance_transform_edt(~inn) * zelle
        self.maske = d <= rand; self.rand = rand; self.hoehe = hoehe; self.quelle = quelle; self.flaeche_m2 = float(inn.sum() * zelle ** 2)

    def innen(self, P):
        P = np.asarray(P, float); ij = np.floor((P[:, :2] - self.lo) / self.z).astype(np.int64)
        ok = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < self.maske.shape[0]) & (ij[:, 1] < self.maske.shape[1])
        m = np.zeros(len(P), bool); m[ok] = self.maske[ij[ok, 0], ij[ok, 1]]
        if self.hoehe > 0: m &= (P[:, 2] >= -self.rand) & (P[:, 2] <= self.hoehe + self.rand)
        return m


def rahmen_aus_objekt(objekt, rand=RAND_M):
    polys, kreise, h, q = rahmen_teile(objekt); return Rahmen(polys, kreise, h, rand, quelle=q)


def stichprobe(W, n=STICHPROBE, seed=0):
    P = np.load(W, mmap_mode="r") if isinstance(W, str) else W; N = len(P)
    if N <= n: return np.asarray(P, float), N
    i = np.sort(np.random.default_rng(seed).choice(N, n, replace=False)); return np.asarray(P[i], float), N


def messen(W, rahmen, freiraum=None, n=STICHPROBE):
    S, N = stichprobe(W, n); aussen = float(1.0 - rahmen.innen(S).mean()) if len(S) else 0.0
    schw = None; fr = None
    if freiraum:
        fr = json.load(open(freiraum)) if isinstance(freiraum, str) else freiraum
        if fr.get("rc") in (0, 3) and "anteil_weg" in fr: schw = float(fr["anteil_weg"])
    return dict(punkte=int(N), stichprobe=int(len(S)), aussen=round(aussen, 5), schwebend=(round(schw, 5) if schw is not None else None),
                streu=round(aussen + (schw or 0.0), 5), freiraum_rc=(fr or {}).get("rc"), rand_m=rahmen.rand, rahmen=rahmen.quelle)


def register_pfad(objekt): return os.path.join(os.path.dirname(os.path.abspath(objekt)), "wolke_streu_beste.json")


def urteil(m, beste, schwelle=SCHWELLE_STREU, faktor=FAKTOR_BESTE, min_delta=MIN_DELTA):
    """-> (rot: bool, gruende: list)."""
    g = []
    if m["streu"] > schwelle: g.append(f"streu {m['streu']:.2%} > Schwelle {schwelle:.2%}")
    if beste and beste.get("rand_m") == m["rand_m"]:
        for k in ("aussen", "schwebend"):
            a, b = m.get(k), beste.get(k)
            if a is None or b is None: continue
            if a > faktor * b + min_delta: g.append(f"{k} {a:.2%} schlechter als beste Wolke '{beste.get('name')}' {b:.2%} (Grenze {faktor} x + {min_delta:.1%})")
    return bool(g), g


def pruef_indizes(objekt, quellen_npy, dicht):
    """Vereinte Wolke: Indizes der Quellen (vereint.json quellen_index neben quellen.npy), deren Register-Feld 'sicht' auf DIESEN dicht-Ordner zeigt
    (nur diese duerfen mit seinen Tiefenkarten beurteilt werden - Lehre 28.11.: fremde Netze = Schein-Durchsicht). '' = keine."""
    vj = os.path.join(os.path.dirname(os.path.abspath(quellen_npy)), "vereint.json"); wj = os.path.join(os.path.dirname(os.path.abspath(objekt)), "wolken.json")
    if not (os.path.exists(vj) and os.path.exists(wj)): return ""
    qi = json.load(open(vj)).get("quellen_index") or {}; reg = {q["name"]: q for q in json.load(open(wj)).get("quellen", [])}; ziel = os.path.realpath(dicht); out = []
    for i, n in qi.items():
        sp = (reg.get(n) or {}).get("sicht") or ""; d = sp.partition("@")[0]
        if d and os.path.realpath(d if os.path.isabs(d) else os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(objekt)))), d)) == ziel: out.append(str(i))
    return ",".join(sorted(out, key=int))


def freiraum_messen(W, dicht, ausrichtung, bericht, quellen="", pruefen=""):
    """tools/wolke_tiefen_freiraum.py --nur_messen (GPU, wenn da) -> Bericht-Dict (anteil_weg = schwebend)."""
    import wolke_tiefen_freiraum as WTF
    arg = [W, "--dicht", dicht, "--ausrichtung", ausrichtung, "--nur_messen", "--bericht", bericht] + (["--quellen", quellen, "--pruefen", pruefen] if quellen and pruefen else [])
    WTF.main(arg); return json.load(open(bericht))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("objekt"); ap.add_argument("--wolke", required=True)
    ap.add_argument("--freiraum", default="", help="Bericht von tools/wolke_tiefen_freiraum.py (anteil_weg = schwebend)")
    ap.add_argument("--dicht", default="", help="statt --freiraum: Tiefenkarten-Ordner, schwebend wird hier gemessen (mit --ausrichtung)")
    ap.add_argument("--ausrichtung", default=""); ap.add_argument("--quellen", default="", help="vereinte Wolke: quellen.npy - beurteilt werden nur Quellen mit sicht = --dicht")
    ap.add_argument("--name", default=""); ap.add_argument("--rand", type=float, default=RAND_M); ap.add_argument("--stichprobe", type=int, default=STICHPROBE)
    ap.add_argument("--register", default=""); ap.add_argument("--eintragen", action="store_true"); ap.add_argument("--bericht", default="")
    ap.add_argument("--schwelle", type=float, default=SCHWELLE_STREU)
    a = ap.parse_args(argv); t0 = time.time()
    if not os.path.exists(a.wolke): print(f"WOLKEN-TOR: {a.wolke} fehlt"); return 2
    try: R = rahmen_aus_objekt(a.objekt, a.rand)
    except (ValueError, OSError, KeyError) as ex: print(f"WOLKEN-TOR OHNE URTEIL: {ex}"); return 2
    fr = a.freiraum or None
    if not fr and a.dicht and a.ausrichtung and os.path.isdir(os.path.join(a.dicht, "stereo", "depth_maps")):
        pr = pruef_indizes(a.objekt, a.quellen, a.dicht) if a.quellen else ""
        if a.quellen and not pr: print(f"  schwebend: keine Quelle der vereinten Wolke hat sicht = {a.dicht} - ungemessen")
        else: fr = freiraum_messen(a.wolke, a.dicht, a.ausrichtung, (a.bericht or os.path.join(os.path.dirname(os.path.abspath(a.wolke)), "wolke")) + ".freiraum.json", a.quellen, pr)
    m = messen(a.wolke, R, fr, a.stichprobe); m.update(name=a.name or os.path.basename(a.wolke), wolke=os.path.abspath(a.wolke), datum=time.strftime("%Y-%m-%d %H:%M"))
    rp = a.register or register_pfad(a.objekt); reg = json.load(open(rp)) if os.path.exists(rp) else {"zweck": "beste bekannte dichte Wolke je Objekt (tools/wolke_streu_tor.py)", "beste": None, "verlauf": []}
    rot, gr = urteil(m, reg.get("beste"), a.schwelle); m.update(rot=rot, gruende=gr, schwelle=a.schwelle, sekunden=round(time.time() - t0, 1))
    b = reg.get("beste") or {}
    print(f"WOLKEN-TOR {'ROT' if rot else 'gruen'}: {m['name']} streu {m['streu']:.2%} (aussen {m['aussen']:.2%}, schwebend "
          f"{'ungemessen' if m['schwebend'] is None else format(m['schwebend'], '.2%')}) | beste {b.get('name', '-')} {b.get('streu', float('nan')):.2%} | Rahmen {R.quelle}, Rand {R.rand} m")
    for x in gr: print("  ROT: " + x)
    if a.eintragen:
        reg["verlauf"] = (reg.get("verlauf") or [])[-49:] + [{k: m[k] for k in ("name", "datum", "streu", "aussen", "schwebend", "rot", "punkte")}]
        if not rot and m["schwebend"] is not None and (not b or b.get("rand_m") != m["rand_m"] or m["streu"] < b.get("streu", 1.0)):
            reg["beste"] = {k: m[k] for k in ("name", "wolke", "datum", "streu", "aussen", "schwebend", "rand_m", "punkte")}; print("  neue beste Wolke eingetragen")
        os.makedirs(os.path.dirname(os.path.abspath(rp)), exist_ok=True); json.dump(reg, open(rp, "w"), indent=1, ensure_ascii=False)
    if a.bericht: os.makedirs(os.path.dirname(os.path.abspath(a.bericht)), exist_ok=True); json.dump(m, open(a.bericht, "w"), indent=1, ensure_ascii=False)
    return 3 if rot else 0


if __name__ == "__main__":
    sys.exit(main())
