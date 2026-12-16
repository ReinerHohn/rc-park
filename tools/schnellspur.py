#!/usr/bin/env python3
"""schnellspur.py - SCHNELLE VORPRUEFUNG EINES EINZELNEN FIXES (P-O 16.12.2026; Nutzerentscheidung 12.12.2026 'innere Schnellschleife je Bauteil' +
seltene volle Kette, Memory project-schnellschleife-12-12). KEINE ABNAHME: die Schnellspur ersetzt weder Kurzkette noch vollen Lauf.
WARUM: Kurzkette 42-52 min (kurz_20261216_161602: 51,8 min, Kopie 138 s, Kette 1945 s; 38 Stufen, weil der Stand vom 12.12. gegen den Code von heute
veraltet ist und jede veraltete Stufe nachgezogen wird; dazu 4 Bauten a 1,5 min und Pruefstufen). Fuer EINEN Fix braucht es nur: die vom Fix beruehrten
Stufen + deren Leser, EINEN Bau und einen gepaarten Foto-Vergleich alt|neu nur dort, wo sich das Modell aendert.
Verwandt/Vorlaeufer: tools/kurzkette.py (stufen_ableiten: Stufen aus Code-Stand gegen den eingefrorenen Stand, transitiv ueber die Datei-Spur - hier
dieselbe Spur-Logik bauteil_schleife.folgestufen, aber gegen einen FERTIGEN Kurzlauf als Basis und nur den Diff des Fixes), tools/bauteil_schleife.py
(Teilbau je Bauteil-Familie, Ueberlagerung), tools/aenderung_foto_tor.py (gepaarter alt/neu-Richter, Entscheidung 12.12.; hier mit --kasten).
ABLAUF:
 (1) Basis = fertiger Kurzlauf (kurzkette_ergebnis.json vorhanden; Standard der juengste unter <wurzel>/<ziel>/kurz_*). Laufende Laeufe ohne Ergebnis
     werden nie benutzt; die Basis wird nur gelesen (Pruefung STL/objekt.json-Pruefsumme vorher/nachher, sonst ROT).
 (2) Code = tools/ des Basis-Commits (git archive) + Patch 'git diff <seit> <zweig> -- tools modelle/<ziel>_gen.py' (seit = merge-base Basis/Zweig).
     Gepaart: alt = Basis-Code, neu = Basis-Code + NUR der Fix. Patch scheitert -> unvergleichbar.
 (3) Stufen: direkte Werkzeuge (argv der Stufe in daten/stufen_befehle.jsonl der Basis) im Diff + transitiv jeder spaetere LESER/Mitschreiber ihrer Ausgaben
     (Datei-Spur stufen_spur.jsonl, bauteil_schleife.folgestufen lesend=True). Stufen ohne Befehl in der Basis (Gruppe fassaden, Pruefstufen) -> NICHT GEPRUEFT.
 (4) Kopie: repo/modelle/<ziel> + STL + Generator-Rumpf + daten kopiert (Verweise auf die Kopie umgeschrieben), Rest verknuepft (nur gelesen).
 (5) Stufen nacheinander mit ihrem argv aus der Basis (Pfade auf die Kopie), dann EIN Bau (letzter bauen_*-Befehl der Basis).
 (6) Vergleich: STL der Basis (alt) gegen STL der Kopie (neu) mit tools/aenderung_foto_tor.py --kasten <Zone>; Zone = 'auto' (Kasten der geaenderten
     Geometrie), 'fNN' (Wand aus daten/fassade/fassaden.json) oder Zonenname aus bestand.json (geo). Bilder Foto|alt|neu: <aus>/vergleich/bilder/rNN.jpg.
 (7) Urteil besser / gleich / schlechter / unvergleichbar + Dauer je Teil -> <aus>/schnellspur.json, Zeile 'SCHNELLSPUR URTEIL: ...'.
WAS SIE NICHT PRUEFT (steht in jedem Ergebnis, Feld 'nicht_geprueft_immer'): Wechselwirkung mit anderen Fixes/Zweigen; Bestand-Tor, Bestenliste,
Handvergleich, Bauweise-Bilanz, Finder-Liste (Abnahme-Tore der Kurzkette/Kette); Stufen der Gruppe fassaden und alles, was nur der volle Lauf rechnet
(SfM, Wolke, Kanten-Sweep); Zwischenbauten der Basis (nur ein Bau am Ende); Hilfsmodule, die eine Stufe nur importiert (direktes Werkzeug zaehlt);
Messgeraetwechsel (aendert der Fix ein Messwerkzeug, misst alt und neu dasselbe Geraet der Basis - der Wechsel selbst braucht eine gepaarte Messung
nach Skill klassen-absicherung); Rauschen des Baus (--null misst es: Basis-Code ohne Fix).
Aufruf (Skill langer-job, GPU-Budget JOB_GPU_MB=2500):
  schnellspur.py plan <zweig|stufe1,stufe2> [--basis DIR] [--seit REF]               -> Trockenlauf (Stufen, Bau, nicht geprueft), rechnet nichts
  schnellspur.py lauf <zweig|stufe1,stufe2> [--zone auto|f00|fenster_f00] [--basis DIR] [--seit REF] [--aus DIR] [--null] [--behalten]
rc lauf: 0 besser/gleich, 5 schlechter, 3 unvergleichbar, 2 verweigert. Test tools/test_schnellspur.py."""
import os, re, sys, ast, json, time, shutil, hashlib, argparse, subprocess

T = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(T); sys.path.insert(0, T)
import bauteil_schleife as BS

WURZEL = os.environ.get("RCPARK_KURZKETTE_WURZEL", "/media/oem/rcdaten/rc-park_kurzkette")
AUS_WURZEL = os.environ.get("RCPARK_SCHNELLSPUR_WURZEL", "/media/oem/rcdaten/rc-park_schnellspur")
PY_SEG = "/media/oem/scan/venv-seg/bin/python"
WAND_TIEFE_M = 1.0        # B Kasten einer Wand: +-1 m um die Fassadenebene (Gesimse/Relief/Nischen liegen darin; nur Kamerawahl, kein Urteilsmass)
AENDER_TOL_M = 0.02       # B geaenderte Geometrie fuer Zone 'auto': Abstand neu->alt > 2 cm real (= unter der Kantentoleranz des Finders, nur Kastenwahl)
SCHALTER = ("RCPARK_BESTAND_MAX_FOTOS", "RCPARK_GPU_MB", "RCPARK_RAM_MB")   # aus der Basis uebernommene Schalter (Pfade der Basis nicht)
RC = dict(besser=0, gleich=0, schlechter=5, unvergleichbar=3)
NICHT_IMMER = ["Wechselwirkung mit anderen Fixes/Zweigen (nur dieser Diff auf dem Basis-Code)",
               "Bestand-Tor, Bestenliste, Handvergleich, Bauweise-Bilanz, Finder-Liste (Abnahme-Tore von Kurzkette/Kette)",
               "Stufen der Gruppe fassaden und alles nur im vollen Lauf (SfM, Wolke, Kanten-Sweep, Fassaden-Kette)",
               "Zwischenbauten der Basis (ein Bau am Ende; Stufen nach einem Zwischenbau lesen das STL der Basis)",
               "Hilfsmodule, die eine Stufe nur importiert (Stufe laeuft nur bei geaendertem DIREKTEM Werkzeug; Generator-Module wirken ueber den Bau)",
               "Messgeraetwechsel (alt und neu mit dem aenderung_foto_tor DIESES Repos gemessen; aendert der Fix ein Messwerkzeug, braucht der Wechsel eine eigene gepaarte Messung)",
               "Fotos ausserhalb der Zone (nur Kameras, die auf den Zonenkasten blicken)"]


# ------------------------------------------------------------------ reine Logik (Test tools/test_schnellspur.py)
def werkzeug_von(argv):
    for x in argv:
        if re.search(r"(^|/)tools/[\w.]+\.(py|sh)$", x): return os.path.basename(x)
    return None


def ist_bau(n): return bool(re.match(r"^bauen(_mit_\w+)?$", n))


def stufen_ableiten(befehle, geaendert, spur, karte, reihe=None, hand=(), lvs=None):
    """befehle = [dict(stufe, argv)] der Basis (Kettenreihenfolge), geaendert = Werkzeug-Dateinamen des Diffs, spur = bauteil_schleife.spur_laden,
    karte = bauteil_schleife.stufen_karte(gesamtkette.py), reihe = Stufen in Kettenreihenfolge (Standard: Spur-Reihenfolge, sonst befehle).
    lvs = {stufe: [Dateien, die sie VOR dem Schreiben liest]} (Spur 'lesen_vor_schreiben', In-Place-Stufen).
    -> dict(direkt, laufen (Reihenfolge), gelesen {stufe: grund}, nicht_geprueft [Text], bau, bau_grund, wiederherstellen [Dateien aus dem Eingangsstand])."""
    hand = [h for h in hand if h]; B = {}
    for b in befehle: B[b["stufe"]] = b
    spielbar = lambda n: n in B and not ist_bau(n) and n not in BS.IMMER
    direkt = [n for n in B if spielbar(n) and (werkzeug_von(B[n]["argv"]) in geaendert or n in hand)]
    reihe = list(reihe or [b["stufe"] for b in befehle])
    for n in B:
        if n not in reihe: reihe.append(n)
    # IN-PLACE-KETTE (16.12.2026, Nische-Fix dde6fc79d): eine direkte Stufe, die F vor dem Schreiben liest, saehe sonst F NACH dem Basislauf (also schon mit
    # dem Fehler, den der Fix behebt). Wie in Kurzkette/Kette: F aus dem Eingangsstand und die frueheren spielbaren In-Place-Schreiber von F laufen mit.
    lvs = lvs or {}; pos = {n: i for i, n in enumerate(reihe)}; vor = {}; wieder = []
    offen = list(direkt)                                                          # Fixpunkt: auch die In-Place-Dateien der Vorgaenger
    while offen:
        n = offen.pop(0)
        for f in lvs.get(n) or []:
            for m in reversed(reihe[:pos.get(n, len(reihe))]):
                if f not in (spur.get(m) or {}).get("ausgaben", []): continue
                if f in (lvs.get(m) or []) and spielbar(m):
                    if m not in vor and m not in direkt: vor[m] = f"In-Place-Vorgaenger von {n} auf {os.path.basename(f)} (laeuft auf dem Eingangsstand wie in der Kette)"; offen.append(m)
                    continue
                break
            if f not in wieder: wieder.append(f)
    direkt_v = set(direkt) | set(vor)
    # BAU-PRODUKTE (STL, elemente.json, ...: Ausgaben der bauen_*-Stufen) tragen die Folge nicht weiter: die Schnellspur baut EINMAL am Ende, Leser eines
    # Zwischenbaus lesen das STL der Basis (steht in NICHT_IMMER). Ohne diesen Schnitt zieht jede Fenster-Aenderung ueber uhr_variante -> STL die halbe Kette nach.
    bp = {f for n, e in spur.items() if ist_bau(n) or n.startswith("abnahme_nach") for f in e.get("ausgaben") or []}
    spur_s = {n: dict(ausgaben=[f for f in e.get("ausgaben") or [] if f not in bp], eingaben=[f for f in e.get("eingaben") or [] if f not in bp]) for n, e in spur.items()}
    gestalt = lambda n: (karte.get(n) or BS.karte_eintrag(karte, n) or {}).get("gruppe") in BS.GUARD_GRUPPEN
    FS = BS.folgestufen(reihe, direkt_v, spur_s, spielbar, lesend=True, melden=lambda n: not ist_bau(n) and n not in B)
    laufen = direkt_v | set(FS["gelesen"]) | set(FS["mitgezogen"])
    ng = [f"Stufe {n}: {g} - kein Befehl in der Basis (nicht spielbar), von der Schnellspur NICHT geprueft" for n, g in FS["nicht_geprueft"] if gestalt(n)]
    pruef = sorted(n for n, _ in FS["nicht_geprueft"] if not gestalt(n))
    if pruef: ng.append(f"{len(pruef)} Pruef-/Messstufen der Kette lesen geaenderte Ausgaben ({', '.join(pruef[:6])}{' ...' if len(pruef) > 6 else ''}) - laufen nur in Kurzkette/Kette")
    for n, e in sorted(karte.items()):                                            # geaendertes Werkzeug einer Stufe ohne Befehl in der Basis
        w = [x for x in e.get("werkzeuge") or [] if x in geaendert]
        if w and n not in B and not ist_bau(n) and not any(n in x for x in ng):
            ng.append(f"Stufe {n} (Gruppe {e.get('gruppe')}): Werkzeug {', '.join(w)} geaendert - kein Befehl in der Basis, von der Schnellspur NICHT geprueft")
    code = {g for g in geaendert if g.endswith((".py", ".sh")) and not g.startswith("test_")}
    bau = bool(laufen) or bool(code)
    return dict(direkt=direkt, laufen=[n for n in reihe if n in laufen], gelesen=dict(FS["gelesen"], **FS["mitgezogen"], **vor), nicht_geprueft=ng, bau=bau,
                unbekannt=FS["unbekannt"], wiederherstellen=wieder,
                bau_grund=("Stufen laufen" if laufen else f"Code geaendert ({', '.join(sorted(code)[:6])}) - wirkt ggf. ueber den Generator") if bau else "nichts Ausfuehrbares geaendert")


def argv_umschreiben(argv, alt, neu):
    """Praefix alt -> neu in jedem Argument (auch '--x=<pfad>'); nur ganze Pfadteile (kurz_1 ist nicht Praefix von kurz_10)."""
    r = re.compile(re.escape(alt.rstrip("/")) + r"(?=/|$)")
    return [r.sub(neu.rstrip("/"), a) for a in argv]


def urteil(V, gleiches_stl=False, fehler=()):
    """V = Ergebnis von aenderung_foto_tor (dict mit rc, regionen) -> (urteil, grund)."""
    if fehler: return "unvergleichbar", "; ".join(fehler)[:400]
    if gleiches_stl: return "gleich", "STL unveraendert (gleiche Pruefsumme) - der Fix aendert die Gestalt hier nicht"
    if not V or V.get("rc") not in (0, 5): return "unvergleichbar", f"aenderung_foto_tor ohne Urteil (rc {None if not V else V.get('rc')})"
    R = V.get("regionen") or []; s = [r for r in R if r.get("urteil") == "schlechter"]; b = [r for r in R if r.get("urteil") == "besser"]
    if s: return "schlechter", f"{len(s)} Region(en) SCHLECHTER, {len(b)} besser"
    if b: return "besser", f"{len(b)} Region(en) besser, keine schlechter"
    return "gleich", "Modell geaendert, aber keine Region mit Fotomehrheit besser/schlechter"


def _geo(g): return ast.literal_eval(g) if isinstance(g, str) else g


def zone_kasten(zone, fassaden, bestand):
    """Zone -> (lo, hi) in m im STL-Rahmen (= Fassadenrahmen: o + u d + w n, z). 'fNN' = ganze Wand (+-WAND_TIEFE_M), sonst bestand.json-Zone mit geo
    art 'fassade'. None = unbekannt (der Aufrufer meldet es laut)."""
    import numpy as np
    def kasten(o, d, n, u, z, w):
        P = [np.array([*(np.asarray(o) + uu * np.asarray(d) + ww * np.asarray(n)), zz]) for uu in u for ww in w for zz in z]
        P = np.array(P, float); return P.min(0), P.max(0)
    for f in (fassaden or {}).get("fassaden") or []:
        if f.get("id") == zone: return kasten(f["o"], f["d"], f["n"], f["u"], f["z"], (-WAND_TIEFE_M, WAND_TIEFE_M))
    e = ((bestand or {}).get("zonen") or {}).get(zone)
    if e and e.get("geo"):
        g = _geo(e["geo"])
        if g.get("art") == "fassade" and all(k in g for k in ("o", "d", "n", "u0", "u1", "z0", "z1")):
            return kasten(g["o"], g["d"], g["n"], (g["u0"], g["u1"]), (g["z0"], g["z1"]), (g.get("w0", -0.3), g.get("w1", 0.3)))
    return None


# ------------------------------------------------------------------ Lauf
def _git(*a, **k): return subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True, timeout=120, **k)


def basis_finden(ziel, basis=None, wurzel=WURZEL):
    if basis:
        if not os.path.exists(os.path.join(basis, "kurzkette_ergebnis.json")): raise BS.Verweigert(f"Basis {basis} ohne kurzkette_ergebnis.json (laeuft noch/abgebrochen)")
        return os.path.abspath(basis)
    d = os.path.join(wurzel, ziel)
    K = sorted(p for p in (os.path.join(d, n) for n in os.listdir(d) if n.startswith("kurz_"))
               if os.path.exists(os.path.join(p, "kurzkette_ergebnis.json")) and os.path.exists(os.path.join(p, "daten", "stufen_befehle.jsonl")))
    if not K: raise BS.Verweigert(f"kein fertiger Kurzlauf mit stufen_befehle.jsonl unter {d}")
    return K[-1]


def befehle_laden(basis):
    B = {}
    for z in open(os.path.join(basis, "daten", "stufen_befehle.jsonl")):
        try: e = json.loads(z)
        except ValueError: continue
        n = e["schluessel"].split("#")[0]; B.pop(n, None); B[n] = dict(stufe=n, argv=e["argv"], zeit=e.get("zeit"))
    return list(B.values())


def spur_lvs(spur_pfad):
    """{stufe: [Dateien lesen_vor_schreiben]} aus dem juengsten Spur-Eintrag je Stufe (In-Place-Stufen)."""
    D = {}
    for z in open(spur_pfad, errors="replace"):
        try: e = json.loads(z)
        except ValueError: continue
        if e.get("stufe"): D[e["stufe"]] = list(e.get("lesen_vor_schreiben") or [])
    return D


def eingang_pfade(f, S_, stand, aus):
    """Lebender Pfad der Spur -> (Datei im Eingangsstand, Datei in der Kopie) oder None (Repo- und Datenordner des vollen Laufs, auch per realpath)."""
    for q, zs, za in ((S_.get("repo"), os.path.join(stand, "repo"), os.path.join(aus, "repo")), (S_.get("daten"), os.path.join(stand, "daten"), os.path.join(aus, "daten")),
                      (os.path.realpath(S_["daten"]) if S_.get("daten") else None, os.path.join(stand, "daten"), os.path.join(aus, "daten"))):
        if q and (f == q or f.startswith(q.rstrip("/") + "/")): r = os.path.relpath(f, q); return os.path.join(zs, r), os.path.join(za, r)
    return None


def spur_reihe(spur_pfad):
    D = {}
    for z in open(spur_pfad, errors="replace"):
        try: e = json.loads(z)
        except ValueError: continue
        if e.get("stufe"): D[e["stufe"]] = e.get("start") or 0
    return [n for n, _ in sorted(D.items(), key=lambda t: t[1])]


def ziel_aufloesen(arg, befehle):
    """'<zweig>' -> (ref, []); 'stufe1,stufe2' (Namen der Basis) -> ('HEAD', [stufen])."""
    namen = {b["stufe"] for b in befehle}; teile = [x for x in arg.split(",") if x]
    if teile and all(t in namen for t in teile): return "HEAD", teile
    return arg, []


def diff_holen(ref, seit, ziel):
    pf = ["--", "tools", f"modelle/{ziel}_gen.py"]
    namen = _git("diff", "--name-only", seit, ref, *pf).stdout.split()
    patch = _git("diff", "--binary", seit, ref, *pf).stdout
    return namen, patch


def _sha(p):
    try: return hashlib.sha1(open(p, "rb").read()).hexdigest()[:16]
    except OSError: return None


def code_anlegen(aus, commit, patch, ziel, basis_repo):
    C = os.path.join(aus, "code"); os.makedirs(C)
    a = subprocess.run(f"git -C {ROOT} archive {commit} tools | tar -x -C {C}", shell=True, capture_output=True, text=True)
    if a.returncode: return None, f"git archive {commit} scheiterte: {a.stderr[-200:]}"
    os.makedirs(os.path.join(C, "modelle")); g = os.path.join(basis_repo, "modelle", f"{ziel}_gen.py")
    if os.path.exists(g): shutil.copy2(g, os.path.join(C, "modelle", f"{ziel}_gen.py"))
    if patch.strip():
        open(os.path.join(aus, "fix.patch"), "w").write(patch)
        r = subprocess.run(["git", "apply", "--whitespace=nowarn", os.path.join(aus, "fix.patch")], cwd=C, capture_output=True, text=True)
        if r.returncode: return None, f"Patch passt nicht auf den Basis-Code {commit[:10]}: {r.stderr.strip()[-300:]}"
    return C, None


def kopie_anlegen(basis, aus, code, ziel):
    import stand_huelle as SH
    R0, R = os.path.join(basis, "repo"), os.path.join(aus, "repo"); os.makedirs(os.path.join(R, "modelle"))
    for n in os.listdir(R0):
        q = os.path.join(R0, n)
        if n == "tools": os.symlink(os.path.join(code, "tools"), os.path.join(R, "tools"))
        elif n != "modelle": os.symlink(os.readlink(q) if os.path.islink(q) else q, os.path.join(R, n))
    for n in os.listdir(os.path.join(R0, "modelle")):
        q = os.path.join(R0, "modelle", n); z = os.path.join(R, "modelle", n)
        if os.path.islink(q): os.symlink(os.readlink(q), z)
        elif n == f"{ziel}_gen.py": shutil.copy2(os.path.join(code, "modelle", n), z)
        elif os.path.isdir(q): shutil.copytree(q, z, symlinks=True)
        else: shutil.copy2(q, z)
    shutil.copytree(os.path.join(basis, "daten"), os.path.join(aus, "daten"), symlinks=True)
    if os.path.isdir(os.path.join(basis, "aussen")): os.symlink(os.path.join(basis, "aussen"), os.path.join(aus, "aussen"))   # ANNAHME: nur gelesen (Pruefung danach)
    ab = {os.path.join(basis, "daten"): os.path.join(aus, "daten"), os.path.join(R0, "modelle", ziel): os.path.join(R, "modelle", ziel),
          os.path.join(R0, "modelle", "stl"): os.path.join(R, "modelle", "stl")}
    n_ = len(SH.umschreiben_in(os.path.join(aus, "daten"), ab)) + len(SH.umschreiben_in(os.path.join(R, "modelle", ziel), ab))
    oj = os.path.join(R, "modelle", ziel, "objekt.json")
    if not os.path.realpath(oj).startswith(os.path.realpath(aus) + os.sep): raise BS.Verweigert(f"objekt.json der Kopie liegt unter {os.path.realpath(oj)}")
    return R, n_


def aussen_stempel(basis):
    m = 0.0; n = 0
    for w, ds, fs in os.walk(os.path.join(basis, "aussen")):
        for f in fs:
            try: m = max(m, os.lstat(os.path.join(w, f)).st_mtime); n += 1
            except OSError: pass
    return n, m


def kasten_auto(alt, neu, massstab, n_max=40000):
    """Kasten der geaenderten Geometrie (STL-Rahmen, m) oder (None, 0). (1) Kandidaten = Dreiecke, die es (auf 0,01 STL-Einheiten gerundet) nur in einem der
    beiden STLs gibt; (2) Stichprobe darauf (hoechstens n_max je Seite), ECHTER Abstand zur Oberflaeche des anderen STL (trimesh closest_point) > AENDER_TOL_M.
    16.12.2026: vorher Abstand zu Stichproben des anderen STL - bei 15 cm Stichprobenabstand galt der ganze Turm als geaendert (210 Kameras, 0 Fotos mit
    Aenderung, Vergleich 8,5 min umsonst). Test tools/test_schnellspur.py (gleiche Geometrie anders vernetzt -> kein Kasten)."""
    import numpy as np, trimesh
    s = massstab / 1000.0; A = trimesh.load(alt); N = trimesh.load(neu)
    def schluessel(m):
        V = np.round(m.triangles, 2); V = np.sort(V.view([("x", float), ("y", float), ("z", float)]).reshape(len(m.faces), 3), axis=1)
        return np.ascontiguousarray(V).view(np.dtype((np.void, 72))).ravel()
    kA, kN = schluessel(A), schluessel(N)
    nurA = ~np.isin(kA, kN); nurN = ~np.isin(kN, kA)
    P = []
    rng = np.random.default_rng(1)
    for M, maske, O in ((A, nurA, N), (N, nurN, A)):
        f = np.flatnonzero(maske)
        if not len(f): continue
        sub = M.submesh([f], append=True)
        pts = trimesh.sample.sample_surface(sub, min(n_max, max(1000, len(f) * 3)), seed=1)[0]
        pts = np.vstack([pts, sub.triangles_center[rng.permutation(len(sub.faces))[:n_max]]])
        d = trimesh.proximity.closest_point(O, pts)[1] * s
        P.append(pts[d > AENDER_TOL_M] * s)
    P = np.vstack(P) if P else np.zeros((0, 3))
    if len(P) == 0: return None, 0
    lo, hi = np.percentile(P, 0.5, axis=0), np.percentile(P, 99.5, axis=0)       # einzelne Ausreisser-Punkte spannen den Kasten nicht auf
    return (lo - 0.25, hi + 0.25), len(P)


def lauf(arg, zone="auto", ziel="schwabentor-1122", basis=None, seit=None, aus=None, null=False, behalten=False, plan_nur=False, kameras=0):
    t0 = time.time(); D = {}; fehler = []
    basis = basis_finden(ziel, basis); E0 = json.load(open(os.path.join(basis, "kurzkette_ergebnis.json"))); commit = E0["commit"]
    befehle = befehle_laden(basis); ref, hand = ziel_aufloesen(arg, befehle)
    if not _git("cat-file", "-e", commit + "^{commit}").returncode == 0: raise BS.Verweigert(f"Basis-Commit {commit} nicht im Repo {ROOT}")
    if null: seit_ = ref_ = commit; hand = []
    else:
        ref_ = _git("rev-parse", ref).stdout.strip() or ref
        seit_ = seit or _git("merge-base", commit, ref_).stdout.strip()
    if not seit_: raise BS.Verweigert(f"keine gemeinsame Basis von {commit[:10]} und {ref}")
    if not null and not seit and seit_ == ref_:
        raise BS.Verweigert(f"Fix {ref} ist schon im Basis-Commit {commit[:10]} enthalten - aelteren Kurzlauf als --basis waehlen (oder --seit fuer einen Gegentest)")
    namen, patch = diff_holen(ref_, seit_, ziel)
    geaendert = {os.path.basename(n) for n in namen}
    S_ = json.load(open(os.path.join(E0["stand"], "stand.json"))) if os.path.exists(os.path.join(E0["stand"], "stand.json")) else {}
    sp = BS.spur_pfad(E0["stand"], ziel); spur = BS.spur_laden(sp) if sp else {}
    karte = BS.stufen_karte(_git("show", f"{commit}:tools/gesamtkette.py").stdout)
    A = stufen_ableiten(befehle, geaendert, spur, karte, reihe=spur_reihe(sp) if sp else None, hand=hand, lvs=spur_lvs(sp) if sp else None)
    for f in A["wiederherstellen"]: print(f"SCHNELLSPUR EINGANGSSTAND: {f} kommt aus dem Stand {E0['stand']} (In-Place-Kette)", flush=True)
    print(f"SCHNELLSPUR {ziel}: Basis {basis} (Commit {commit[:10]}), Fix {ref} seit {seit_[:10]}: {len(namen)} Dateien ({', '.join(sorted(geaendert)[:8])})", flush=True)
    for n in A["laufen"]: print(f"SCHNELLSPUR STUFE: {n} ({'direkt' if n in A['direkt'] else A['gelesen'].get(n)})", flush=True)
    for x in A["nicht_geprueft"]: print(f"SCHNELLSPUR NICHT GEPRUEFT: {x}", flush=True)
    if not sp: print("SCHNELLSPUR WARNUNG: keine Datei-Spur - Leser der Ausgaben nicht ableitbar, nur direkte Stufen", flush=True)
    print(f"SCHNELLSPUR BAU: {'ja' if A['bau'] else 'nein'} ({A['bau_grund']})", flush=True)
    if plan_nur: return dict(plan=A, basis=basis, commit=commit, seit=seit_, ref=ref_), 0
    if not A["bau"] and not null:
        print("SCHNELLSPUR URTEIL: gleich (nichts Ausfuehrbares geaendert)", flush=True); return dict(urteil="gleich", plan=A), 0
    aus = os.path.abspath(aus or os.path.join(AUS_WURZEL, ziel, f"spur_{time.strftime('%Y%m%d_%H%M%S')}")); os.makedirs(aus)
    oj0 = json.load(open(os.path.join(basis, "repo", "modelle", ziel, "objekt.json"))); stl_rel = oj0.get("stl") or f"modelle/stl/{ziel}_1-87.stl"
    stl_alt = os.path.join(basis, "repo", stl_rel); sha0 = (_sha(stl_alt), _sha(os.path.join(basis, "repo", "modelle", ziel, "objekt.json"))); st0 = aussen_stempel(basis)
    t = time.time(); code, f_ = code_anlegen(aus, commit, patch, ziel, os.path.join(basis, "repo")); D["code_s"] = round(time.time() - t, 1)
    if f_: fehler.append(f_)
    E = dict(werkzeug="tools/schnellspur.py", hinweis="SCHNELLSPUR = Vorpruefung EINES Fixes, KEINE Abnahme", ziel=ziel, basis=basis, basis_commit=commit,
             fix=ref, seit=seit_, null=null, dateien=namen, plan=A, zone=zone, aus=aus, nicht_geprueft_immer=NICHT_IMMER)
    stl_neu = None; V = None
    if not fehler:
        t = time.time(); R, n_um = kopie_anlegen(basis, aus, code, ziel); D["kopie_s"] = round(time.time() - t, 1)
        stl_neu = os.path.join(R, stl_rel); print(f"SCHNELLSPUR KOPIE: {aus} ({D['kopie_s']} s, {n_um} Dateien umgeschrieben)", flush=True)
        for f in A["wiederherstellen"]:
            pp = eingang_pfade(f, S_, E0["stand"], aus)
            if not pp or not os.path.isfile(pp[0]): fehler.append(f"Eingangsstand von {f} fehlt ({pp[0] if pp else 'Pfad nicht abbildbar'}) - In-Place-Kette nicht nachstellbar"); continue
            shutil.copy2(pp[0], pp[1])
        env = dict(os.environ, RCPARK_TEILBAU="1", **{k: str(v) for k, v in (E0.get("schalter") or {}).items() if k in SCHALTER})
        B = {b["stufe"]: b for b in befehle}; D["stufen"] = {}
        bau_cmd = next((b["argv"] for b in reversed(befehle) if ist_bau(b["stufe"])), ["bash", "tools/bauen_abnehmen.sh", ziel])
        os.makedirs(os.path.join(aus, "logs"))
        for n in A["laufen"] + ["bauen"]:
            cmd = argv_umschreiben(B[n]["argv"] if n in B else bau_cmd, basis, aus); t = time.time()
            with open(os.path.join(aus, "logs", f"{n}.log"), "w") as L: rc = subprocess.run(cmd, cwd=R, env=env, stdout=L, stderr=subprocess.STDOUT).returncode
            D["stufen"][n] = dict(rc=rc, s=round(time.time() - t, 1)); print(f"SCHNELLSPUR LAUF {n}: rc {rc}, {D['stufen'][n]['s']} s", flush=True)
            # Absturz = rc 1/negativ oder Traceback; andere rc sind Urteile der Stufe (bauen_abnehmen rc 3 = Abnahme-Pruefung rot, in der Basis 85x so) -> nur Hinweis
            tb = "Traceback (most recent call last)" in open(os.path.join(aus, "logs", f"{n}.log"), errors="replace").read()
            if n == "bauen":
                if not os.path.exists(stl_neu) or os.path.getmtime(stl_neu) < t: fehler.append(f"Bau rc {rc}: STL nicht neu geschrieben (logs/bauen.log)")
                elif rc: E.setdefault("hinweise", []).append(f"Bau rc {rc} (Abnahme-Pruefung im Bau rot, logs/bauen.log) - STL neu, Vergleich laeuft")
            elif rc == 1 or rc < 0 or tb: fehler.append(f"Stufe {n} abgestuerzt rc {rc} (logs/{n}.log)")
        if not fehler and not os.path.exists(stl_neu): fehler.append("kein STL nach dem Bau")
    gleich = not fehler and _sha(stl_neu) == sha0[0]
    if not fehler and not gleich:
        t = time.time()
        if zone == "auto": k, npkt = kasten_auto(stl_alt, stl_neu, oj0.get("stl_massstab", 87)); E["aenderung_punkte"] = npkt
        else:
            k = zone_kasten(zone, json.load(open(os.path.join(aus, "daten", "fassade", "fassaden.json"))) if os.path.exists(os.path.join(aus, "daten", "fassade", "fassaden.json")) else {},
                            json.load(open(os.path.join(aus, "repo", "modelle", ziel, "bestand", "bestand.json"))) if os.path.exists(os.path.join(aus, "repo", "modelle", ziel, "bestand", "bestand.json")) else {})
            if k is None: fehler.append(f"Zone {zone} unbekannt (weder Wand fNN in fassaden.json noch bestand.json-Zone mit geo)")
        D["kasten_s"] = round(time.time() - t, 1)
        if k is not None and not fehler:
            E["kasten"] = [[round(float(x), 3) for x in k[0]], [round(float(x), 3) for x in k[1]]]
            cmd = [PY_SEG, "-W", "ignore", "-I", os.path.join(T, "aenderung_foto_tor.py"), os.path.join(R, "modelle", ziel, "objekt.json"), "--alt", stl_alt,
                   "--neu", stl_neu, "--aus", os.path.join(aus, "vergleich"), "--kasten=" + ",".join(f"{x:.3f}" for x in list(k[0]) + list(k[1])), "--kameras", str(kameras)]
            t = time.time()
            with open(os.path.join(aus, "logs", "vergleich.log"), "w") as L: rc = subprocess.run(cmd, cwd=R, env=env, stdout=L, stderr=subprocess.STDOUT).returncode
            D["vergleich_s"] = round(time.time() - t, 1)
            try: V = json.load(open(os.path.join(aus, "vergleich", "aenderung_foto_tor.json")))
            except (OSError, ValueError): V = {}
            V["rc"] = rc; E["vergleich"] = {k_: V.get(k_) for k_ in ("kameras", "fotos_verglichen", "fotos_mit_aenderung", "laufzeit_s", "rc")}
            E["regionen"] = [dict(urteil=r["urteil"], z=r["mitte"][2], n_schlechter=r["n_schlechter"], n_besser=r["n_besser"], laenge_m=r["laenge_m"], bild=r.get("bild"))
                             for r in (V.get("regionen") or [])[:20]]
        elif zone == "auto" and k is None and not fehler: gleich = True                    # STL-Bytes anders, Geometrie gleich (Reihenfolge/Rundung)
    if sha0 != (_sha(stl_alt), _sha(os.path.join(basis, "repo", "modelle", ziel, "objekt.json"))): fehler.append(f"BASIS VERAENDERT: STL/objekt.json der Basis {basis} haben sich geaendert")
    if aussen_stempel(basis) != st0: fehler.append(f"BASIS VERAENDERT: {basis}/aussen wurde beschrieben (ANNAHME 'nur gelesen' falsch) - Schnellspur muss aussen kopieren")
    u, g = urteil(V, gleiches_stl=gleich, fehler=fehler)
    D["gesamt_s"] = round(time.time() - t0, 1); E.update(urteil=u, grund=g, fehler=fehler, dauer=D, stl_alt=stl_alt, stl_neu=stl_neu,
                                                       stl_sha=dict(alt=sha0[0], neu=_sha(stl_neu) if stl_neu else None))
    json.dump(E, open(os.path.join(aus, "schnellspur.json"), "w"), indent=1, ensure_ascii=False)
    for r in E.get("regionen") or []: print(f"SCHNELLSPUR REGION {r['urteil'].upper()}: z {r['z']} m, {r['n_schlechter']} Fotos schlechter / {r['n_besser']} besser, "
                                             f"{r['laenge_m']} m -> {r.get('bild')}", flush=True)
    print(f"SCHNELLSPUR URTEIL: {u} - {g} | Dauer {round(D['gesamt_s'] / 60, 1)} min (" + ", ".join(f"{k_} {v}" for k_, v in D.items() if k_ not in ("stufen", "gesamt_s"))
          + f", Stufen+Bau {round(sum(x['s'] for x in (D.get('stufen') or {}).values()), 1)} s) -> {os.path.join(aus, 'schnellspur.json')}", flush=True)
    print("SCHNELLSPUR IST KEINE ABNAHME - nicht geprueft: " + " | ".join(NICHT_IMMER[:3]) + " ...", flush=True)
    if not behalten and u != "unvergleichbar":                                          # Platz: Kopie weg, Ergebnis/Bilder/Logs bleiben
        for n in ("daten", "code"): shutil.rmtree(os.path.join(aus, n), ignore_errors=True)
        mz = os.path.join(aus, "repo", "modelle", ziel)
        for n in os.listdir(mz) if os.path.isdir(mz) else []:
            if n not in ("audit", "objekt.json"): p = os.path.join(mz, n); shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) and not os.path.islink(p) else None
    return E, RC[u]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("modus", choices=("plan", "lauf")); ap.add_argument("ziel_arg", help="Zweig/Commit oder Stufenliste stufe1,stufe2 (Namen der Basis)")
    ap.add_argument("--zone", default="auto"); ap.add_argument("--ziel", default="schwabentor-1122"); ap.add_argument("--basis"); ap.add_argument("--seit")
    ap.add_argument("--aus"); ap.add_argument("--null", action="store_true", help="Nullkontrolle: Basis-Code ohne Fix (misst Bau-Rauschen)")
    ap.add_argument("--behalten", action="store_true", help="Kopie nicht loeschen"); ap.add_argument("--kameras", type=int, default=0)
    a = ap.parse_args(argv)
    try:
        _, rc = lauf(a.ziel_arg, a.zone, a.ziel, a.basis, a.seit, a.aus, a.null, a.behalten, a.modus == "plan", a.kameras)
    except BS.Verweigert as e:
        print(f"SCHNELLSPUR VERWEIGERT: {e}", flush=True); return 2
    return rc


if __name__ == "__main__":
    sys.exit(main())
