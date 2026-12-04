#!/usr/bin/env python3
"""ablaufplaner.py - ABLAUFPLANER der Kette, Phase 1 = SIMULATION (30.11.2026, Spec Doku/projekt/pipeline/planer.md; Befund LZ1: GPU in 72 % der Kettenzeit leer).
Synonyme: Planer, Listenplanung, kritischer Restpfad, Arbeitspakete, Abhaengigkeiten, Fliessband CPU/GPU, Luecken fuellen, Scheduling.
Verwandt: tools/kette_grenze.py (Stufen aus dem Bericht, Auslastung je Stufe, kritischer Pfad, Betriebsmittel-Schranken - WIEDERVERWENDET, keine Kopie),
tools/stufen_graph.py (Datei-Spur -> RAW/WAW/WAR/BERICHT), tools/stufen_parallel.py (GRAPH von Hand = Gruppen 'tor'/'mono', gemessener Bedarf stufen_bedarf.json),
Doku/projekt/pipeline/stufen_graph.json (kandidaten_ungeprueft), tools/jobplan.py (Ausfuehrung, Phase 2), tools/lauf_bitgleich.py (Phase 2).

ZWECK: Arbeitspakete {id, befehl, liest[], schreibt[], dauer_s, kerne, gpu_mb, ram_mb, steuert_bau, wichtig_fuer_ergebnis} aus einem vollen Lauf bilden und
den Plan unter den Betriebsmitteln simulieren: Plan-Wandzeit vs. linear vs. Schranke. Diese Phase STARTET NICHTS und aendert keine Kettendatei.
QUELLEN je Paket (Feld 'quelle'):
  dauer_s/kerne/gpu  audit/laufzeit.json (--laufzeit) bzw. gesamtkette_bericht.json + Auslastungsproben (--bericht/--auslastung, Spitzen je Stufenfenster).
  ram_mb/gpu_mb      gemessener Bedarf allein gelaufener Stufen (stufen_parallel.bedarf, modelle/stufen_bedarf.json), sonst Spitze im Stufenfenster
                     (maschinenweit = konservativ), sonst ANNAHME (RAM ANNAHME_RAM_MB; VRAM = ganzes Budget, wenn GPU-Last > 0, sonst 0).
  liest/schreibt     NUR aus der Datei-Spur (--spur, RCPARK_STUFEN_SPUR=1); ohne Spur leer.
ABHAENGIGKEITEN je Paket (Feld 'abh'):
  'spur'             stufen_graph.gruende (RAW/WAW/WAR/BERICHT) aus der Spur; dazu Sperre hinter jeder Stufe OHNE Spur (deren Dateien sind unbekannt).
  'code'             Gruppe aus stufen_parallel.GRAPH (Code-Lesen 28.11., Bitgleich offen): Mitglieder einer Gruppe in DIREKTER Folge haengen nicht aneinander.
  'ANNAHME Kandidat' Gruppe aus stufen_graph.json kandidaten_ungeprueft (ungeprueft) - geht nur in den ANNAHME-Plan.
  'ANNAHME linear'   alles andere: haengt am Vorgaenger (konservativ, gleiche Reihenfolge wie heute).
  Gruppenregel: Stufe i wartet auf die Stufen davor bis einschliesslich der ersten Nicht-Gruppen-Stufe; Geschwister ihrer eigenen Gruppe ueberspringt sie.
PLANER (Listenplanung, Spec "das Spiel"): Prioritaet = kritischer Restpfad (laengste Kette ab dem Paket, inkl. eigener Dauer); Gleichstand -> mehr Nachfolger;
  dann CPU-Paket neben laufendem GPU-Paket; dann alte Reihenfolge. Start, sobald Abhaengigkeiten fertig UND Kerne (P+E = 28), VRAM (<= GPU_BUDGET_MB),
  RAM (<= RAM_MB) frei UND keine laufende Stufe dieselbe Zwischendatei schreibt/liest, die das Paket schreibt (CLAUDE.md "nie zwei mit gleicher Zwischendatei").
  Bedarf ueber dem Budget wird auf das Budget gekappt (Paket laeuft dann allein).
PRUEFUNG pruefen(): jeder Plan wird nachgerechnet (Abhaengigkeit, Betriebsmittel zu jedem Startzeitpunkt, Zwischendatei, Dauer) - Verletzung = rc 3.
AUSGABE: "PLANER: linear X min, Plan Y min, Schranke Z min, Gewinn X-Y min (davon sicher belegt: a min, ANNAHME: b min)".
  linear = Summe der Paketdauern; sicher = Plan nur mit 'spur'/'code'; ANNAHME = zusaetzlich 'ANNAHME Kandidat'; Schranke = kette_grenze (max aus kritischem
  Pfad mit belegtem Graphen [unbelegt = unabhaengig] und Betriebsmittel-Arbeit/Kapazitaet).
GRENZEN: Dauern gelten als gegeben (gemessen in EINEM Lauf, Streuung ~5 %); Python-Code der Kette zwischen den Stufen sieht die Spur nicht (stufen_graph RESTRISIKO);
  Kernzahl = Spitze maschinenweit im Stufenfenster (andere Jobs zaehlen mit -> konservativ); P/E-Aufteilung nur in der Schranke, im Plan Kerne gesamt.
CLI: ablaufplaner.py [--laufzeit modelle/<obj>/audit/laufzeit.json] [--bericht B.json (--lauf N | --ab_schritt I)] [--auslastung J.jsonl] [--spur S.jsonl]
                     [--log kettenlog] [--stufen_graph Doku/projekt/pipeline/stufen_graph.json] [--aus plan.json]
rc 0 = Plaene gueltig (Zeile ausgegeben), 2 = keine Stufen, 3 = Plan verletzt eine Regel (Fehler im Planer).
Test: tools/test_ablaufplaner.py. Nur Standardbibliothek.
"""
import os, re, sys, json, math, argparse

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import kette_grenze as KG
import stufen_parallel as SPa
from pfade import ROOT

GPU_BUDGET_MB = SPa.GPU_GRENZE_MB - SPa.VRAM_RESERVE_MB     # 7000 - 500 = 6500 MiB buchbar (Spec planer.md, job_start.sh)
RAM_MB = 13000                 # Spec planer.md "RAM ~13 GB buchbar" (15 GB Rechner minus Kette/System)
ANNAHME_RAM_MB = 1000          # ANNAHME fuer Stufen ohne Messung (kurz, unter dem Probenabstand ~10 s)
BUDGET = dict(kerne=KG.P_KERNE + KG.E_KERNE, gpu_mb=GPU_BUDGET_MB, ram_mb=RAM_MB)
STUFEN_GRAPH_JSON = os.path.join(ROOT, "Doku", "projekt", "pipeline", "stufen_graph.json")
EPS = 1e-6


# ---------------------------------------------------------------- Eingaben
def stufen_aus_laufzeit(pfad):
    """audit/laufzeit.json -> [dict(stufe, sekunden, kerne, gpu)] (Mittelwerte, keine Startzeiten)."""
    L = json.load(open(pfad)).get("stufen") or []
    return [dict(stufe=s["stufe"], sekunden=float(s.get("sekunden") or 0), kerne=s.get("kerne"), gpu=s.get("gpu")) for s in L]


def befehle_aus_log(pfad):
    """Kettenlog '[hh:mm:ss] stufe: befehl' -> {stufe: [befehl je Vorkommen]}."""
    out = {}
    if pfad and os.path.exists(pfad):
        for z in open(pfad, errors="replace"):
            m = re.match(r"^\[\d\d:\d\d:\d\d\] ([^:\s][^:]*): (.*)$", z.rstrip("\n"))
            if m: out.setdefault(m.group(1), []).append(m.group(2))
    return out


def gruppen_code(St):
    """Gruppe je Stufe aus stufen_parallel.GRAPH (Code-Lesen) oder None."""
    return [(SPa.graph_eintrag(s["stufe"]) or {}).get("gruppe") for s in St]


def gruppen_kandidaten(pfad=STUFEN_GRAPH_JSON):
    """stufen_graph.json kandidaten_ungeprueft -> {stufe: 'kandidat<k>'} (ANNAHME)."""
    try: K = json.load(open(pfad)).get("kandidaten_ungeprueft") or []
    except (OSError, ValueError): K = []
    return {n: f"kandidat{k}" for k, g in enumerate(K) for n in g.get("stufen", [])}


def _graph_json(pfad=STUFEN_GRAPH_JSON):
    try: return json.load(open(pfad))
    except (OSError, ValueError): return {}


def bedingt_ergaenzen(SP, pfad=STUFEN_GRAPH_JSON):
    """01.12.2026: BEDINGTE Lesezugriffe (stufen_graph.json 'bedingt_liest', Beleg Datei:Zeile) zur Spur einer Stufe: ein Lauf zeigt nur den genommenen Zweig
    (Beispiel und Beleg in stufen_graph.json). Pfad-Endung -> jede gleich endende Ausgabe einer frueheren Spur-Stufe wird Eingabe."""
    BL = _graph_json(pfad).get("bedingt_liest") or {}; out = list(SP)
    for i, e in enumerate(SP):
        if e is None or e.get("stufe") not in BL: continue
        end = ["/" + x.lstrip("/") for x in BL[e["stufe"]].get("liest") or []]
        neu = sorted({p for j in range(i) if SP[j] is not None for p in SP[j].get("ausgaben", []) if any(p.endswith(x) for x in end)})
        if neu: out[i] = dict(e, eingaben=sorted(set(e.get("eingaben", [])) | set(neu)), bedingt=neu)
    return out


BAU_AUSGABE = "/modelle/stl/"      # Bau-Stufe = schreibt das Modell-STL (Generatorlauf); gilt fuer jedes Objekt


def steuert_bau(SP):
    """Spec planer.md 'steuert_bau' aus der Spur: liest eine SPAETERE Bau-Stufe (transitiv ueber RAW-Kanten) eine Ausgabe dieser Stufe? -> je Stufe
    (True/False/None ohne Spur, Beleg-Kette als Liste 'stufe <- stufe ... (Grund)')."""
    n = len(SP); bau = [e is not None and any(BAU_AUSGABE in p and p.endswith(".stl") for p in e.get("ausgaben", [])) for e in SP]
    N = [[] for _ in range(n)]
    for k in range(n):
        if SP[k] is None: continue
        for j in range(k):
            if SP[j] is None: continue
            g = [x for x in KG.SG.gruende(SP[j], SP[k]) if x.startswith("RAW")]
            if g: N[j].append((k, g[0]))
    out = []
    for i in range(n):
        if SP[i] is None: out.append((None, [])); continue
        vor = {i: None}; offen = [i]; ziel = None
        while offen and ziel is None:
            j = offen.pop(0)
            for k, g in N[j]:
                if k in vor: continue
                vor[k] = (j, g); offen.append(k)
                if bau[k]: ziel = k; break
        if ziel is None: out.append((False, [])); continue
        kette = []; k = ziel
        while vor[k] is not None: j, g = vor[k]; kette.append(f"{SP[k]['stufe']} <- {SP[j]['stufe']} ({g[:120]})"); k = j
        out.append((True, kette[::-1]))
    return out


def fliessband_simulieren(P, regeln, bedarf=SPa.bedarf, ram=SPa.KETTE_RAM_MIN_MB - SPa.KETTE_SELBST_MB, gpu=GPU_BUDGET_MB):
    """01.12.2026: Simulation der Laufzeit-Regel von tools/fliessband.py (gleiche Regel, Plan = alte Reihenfolge): Tor startet vor der Stufe 'start_vor' als
    Nebenprozess (nur mit gemessenem Bedarf, VRAM <= gpu), jede Hauptstufe wartet auf den Nebenprozess, wenn sie ungemessen ist oder VRAM/RAM-Summe das
    Budget uebersteigt; an der alten Stelle des Tors wartet die Kette auf sein Ende. ram Standard = Kettenbuchung 11000 - 1500 (Kette selbst) = 9500 MiB.
    -> dict(wand_s, linear_s, tore {tor: dict(start_s, ende_s, eingesammelt_s)}, wartet [(stufe, auf, s, grund)])."""
    n = len(P); st = [p["stufe"] for p in P]; start = {}
    for r in regeln or []:
        s0 = next((i for i, x in enumerate(st) if x == r.get("start_vor")), None)
        k = next((i for i in range(s0 + 1, n) if st[i] == r.get("tor")), None) if s0 is not None else None
        if k is not None: start.setdefault(s0, []).append(k)
    t = 0.0; lauf = {}; tore = {}; W = []
    def _b(name):
        try: return bedarf(name)
        except Exception: return None
    for i in range(n):
        for k in start.get(i, []):
            b = _b(st[k])
            if b is None or b[1] > gpu or b[0] > ram: continue
            for k2, (e2, b2) in list(lauf.items()):
                if e2 > t and (b2[1] + b[1] > gpu or b2[0] + b[0] > ram): W.append((f"start {st[k]}", st[k2], e2 - t, "Budget")); t = e2
            lauf[k] = (t + P[k]["dauer_s"], b); tore[st[k]] = dict(start_s=t, ende_s=t + P[k]["dauer_s"])
        if i in lauf:
            e, _ = lauf.pop(i)
            if e > t: W.append((st[i], st[i], e - t, "alte Stelle")); t = e
            tore[st[i]]["eingesammelt_s"] = t; continue
        b = _b(st[i])
        for k, (e, bk) in list(lauf.items()):
            if e <= t: continue
            g = "ungemessen" if b is None else "VRAM" if b[1] + bk[1] > gpu else "RAM" if b[0] + bk[0] > ram else None
            if g: W.append((st[i], st[k], e - t, g)); t = e
        t += P[i]["dauer_s"]
    return dict(wand_s=round(t, 1), linear_s=round(sum(p["dauer_s"] for p in P), 1), tore=tore, wartet=[(a, b_, round(s_), g) for a, b_, s_, g in W])


# ---------------------------------------------------------------- Abhaengigkeiten
def abh_gruppen(grp):
    """Gruppenregel (s. Kopf): grp[i] = Gruppenname oder None -> D[i] = Liste frueherer Indizes. Ohne Gruppen = linear (D[i] = [i-1])."""
    D = []
    for i in range(len(grp)):
        d = []; j = i - 1
        while j >= 0:
            if grp[i] is not None and grp[j] == grp[i]: j -= 1; continue       # Geschwister: unabhaengig
            d.append(j)
            if grp[j] is None: break                                          # Nicht-Gruppen-Stufe: alles davor haengt transitiv daran
            j -= 1
        D.append(sorted(d))
    return D


def abhaengigkeiten(St, SP=None, gruppen=None):
    """-> (D, art). SP = Spur-Eintrag je Stufe oder None; gruppen = Gruppe je Stufe (None = keine). Spur-Stufen: Spur-Graph + Sperre hinter der letzten
    Stufe ohne Spur; Stufen ohne Spur: Gruppenregel bzw. linear."""
    n = len(St); SP = SP or [None] * n; grp = gruppen or [None] * n
    Dg = abh_gruppen(grp); D, art = [], []
    for i in range(n):
        if SP[i] is not None:
            d = {j for j in range(i) if SP[j] is not None and KG.SG.gruende(SP[j], SP[i])}
            u = max((j for j in range(i) if SP[j] is None), default=None)
            if u is not None: d.add(u)
            D.append(sorted(d)); art.append("spur")
        else:
            D.append(Dg[i]); art.append(("gruppe " + grp[i]) if grp[i] is not None else "ANNAHME linear")
    return D, art


# ---------------------------------------------------------------- Pakete
def _ceil(x, lo=1): return max(lo, int(math.ceil(x - 1e-9)))


def pakete_bilden(St, D, art, SP=None, befehle=None, bedarf=SPa.bedarf, budget=BUDGET):
    """Stufen + Abhaengigkeiten -> Arbeitspakete (Spec-Format) mit Quelle je Feld."""
    SP = SP or [None] * len(St); befehle = befehle or {}; n_vork = {}; P = []
    for i, s in enumerate(St):
        k = n_vork.get(s["stufe"], 0); n_vork[s["stufe"]] = k + 1; q = {}
        if s.get("kerne_spitze") is not None: kerne = _ceil(s["kerne_spitze"]); q["kerne"] = "Spitze Stufenfenster"
        elif s.get("kerne") is not None: kerne = _ceil(s["kerne"]); q["kerne"] = "Mittel laufzeit.json (aufgerundet)"
        else: kerne = 1; q["kerne"] = "ANNAHME 1 (keine Probe)"
        b = None
        try: b = bedarf(s["stufe"])
        except Exception: b = None
        if b is not None: ram, vram = b; q["ram_mb"] = q["gpu_mb"] = "gemessen stufen_bedarf.json"
        else:
            if s.get("ram_spitze") is not None: ram = int(s["ram_spitze"]); q["ram_mb"] = "Spitze Stufenfenster"
            else: ram = ANNAHME_RAM_MB; q["ram_mb"] = f"ANNAHME {ANNAHME_RAM_MB}"
            if s.get("vram_spitze") is not None: vram = int(s["vram_spitze"]); q["gpu_mb"] = "Spitze Stufenfenster"
            elif (s.get("gpu") or 0) > 0: vram = budget["gpu_mb"]; q["gpu_mb"] = "ANNAHME ganzes Budget (GPU-Last > 0, ungemessen)"
            else: vram = 0; q["gpu_mb"] = "GPU-Last 0"
        sp = SP[i] or {}
        liest = sorted(set().union(*[sp.get(a, []) for a in KG.SG.LESEN])); schreibt = sorted(set().union(*[sp.get(a, []) for a in KG.SG.SCHREIBEN]))
        bef = befehle.get(s["stufe"], []); kap = {}
        for f, v in (("kerne", kerne), ("gpu_mb", vram), ("ram_mb", ram)):
            if v > budget[f]: kap[f] = v
        P.append(dict(id=f"{i:03d}_{s['stufe']}", stufe=s["stufe"], befehl=bef[k] if k < len(bef) else None, liest=liest, schreibt=schreibt,
                      dauer_s=float(s["sekunden"]), kerne=min(kerne, budget["kerne"]), gpu_mb=min(int(vram), budget["gpu_mb"]), ram_mb=min(int(ram), budget["ram_mb"]),
                      steuert_bau=None, wichtig_fuer_ergebnis=None, haengt_an=[f"{j:03d}_{St[j]['stufe']}" for j in D[i]], abh=art[i], quelle=q,
                      gekappt=kap or None, spur=SP[i] is not None))
    return P


# ---------------------------------------------------------------- Planer
def _nachfolger(P):
    ix = {p["id"]: i for i, p in enumerate(P)}; N = [[] for _ in P]
    for i, p in enumerate(P):
        for d in p["haengt_an"]: N[ix[d]].append(i)
    return ix, N


def restpfad(P):
    """Kritischer Restpfad je Paket (eigene Dauer + laengster Nachfolgerpfad). Pakete in topologischer Reihenfolge (Abhaengigkeit nur auf fruehere)."""
    _, N = _nachfolger(P); R = [0.0] * len(P)
    for i in range(len(P) - 1, -1, -1): R[i] = P[i]["dauer_s"] + max((R[j] for j in N[i]), default=0.0)
    return R


def _datei_konflikt(a, b):
    sa, sb = set(a["schreibt"]), set(b["schreibt"])
    return bool(sa & (sb | set(b["liest"])) or sb & set(a["liest"]))


def planen(P, budget=BUDGET):
    """Listenplanung (s. Kopf) -> [dict(id, start, ende)] in Startreihenfolge."""
    ix, N = _nachfolger(P); R = restpfad(P); dep = [[ix[d] for d in p["haengt_an"]] for p in P]
    ende = {}; laufend = []; offen = set(range(len(P))); t = 0.0; plan = []
    while offen or laufend:
        bereit = [i for i in offen if all(d in ende and ende[d] <= t + EPS for d in dep[i])]
        gpu_laeuft = any(P[j]["gpu_mb"] > 0 for j, _ in laufend)
        bereit.sort(key=lambda i: (-R[i], -len(N[i]), (1 if P[i]["gpu_mb"] > 0 else 0) if gpu_laeuft else 0, i))
        for i in bereit:
            if any(sum(P[j][f] for j, _ in laufend) + P[i][f] > budget[f] for f in ("kerne", "gpu_mb", "ram_mb")): continue
            if any(_datei_konflikt(P[i], P[j]) for j, _ in laufend): continue
            laufend.append((i, t + P[i]["dauer_s"])); offen.discard(i); plan.append(dict(id=P[i]["id"], start=t, ende=t + P[i]["dauer_s"]))
            gpu_laeuft = gpu_laeuft or P[i]["gpu_mb"] > 0
        if not laufend:
            raise RuntimeError("Planer festgefahren (Abhaengigkeit auf spaeteres Paket oder Zyklus): " + ", ".join(P[i]["id"] for i in sorted(offen)[:5]))
        t = min(e for _, e in laufend)
        for j, e in [x for x in laufend if x[1] <= t + EPS]: ende[j] = e
        laufend = [x for x in laufend if x[1] > t + EPS]
    return plan


def pruefen(P, plan, budget=BUDGET):
    """Rechnet einen Plan nach -> Liste der Verletzungen (leer = gueltig)."""
    V = []; ix = {p["id"]: i for i, p in enumerate(P)}; Z = {}
    for e in plan:
        if e["id"] in Z: V.append(f"doppelt {e['id']}")
        Z[e["id"]] = e
    for p in P:
        if p["id"] not in Z: V.append(f"fehlt {p['id']}"); continue
        e = Z[p["id"]]
        if abs((e["ende"] - e["start"]) - p["dauer_s"]) > EPS: V.append(f"Dauer {p['id']}")
        for d in p["haengt_an"]:
            if d in Z and e["start"] < Z[d]["ende"] - EPS: V.append(f"ABHAENGIGKEIT {p['id']} startet {e['start']:.0f} vor Ende {d} {Z[d]['ende']:.0f}")
    for e in plan:
        t = e["start"]; an = [x for x in plan if x["start"] <= t + EPS and x["ende"] > t + EPS and x["id"] in ix]
        for f in ("kerne", "gpu_mb", "ram_mb"):
            s = sum(P[ix[x["id"]]][f] for x in an)
            if s > budget[f]: V.append(f"BUDGET {f} {s} > {budget[f]} bei t={t:.0f}")
    for a in range(len(plan)):
        for b in range(a + 1, len(plan)):
            x, y = plan[a], plan[b]
            if x["start"] < y["ende"] - EPS and y["start"] < x["ende"] - EPS and x["id"] in ix and y["id"] in ix and _datei_konflikt(P[ix[x["id"]]], P[ix[y["id"]]]):
                V.append(f"ZWISCHENDATEI {x['id']} und {y['id']} gleichzeitig")
    return sorted(set(V))


def wandzeit(plan): return max((e["ende"] for e in plan), default=0.0)


# ---------------------------------------------------------------- Simulation
def simulieren(St, SP=None, frei0=None, kandidaten=None, befehle=None, bedarf=SPa.bedarf, budget=BUDGET, fliessband=None):
    """-> dict mit linear/sicher/annahme/schranke (s), Plaenen, Paketen, Verletzungen, Zeile."""
    n = len(St); SP = SP or [None] * n; kandidaten = kandidaten or {}
    g_code = gruppen_code(St)
    D1, a1 = abhaengigkeiten(St, SP, g_code)
    g_ann = [g if g is not None else (kandidaten.get(s["stufe"])) for g, s in zip(g_code, St)]
    D2, a2 = abhaengigkeiten(St, SP, g_ann)
    a2 = [("ANNAHME Kandidat " + g) if (SP[i] is None and g_code[i] is None and g_ann[i] is not None) else a2[i] for i, g in enumerate(g_ann)]
    a1 = [("code " + x[7:]) if x.startswith("gruppe ") else x for x in a1]; a2 = [("code " + x[7:]) if x.startswith("gruppe ") else x for x in a2]
    P1 = pakete_bilden(St, D1, a1, SP, befehle, bedarf, budget); P2 = pakete_bilden(St, D2, a2, SP, befehle, bedarf, budget)
    for p in P1:                                    # 01.12.2026 SICHER = nur gemessener Bedarf: Paket mit ANNAHME-Bedarf laeuft im sicheren Plan ALLEIN
        if any(v.startswith("ANNAHME") for v in p["quelle"].values()):
            p.update(kerne=budget["kerne"], gpu_mb=budget["gpu_mb"], ram_mb=budget["ram_mb"]); p["quelle"] = dict(p["quelle"], sicher="exklusiv (ANNAHME-Bedarf)")
    if any(x is not None for x in SP):
        for i, (sb, bl) in enumerate(steuert_bau(SP)):
            for P_ in (P1, P2): P_[i]["steuert_bau"] = sb; P_[i]["steuert_bau_beleg"] = bl[:4]
    pl1, pl2 = planen(P1, budget), planen(P2, budget)
    V = pruefen(P1, pl1, budget) + pruefen(P2, pl2, budget)
    linear = sum(p["dauer_s"] for p in P1); w1, w2 = wandzeit(pl1), wandzeit(pl2)
    # Schranke = kette_grenze: kritischer Pfad im BELEGTEN Graphen (Stufen ohne Spur = unabhaengig) + Betriebsmittel-Arbeit
    Dk = [D1[i] if SP[i] is not None else None for i in range(n)]
    cp, pfad = KG.kritischer_pfad(St, Dk); sch = KG.schranken(St, frei0); sch["kritischer_pfad"] = cp
    L = max(sch.values()); bind = max(sch, key=sch.get)
    R1 = restpfad(P1); cp_plan = max(R1, default=0.0)
    art_n = {}
    for x in a2: k = x.split(" ")[0] if not x.startswith("ANNAHME") else " ".join(x.split(" ")[:2]); art_n[k] = art_n.get(k, 0) + 1
    m = lambda s: s / 60.0
    zeile = (f"PLANER: linear {m(linear):.1f} min, Plan {m(w2):.1f} min, Schranke {m(L):.1f} min, Gewinn {m(linear - w2):.1f} min "
             f"(davon sicher belegt: {m(linear - w1):.1f} min, ANNAHME: {m(w1 - w2):.1f} min)")
    FBs = fliessband_simulieren(P1, fliessband, bedarf=bedarf) if fliessband else None
    return dict(zeile=zeile, fliessband=FBs, linear_s=round(linear, 1), plan_sicher_s=round(w1, 1), plan_annahme_s=round(w2, 1), schranke_s=round(L, 1), schranke_bindend=bind,
                schranken_s={k: round(v) for k, v in sch.items()}, kritischer_pfad_plan_s=round(cp_plan, 1), abh_arten=art_n, verletzungen=V,
                pakete_annahme=P2, plan_sicher=pl1, plan_annahme=pl2, stufen=n, spur_stufen=sum(1 for x in SP if x is not None))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--laufzeit"); ap.add_argument("--bericht"); ap.add_argument("--lauf", type=int, default=1); ap.add_argument("--ab_schritt", type=int)
    ap.add_argument("--auslastung"); ap.add_argument("--spur"); ap.add_argument("--log"); ap.add_argument("--stufen_graph", default=STUFEN_GRAPH_JSON); ap.add_argument("--aus")
    ap.add_argument("--steuert_min_s", type=float, default=300); ap.add_argument("--tore", default="")
    a = ap.parse_args(argv)
    frei0 = None; quelle = ""
    if a.bericht:
        St, _ = KG.stufen(a.bericht, a.lauf, a.ab_schritt); frei0 = KG.auslastung_je_stufe(St, KG.proben_lesen(a.auslastung)) if a.auslastung else None
        quelle = f"Bericht {os.path.basename(a.bericht)} ab Schritt {a.ab_schritt if a.ab_schritt is not None else '-' + str(a.lauf)}" + (" + Auslastung" if a.auslastung else "")
        if a.laufzeit and os.path.exists(a.laufzeit):
            Lz = stufen_aus_laufzeit(a.laufzeit); mz = {}
            for s in Lz: mz.setdefault(s["stufe"], []).append(s)
            n = {}
            for s in St:                                       # GPU-Mittel aus laufzeit.json ergaenzen (Bericht hat nur Proben)
                k = n.get(s["stufe"], 0); n[s["stufe"]] = k + 1; v = mz.get(s["stufe"], [])
                if s.get("gpu") is None and k < len(v): s["gpu"] = v[k].get("gpu")
            print(f"ABGLEICH laufzeit.json: {len(Lz)} Stufen {sum(s['sekunden'] for s in Lz) / 60:.1f} min, Bericht {len(St)} Stufen {sum(s['sekunden'] for s in St) / 60:.1f} min")
    elif a.laufzeit:
        St = stufen_aus_laufzeit(a.laufzeit); quelle = f"laufzeit.json {a.laufzeit}"
    else:
        print("--laufzeit oder --bericht noetig"); return 2
    if not St: print("keine Stufen"); return 2
    SP = bedingt_ergaenzen(KG.spur_zuordnen(St, a.spur), a.stufen_graph) if a.spur else None
    fb_ = _graph_json(a.stufen_graph).get("fliessband")
    if SPa.an() and fb_:                                # 04.12.2026 wie fliessband.parallelgruppe: Gruppenmitglieder (RCPARK_STUFEN_PARALLEL=1) nimmt das Fliessband aus
        seq_ = {z.split(":")[0] for z in SPa.gruppen_ueber_buchung()}     # Gruppe passt gemessen nie -> Rueckfall sequentiell -> Fliessband darf (entschieden_ohne)
        weg_ = [r.get("tor") for r in fb_ if (SPa.graph_eintrag(r.get("tor") or "") or {}).get("gruppe") not in (None, *seq_)]
        if seq_: print(f"PARALLELGRUPPEN gemessen ueber Buchung (laufen sequentiell, Fliessband nimmt ihre Stufen): {', '.join(sorted(seq_))}")
        fb_ = [r for r in fb_ if r.get("tor") not in weg_]
        if weg_: print(f"FLIESSBAND ohne Gruppenmitglieder ({SPa.SCHALTER}=1): {', '.join(weg_)}")
    R = simulieren(St, SP, frei0, gruppen_kandidaten(a.stufen_graph), befehle_aus_log(a.log), fliessband=fb_)
    print(f"QUELLE {quelle}; {R['stufen']} Pakete, mit Spur {R['spur_stufen']}; Abhaengigkeiten: " + ", ".join(f"{k} {v}" for k, v in sorted(R["abh_arten"].items())))
    print(f"SCHRANKE bindend: {R['schranke_bindend']} (" + ", ".join(f"{k} {v / 60:.1f}" for k, v in sorted(R["schranken_s"].items(), key=lambda x: -x[1])[:4]) + " min)")
    P = R["pakete_annahme"]; ix = {p["id"]: p for p in P}
    par = [e for e in R["plan_annahme"] if any(x is not e and x["start"] < e["ende"] - EPS and e["start"] < x["ende"] - EPS for x in R["plan_annahme"])]
    if par: print("NEBENEINANDER (ANNAHME-Plan): " + ", ".join(f"{ix[e['id']]['stufe']} {e['start'] / 60:.1f}-{e['ende'] / 60:.1f}" for e in par[:12]))
    ann = sorted({k for p in P for k, v in p["quelle"].items() if v.startswith("ANNAHME")})
    if ann: print(f"ANNAHME-Bedarf in Feldern: {', '.join(ann)} ({sum(1 for p in P if any(v.startswith('ANNAHME') for v in p['quelle'].values()))} Pakete)")
    if SP:
        ex = sum(1 for p in R["pakete_annahme"] if any(v.startswith("ANNAHME") for v in p["quelle"].values()))
        print(f"SICHER: {ex} Pakete mit ANNAHME-Bedarf laufen im sicheren Plan allein; bedingte Lesezugriffe: " +
              (", ".join(f"{e['stufe']} +{len(e['bedingt'])}" for e in SP if e and e.get("bedingt")) or "keine"))
        lang = [p for p in P if p.get("steuert_bau") is not None and (p["dauer_s"] >= a.steuert_min_s or p["stufe"] in (a.tore or "").split(","))]
        for p in lang:
            print(f"STEUERT_BAU {p['stufe']} ({p['dauer_s']:.0f} s): {'JA' if p['steuert_bau'] else 'NEIN'}" + (f" - {p['steuert_bau_beleg'][0]}" if p["steuert_bau_beleg"] else ""))
    if R.get("fliessband"):
        F_ = R["fliessband"]
        print(f"FLIESSBAND (Regel tools/fliessband.py, Startstellen stufen_graph.json): linear {F_['linear_s'] / 60:.1f} min, mit Fliessband {F_['wand_s'] / 60:.1f} min, "
              f"gespart {(F_['linear_s'] - F_['wand_s']) / 60:.1f} min; Tore " + ", ".join(f"{k} {v['start_s'] / 60:.1f}-{v['ende_s'] / 60:.1f}" for k, v in F_["tore"].items())
              + "; gewartet: " + ", ".join(f"{a_} auf {b_} {s_} s ({g_})" for a_, b_, s_, g_ in F_["wartet"][:8]))
    if R["verletzungen"]: print("PLAN VERLETZT: " + "; ".join(R["verletzungen"][:5]))
    print(R["zeile"])
    if a.aus: json.dump(R, open(a.aus, "w"), indent=1, ensure_ascii=False)
    return 3 if R["verletzungen"] else 0


if __name__ == "__main__":
    sys.exit(main())
