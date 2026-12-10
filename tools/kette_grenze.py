#!/usr/bin/env python3
"""kette_grenze.py - BEWEIS "MAXIMAL BESCHLEUNIGT?" fuer einen Kettenlauf (29.11.2026, Nutzer: "Beweise, dass wir die Kette maximal beschleunigt haben.").
Synonyme: kritischer Pfad, untere Schranke, Wandzeit-Grenze, Laufzeit-Optimum, Amdahl, Leerlauf, Parallelisierung belegt.
Verwandt: tools/stufen_graph.py (Abhaengigkeiten aus der Datei-Spur, gruende()), tools/laufzeit_bericht.py (Stufen + Auslastung), tools/stufen_parallel.py (Gruppen,
BEDARF, Buchung), tools/datei_spur.py + gesamtkette RCPARK_STUFEN_SPUR=1 (Spur je Stufe), tools/lauf_bitgleich.py (Gleichheit zweier Laeufe).

EINGABEN eines Laufs: gesamtkette_bericht.json (Stufen mit start + sekunden ab LAUF_START), Auslastungsproben <daten>/auslastung/<job>.jsonl (kerne_p/kerne_e/gpu/
vram_mb/ram_frei_mb je ~10 s), Stufen-Spur <daten>/stufen_spur.jsonl (Lese-/Schreibmenge je Stufe, nur mit RCPARK_STUFEN_SPUR=1).
AUSGABE:
  (1) Abhaengigkeitsgraph der Stufen aus der Spur (RAW/WAW/WAR/BERICHT wie stufen_graph.gruende); Stufe ohne Spur-Eintrag = 'unbelegt'.
  (2) KRITISCHER PFAD = laengste Kette abhaengiger Stufen = untere Schranke der Wandzeit bei unbegrenzter Parallelitaet (gegebene Stufendauern).
  (3) Schranke unter den Betriebsmitteln: max(kritischer Pfad, laengste Stufe, P-Kern-Arbeit/16, E-Kern-Arbeit/12, Kern-Arbeit/28, GPU-Arbeit/1 GPU,
      RAM-Flaeche/RAM frei, VRAM-Flaeche/7000 MiB). Arbeit/Flaeche = MITTEL je Stufe x Dauer (gueltige untere Schranke; Spitzen gehen nur in den Plan).
      Dazu ERREICHBARER PLAN = Listenplanung im Graphen unter Kernen/RAM/VRAM (Spitzen je Stufe) - eine Obergrenze dessen, was ohne Stufen-Umbau ginge.
  (4) gemessene Wandzeit, Abstand zur Schranke in min und %.
  (5) je Stufe auf dem kritischen Pfad: Kerne genutzt (Mittel) / moeglich (16 P-Kerne), 'einfaedig' unter EINFAEDIG_KERNE.
  (6) "was noch ginge" mit Minuten: Abstand zum Plan, unabhaengige Folgen (stufen_graph.gruppen), einfaedige Stufen auf dem Pfad (Obergrenze), Gruppen ueber der Buchung.
URTEIL "MAXIMAL BESCHLEUNIGT" nur wenn (a) jede Stufe einen Spur-Eintrag hat (Graph belegt) UND (b) gemessen - Schranke <= Toleranz. Toleranz = Anteil x Schranke,
  Anteil hergeleitet aus der Laufzeit-Streuung zweier Laeufe mit gleichen Eingaben (--vergleich: Median |d1-d2|/d1 der Stufen >= MIN_STUFE_S), sonst
  Fallback TOLERANZ_ANTEIL (ANNAHME, Register). Sonst ehrlich: "NICHT maximal, es fehlen X min: ..." bzw. "NICHT BEWIESEN (Spur fehlt)".
GRENZE: Stufendauern gelten als gegeben - ob eine Stufe in sich schneller ginge (mehr Kerne, Cache), zeigt nur Punkt (5)/(6). Python-Code der Kette zwischen den Stufen
  sieht die Spur nicht (stufen_graph RESTRISIKO). Der Plan rechnet Stufenspitzen als gleichzeitig belegt (konservativ).
CLI: kette_grenze.py --bericht <gesamtkette_bericht.json> [--lauf N | --ab_schritt I] [--auslastung J.jsonl] [--spur S.jsonl] [--vergleich <bericht2.json> [--vergleich_lauf N]]
     [--aus grenze.json]      (--lauf N = N-ter LAUF_START von hinten, 1 = letzter)
Test: tools/test_kette_grenze.py. Nur Standardbibliothek.
"""
import os, sys, json, argparse, statistics

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import stufen_graph as SG

P_KERNE, E_KERNE = 16, 12      # Rechner: P-Kerne 0-15, E-Kerne 16-27 (CLAUDE.md, Memory feedback-keine-ekern-bindung)
RAM_MB = 15360                 # Rechner 15 GB (CLAUDE.md Technik); Schranke nimmt das Kleinere aus RAM_MB und dem groessten gemessenen 'ram_frei_mb'
VRAM_MB = 7000                 # VRAM-Summe <= 7000 MiB (CLAUDE.md, tools/job_start.sh JOB_GPU_LIMIT_MB)
MIN_STUFE_S = 30               # Stufen unter 30 s gehen nicht in die Streuung (Startkosten dominieren)
EINFAEDIG_KERNE = 1.5          # Mittel unter 1,5 Kernen = einfaedig (eine Kette selbst + Werkzeug ~1 Kern, laufzeit_bericht LEER_KERNE 2)
TOLERANZ_ANTEIL = 0.05         # Fallback: Wiederholstreuung w00_fein 629/631/637/658 s (Logs 26.-29.11.) = bis 4,6 % um den Median 634 s -> 5 %


def laeufe(bericht):
    S = json.load(open(bericht)).get("schritte") or []
    return S, [i for i, e in enumerate(S) if e.get("stufe") == "LAUF_START"]


def stufen(bericht, lauf=1, ab_schritt=None):
    """Stufen (mit start + sekunden) eines Laufs -> [dict(stufe, start, sekunden, parallel)], Startzeile."""
    S, L = laeufe(bericht)
    if ab_schritt is None: ab_schritt = L[-lauf] if len(L) >= lauf else 0
    bis = next((i for i in L if i > ab_schritt), len(S))
    out = [dict(stufe=e["stufe"], start=float(e["start"]), sekunden=float(e.get("sekunden") or 0), parallel=e.get("parallel"), ram_max_prozess_mb=e.get("ram_max_prozess_mb"))
           for e in S[ab_schritt:bis] if e.get("start") and "sekunden" in e and "rc" in e]
    return out, (S[ab_schritt] if ab_schritt < len(S) else {})


def proben_lesen(pfad):
    out = []
    if pfad and os.path.exists(pfad):
        for z in open(pfad, errors="replace"):
            try: out.append(json.loads(z))
            except Exception: pass
    return sorted(out, key=lambda p: p.get("t") or 0)


def _m(v): return sum(v) / len(v) if v else None


def auslastung_je_stufe(St, P):
    """Mittel und Spitzen je Stufe aus den Proben im Stufenfenster. RAM belegt = groesstes ram_frei des Laufs - ram_frei."""
    frei0 = max((p["ram_frei_mb"] for p in P if p.get("ram_frei_mb") is not None), default=None)
    for s in St:
        ps = [p for p in P if s["start"] <= (p.get("t") or 0) < s["start"] + s["sekunden"]]      # halboffen: Grenzprobe nur einmal
        g = lambda k: [p[k] for p in ps if p.get(k) is not None]
        ram = [frei0 - x for x in g("ram_frei_mb")] if frei0 is not None else []
        s.update(proben=len(ps), kerne=_m(g("kerne")), kerne_p=_m(g("kerne_p")), kerne_e=_m(g("kerne_e")), kerne_spitze=max(g("kerne"), default=None),
                 gpu=_m(g("gpu")), vram=_m(g("vram_mb")), vram_spitze=max(g("vram_mb"), default=None), vram_kette_spitze=max(g("vram_kette_mb"), default=None), ram=_m(ram), ram_spitze=max(ram, default=None))
    return frei0


def spur_zuordnen(St, spur):
    """Spur-Eintraege den Stufen zuordnen (gleicher Name, gleiche Reihenfolge; Startzeit naechster Treffer). -> Liste je Stufe (Eintrag oder None)."""
    E = SG.laden(spur) if spur and os.path.exists(spur) else []; frei = list(range(len(E))); out = []
    for s in St:
        k = [j for j in frei if E[j].get("stufe") == s["stufe"]]
        if not k: out.append(None); continue
        j = min(k, key=lambda j: abs((E[j].get("start") or s["start"]) - s["start"])); frei.remove(j); out.append(E[j])
    return out


def abhaengigkeiten(St, SP):
    """-> je Stufe Liste der frueheren Stufen (Index), auf die sie warten muss; None = Stufe ohne Spur (unbelegt). Graph aus SG.gruende."""
    D = []
    for i, s in enumerate(St):
        if SP[i] is None: D.append(None); continue
        D.append([j for j in range(i) if SP[j] is not None and SG.gruende(SP[j], SP[i])])
    return D


def kritischer_pfad(St, D):
    """Laengster Pfad (Stufendauern) im Graphen D. Unbelegte Stufen (None) gelten hier als UNABHAENGIG (kleinste Schranke - das Urteil verlangt ohnehin
    einen belegten Graphen). -> (Laenge s, [Indizes des Pfads])."""
    ende = []; vor = []
    for i, s in enumerate(St):
        d = D[i] or []; j = max(d, key=lambda j: ende[j], default=None)
        ende.append((ende[j] if j is not None else 0.0) + s["sekunden"]); vor.append(j)
    if not ende: return 0.0, []
    i = max(range(len(ende)), key=lambda i: ende[i]); p = []
    while i is not None: p.append(i); i = vor[i]
    return ende[p[0]], p[::-1]


def schranken(St, frei0):
    """Untere Schranken aus den Betriebsmitteln (Arbeit = Mittel x Dauer). -> dict name: Sekunden."""
    w = lambda k: sum((s.get(k) or 0.0) * s["sekunden"] for s in St)
    ram_kap = min(RAM_MB, frei0) if frei0 else RAM_MB
    return dict(laengste_stufe=max((s["sekunden"] for s in St), default=0.0), p_kerne=w("kerne_p") / P_KERNE, e_kerne=w("kerne_e") / E_KERNE,
                alle_kerne=w("kerne") / (P_KERNE + E_KERNE), gpu=w("gpu") / 100.0, ram=w("ram") / ram_kap, vram=w("vram") / VRAM_MB)


def plan(St, D, frei0):
    """Listenplanung: Stufen in alter Reihenfolge, jede startet frueh moeglichst nach ihren Abhaengigkeiten, wenn Kerne (Spitze), RAM (Spitze), VRAM (Spitze)
    frei sind; unbelegte Stufen warten auf ALLE frueheren (alter Weg). -> Wandzeit s."""
    ram_kap = min(RAM_MB, frei0) if frei0 else RAM_MB; lauf = []; ende = []
    for i, s in enumerate(St):
        dep = D[i] if D[i] is not None else list(range(i)); t = max((ende[j] for j in dep), default=0.0)
        bed = (min(s.get("kerne_spitze") or 1.0, P_KERNE + E_KERNE), min(s.get("ram_spitze") or 0.0, ram_kap), min(s.get("vram_spitze") or 0.0, VRAM_MB))
        kand = sorted({t} | {e for (_, e, _) in lauf if e > t})
        for t0 in kand:
            an = [(a, e, b) for (a, e, b) in lauf if a < t0 + s["sekunden"] and e > t0]
            # konservativ: alle im Zeitraum laufenden gelten als gleichzeitig
            if all(sum(b[k] for (_, _, b) in an) + bed[k] <= kap for k, kap in enumerate((P_KERNE + E_KERNE, ram_kap, VRAM_MB))): break
        else: t0 = max((e for (_, e, _) in lauf), default=t)
        lauf.append((t0, t0 + s["sekunden"], bed)); ende.append(t0 + s["sekunden"])
    return max(ende, default=0.0)


def toleranz_aus_daten(St, St2=None):
    """Toleranz-Anteil aus der Streuung zweier Laeufe mit gleichen Eingaben: Median |d1 - d2| / d1 ueber Stufen gleichen Namens (n-tes Vorkommen) >= MIN_STUFE_S.
    -> (Anteil, Herleitung). Ohne zweiten Lauf oder < 3 Paare: (TOLERANZ_ANTEIL, 'ANNAHME ...')."""
    if St2:
        z2 = {}
        for s in St2: z2.setdefault(s["stufe"], []).append(s["sekunden"])
        n = {}; r = []
        for s in St:
            k = n.get(s["stufe"], 0); n[s["stufe"]] = k + 1; v = z2.get(s["stufe"], [])
            if k < len(v) and s["sekunden"] >= MIN_STUFE_S and v[k] >= MIN_STUFE_S: r.append(abs(s["sekunden"] - v[k]) / s["sekunden"])
        if len(r) >= 3: return statistics.median(r), f"hergeleitet: Median |d1-d2|/d1 aus {len(r)} Stufenpaaren (>= {MIN_STUFE_S} s) zweier Laeufe"
    return TOLERANZ_ANTEIL, f"ANNAHME TOLERANZ_ANTEIL {TOLERANZ_ANTEIL} (Wiederholstreuung w00_fein; kein Vergleichslauf mit gleichen Eingaben)"


def auswerten(St, D, frei0, St2=None, ueber_buchung=()):
    gem = (max(s["start"] + s["sekunden"] for s in St) - min(s["start"] for s in St)) if St else 0.0
    cp, pfad = kritischer_pfad(St, D); sch = schranken(St, frei0); sch["kritischer_pfad"] = cp
    L = max(sch.values()); bind = max(sch, key=sch.get); pl = plan(St, D, frei0)
    ant, herl = toleranz_aus_daten(St, St2); tol = ant * L; abst = gem - L
    unbelegt = [St[i]["stufe"] for i in range(len(St)) if D[i] is None]
    auf_pfad = [dict(stufe=St[i]["stufe"], sekunden=round(St[i]["sekunden"]), kerne=None if St[i].get("kerne") is None else round(St[i]["kerne"], 2), moeglich=P_KERNE,
                     einfaedig=St[i].get("kerne") is not None and St[i]["kerne"] < EINFAEDIG_KERNE) for i in pfad]
    ginge = []
    if gem - pl > 0: ginge.append((gem - pl, f"Stufen nach dem Graphen nebeneinander (Listenplanung unter Kernen/RAM/VRAM): Plan {pl / 60:.1f} min statt {gem / 60:.1f} min"))
    ef = [e for e in auf_pfad if e["einfaedig"]]
    if ef: ginge.append((sum(e["sekunden"] for e in ef) * (1 - 1.0 / P_KERNE), "OBERGRENZE einfaedige Stufen auf dem kritischen Pfad in sich parallel (nur wo je Foto/Zone unabhaengig): "
                         + ", ".join(f"{e['stufe']} {e['sekunden']} s" for e in sorted(ef, key=lambda e: -e["sekunden"])[:6])))
    for g in ueber_buchung: ginge.append((0.0, "bleibt sequentiell (Buchungsgrenze): " + g))
    ginge.sort(key=lambda x: -x[0])
    if unbelegt: urteil = f"NICHT BEWIESEN: {len(unbelegt)} von {len(St)} Stufen ohne Spur-Eintrag (Graph unbelegt; Lauf mit RCPARK_STUFEN_SPUR=1 noetig)"
    elif abst <= tol: urteil = f"MAXIMAL BESCHLEUNIGT (Stufenebene): Abstand {abst / 60:.1f} min <= Toleranz {tol / 60:.1f} min"
    else: urteil = f"NICHT maximal, es fehlen {(abst - tol) / 60:.1f} min ueber der Toleranz: " + "; ".join(t for _, t in ginge[:2])
    return dict(gemessen_s=round(gem), schranke_s=round(L), schranke_bindend=bind, schranken_s={k: round(v) for k, v in sch.items()}, kritischer_pfad_s=round(cp),
                kritischer_pfad=[St[i]["stufe"] for i in pfad], auf_pfad=auf_pfad, plan_s=round(pl), abstand_s=round(abst), abstand_prozent=round(100 * abst / gem, 1) if gem else None,
                toleranz_s=round(tol), toleranz_anteil=round(ant, 4), schwellen_herleitung=dict(toleranz_anteil=dict(wert=round(ant, 4), quelle=herl, annahme=herl.startswith("ANNAHME"))),
                stufen=len(St), unbelegt=unbelegt, was_noch_ginge=[dict(minuten=round(m / 60, 1), was=t) for m, t in ginge], urteil=urteil,
                graph=[dict(stufe=St[i]["stufe"], wartet_auf=None if D[i] is None else [St[j]["stufe"] for j in D[i][-3:]]) for i in range(len(St))])


def zeilen(R):
    out = [f"STUFEN {R['stufen']}, gemessen {R['gemessen_s'] / 60:.1f} min, Spur fehlt fuer {len(R['unbelegt'])}",
           f"KRITISCHER PFAD {R['kritischer_pfad_s'] / 60:.1f} min ({len(R['kritischer_pfad'])} Stufen): " + " -> ".join(R["kritischer_pfad"][-8:]),
           "SCHRANKEN (min): " + ", ".join(f"{k} {v / 60:.1f}" for k, v in sorted(R["schranken_s"].items(), key=lambda x: -x[1])),
           f"SCHRANKE {R['schranke_s'] / 60:.1f} min (bindend: {R['schranke_bindend']}), PLAN erreichbar {R['plan_s'] / 60:.1f} min",
           f"ABSTAND gemessen - Schranke {R['abstand_s'] / 60:.1f} min ({R['abstand_prozent']} %), Toleranz {R['toleranz_s'] / 60:.1f} min ({R['schwellen_herleitung']['toleranz_anteil']['quelle']})"]
    for e in sorted(R["auf_pfad"], key=lambda e: -e["sekunden"])[:8]:
        out.append(f"  PFAD {e['stufe']}: {e['sekunden']} s, Kerne {e['kerne']} von {e['moeglich']}" + (" EINFAEDIG" if e["einfaedig"] else ""))
    for g in R["was_noch_ginge"][:8]: out.append(f"  GINGE NOCH {g['minuten']} min: {g['was'][:220]}")
    out.append("URTEIL: " + R["urteil"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--bericht", required=True); ap.add_argument("--lauf", type=int, default=1); ap.add_argument("--ab_schritt", type=int)
    ap.add_argument("--auslastung"); ap.add_argument("--spur"); ap.add_argument("--vergleich"); ap.add_argument("--vergleich_lauf", type=int, default=1); ap.add_argument("--aus")
    a = ap.parse_args(argv)
    St, kopf = stufen(a.bericht, a.lauf, a.ab_schritt)
    if not St: print("keine Stufen mit start/sekunden im Bericht"); return 2
    frei0 = auslastung_je_stufe(St, proben_lesen(a.auslastung)); D = abhaengigkeiten(St, spur_zuordnen(St, a.spur))
    St2 = stufen(a.vergleich, a.vergleich_lauf)[0] if a.vergleich else None
    try:
        import stufen_parallel as SPa; ub = SPa.gruppen_ueber_buchung()
    except Exception: ub = []
    R = auswerten(St, D, frei0, St2, ub); R["lauf"] = kopf
    for z in zeilen(R): print(z)
    if a.aus: json.dump(R, open(a.aus, "w"), indent=1, ensure_ascii=False)
    return 0 if R["urteil"].startswith("MAXIMAL") else 4


if __name__ == "__main__":
    sys.exit(main())
