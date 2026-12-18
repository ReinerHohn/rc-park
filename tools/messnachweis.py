#!/usr/bin/env python3
"""messnachweis.py - NACHWEIS "WIR MESSEN VERLAESSLICH" fuer den Abweichungsfinder (17.12.2026, Plan P0-C, Diskussions-Panel Massnahmen 1-2).
Verwandt: tools/abweichung_rauschen.py (Nullkontrolle, Modus kurzlauf), tools/restkarte_vergleich.py (gepaarter Restwert, BAND_FAKTOR 1,5 auf 2 Nullpaare),
tools/abweichung_bilanz.py (Summe Schwere wie die Auto-Schleife), tools/gepaart_messen.py (Finder-Befehl), Doku/projekt/pipeline/messgeraet_nullkontrolle_1217.md.

Zwei Teile, beide mit DEMSELBEN Messgeraet (Finder-Code --code, fester Fotosatz --fotosatz, Bezug --bestand):
A POSITIVKONTROLLE mit Dosis-Wirkung: Kopie des Kurzlauf-STL (= Bezug) -> Varianten mit BEKANNTER Aenderung (nur Scratch-Kopien, nie Repo/Bestand):
  wand_<cm>   eine grosse ebene Wand (--wand_seite, Standard West) um 5/15/30 cm nach aussen versetzt (alle Punkte jenseits Wandebene - SCHNITT_MM)
  weg_<seite> ein Vorsprungsteil entfernt: Punkte jenseits der Wandebene (--teil_seite, Standard Nord) unterhalb --teil_z_max auf die Ebene gedrueckt
  lot_<grad>  ganzes Modell um 0,2/0,5 Grad gekippt (Drehpunkt Fussmitte, Kopf zur --lot_seite, Standard Nord)
  Je Variante gepaart gegen den Bezug: Restwert je Foto (Summe/Mittel der Deltas auf gemeinsamen Fotos, je Seite nach Kamerastandort) und Summe Schwere
  (abweichung_bilanz, je Seite nach Fleckseite), Flecken, Vorzeichen (schlechter = +), restkarte_vergleich-Urteil.
B RAUSCHBAND: N Teilsaetze (Standard 10) zu ANTEIL_PROZENT des Fotosatzes, Seed k fest je Teilsatz; Nullpaare = (Bezug, S_k) und zusaetzlich alle (S_i, S_j).
  Band = 95-%-Quantil von |Delta| (nicht max x 1,5), auch je Seite (Ost/Nord/Sued/West) -> --band_json.
Nachweis je Dosis: |Wirkung| > Band (Rauschband neu UND fuer den Restwert das Bau-Rauschband tools/restkarte_rauschen.json 'restkarte' rest_m) und
Vorzeichen richtig. Kleinste nachweisbare Aenderung = Dosis, bei der die Ausgleichsgerade durch 0 (Wand-Dosen) das Band schneidet; dazu mm bei H0.
Gestalt kommt nie hieraus (nur Messgeraet-Nachweis, .claude/rules/gestalt-aus-fotokanten.md).
Aufruf (venv-seg, trimesh+scipy):
  messnachweis.py varianten --stl BEZUG.stl --aus DIR [--objekt_json J]
  messnachweis.py teilsaetze --fotosatz finder_fotosatz.json --aus DIR [--n 10]
  messnachweis.py messen --aus DIR --code REPO --daten KURZLAUF/daten --bestand BESTAND [--nur name,...]   (Finder je Lauf, nacheinander, Laufzeit je Lauf)
  messnachweis.py auswerten --aus DIR [--band_json DIR/rauschband_neu.json]
  messnachweis.py alles ...   (= varianten + teilsaetze + messen + auswerten; GPU-Job: JOB_GPU_MB=2000 JOB_RAM_MB=9000 bash tools/job_warten.sh ...)
rc 0 = fertig, 2 = Eingabe fehlt/unvollstaendig, 3 = Messgeraet gemischt (finder_version/Fotosatz/STL passen nicht), 1 = Absturz.
Test: tools/test_messnachweis.py (Attrappen + roter Gegentest, ohne Finder/GPU)."""
import os, sys, json, time, random, hashlib, argparse, subprocess, itertools

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
ANTEIL_PROZENT = 80          # B Teilsatz-Groesse (Auftrag P0-C 17.12.: 80-%-Teilsaetze; frueher 5 Fotos weg = 3 %)
QUANTIL_PROZENT = 95         # B Bandquantil (Auftrag P0-C: Quantil statt max x 1,5)
SCHNITT_MM = 6               # B Wandschicht (STL-mm, ~0,5 m): Punkte jenseits Ebene - 6 mm wandern mit (Relief der Wand), Innenseite nicht
VORSPRUNG_MM = 3             # B ab 3 mm (~0,26 m) vor der Wandebene gilt ein Punkt als Vorsprungsteil
SEITEN = ("Ost", "Nord", "Sued", "West")
PY_SEG = "/media/oem/scan/venv-seg/bin/python"


# ------------------------------------------------------------------ Varianten (reine Geometrie, numpy)
def achse_von(seite, konv):
    """'West' + seiten_konvention {'+y': 'West', ...} -> (achse 0/1, vorzeichen +1/-1)."""
    for k, v in konv.items():
        if v == seite and len(k) == 2 and k[1] in "xy": return (0 if k[1] == "x" else 1), (1 if k[0] == "+" else -1)
    raise ValueError(f"Seite {seite} nicht in seiten_konvention {konv}")


def wandebene(V, F, achse, vz, bin_mm=2.0, anteil=0.3):
    """Aeusserste dominante Wandebene (STL-mm): Flaechen mit |n_achse| > 0,95, Flaeche je bin_mm-Scheibe; aeusserste Scheibe mit >= anteil der groessten."""
    import numpy as np
    P = V[F]; n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); a = np.linalg.norm(n, axis=1); ok = a > 0
    n = n[ok] / a[ok][:, None]; c = P[ok].mean(1); a = a[ok] / 2
    s = np.abs(n[:, achse]) > 0.95
    if not s.any(): raise ValueError("keine Wandflaechen in dieser Achse")
    b = np.round(c[s, achse] / bin_mm).astype(int); u, inv = np.unique(b, return_inverse=True); fl = np.bincount(inv, a[s])
    gross = u[fl >= anteil * fl.max()]
    return float((gross.max() if vz > 0 else gross.min()) * bin_mm)


def wand_versetzen(V, achse, vz, ebene, d_mm, schnitt=SCHNITT_MM):
    """Alle Punkte jenseits (ebene - schnitt) in Aussenrichtung um d_mm nach aussen; Rest unveraendert (Nachbarflaechen werden gestreckt)."""
    W = V.copy(); sel = vz * (V[:, achse] - ebene) > -schnitt; W[sel, achse] += vz * d_mm; return W, int(sel.sum())


def teil_entfernen(V, achse, vz, ebene, z_max, vorsprung=VORSPRUNG_MM):
    """Vorsprungsteil weg: Punkte > vorsprung vor der Wandebene und unter z_max auf die Ebene druecken (Teil wird zur Flaeche in der Wand)."""
    W = V.copy(); sel = (vz * (V[:, achse] - ebene) > vorsprung) & (V[:, 2] < z_max); W[sel, achse] = ebene; return W, int(sel.sum())


def lot_kippen(V, grad, achse, vz):
    """Ganzes Modell um grad kippen, Drehpunkt = Mitte der Grundflaeche, Kopf wandert zur Seite (achse, vz)."""
    import numpy as np
    w = np.radians(grad); p = np.array([(V[:, 0].min() + V[:, 0].max()) / 2, (V[:, 1].min() + V[:, 1].max()) / 2, V[:, 2].min()])
    X = V - p; h = X[:, 2].copy(); q = X[:, achse].copy()
    X[:, achse] = q * np.cos(w) + vz * h * np.sin(w); X[:, 2] = -vz * q * np.sin(w) + h * np.cos(w)
    return X + p, len(V)


def varianten(stl, aus, objekt_json, wand_seite="West", wand_cm=(5, 15, 30), teil_seite="Nord", teil_z_max_m=None, lot_grad=(0.2, 0.5), lot_seite="Nord"):
    import numpy as np, trimesh
    o = json.load(open(objekt_json)); konv = o["seiten_konvention"]; mm_je_m = 1000.0 / float(o.get("stl_massstab", 87))
    m = trimesh.load(stl); V = np.asarray(m.vertices, float); F = np.asarray(m.faces)
    os.makedirs(aus, exist_ok=True); D = {}
    def schreiben(name, W, info):
        p = os.path.join(aus, f"{name}.stl"); trimesh.Trimesh(W, F, process=False).export(p)
        D[name] = dict(info, stl=p, sha1=_sha(p)); print(f"  VARIANTE {name}: {info}", flush=True)
    ax, vz = achse_von(wand_seite, konv); e = wandebene(V, F, ax, vz)
    for cm in wand_cm:
        W, n = wand_versetzen(V, ax, vz, e, cm / 100.0 * mm_je_m)
        schreiben(f"wand_{cm}cm", W, dict(art="wand", seite=wand_seite, dosis_m=cm / 100.0, dosis_h0_mm=round(cm / 100.0 * mm_je_m, 3),
                                         ebene_mm=e, punkte=n, erwartung=f"schlechter, v. a. {wand_seite}"))
    ax, vz = achse_von(teil_seite, konv); e = wandebene(V, F, ax, vz)
    zmax = (teil_z_max_m * mm_je_m) if teil_z_max_m else V[:, 2].min() + 0.5 * (V[:, 2].max() - V[:, 2].min())
    W, n = teil_entfernen(V, ax, vz, e, zmax); sel = (W != V).any(1)
    tief = float(np.abs(V[sel, ax] - e).max() / mm_je_m) if n else 0.0
    schreiben(f"weg_{teil_seite.lower()}", W, dict(art="weg", seite=teil_seite, ebene_mm=e, z_max_mm=round(float(zmax), 1), punkte=n, tiefe_m=round(tief, 2),
                                                     kasten_m=(np.round(V[sel].min(0) / mm_je_m, 2).tolist(), np.round(V[sel].max(0) / mm_je_m, 2).tolist()) if n else None,
                                                     erwartung=f"schlechter, v. a. {teil_seite}"))
    ax, vz = achse_von(lot_seite, konv); hoehe = (V[:, 2].max() - V[:, 2].min()) / mm_je_m
    for g in lot_grad:
        W, n = lot_kippen(V, g, ax, vz)
        schreiben(f"lot_{g}grad", W, dict(art="lot", seite=lot_seite, dosis_grad=g, kopf_m=round(hoehe * np.tan(np.radians(g)), 3), punkte=n, erwartung="schlechter, Nord/Sued"))
    json.dump(dict(bezug=os.path.abspath(stl), bezug_sha1=_sha(stl), mm_je_m=mm_je_m, varianten=D), open(os.path.join(aus, "varianten.json"), "w"), indent=1, ensure_ascii=False)
    return D


# ------------------------------------------------------------------ Teilsaetze
def teilsatz(liste, seed, anteil=ANTEIL_PROZENT):
    """Fester Seed -> zufaelliger Teilsatz, Reihenfolge wie im Fotosatz (Reihenfolge-Effekt ausgeschlossen)."""
    k = max(1, round(len(liste) * anteil / 100.0)); w = set(random.Random(seed).sample(list(liste), k)); return [x for x in liste if x in w]


def teilsaetze(fotosatz, aus, n=10):
    S = json.load(open(fotosatz)); L = S["kamera_liste"]; os.makedirs(aus, exist_ok=True); out = {}
    for k in range(1, n + 1):
        p = os.path.join(aus, f"satz_S{k}.json"); json.dump(dict(S, kamera_liste=teilsatz(L, k), seed=k, anteil_prozent=ANTEIL_PROZENT, quelle_satz=fotosatz), open(p, "w"))
        out[f"S{k}"] = p
    return out


# ------------------------------------------------------------------ Messen (Finder, nacheinander)
def _sha(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def laufplan(aus, fotosatz):
    """[(name, stl, satz)] : bezug (voller Satz), alle Varianten (voller Satz), alle Teilsaetze (Bezug-STL)."""
    V = json.load(open(os.path.join(aus, "varianten.json"))); P = [("bezug", V["bezug"], fotosatz)]
    P += [(n, v["stl"], fotosatz) for n, v in V["varianten"].items()]
    P += [(n[5:-5], V["bezug"], os.path.join(aus, n)) for n in sorted(os.listdir(aus), key=lambda x: (len(x), x)) if n.startswith("satz_S") and n.endswith(".json")]
    return P


def messen(a):
    lp = os.path.join(a.aus, "laeufe.json"); L = json.load(open(lp)) if os.path.exists(lp) else {}
    obj = os.path.join(a.code, "modelle", a.objekt, "objekt.json"); nur = set(a.nur.split(",")) if a.nur else None
    plan = laufplan(a.aus, a.fotosatz)
    if nur: o = a.nur.split(","); plan = sorted((x for x in plan if x[0] in nur), key=lambda x: o.index(x[0]))   # --nur gibt auch die Reihenfolge vor
    for name, stl, satz in plan:
        j = os.path.join(a.aus, name, "liste", "abweichungen.json")
        if os.path.exists(j) and L.get(name, {}).get("rc") == 0 and json.load(open(j)).get("stl_sha1") == _sha(stl)[:16]: print(f"  {name}: schon gemessen", flush=True); continue
        cmd = [PY_SEG, "-W", "ignore", "-I", os.path.join(a.code, "tools", "abweichungsfinder.py"), obj, "--stl", stl, "--name", "liste", "--aus", os.path.join(a.aus, name),
               "--kameras", "0", "--kameras_wie", satz, "--bilder", str(a.bilder), "--daten", a.daten, "--bezug", os.path.join(a.bestand, "finder_bezug.json")]
        env = dict(os.environ, RCPARK_KANTEN_GUETE="0", RCPARK_EINGABE_ZAEHLUNG=os.path.join(a.aus, name, "eingabe_zaehlung.json"))
        os.makedirs(os.path.join(a.aus, name), exist_ok=True); t0 = time.time()
        r = subprocess.run(["nice", "-n", "15"] + cmd, capture_output=True, text=True, cwd=a.code, env=env)
        open(os.path.join(a.aus, name, "finder.log"), "w").write(r.stdout + "\n--- stderr\n" + r.stderr)
        L[name] = dict(rc=r.returncode, s=round(time.time() - t0, 1), stl=stl, satz=satz, start=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t0)))
        json.dump(L, open(lp, "w"), indent=1)
        print(f"  LAUF {len(L)} {name}: rc {r.returncode}, {L[name]['s']:.0f} s", flush=True)
        if r.returncode != 0: print((r.stderr or r.stdout)[-600:]); return 1
    return 0


# ------------------------------------------------------------------ Auswerten
def seite_je_foto(code, objekt, namen, mitte_xy, konv):
    """Foto -> Seite nach Kamerastandort (messprotokoll/K-<foto>.json standort_xyz) relativ zur Modellmitte; fehlt -> '?'."""
    import fotokanten_tor as FK
    out = {}
    for n in namen:
        try: s = json.load(open(os.path.join(code, "modelle", objekt, "messprotokoll", f"K-{n}.json")))["kamera"]["standort_xyz"]
        except Exception: out[n] = "?"; continue
        out[n] = FK.seite_von(s[0] - mitte_xy[0], s[1] - mitte_xy[1], konv)
    return out


def kennzahlen_paar(alt, neu, seite_foto):
    """Gepaarte Kennzahlen alt -> neu (Delta = neu - alt, + = schlechter). Restwert nur auf gemeinsamen Fotos; Schwere ungepaart (wie Auto-Schleife)."""
    import abweichung_bilanz as AB
    va, vn = AB.finder_version(alt), AB.finder_version(neu)
    if va != vn: raise ValueError(f"Messgeraet gemischt: finder_version {va} gegen {vn}")
    ra = {k: v.get("rest_m") for k, v in (alt.get("rest_je_foto") or {}).items()}; rn = {k: v.get("rest_m") for k, v in (neu.get("rest_je_foto") or {}).items()}
    gem = sorted(k for k in ra if ra[k] is not None and rn.get(k) is not None); d = {k: rn[k] - ra[k] for k in gem}
    rs = {s: round(sum(v for k, v in d.items() if seite_foto.get(k) == s), 4) for s in SEITEN}
    ba, bn = AB.bilanz(alt), AB.bilanz(neu)
    ss = {s: round((bn["je_seite"].get(s) or {}).get("schwere", 0.0) - (ba["je_seite"].get(s) or {}).get("schwere", 0.0), 3) for s in SEITEN}
    return dict(n_gemeinsam=len(gem), n_nur_alt=len(set(ra) - set(gem)), n_nur_neu=len(set(rn) - set(gem)),
                rest_summe_m=round(sum(d.values()), 4), rest_mittel_m=round(sum(d.values()) / len(d), 5) if d else None,
                fotos_schlechter=sum(v > 0 for v in d.values()), fotos_besser=sum(v < 0 for v in d.values()), rest_je_seite_m=rs,
                schwere=round(bn["summe_schwere"] - ba["summe_schwere"], 3), schwere_alt=ba["summe_schwere"], schwere_neu=bn["summe_schwere"],
                schwere_je_seite=ss, d_flecken=bn["n_flecken"] - ba["n_flecken"], flecken_alt=ba["n_flecken"], flecken_neu=bn["n_flecken"])


def quantil(werte, q=QUANTIL_PROZENT):
    import numpy as np
    a = np.abs(np.asarray(werte, float)); return round(float(np.quantile(a, q / 100.0)), 4) if len(a) else None


def band_aus_paaren(P):
    """P: Liste kennzahlen_paar der Nullpaare -> Band je Groesse: p50/p95/max von |Delta| (kein Faktor)."""
    def st(w):
        import numpy as np
        a = np.abs(np.asarray(w, float)); return dict(p50=round(float(np.median(a)), 4), p95=quantil(w), max=round(float(a.max()), 4), n=len(a))
    if not P: raise ValueError("keine Nullpaare")
    B = dict(rest_summe_m=st([p["rest_summe_m"] for p in P]), rest_mittel_m=st([p["rest_mittel_m"] or 0.0 for p in P]),
             schwere=st([p["schwere"] for p in P]), d_flecken=st([p["d_flecken"] for p in P]),
             rest_je_seite_m={s: st([p["rest_je_seite_m"][s] for p in P]) for s in SEITEN}, schwere_je_seite={s: st([p["schwere_je_seite"][s] for p in P]) for s in SEITEN})
    return B


def nachweis(wirkung, band, erwartet=1):
    """Urteil einer Dosis: 'nachweisbar' (Vorzeichen wie erwartet UND |w| > band), 'im_band', 'falsches_vorzeichen' (|w| > band, Gegenrichtung)."""
    if wirkung is None or band is None: return "kein_urteil"
    if abs(wirkung) <= band: return "im_band"
    return "nachweisbar" if wirkung * erwartet > 0 else "falsches_vorzeichen"


def kleinste_dosis(dosen, wirkungen, band):
    """Dosis, bei der die Wirkung das Band erreicht: linear zwischen der groessten Dosis IM Band und der kleinsten nachweisbaren (davor (0, 0)).
    Keine Gerade durch 0 ueber alle Dosen: die Antwort ist nicht linear (17.12.: 5/15/30 cm -> 5,3/10,4/13,4 m je m), die Gerade wuerde die
    Empfindlichkeit bei kleinen Dosen ueberschaetzen. -> (dosis, oertliche Steigung) oder (None, None) wenn keine Dosis nachweisbar."""
    P = [(0.0, 0.0)] + sorted(zip(dosen, wirkungen))
    for i in range(1, len(P)):
        if P[i][1] > band:
            (d0, w0), (d1, w1) = P[i - 1], P[i]; s = (w1 - w0) / (d1 - d0) if d1 > d0 else 0.0
            return (round(d0 + (band - w0) / s, 4), round(s, 4)) if s > 0 and w0 <= band else (round(d1, 4), round(s, 4))
    return None, None


def _lade(aus, name):
    p = os.path.join(aus, name, "liste", "abweichungen.json"); return json.load(open(p)) if os.path.exists(p) else None


def auswerten(a):
    import numpy as np, trimesh
    V = json.load(open(os.path.join(a.aus, "varianten.json"))); L = json.load(open(os.path.join(a.aus, "laeufe.json")))
    o = json.load(open(os.path.join(a.code, "modelle", a.objekt, "objekt.json"))); konv = o["seiten_konvention"]
    A = _lade(a.aus, "bezug")
    if A is None: print("Bezug-Lauf fehlt"); return 2
    if A.get("stl_sha1") != V["bezug_sha1"][:16]: print("Bezug-STL passt nicht"); return 3
    b = trimesh.load(V["bezug"]).bounds / V["mm_je_m"]; mitte = (b[0, :2] + b[1, :2]) / 2       # zentrierung 'achse': STL-Rahmen = Finder-Rahmen (ANNAHME, Seiten der Flecken passen)
    if o.get("zentrierung", "huelle") == "huelle": mitte = mitte * 0
    S = {n: _lade(a.aus, n) for n in sorted(L) if n.startswith("S") and n[1:].isdigit()}; S = {n: e for n, e in S.items() if e is not None}
    alle = set(A.get("rest_je_foto") or {}) | {k for e in S.values() for k in (e.get("rest_je_foto") or {})}
    sf = seite_je_foto(a.code, a.objekt, sorted(alle), mitte, konv)
    # B Rauschband
    if len(S) < 2: print(f"zu wenige Teilsatz-Laeufe ({len(S)})"); return 2
    P_A = {n: kennzahlen_paar(A, e, sf) for n, e in S.items()}
    P_SS = {f"{i}~{j}": kennzahlen_paar(S[i], S[j], sf) for i, j in itertools.combinations(sorted(S, key=lambda x: int(x[1:])), 2)}
    B = band_aus_paaren(list(P_A.values())); B_ss = band_aus_paaren(list(P_SS.values()))
    bau = json.load(open(os.path.join(T, "restkarte_rauschen.json")))["restkarte"]["rest_m"]
    rb = dict(datum=time.strftime("%Y-%m-%d %H:%M"), werkzeug="tools/messnachweis.py", finder_version=A.get("finder_version"), stl_sha1=A.get("stl_sha1"),
              fotosatz=a.fotosatz, anteil_prozent=ANTEIL_PROZENT, quantil_prozent=QUANTIL_PROZENT, n_teilsaetze=len(S), seeds=sorted(int(n[1:]) for n in S),
              band=B, band_teilsatz_paare=B_ss, bau_rauschen_rest_m=bau, seiten_fotos={s: sum(v == s for v in sf.values()) for s in SEITEN + ("?",)},
              herleitung=(f"Nullpaare (Bezug voller Satz, S_k = {ANTEIL_PROZENT}-%-Teilsatz Seed k), gleiches STL, gleicher Finder; band = Quantil {QUANTIL_PROZENT} % "
                          "von |Delta| ueber die Paare (Bezug, S_k); band_teilsatz_paare dito ueber alle (S_i, S_j). Restwert gepaart auf gemeinsamen Fotos, "
                          "Schwere ungepaart (abweichung_bilanz). Seite eines Fotos = Kamerastandort relativ zur Modellmitte."),
              paare_bezug=P_A, laufzeit_s={n: L[n]["s"] for n in L})
    # A Positivkontrolle
    PK = {}
    try:
        import restkarte_vergleich as RV
    except Exception: RV = None
    for n, v in V["varianten"].items():
        e = _lade(a.aus, n)
        if e is None: continue
        if e.get("stl_sha1") != v["sha1"][:16]: print(f"{n}: STL passt nicht zur Variante"); return 3
        k = kennzahlen_paar(A, e, sf); s = v["seite"]
        k["urteil_rest"] = nachweis(k["rest_summe_m"], max(B["rest_summe_m"]["p95"], bau)); k["urteil_schwere"] = nachweis(k["schwere"], B["schwere"]["p95"])
        k["urteil_rest_seite"] = nachweis(k["rest_je_seite_m"].get(s), max(B["rest_je_seite_m"].get(s, {}).get("p95") or 0.0, bau)) if s in SEITEN else None
        k["urteil_schwere_seite"] = nachweis(k["schwere_je_seite"].get(s), B["schwere_je_seite"].get(s, {}).get("p95")) if s in SEITEN else None
        k["einig"] = (k["urteil_rest"] == "nachweisbar") == (k["urteil_schwere"] == "nachweisbar")
        if RV is not None:
            try: z = RV.vergleich(A, e); k["restkarte_urteil"] = z.get("urteil"); k["restkarte_flecken"] = len(z.get("flecken") or [])
            except Exception as x: k["restkarte_urteil"] = f"Fehler {x}"
        PK[n] = dict(v, **k, laufzeit_s=L.get(n, {}).get("s"))
    wd = sorted((v["dosis_m"], PK[n]) for n, v in V["varianten"].items() if v["art"] == "wand" and n in PK)
    kl = {}
    if wd:
        ds = [d for d, _ in wd]; ws = wd[0][1]["seite"]
        for g, w, bd in (("rest_summe_m", [p["rest_summe_m"] for _, p in wd], max(B["rest_summe_m"]["p95"], bau)), ("schwere", [p["schwere"] for _, p in wd], B["schwere"]["p95"]),
                         ("rest_seite_m", [p["rest_je_seite_m"][ws] for _, p in wd], max(B["rest_je_seite_m"][ws]["p95"], bau)),
                         ("schwere_seite", [p["schwere_je_seite"][ws] for _, p in wd], B["schwere_je_seite"][ws]["p95"])):
            dm, st = kleinste_dosis(ds, w, bd)
            kl[g] = dict(band=bd, steigung_je_m=st, kleinste_m=dm, kleinste_h0_mm=round(dm * V["mm_je_m"], 3) if dm else None,
                         kleinste_gemessen=next((d for d, ww in zip(ds, w) if nachweis(ww, bd) == "nachweisbar"), None))
    rb["positivkontrolle"] = PK; rb["kleinste_nachweisbare_wand"] = kl
    rb["laeufe"] = dict(n=len(L), summe_s=round(sum(x["s"] for x in L.values()), 1), je_lauf_s=dict((n, x["s"]) for n, x in L.items()))
    json.dump(rb, open(a.band_json, "w"), indent=1, ensure_ascii=False, default=str)
    print(f"RAUSCHBAND {len(S)} Nullpaare (Finder {rb['finder_version']}): Restwert-Summe p95 {B['rest_summe_m']['p95']} m (max {B['rest_summe_m']['max']}), "
          f"Schwere p95 {B['schwere']['p95']} (max {B['schwere']['max']}), Flecken p95 {B['d_flecken']['p95']}; je Seite Schwere p95 "
          + ", ".join(f"{s} {B['schwere_je_seite'][s]['p95']}" for s in SEITEN) + f"; Bau-Rauschen Rest {bau} m -> {a.band_json}")
    for n, p in PK.items():
        print(f"  DOSIS {n}: Rest {p['rest_summe_m']:+.3f} m ({p['fotos_schlechter']}/{p['fotos_besser']} Fotos schl/bess, {p['seite']} {p['rest_je_seite_m'].get(p['seite'])}) "
              f"[{p['urteil_rest']}], Schwere {p['schwere']:+.2f} ({p['seite']} {p['schwere_je_seite'].get(p['seite'])}) [{p['urteil_schwere']}], "
              f"Flecken {p['d_flecken']:+d}, einig {p['einig']}, Restkarte {p.get('restkarte_urteil')}")
    for g, k in kl.items(): print(f"  KLEINSTE {g}: {k['kleinste_m']} m (H0 {k['kleinste_h0_mm']} mm), gemessen ab {k['kleinste_gemessen']} m, Band {k['band']}")
    print(f"  LAEUFE {rb['laeufe']['n']}, zusammen {rb['laeufe']['summe_s']:.0f} s")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("modus", choices=["varianten", "teilsaetze", "messen", "auswerten", "alles"])
    ap.add_argument("--aus", required=True); ap.add_argument("--stl"); ap.add_argument("--objekt", default="schwabentor-1122")
    ap.add_argument("--code", default=os.path.dirname(T), help="Repo-Kopie mit Finder-Code + modelle/<objekt> (Messgeraet)"); ap.add_argument("--objekt_json")
    ap.add_argument("--fotosatz"); ap.add_argument("--n", type=int, default=10); ap.add_argument("--daten"); ap.add_argument("--bestand")
    ap.add_argument("--bilder", type=int, default=30); ap.add_argument("--nur"); ap.add_argument("--band_json")
    ap.add_argument("--wand_seite", default="West"); ap.add_argument("--teil_seite", default="Nord"); ap.add_argument("--lot_seite", default="Nord")
    ap.add_argument("--teil_z_max_m", type=float); ap.add_argument("--wand_cm", default="5,15,30", help="Wand-Dosen in cm, Komma"); a = ap.parse_args(argv)
    a.band_json = a.band_json or os.path.join(a.aus, "rauschband_neu.json"); a.objekt_json = a.objekt_json or os.path.join(a.code, "modelle", a.objekt, "objekt.json")
    a.fotosatz = a.fotosatz or (os.path.join(a.bestand, "finder_fotosatz.json") if a.bestand else None)
    if a.modus in ("varianten", "alles"):
        if not a.stl: print("--stl fehlt"); return 2
        varianten(a.stl, a.aus, a.objekt_json, wand_seite=a.wand_seite, wand_cm=tuple(int(x) for x in a.wand_cm.split(",")), teil_seite=a.teil_seite, teil_z_max_m=a.teil_z_max_m, lot_seite=a.lot_seite)
    if a.modus in ("teilsaetze", "alles"):
        if not a.fotosatz: print("--fotosatz/--bestand fehlt"); return 2
        teilsaetze(a.fotosatz, a.aus, a.n)
    if a.modus in ("messen", "alles"):
        if not (a.daten and a.bestand and a.fotosatz): print("--daten/--bestand fehlt"); return 2
        rc = messen(a)
        if rc: return rc
    if a.modus in ("auswerten", "alles"):
        try: return auswerten(a)
        except ValueError as x: print(f"MESSGERAET GEMISCHT/UNGUELTIG: {x}"); return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
