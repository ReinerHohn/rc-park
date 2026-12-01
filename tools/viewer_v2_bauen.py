"""viewer_v2_bauen.py - 3D-Seite 'Version 2' (three.js) je Objekt, Nachfolger von tools/modell_3d_html.py (28.11.2026, Schwabentor inkl. Bruecke).
Alle Ebenen im Rahmen von objekt.json (u, v, z ueber rahmen.gelaende = Modellsystem der Pruefwerkzeuge); nichts von Hand ausgerichtet.
Verwandt: tools/viewer_staende.py (nur Modellstaende mit fester Standliste, ruft dieses Werkzeug), tools/viewer_stl_wolke.py, tools/kh_dicht_viewer.py.
Vorlaeufer: tools/modell_3d_html.py.

Ebenen (jede schaltbar): Modell (STL 1:87 -> m, fuer die Anzeige per Quadrik-Vereinfachung ausgeduennt), dichte Wolke mit Fotofarben (Voxel-Ausduennung,
optional nur Punkte der gefilterten Anzeige-Wolke), Handykameras als Pyramiden (COLMAP-Modell + SFM-AUSRICHTUNG -> Modellrahmen; Steg-Kameras farbig),
Hauptnetz-Kameras, LIMAP-3D-Linien (lot/waagrecht/schraeg), Brueckenstreifen aus BRUECKE-LAGE.json (Quader, 'Lage, nicht gebaut'), DOM1-Laser, LoD2-Waende.
Dazu Kompass, Sichten Nord/Ost/Sued/West/Draufsicht, Messen (zwei Punkte -> m), Hell/Dunkel, Rahmenprobe und Herkunft (gemessen/ANNAHME) im Seitenteil.

Aufruf (venv-seg: trimesh + fast_simplification; pycolmap NICHT noetig, eigener COLMAP-Binaerleser):
  /media/oem/scan/venv-seg/bin/python -I tools/viewer_v2_bauen.py modelle/schwabentor-1122/objekt.json <aus.html> \
     --wolke <punkte_modell.npy> --farben <punkte_farben.npy> [--wolke_filter <anzeige.npy>] --sparse <sparse/0> --registrierung <registrierung.json> \
     --ausrichtung <SFM-AUSRICHTUNG.json> --linien <k2_linien.json> --bruecke <BRUECKE-LAGE.json> [--max_mb 14] [--dreiecke 150000] [--bilder <ordner>]
Modellstaende (28.11., Nutzer wusste nicht, welcher STL gezeigt wird): --stand "NAME|STL|HERKUNFT" mehrfach -> je Stand eine schaltbare Ebene (Umschalter
'Modellstand', Standard nur --stand_start sichtbar, 'Vergleich' legt mehrere uebereinander), Name im Bild, Herkunft + eigene Rahmenprobe (Linien, Wolke, Rahmen-Versatz) im Seitenteil.
Speicher: je Stand Probe + Vereinfachung in einem Kindprozess (sonst 2,7 GB Rest), Binaer-STL direkt gelesen; Bau mit zwei 3,5-Mio-Staenden < 2,6 GB.
Rahmenprobe (immer): Kamerahoehe ueber DGM1 (Median), Abstand der LIMAP-Linienpunkte (Zone turm/treppenturm) zur Modelloberflaeche (exakt, volles STL),
Abstand Wolke -> Modell (Stichprobe in der Modellbox). --bilder: Kontrollbilder (matplotlib, orthografisch) Nord + Draufsicht aus denselben Daten.
Exit 0 = geschrieben und Seite <= max_mb; 3 = groesser (Warnung).
Tempo (01.12.2026, 5 Staende > 15 min auf 1 Kern): je Stand und Dreiecksbudget Netz-Cache (--cache, Standard /media/oem/rcdaten/tmp/viewer_staende/cache;
Schluessel = STL-sha1 + Massstab + Budget + Kantenwinkel + Code-Stand; --ohne_cache = Vergleichslauf, Seite bitgleich, Test tools/test_viewer_cache.py),
Staende parallel in fork-Kindern (volle Kette aktiv -> nur E-Kerne 16-27 + nice 19, sonst alle Kerne; RCPARK_VIEWER_PARALLEL=N fest), Schweben des
Ausgangsnetzes nur einmal je Stand, Seitenbudget aus den Netzbytes je Stand geschaetzt (eine statt drei Verkleinerungsstufen).
"""
import sys, os, json, base64, argparse, struct, time
import numpy as np

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
TPL = os.path.join(T, "viewer_v2.tpl.html")
KAM_TIEFE_M = 0.8          # Anzeige: Pyramidentiefe der Kameras (m), keine Messgroesse
STEG_RAND_M = 1.0          # ANNAHME: Kamera 'auf dem Steg' = im Streifen +1 m und hoeher als Laufebene - 1,5 m; 'Blick auf Steg' = optische Achse trifft Streifen +1 m bis 60 m
BLICK_MAX_M = 60.0


def ram(was):
    """RAM-Protokoll (28.11.: Bau unter 3-GB-Grenze): anonymer Speicher des Prozesses in MB."""
    try: print(f"  RAM {was}: {int(open('/proc/self/status').read().split('RssAnon:')[1].split()[0]) // 1024} MB", flush=True)
    except Exception: pass


def vereinfachen(V, F, n, a0=None, mess=None):
    """29.11.2026 (Nutzer 16:25, Viewer 1129b: Laterne schwebt, Dach gekappt): Quadrik-Vereinfachung auf <= n Dreiecke OHNE neues Schweben. fast_simplification
    loescht duenne Traeger (Laternenpfosten 0,18 m) und kappt Spitzen -> Aufsatz schwebt nur in der Anzeige. Guard: schweben_pruefen.vergleichen(voll, vereinfacht);
    neues Schweben -> Dreieckszahl verdoppeln bis zum vollen Netz. Liefert (V, F, info).
    01.12.: a0 = schon bekanntes schweben(V, F) (Cache je Stand); das Schweben des Ausgangsnetzes wird nur noch EINMAL gerechnet (frueher je Verdopplung).
    mess (dict) sammelt Sekunden je Stufe ('fast_simplification', 'schweben_aus', 'schweben_ziel') und mess['a0']."""
    import fast_simplification, schweben_pruefen as SP_
    V = np.asarray(V, np.float32); F = np.asarray(F, np.int32); nf = int(n); info = ""; mess = {} if mess is None else mess
    plus = lambda k, t: mess.__setitem__(k, mess.get(k, 0.0) + time.time() - t)
    while nf < len(F):
        t = time.time(); Vs, Fs = fast_simplification.simplify(V, F, target_reduction=max(0.0, 1 - nf / len(F)))
        benutzt = np.unique(Fs); neu = np.full(len(Vs), -1, np.int64); neu[benutzt] = np.arange(len(benutzt)); Vs, Fs = Vs[benutzt], neu[Fs].astype(np.int32)
        plus("fast_simplification", t)
        if a0 is None: t = time.time(); a0 = SP_.schweben(V, F); plus("schweben_aus", t)
        mess["a0"] = a0; t = time.time(); sw = SP_.vergleichen(V, F, Vs, Fs, a=a0); plus("schweben_ziel", t)
        if not sw: return Vs, Fs, info + f"vereinfacht auf {len(Fs)} Dreiecke, kein neues Schweben"
        if os.environ.get("RCPARK_VIEWER_SCHWEBEN") == "warnen":   # 29.11. 20:50 Nutzer wartet 2 h auf Seite: Guard-Verdopplung + Groessen-Schrumpfung liefen im Kreis
            print(f"  WARNUNG Schweben nur in der Anzeige ({nf} Dreiecke): {sw[:2]}", flush=True)
            return Vs, Fs, info + f"vereinfacht auf {len(Fs)} Dreiecke, WARNUNG {len(sw)} Teil(e) schweben nur in der Anzeige"
        info += f"{nf} Dreiecke: {len(sw)} Teil(e) schweben (z {sw[0]['z0']}..{sw[0]['z1']}) -> mehr Dreiecke; "
        print(f"  SCHWEBEN in der Vereinfachung ({nf} Dreiecke): {sw[:2]} -> {2 * nf}", flush=True); nf *= 2
    return V, F, info + f"volles Netz {len(F)} Dreiecke (jede Vereinfachung liess Teile schweben)"


def b64(a): return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()
def cm16(X): return b64(np.round(np.asarray(X, float) * 100).clip(-32767, 32767).astype(np.int16))


def netz_z(V, F):
    """Anzeige-Netz gepackt (29.11., Nutzer am Handy: 'keine Konturen' - 165k Dreiecke reichten nicht fuer Fenster/Gesimse): Ecken in Reihenfolge des ersten
    Auftretens, cm-int16 als Differenz zur Vorgaenger-Ecke, Dreiecksindizes als int32-Differenz, beides zlib -> base64. ~2,8x kleiner als mv/mf
    (1129a voll: 17,9 -> 6,2 MB) - bei gleicher Seitengroesse also ~2,5x mehr Dreiecke. Entpacken in der Vorlage per pako (cdnjs) + laufende Summe;
    int16-Ueberlauf der Differenz ist gewollt (Rueckweg rechnet ebenfalls modulo 2^16)."""
    import zlib
    fl = np.asarray(F, np.int64).ravel(); _, erst = np.unique(fl, return_index=True); folge = fl[np.sort(erst)]
    neu = np.full(len(V), -1, np.int64); neu[folge] = np.arange(len(folge))
    q = np.round(np.asarray(V, float)[folge] * 100).clip(-32767, 32767).astype(np.int32)
    dq = np.diff(q, axis=0, prepend=np.zeros((1, 3), np.int32)).astype(np.int16)                   # bewusst modulo 2^16
    df = np.diff(neu[fl], prepend=0).astype(np.int32)
    z = lambda a: base64.b64encode(zlib.compress(np.ascontiguousarray(a).tobytes(), 9)).decode()
    return z(dq), z(df), len(folge)


# ------------------------------------------------------------------ Netz-Cache + parallele Staende (01.12.2026, Nutzer: "ich will es jetzt halt schnell haben")
# Anlass: 5 Staende (V3 2,7 Mio, 1129a, Laterne, 1201a, Teilbau) > 15 min auf 1 Kern; beim Ergaenzen EINES Stands wurde jeder Stand neu vereinfacht/gepackt.
# Jetzt: je Stand und Dreiecksbudget ein Cache-Eintrag (vereinfachtes Netz V/F, gepackt mvz/mfz/nv, Box, Schweben des Ausgangsnetzes) unter einem Schluessel aus
# STL-Inhalt (sha1 ganz) + Massstab + Budget + Kantenwinkel + Code-Stand (dieses Werkzeug, schweben_pruefen, Bibliotheksversionen, Umgebung MINMM/SCALE/Schweben-Modus).
# Unveraenderte Staende werden nur geladen; fehlende parallel in fork-Kindern (Kerne nach Regel: volle Kette aktiv -> nur E-Kerne 16-27 + nice 19).
CACHE_STD = "/media/oem/rcdaten/tmp/viewer_staende/cache"
CACHE_VERSION = 2          # hochzaehlen, wenn sich Inhalt/Berechnung der Cache-Eintraege in main() aendert (stand_bearbeiten, stufe_rechnen)
CACHE_TAGE = 30            # Eintraege, die so lange nicht benutzt wurden, werden beim Start entfernt (Platz auf rcdaten)
E_KERNE = set(range(16, 28))   # i7-14700HX: logische CPUs 16-27 = E-Kerne (tools/kette_grenze.py, Hook ekern_waechter)
LEITER_Q, LEITER_MIN = 0.85, 20000   # Stufen der Seitenverkleinerung: --dreiecke x 0,85^k, nicht unter 20000 (01.12.: Cache-Treffer beim Ergaenzen eines Stands)
BUDGET_RESERVE = 0.93     # Ziel = max_mb x 0.93: gepackte Netze werden beim Vergroebern je Dreieck etwas groesser (01.12. gemessen: Schaetzung 0,97 -> 14,6 statt 14 MB = eine Stufe mehr)
RAM_JE_KIND_MB = 1600      # gemessen 29.11.: Stand 3,5 Mio Dreiecke 1286 MB, 2,7 Mio 1035 MB Spitze im Kind (+ Reserve fuer den Schweben-Guard)


def stl_laden(p, sk):
    """-> (V float32, F int32) in m; Binaer-STL direkt gelesen (trimesh.load braucht 2 GB je 3,5-Mio-Netz, 28.11.), gleiche Ecken exakt verschmolzen."""
    n_ = (os.path.getsize(p) - 84) // 50
    if os.path.getsize(p) == 84 + 50 * n_ and n_ == np.fromfile(p, np.uint32, 1, offset=80)[0]:
        T_ = np.fromfile(p, np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), offset=84)["v"].reshape(-1, 3)
        uq, inv = np.unique(np.ascontiguousarray(T_).view(np.dtype((np.void, 12))).ravel(), return_inverse=True); del T_
        return (uq.view(np.float32).reshape(-1, 3) * np.float32(sk)), inv.reshape(-1, 3).astype(np.int32)
    import trimesh
    m_ = trimesh.load(p, process=False); m_.merge_vertices(); m_.apply_scale(sk); V_, F_ = np.asarray(m_.vertices, np.float32), np.asarray(m_.faces, np.int32); del m_; return V_, F_     # STL: je Dreieck eigene Ecken -> ohne Verschmelzen zerfaellt die Vereinfachung in Einzeldreiecke (28.11.)


def datei_hash(p):
    """sha1 ueber den GANZEN Inhalt (Cache-Schluessel; 134 MB V3 ~0,3 s). kurz_hash in viewer_staende reicht dafuer nicht (Mitte unbeachtet)."""
    import hashlib
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""): h.update(b)
    return h.hexdigest()


def code_stand():
    """Kennung des rechnenden Codes: Quelltext der Netz-Funktionen (stl_laden, vereinfachen, netz_z) + CACHE_VERSION + schweben_pruefen + Versionen der
    Bibliotheken + Umgebung, die das Ergebnis aendert. Nicht die ganze Datei: Aenderungen an Seite/Doku sollen den Cache nicht verwerfen.
    Was main() je Stand in den Cache legt (Felder, Stufenlogik), ist durch CACHE_VERSION abgedeckt - bei Aenderung dort hochzaehlen."""
    import hashlib, inspect, importlib.metadata as md
    h = hashlib.sha1(f"v{CACHE_VERSION};".encode())
    for fn in (stl_laden, vereinfachen, netz_z): h.update(inspect.getsource(fn).encode())
    h.update(open(os.path.join(T, "schweben_pruefen.py"), "rb").read())
    for b in ("numpy", "fast_simplification", "trimesh", "shapely"):
        try: h.update(f"{b}={md.version(b)};".encode())
        except Exception: h.update(f"{b}=?;".encode())
    for k in ("MINMM", "SCALE", "RCPARK_VIEWER_SCHWEBEN"): h.update(f"{k}={os.environ.get(k, '')};".encode())
    return h.hexdigest()[:16]


class NetzCache:
    """Ein Eintrag = <ordner>/<schluessel>.npz (Arrays) + Metadaten als JSON im Feld 'meta'. ordner None = aus (Lauf ohne Cache)."""
    def __init__(self, ordner):
        self.ordner = ordner; self.treffer = self.neu = 0
        if ordner:
            os.makedirs(ordner, exist_ok=True); grenze = time.time() - CACHE_TAGE * 86400
            for f in os.listdir(ordner):
                p = os.path.join(ordner, f)
                if (f.endswith(".npz") or f.endswith(".teil")) and os.path.getmtime(p) < grenze: os.remove(p)

    @staticmethod
    def schluessel(*teile):
        import hashlib
        return hashlib.sha1(json.dumps(teile, sort_keys=True).encode()).hexdigest()[:24]

    def holen(self, k):
        if not self.ordner: return None
        p = os.path.join(self.ordner, k + ".npz")
        if not os.path.exists(p): return None
        try:
            with np.load(p, allow_pickle=False) as z: d = {n: z[n] for n in z.files}
        except Exception as e: print(f"  Cache {k} unlesbar ({e}) -> neu rechnen", flush=True); return None
        os.utime(p); self.treffer += 1
        m = json.loads(str(d.pop("meta"))); m.update(d); return m

    def ablegen(self, k, arrays, meta):
        if not self.ordner: return
        p = os.path.join(self.ordner, k + ".npz"); tmp = p[:-4] + f".{os.getpid()}.teil"
        with open(tmp, "wb") as f: np.savez(f, meta=np.array(json.dumps(meta)), **arrays)
        os.replace(tmp, p); self.neu += 1


def kette_laeuft():
    """Laeuft eine volle Kette (rcpark-kette-*.service, ohne gpuwache)? Gleiche Pruefung wie Hook .claude/hooks/ekern_waechter.py."""
    import subprocess
    try: out = subprocess.run(["systemctl", "--user", "list-units", "rcpark-kette-*", "--no-legend", "--state=active"], capture_output=True, text=True, timeout=5).stdout
    except Exception: return False
    return any(z.split()[0].endswith(".service") and "gpuwache" not in z for z in out.splitlines() if z.strip())


def kerne_einstellen(kette=None):
    """Kerne nach Regel (01.12.): volle Kette aktiv -> nur E-Kerne 16-27 und nice 19 (P-Kerne fuer die Kette); sonst alle erlaubten Kerne.
    Wirkt auf diesen Prozess und damit auf alle fork-Kinder. -> (Kernmenge, Text)."""
    kette = kette_laeuft() if kette is None else kette; jetzt = os.sched_getaffinity(0)
    if kette:
        e = jetzt & E_KERNE
        if e: os.sched_setaffinity(0, e)
        try: os.nice(max(0, 19 - os.nice(0)))
        except OSError: pass
        return os.sched_getaffinity(0), f"volle Kette laeuft -> E-Kerne {min(e or jetzt)}-{max(e or jetzt)}, nice {os.nice(0)}"
    return jetzt, f"keine Kette -> alle {len(jetzt)} Kerne, nice {os.nice(0)}"


def kinder_zahl(n_auf, kerne, ram_mb=RAM_JE_KIND_MB):
    """Gleichzeitige Kinder: <= Aufgaben, <= Kerne, <= freier RAM / RAM_JE_KIND_MB; RCPARK_VIEWER_PARALLEL setzt fest (1 = seriell wie vor 01.12.)."""
    if os.environ.get("RCPARK_VIEWER_PARALLEL"): return max(1, min(n_auf, int(os.environ["RCPARK_VIEWER_PARALLEL"])))
    try: frei = int(open("/proc/meminfo").read().split("MemAvailable:")[1].split()[0]) // 1024
    except Exception: frei = 4000
    return max(1, min(n_auf, len(kerne), int(frei * 0.7 // ram_mb)))


def kinder_parallel(aufgaben, k):
    """aufgaben = [(fn, args), ...] -> Ergebnisse in derselben Reihenfolge. Je Aufgabe ein fork-Kind (Speicher geht beim Ende zurueck, 28.11.), hoechstens k zugleich."""
    import multiprocessing as mp, queue
    ctx = mp.get_context("fork"); offen = list(enumerate(aufgaben)); lauf = {}; erg = [None] * len(aufgaben); fertig = [False] * len(aufgaben)
    while offen or lauf:
        while offen and len(lauf) < k:
            i, (fn, args) = offen.pop(0); q = ctx.Queue()
            pr = ctx.Process(target=lambda fn=fn, args=args, q=q: q.put(fn(*args))); pr.start(); lauf[i] = (pr, q)
        for i, (pr, q) in list(lauf.items()):
            try: erg[i] = q.get(timeout=0.2); fertig[i] = True
            except queue.Empty:
                if not pr.is_alive():
                    try: erg[i] = q.get(timeout=1); fertig[i] = True
                    except queue.Empty:
                        for p_, _ in lauf.values(): p_.terminate()
                        raise RuntimeError(f"Kindprozess ohne Ergebnis beendet (Exit {pr.exitcode}, Speicher?)")
                else: continue
            pr.join(); del lauf[i]
            if pr.exitcode:
                for p_, _ in lauf.values(): p_.terminate()
                raise RuntimeError(f"Kindprozess Exit {pr.exitcode}")
    return erg


# ------------------------------------------------------------------ COLMAP binaer (cameras.bin / images.bin), ohne pycolmap
CAM_NPAR = {0: 3, 1: 4, 2: 4, 3: 5, 4: 8, 5: 8, 6: 12, 7: 5, 8: 4, 9: 5, 10: 12}


from viewer_staende import abnahme_klasse      # 29.11.: eine Stelle (viewer_staende laeuft mit nacktem python3)


def colmap_kameras(sp):
    K = {}
    with open(os.path.join(sp, "cameras.bin"), "rb") as f:
        for _ in range(struct.unpack("<Q", f.read(8))[0]):
            cid, mod = struct.unpack("<ii", f.read(8)); w, h = struct.unpack("<QQ", f.read(16)); p = struct.unpack(f"<{CAM_NPAR[mod]}d", f.read(8 * CAM_NPAR[mod]))
            fx = p[0]; fy = p[1] if mod in (1, 4, 5, 6, 10) else p[0]; K[cid] = (w, h, fx, fy)
    return K


def colmap_bilder(sp):
    """-> Liste (name, R_cw 3x3, t_cw, camera_id); Bildpunkte werden uebersprungen (seek)."""
    out = []
    with open(os.path.join(sp, "images.bin"), "rb") as f:
        for _ in range(struct.unpack("<Q", f.read(8))[0]):
            iid = struct.unpack("<i", f.read(4))[0]; q = np.array(struct.unpack("<4d", f.read(32))); t = np.array(struct.unpack("<3d", f.read(24))); cid = struct.unpack("<i", f.read(4))[0]
            nm = b""
            while (c := f.read(1)) != b"\x00": nm += c
            n2 = struct.unpack("<Q", f.read(8))[0]; f.seek(24 * n2, 1)
            w, x, y, z = q / np.linalg.norm(q)
            R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                          [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
            out.append((nm.decode(), R, t, cid))
    return out


def ausrichtung(pfad):
    """SFM-AUSRICHTUNG: X_sfm = s R X_modell + t -> (Punkte sfm->modell, Richtungen sfm->modell)."""
    from scipy.spatial.transform import Rotation as Ro
    A = json.load(open(pfad))["transformation"]; s = float(A["s"]); R = Ro.from_rotvec(A["rvec"]).as_matrix(); t = np.asarray(A["t"], float)
    return (lambda X: ((np.asarray(X, float) - t) @ R) / s), (lambda D: np.asarray(D, float) @ R)


def pyramiden(bilder, K, P2M, D2M):
    """je Kamera 5 Punkte im Modellrahmen: Zentrum + 4 Bildecken in KAM_TIEFE_M; dazu Zentren und optische Achsen."""
    Z, A, out = [], [], []
    for nm, R, t, cid in bilder:
        w, h, fx, fy = K[cid]; C = P2M(-R.T @ t); ax = D2M(R); xa, ya, za = ax[0], ax[1], ax[2]       # Zeilen von R_cw = Kameraachsen in Weltkoordinaten (28.11.: R.T war falsch, Test)
        ec = [C + KAM_TIEFE_M * (za + sx * w / (2 * fx) * xa + sy * h / (2 * fy) * ya) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        out.append(np.vstack([C] + ec)); Z.append(C); A.append(za)
    return np.array(out).reshape(-1, 3), np.array(Z), np.array(A)


def steg_geometrie(B):
    s = B["steg"]; m = np.array(s["mitte_modell_xy"], float); a = np.array(s["achse_modell_xy"], float); a /= np.linalg.norm(a); q = np.array([-a[1], a[0]])
    L, W = float(s["laenge_dach_m"]), float(s["breite_dach_m"]); z0, z1 = float(s["deck_unterkante_z_m"]), float(s["dach_first_z_m"]); zl = float(s["laufebene_z_m"])
    ecken2 = [m + sa * L / 2 * a + sq * W / 2 * q for sa, sq in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    ecken = [np.r_[e, z0] for e in ecken2] + [np.r_[e, z1] for e in ecken2]
    return dict(m=m, a=a, q=q, L=L, W=W, z0=z0, z1=z1, zl=zl, ecken=np.array(ecken), lauf=np.array([np.r_[e, zl] for e in ecken2]))


def steg_klassen(Z, A, g):
    """0 = Handykamera, 1 = steht auf dem Steg, 2 = blickt auf den Steg (optische Achse durch den Streifen)."""
    rel = Z[:, :2] - g["m"]; la, lq = rel @ g["a"], rel @ g["q"]; L2, W2 = g["L"] / 2 + STEG_RAND_M, g["W"] / 2 + STEG_RAND_M
    auf = (np.abs(la) <= L2) & (np.abs(lq) <= W2) & (Z[:, 2] > g["zl"] - 1.5)
    lo = np.array([-L2, -W2, g["z0"] - STEG_RAND_M]); hi = np.array([L2, W2, g["z1"] + STEG_RAND_M])
    O = np.c_[la, lq, Z[:, 2]]; Dd = np.c_[A[:, :2] @ g["a"], A[:, :2] @ g["q"], A[:, 2]]
    with np.errstate(divide="ignore", invalid="ignore"):
        t1, t2 = (lo - O) / Dd, (hi - O) / Dd
    tn = np.nanmax(np.minimum(t1, t2), 1); tf = np.nanmin(np.maximum(t1, t2), 1); blick = (tf >= np.maximum(tn, 0)) & (tn <= BLICK_MAX_M) & (tf > 0)
    return np.where(auf, 1, np.where(blick, 2, 0)).astype(np.uint8)


def seiten(r):
    nm = lambda v: ["Nord", "Ost", "Sued", "West"][int(((np.degrees(np.arctan2(v[0], v[1])) + 45) % 360) // 90)]       # wie dach_bauen.seiten_aus_rahmen
    xh, yh = np.array(r["xhat_utm"], float), np.array(r["yhat_utm"], float); return {"+x": nm(xh), "-x": nm(-xh), "+y": nm(yh), "-y": nm(-yh)}


def wolke_waehlen(X, ok, voxel, n, rng):
    """Voxel-Ausduennung (ein Punkt je voxel), dann gleichmaessig zufaellig auf n."""
    i = np.flatnonzero(ok); key = np.empty(len(i), np.int64)
    for k in range(0, len(i), 2000000):                                          # 28.11.: in Bloecken (27 Mio Punkte als float64 + Schluessel sprengten 3 GB)
        q = np.floor(np.asarray(X[i[k:k + 2000000]], float) / voxel).astype(np.int64); key[k:k + len(q)] = (q[:, 0] + 20000) * 40000 * 40000 + (q[:, 1] + 20000) * 40000 + (q[:, 2] + 20000)
    _, erst = np.unique(key, return_index=True); i = i[erst]
    if len(i) > n: i = np.sort(rng.choice(i, n, replace=False))
    return i


def kontrollbilder(ordner, V, F, W, WC, KP, KT, LP, LT, BR, nord, ost, name, nordseite=None, tag=""):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; from matplotlib.collections import PolyCollection, LineCollection
    os.makedirs(ordner, exist_ok=True); nord = np.r_[nord, 0]; ost = np.r_[ost, 0]; up = np.array([0, 0, 1.0])
    ns = np.r_[nordseite, 0.0] if nordseite is not None else nord; west = np.cross(-ns, up)        # Nordansicht senkrecht auf die Nordseite der Rahmen-Konvention (wie im Viewer)
    kfarbe = np.array([[0.18, 0.37, 0.56], [0.82, 0.40, 0.11], [0.54, 0.25, 0.63]]); lfarbe = np.array([[0.17, 0.42, 0.69], [0.18, 0.56, 0.36], [0.72, 0.47, 0.12]])
    out = []
    for sicht, ex, ey, tief in (("nord", west, up, -ns), ("oben", ost, nord, -up)):
        fig, axs = plt.subplots(1, 2, figsize=(16, 9), dpi=110); fig.suptitle(f"{name} - Kontrolle {'Nordansicht (Blick von Norden)' if sicht == 'nord' else 'Draufsicht (Nord oben)'} - links Modell+Linien+Kameras, rechts Wolke+Kameras; Brueckenquader blau")
        pr = lambda P: np.c_[P @ ex, P @ ey]
        T_ = V[F]; nrm = np.cross(T_[:, 1] - T_[:, 0], T_[:, 2] - T_[:, 0]); nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
        hell = 0.35 + 0.6 * np.abs(nrm @ (-tief * 0.7 + up * 0.5 + ost * 0.3) / np.linalg.norm(-tief * 0.7 + up * 0.5 + ost * 0.3))
        o = np.argsort(-(T_.mean(1) @ tief)); P2 = pr(T_.reshape(-1, 3)).reshape(-1, 3, 2)
        ax = axs[0]; ax.add_collection(PolyCollection(P2[o], facecolors=np.c_[np.outer(hell[o], [0.79, 0.73, 0.63]), np.ones(len(o))], edgecolors="none"))
        ax.add_collection(LineCollection(pr(LP).reshape(-1, 2, 2), colors=lfarbe[LT], linewidths=0.8))
        for a_ in axs:
            K2 = pr(KP).reshape(-1, 5, 2); seg = [[k[0], k[e]] for k in K2 for e in range(1, 5)] + [[k[e], k[e % 4 + 1]] for k in K2 for e in range(1, 5)]
            a_.add_collection(LineCollection(seg, colors=np.r_[np.repeat(kfarbe[KT], 4, 0), np.repeat(kfarbe[KT], 4, 0)], linewidths=0.7))
            B2 = pr(BR); a_.add_collection(LineCollection([[B2[i], B2[j]] for i, j in ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7))], colors="#3d7ea6", linewidths=1.4))
        o2 = np.argsort(-(W @ tief)); W2 = pr(W)[o2]; axs[1].scatter(W2[:, 0], W2[:, 1], s=0.4, c=WC[o2] / 255.0, linewidths=0)
        alle = np.r_[pr(V), pr(BR)]; lo, hi = alle.min(0) - 3, alle.max(0) + 3; pad = 0.02 * (hi - lo)          # Rahmen = Modell + Bruecke; ferne Kameras werden abgeschnitten
        for a_ in axs:
            a_.set_xlim(lo[0] - pad[0], hi[0] + pad[0]); a_.set_ylim(lo[1] - pad[1], hi[1] + pad[1]); a_.set_aspect("equal"); a_.grid(alpha=0.25)
            a_.set_xlabel("Westen <- m -> Osten" if sicht == "oben" else "Ost-Ecke <- m -> West-Ecke (Blick senkrecht auf die Nordseite)"); a_.set_ylabel("Sueden <- m -> Norden" if sicht == "oben" else "Hoehe m")
        p = os.path.join(ordner, f"kontrolle_{sicht}{tag}.jpg"); fig.tight_layout(); fig.savefig(p, dpi=110); plt.close(fig); out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("aus")
    ap.add_argument("--stl", default=""); ap.add_argument("--stand", action="append", default=[], help="Modellstand 'NAME|STL|HERKUNFT' (mehrfach, erster = Bezug)")
    ap.add_argument("--stand_start", type=int, default=0, help="beim Oeffnen sichtbarer Stand"); ap.add_argument("--stand_hinweis", default="", help="Satz unter den Modellstaenden (z. B. laufender Kettenlauf)"); ap.add_argument("--wolke", default=""); ap.add_argument("--farben", default=""); ap.add_argument("--wolke_filter", default="", help="nur Punkte, die auch in dieser npy liegen (z. B. Anzeige-Wolke ohne Draehte)")
    ap.add_argument("--sparse", default=""); ap.add_argument("--registrierung", default=""); ap.add_argument("--ausrichtung", default=""); ap.add_argument("--linien", default=""); ap.add_argument("--bruecke", default="")
    ap.add_argument("--max_mb", type=float, default=14.0); ap.add_argument("--dreiecke", type=int, default=150000); ap.add_argument("--n", type=int, default=900000); ap.add_argument("--voxel", type=float, default=0.04)
    ap.add_argument("--radius", type=float, default=70.0); ap.add_argument("--bilder", default=""); ap.add_argument("--ohne_dom1", action="store_true")
    ap.add_argument("--stand_abnahme", default="[]", help="JSON-Liste: Abnahme-Etikett je Stand (z. B. 'bester Kettenstand', 'nicht abgenommen: ...')")
    ap.add_argument("--kanten_winkel", type=int, default=40, help="Feature-Kanten ab diesem Knickwinkel (Grad), in der Seite per Regler aenderbar")
    ap.add_argument("--cache", default=os.environ.get("RCPARK_VIEWER_CACHE", CACHE_STD), help="Ordner des Netz-Caches je Stand (01.12.)")
    ap.add_argument("--ohne_cache", action="store_true", help="nichts lesen/schreiben (Vergleichslauf; Seite muss bitgleich sein)")
    a = ap.parse_args(); t0 = time.time(); rng = np.random.default_rng(0); ABN = json.loads(a.stand_abnahme)
    zs = lambda: time.strftime("%H:%M:%S")
    kerne, ktxt = kerne_einstellen(); cache = NetzCache(None if a.ohne_cache else a.cache); CS = code_stand()
    print(f"{zs()} Kerne: {ktxt}; Cache {'aus' if a.ohne_cache else a.cache} (Code-Stand {CS})", flush=True)
    obj = json.load(open(a.objekt)); od = os.path.dirname(os.path.abspath(a.objekt)); r = obj["rahmen"]; root = os.path.dirname(os.path.dirname(od))
    m0, xh, yh, g0 = np.array(r["mitte_utm"], float), np.array(r["xhat_utm"], float), np.array(r["yhat_utm"], float), float(r["gelaende"])
    nord = np.array([xh[1], yh[1]]); ost = np.array([xh[0], yh[0]])                 # Einheitsvektor Nord/Ost in (u, v): N_utm=(0,1) . xhat, . yhat
    import trimesh, fast_simplification
    sk = float(obj.get("stl_massstab", 87)) / 1000.0 if obj.get("stl_einheit_mm", True) else 1.0

    # Modellstaende (28.11.: Nutzer wusste nicht, welcher Stand gezeigt wird) - je Stand NAME|STL|HERKUNFT; der erste gibt Rahmenmitte und Sichten vor
    stl = a.stl or os.path.join(root, obj["stl"])
    st_def = [s.split("|", 2) + [""] * (3 - len(s.split("|", 2))) for s in a.stand] or [[os.path.basename(stl), stl, "objekt.json 'stl'"]]
    t_ = time.time(); HS = [datei_hash(s[1]) for s in st_def]; print(f"{zs()} STL-Hashes ({len(HS)}): {time.time() - t_:.1f} s", flush=True)
    nkey = lambda i, nf: NetzCache.schluessel("netz", HS[i], sk, a.dreiecke, int(nf), a.kanten_winkel, CS)     # Cache-Schluessel je Stand und Budget
    e0 = cache.holen(nkey(0, a.dreiecke)); stl = st_def[0][1]
    if e0 is None: VF0 = stl_laden(stl, sk); ms_bounds = np.array([VF0[0].min(0), VF0[0].max(0)], float); n00 = len(VF0[1])
    else: VF0 = None; ms_bounds = np.array([e0["lo"], e0["hi"]], float); n00 = int(e0["n0"])               # Box des vollen STL aus dem Cache (gleiche float32-Werte)
    print(f"STL {os.path.basename(stl)}: {n00} Dreiecke, Box {ms_bounds.round(2).tolist()} m ({time.time() - t0:.0f} s)")
    probe, quellen = [], []
    D = dict(name=obj.get("name", os.path.basename(od)), seiten=seiten(r), nord=nord.round(5).tolist(), ost=ost.round(5).tolist())
    ACHSE = {"+x": [1, 0], "-x": [-1, 0], "+y": [0, 1], "-y": [0, -1]}                # Sichten Nord/Ost/... senkrecht auf die Seite, Seitenname aus der Konvention (seiten_aus_rahmen)
    D["sichten"] = {nm.lower(): ACHSE[k] for k, nm in D["seiten"].items()}
    bmin, bmax = ms_bounds; c = (bmin + bmax) / 2; D["mitte"] = c[:2].round(2).tolist(); D["ziel"] = c.round(2).tolist()
    LQ = {}                                                                     # Zone -> Linienpunkte, Abstand je Modellstand (unten)
    # Wolke
    W = WC = np.zeros((0, 3))
    if a.wolke:
        X = np.load(a.wolke, mmap_mode="r"); ok = np.hypot(X[:, 0] - c[0], X[:, 1] - c[1]) < a.radius; txt = f"{len(X) / 1e6:.1f} Mio Punkte ({os.path.basename(os.path.dirname(a.wolke))}/{os.path.basename(a.wolke)})"
        if a.wolke_filter:                                                       # 28.11.: Anzeige-Wolke (Draehte weg) hat keine Farbdatei, ist aber Teilmenge der vereinten Wolke
            def h(f_):
                Y = np.load(f_, mmap_mode="r"); o_ = np.empty(len(Y), np.uint64)
                for i in range(0, len(Y), 4000000):
                    b = np.ascontiguousarray(Y[i:i + 4000000], dtype=np.float64).view(np.uint64); o_[i:i + len(b)] = b[:, 0] * np.uint64(1000003) ^ b[:, 1] * np.uint64(998244353) ^ b[:, 2]
                return o_
            with np.errstate(over="ignore"):                                   # 28.11.: np.isin auf 2 x 27 Mio braucht > 1 GB -> sortieren + searchsorted in Bloecken (RAM-Grenze 3 GB)
                Hf = h(a.wolke_filter); Hf.sort(); Y_ = np.load(a.wolke, mmap_mode="r"); fm = np.zeros(len(Y_), bool)
                for i in range(0, len(Y_), 4000000):
                    b = np.ascontiguousarray(Y_[i:i + 4000000], dtype=np.float64).view(np.uint64); hb = b[:, 0] * np.uint64(1000003) ^ b[:, 1] * np.uint64(998244353) ^ b[:, 2]
                    j = np.searchsorted(Hf, hb).clip(0, len(Hf) - 1); fm[i:i + len(hb)] = Hf[j] == hb
                del Hf
            ok &= fm; txt += f", gefiltert wie {os.path.basename(a.wolke_filter)} ({int((~fm).sum())} Draht-/Fahnenpunkte weg)"
        D["wquelle"] = txt; Xok = ok
    ram("vor Kameras")
    # Kameras
    if a.sparse and a.ausrichtung:
        P2M, D2M = ausrichtung(a.ausrichtung); K = colmap_kameras(a.sparse); alle = colmap_bilder(a.sparse)
        reg = json.load(open(a.registrierung))["bilder"] if a.registrierung else {}
        hand = [b for b in alle if reg.get(os.path.basename(b[0]), {}).get("status") == "registriert"]; haupt = [b for b in alle if os.path.basename(b[0]) not in reg]
        KP, KZ, KA = pyramiden(hand, K, P2M, D2M); HP, HZ, _ = pyramiden(haupt, K, P2M, D2M)
        from dom1_kachel import dom1_bilinear
        EN = m0 + KZ[:, :1] * xh + KZ[:, 1:2] * yh; gz = dom1_bilinear(EN[:, 0], EN[:, 1], "dgm1") - g0; ub = KZ[:, 2] - gz
        probe.append(dict(was=f"Handykameras ({len(hand)}) über DGM1", wert=f"Median {np.nanmedian(ub):.2f} m, Mitte 50 % {np.nanpercentile(ub, 25):.2f} bis {np.nanpercentile(ub, 75):.2f} m".replace(".", ","),
                          urteil="passt zur Handhöhe ~1,6 m" if 1.2 < np.nanmedian(ub) < 2.1 else "<b>passt NICHT zur Handhöhe</b>"))
        probe.append(dict(was="Kamerahöhe z im Rahmen", wert=f"Median {np.median(KZ[:, 2]):.2f} m".replace(".", ",")))
        # Blickachse: trifft die Bildmitte die Wolke/das Modell? (Fehler R statt R.T drehte die Pyramiden, Test 28.11.) -> Winkel Achse zu Richtung Modellmitte
        zm = np.r_[(bmin[:2] + bmax[:2]) / 2, 12.0]; rz = zm - KZ; rz /= np.linalg.norm(rz, axis=1, keepdims=True); wink = np.degrees(np.arccos(np.clip((rz * KA).sum(1), -1, 1)))
        nei = np.degrees(np.arcsin(np.clip(KA[:, 2], -1, 1)))
        probe.append(dict(was="Blickachsen der Handykameras", wert=f"Neigung Median {np.median(nei):+.0f}°, Blick zum Turm (< 45°) {int((wink < 45).sum())} von {len(KA)}",
                          urteil="Kameras schauen zum Objekt" if (wink < 45).mean() > 0.4 else "<b>Blickachsen prüfen</b>"))
        print(f"Kameras: {len(hand)} Handy, {len(haupt)} Hauptnetz; ueber DGM1 Median {np.nanmedian(ub):.2f} m; z Median {np.median(KZ[:, 2]):.2f} m")
    ram("vor Bruecke")
    # Bruecke
    if a.bruecke:
        B = json.load(open(a.bruecke)); g = steg_geometrie(B); s = B["steg"]
        D["bruecke"] = dict(ecken=g["ecken"].round(3).tolist(), lauf=g["lauf"].round(3).tolist(), marke=np.r_[g["m"], g["z1"] + 0.6].round(2).tolist())
        quellen.append(dict(ebene="Brücke (Quader)", text=f"Lage aus {os.path.basename(a.bruecke)} ({B.get('stand', '')}): Mitte u {s['mitte_modell_xy'][0]:.2f} / v {s['mitte_modell_xy'][1]:.2f} m, Länge {s['laenge_dach_m']} m (DOM1-Dachstreifen), Breite {s['breite_dach_m']} m, Dachfirst {s['dach_first_z_m']} m (Wolke p95), Unterkante {s['deck_unterkante_z_m']} m. Unsicherheit Seite {s['unsicherheit']['seite_m']}. Gestrichelt: Laufebene {s['laufebene_z_m']} m. Nicht gebaut, nur Lage.".replace(".", ",").replace(",json", ".json"),
                            annahme="Laufebene = Kamerahöhe auf dem Steg minus 1,6 m; westliches Ende an Treppe/Anbau unscharf"))
        if a.sparse:
            KT = steg_klassen(KZ, KA, g); D["kam"] = dict(k=cm16(KP), n=len(hand), typ=b64(KT), namen=[os.path.basename(b[0]) for b in hand])
            probe.append(dict(was="Steg-Kameras", wert=f"{int((KT == 1).sum())} stehen auf dem Steg, {int((KT == 2).sum())} blicken darauf",
                              urteil=f"Höhe auf dem Steg Median {np.median(KZ[KT == 1, 2]):.2f} m (Laufebene {g['zl']} m + Augenhöhe)".replace(".", ",") if (KT == 1).any() else ""))
    if a.sparse and "kam" not in D: KT = np.zeros(len(hand), np.uint8); D["kam"] = dict(k=cm16(KP), n=len(hand), typ=b64(KT), namen=[os.path.basename(b[0]) for b in hand])
    if a.sparse:
        D["haupt"] = dict(k=cm16(HP), n=len(haupt))
        quellen.append(dict(ebene="Kameras", text=f"{len(hand)} Handyfotos per PnP ins Hauptnetz ({os.path.basename(os.path.dirname(os.path.dirname(a.sparse)))}), dazu {len(haupt)} Hauptnetz-Kameras; Rahmen über {os.path.basename(a.ausrichtung)} (X_sfm = s·R·X + t). Pyramidentiefe {KAM_TIEFE_M} m nur Anzeige.".replace("0.8", "0,8"),
                            annahme=f"‚auf dem Steg‘ = Zentrum im Streifen ±{STEG_RAND_M:.0f} m und höher als Laufebene −1,5 m; ‚Blick auf Steg‘ = Bildmitte trifft den Streifen innerhalb {BLICK_MAX_M:.0f} m"))
    ram("vor Linien")
    # Linien
    if a.linien:
        Lj = json.load(open(a.linien)); LP = np.array([np.r_[l["s"], l["e"]] for l in Lj]).reshape(-1, 3)
        LT = np.array([0 if l.get("lot") else 1 if l.get("waag") else 2 for l in Lj], np.uint8); D["lin"] = dict(p=cm16(LP), typ=b64(LT))
        zone = np.array([l.get("zone", "") for l in Lj]); t1 = time.time()
        for zn in ("turm", "treppenturm"):
            m_ = zone == zn
            if m_.any(): LQ[zn] = (int(m_.sum()), np.concatenate([np.linspace(l["s"], l["e"], 3) for l in np.array(Lj, object)[m_]]))
        quellen.append(dict(ebene="3D-Linien LIMAP", text=f"{len(Lj)} Linien aus {os.path.basename(a.linien)} in Modellmetern; Farbe nach Feld lot/waag (sonst schräg). Zonen: " + ", ".join(f"{z} {int((zone == z).sum())}" for z in sorted(set(zone))) + ". ‚sonst‘ = Nachbarhäuser/Straße, nicht im Modell."))
    ram("vor Wolke")
    # Wolke -> Modell (Stichprobe in der Modellbox, je Stand unten)
    if a.wolke:
        idx = np.flatnonzero(Xok); sp = np.sort(rng.choice(idx, min(400000, len(idx)), replace=False)); S_alle = np.asarray(X[sp], float)

    def stand_probe(m_, nm):
        """Rahmenprobe je Modellstand: LIMAP-Linien (turm/treppenturm) und Wolke in der Modellbox -> Oberflaeche (exakt, volles STL)."""
        m_ = trimesh.Trimesh(m_[0], m_[1], process=False); pq_ = trimesh.proximity.ProximityQuery(m_); pr_ = []; lo_, hi_ = m_.bounds; t1 = time.time()
        abst = lambda Q: np.concatenate([pq_.on_surface(Q[k:k + 250])[1] for k in range(0, len(Q), 250)])     # 28.11.: in Bloecken, sonst > 3 GB (Kandidaten je Punkt)
        for zn, (nl, Q) in LQ.items():
            d_ = abst(Q)
            pr_.append(dict(was=f"LIMAP-Linien Zone {zn} ({nl}) → Modelloberfläche", wert=f"Median {np.median(d_) * 100:.1f} cm, 90 % unter {np.percentile(d_, 90) * 100:.1f} cm".replace(".", ","),
                            urteil="liegen auf dem Modell" if np.median(d_) < 0.10 else "<b>liegen NEBEN dem Modell</b>", wert_cm=round(float(np.median(d_) * 100), 1)))
            print(f"  [{nm}] Linien {zn}: {nl} Linien, {len(Q)} Punkte -> Modell Median {np.median(d_) * 100:.1f} cm, p90 {np.percentile(d_, 90) * 100:.1f} cm ({time.time() - t1:.0f} s)")
        if a.wolke:
            inb = np.all((S_alle > lo_ - 0.3) & (S_alle < hi_ + 0.3), 1); S = S_alle[inb][:4000]; dw = abst(S)
            pr_.append(dict(was="Wolke in der Modellbox → Modell", wert=f"Median {np.median(dw) * 100:.1f} cm (Stichprobe {len(S)})".replace(".", ","),
                            urteil="Modell und Wolke im selben Rahmen" if np.median(dw) < 0.15 else "<b>Versatz?</b>", wert_cm=round(float(np.median(dw) * 100), 1)))
            print(f"  [{nm}] Wolke -> Modell Median {np.median(dw) * 100:.1f} cm (n {len(S)})")
            # Rahmen-Versatz (28.11.: Bestand 25.11. lag 28 cm neben der heutigen Wolke): Turmkoerper ohne Dach/Boden, beste reine Verschiebung (4 Runden, innere 70 %)
            Q = S_alle[np.all((S_alle > lo_ + [0.5, 0.5, 3]) & (S_alle < hi_ - [0.5, 0.5, 8]), 1)][:3000]; t_ = np.zeros(3)
            if len(Q) > 200:
                for _ in range(4):
                    C = np.concatenate([pq_.on_surface(Q[k:k + 250] + t_)[0] for k in range(0, len(Q), 250)]); R = C - (Q + t_); d = np.linalg.norm(R, axis=1)
                    t_ = t_ + np.median(R[d < np.percentile(d, 70)], 0)
                tn = float(np.linalg.norm(t_)) * 100
                pr_.append(dict(was="Rahmen-Versatz Modell gegen Wolke (Turmkörper, beste Verschiebung)", wert=f"u {t_[0] * 100:+.0f} · v {t_[1] * 100:+.0f} · z {t_[2] * 100:+.0f} cm, danach Median {np.median(d) * 100:.1f} cm".replace(".", ","),
                                urteil="gleicher Rahmen" if tn < 10 else f"<b>Modell liegt {tn:.0f} cm versetzt zur heutigen Wolke (anderer Rahmen/Ausrichtung beim Bau)</b>", wert_cm=round(tn, 1)))
                print(f"  [{nm}] Versatz Modell-Wolke (u,v,z) {(t_ * 100).round(1).tolist()} cm, danach Median {np.median(d) * 100:.1f} cm")
        return pr_
    ram("vor DOM1")
    # DOM1 + LoD2
    if not a.ohne_dom1:
        from dom1_kachel import dom1_hoehe
        u0, v0 = bmin[:2] - 10; u1, v1 = bmax[:2] + 10
        if "bruecke" in D: E_ = np.array(D["bruecke"]["ecken"]); u0, v0 = np.minimum([u0, v0], E_[:, :2].min(0) - 5); u1, v1 = np.maximum([u1, v1], E_[:, :2].max(0) + 5)
        uu, vv = np.meshgrid(np.arange(u0, u1, 1.0), np.arange(v0, v1, 1.0)); U = np.c_[uu.ravel(), vv.ravel()]
        EN = np.unique(np.floor(m0 + U[:, :1] * xh + U[:, 1:] * yh) + 0.5, axis=0); z = dom1_hoehe(EN[:, 0], EN[:, 1]) - g0; okd = np.isfinite(z)
        D["d"] = cm16(np.c_[(EN - m0) @ xh, (EN - m0) @ yh, z][okd]); D["dn"] = int(okd.sum())
        quellen.append(dict(ebene="DOM1-Laser", text="amtliche 1-m-Pixel (LGL), Höhe über rahmen.gelaende; nur Gegenprobe."))
    try:
        from lod2_gebaeude import grundflaechen
        _, _, wa = grundflaechen(obj, obj["lod2"]["gml"]); lin = []
        for Wl in wa:
            Q = np.c_[(Wl[:, :2] - m0) @ xh, (Wl[:, :2] - m0) @ yh, Wl[:, 2] - g0]
            for i in range(len(Q)): lin.append(np.r_[Q[i], Q[(i + 1) % len(Q)]])
        if lin: D["l2"] = cm16(np.array(lin).reshape(-1, 3)); quellen.append(dict(ebene="LoD2-Wände", text=f"{obj['lod2'].get('id', '')}, nur Abgleich."))
    except Exception as e: print("LoD2 ausgelassen:", e)
    quellen.insert(0, dict(ebene="Modell", text=f"je Modellstand ein STL ×{obj.get('stl_massstab', 87)}/1000 → m im Rahmen (zentrierung {obj.get('zentrierung')}); Anzeige vereinfacht (Quadrik, Budget je Stand so gross, wie die Seite erlaubt; gepackt), Kanten = Knick über dem eingestellten Winkel; die STL bleiben unverändert. Herkunft, Datum und Rahmenprobe je Stand im Block ‚Modellstand‘."))
    # Sichtfeld 'Alles' (Modell + Bruecke + Kameras)
    pts = [ms_bounds]; pts += [np.array(D["bruecke"]["ecken"])] if "bruecke" in D else []; pts += [np.percentile(KZ, [5, 95], 0)] if a.sparse else []
    P_ = np.vstack(pts); lo, hi = P_[:, :2].min(0), P_[:, :2].max(0); D["alles"] = [float(hi[0] - lo[0]), float(hi[1] - lo[1]), float((lo[0] + hi[0]) / 2), float((lo[1] + hi[1]) / 2)]
    D["probe"] = probe; tpl = open(TPL).read()
    ram("vor Modellstaenden"); D["stand_start"] = a.stand_start; D["stand_hinweis"] = a.stand_hinweis; D["kanten_an"] = True; D["kanten_winkel"] = a.kanten_winkel
    # Modellstaende nacheinander laden (RAM: immer nur ein volles Netz), proben, Vollnetz als float32/int32 fuer die Vereinfachung behalten
    ST = []; import gc
    probe_noetig = bool(LQ) or bool(a.wolke)                                     # ohne Linien/Wolke ist die Probe leer -> vollen STL bei Cache-Treffer gar nicht laden
    zeit_txt = lambda m: ", ".join(f"{k} {v:.1f} s" for k, v in m.items() if k != "a0")

    def stand_bearbeiten(i, nm, pfad, herk, VF):
        """Stufe 1 je Stand (im Kind): Laden, Probe, Vereinfachen auf --dreiecke (Schweben-Guard), Packen (netz_z) - Netz aus dem Cache, wenn Schluessel gleich."""
        t_ = time.time(); mess = {}; k1 = nkey(i, a.dreiecke); e = cache.holen(k1); voll = None
        if e is None or probe_noetig:
            if VF is None: t1 = time.time(); VF = stl_laden(pfad, sk); mess["laden"] = time.time() - t1
            voll = VF
        if e is None:
            V_, F_ = voll; lo_, hi_ = V_.min(0), V_.max(0)
            Vs, Fs, info_ = vereinfachen(V_, F_, a.dreiecke, mess=mess); ram(f"Stand {i} vereinfacht")
            t1 = time.time(); mvz, mfz, nv = netz_z(Vs, Fs); mess["netz_z"] = time.time() - t1
            e = dict(V=Vs, F=Fs, lo=lo_, hi=hi_, mvz=mvz, mfz=mfz, nv=nv, n0=len(F_), info=info_)
            cache.ablegen(k1, dict(V=Vs, F=Fs, lo=lo_, hi=hi_), dict(mvz=mvz, mfz=mfz, nv=nv, n0=len(F_), info=info_)); aus_cache = False
        else: aus_cache = True
        lo_, hi_ = np.asarray(e["lo"]).astype(float), np.asarray(e["hi"]).astype(float); n0 = int(e["n0"]); info_ = str(e["info"])
        if i: print(f"STL {os.path.basename(pfad)}: {n0} Dreiecke, Box {np.array([lo_, hi_]).round(2).tolist()} m", flush=True)
        t1 = time.time(); pr_ = stand_probe(voll, nm) if probe_noetig else []
        if probe_noetig: mess["probe"] = time.time() - t1
        r_ = dict(name=nm, pfad=pfad, herkunft=herk, n0=n0, hoehe=float(hi_[2]), box=np.array([lo_, hi_]).round(2).tolist(),
                  boxdiff=float(max(np.abs(lo_ - ms_bounds[0]).max(), np.abs(hi_ - ms_bounds[1]).max())), probe=pr_)
        r_.update(V=np.asarray(e["V"]), F=np.asarray(e["F"]), vereinfachung=info_, mvz=str(e["mvz"]), mfz=str(e["mfz"]), nv=int(e["nv"]), cache=aus_cache)
        if len(st_def) > 1:            # mehrere Staende -> Seite braucht fast immer Stufe 2: Schweben des Stufe-1-Netzes gleich hier (parallel, Cache), nicht als eigene Runde
            ksw = NetzCache.schluessel("sw", k1); esw = cache.holen(ksw)
            if esw is not None: r_["sw"] = json.loads(str(esw["sw"]))
            else:
                import schweben_pruefen as SP_
                t1 = time.time(); voll_gleich = "a0" in mess and len(r_["F"]) == n0         # Guard lieferte das volle Netz: dessen Schweben ist schon gerechnet
                r_["sw"] = mess["a0"] if voll_gleich else SP_.schweben(r_["V"], r_["F"]); mess["schweben_stufe1"] = time.time() - t1
                cache.ablegen(ksw, {}, dict(sw=json.dumps(r_["sw"])))
        print(f"  {zs()} Stand {nm}: {info_} | {'CACHE' if aus_cache else 'gerechnet'}: {zeit_txt(mess) or '-'}, gesamt {time.time() - t_:.1f} s", flush=True)
        return r_

    def stufe_rechnen(i, nf):
        """Stufe 2 (Seite zu gross): Stand i von seinem Stufe-1-Netz auf nf vereinfachen (Guard gegen Stufe 1) + packen; Cache je (Stand, nf)."""
        t_ = time.time(); k = nkey(i, nf); e = cache.holen(k)
        if e is not None: return dict(V=np.asarray(e["V"]), F=np.asarray(e["F"]), mvz=str(e["mvz"]), mfz=str(e["mfz"]), nv=int(e["nv"]), cache=True, sw=None)
        s_ = ST[i]; ksw = NetzCache.schluessel("sw", nkey(i, a.dreiecke)); a0 = s_.get("sw")
        if a0 is None: esw = cache.holen(ksw); a0 = json.loads(str(esw["sw"])) if esw is not None else None
        mess = {}; V, F, _ = vereinfachen(s_["V"], s_["F"], nf, a0=a0, mess=mess)        # 29.11.: auch die Nachverkleinerung ohne neues Schweben
        if a0 is None and "a0" in mess: cache.ablegen(ksw, {}, dict(sw=json.dumps(mess["a0"])))
        t1 = time.time(); mvz, mfz, nv = netz_z(V, F); mess["netz_z"] = time.time() - t1
        cache.ablegen(k, dict(V=V, F=F), dict(mvz=mvz, mfz=mfz, nv=nv))
        print(f"  {zs()} Stufe {nf} Stand {s_['name']}: gerechnet {zeit_txt(mess)}, gesamt {time.time() - t_:.1f} s", flush=True)
        return dict(V=V, F=F, mvz=mvz, mfz=mfz, nv=nv, cache=False, sw=a0 if a0 is not None else mess.get("a0"))

    t_ = time.time(); k_ = kinder_zahl(len(st_def), kerne)
    print(f"{zs()} Modellstaende: {len(st_def)} Staende, {k_} parallel ({ktxt})", flush=True)
    ST = kinder_parallel([(stand_bearbeiten, (i, nm, pfad, herk, VF0 if i == 0 else None)) for i, (nm, pfad, herk) in enumerate(st_def)], k_)
    VF0 = None; gc.collect(); ram("nach Staenden")
    print(f"{zs()} Stufe 1 fertig: {time.time() - t_:.1f} s, aus Cache {sum(s_['cache'] for s_ in ST)} von {len(ST)}", flush=True)
    netz = {}

    def vereinfacht(i, nf):
        """Anzeige-Netz (V, F, mvz, mfz, nv): Stufe 1 (--dreiecke); nur wenn die Seite zu gross ist, Stufe 2 von dort aus (vorher parallel in stufen_vorbereiten)."""
        if (i, nf) not in netz:
            s_ = ST[i]
            if nf >= len(s_["F"]): netz[(i, nf)] = (s_["V"], s_["F"], s_["mvz"], s_["mfz"], s_["nv"])
            else: stufen_vorbereiten([(i, nf)])
        return netz[(i, nf)]

    def stufen_vorbereiten(paare):
        """Stufe 2 fuer alle (Stand, Budget)-Paare in EINER parallelen Runde (Cache-Treffer sofort, Stufe-1-Budgets entfallen)."""
        auf = [(i, nf) for i, nf in dict.fromkeys(paare) if (i, nf) not in netz and nf < len(ST[i]["F"])]
        if not auf: return
        t_ = time.time()
        E = kinder_parallel([(stufe_rechnen, x) for x in auf], kinder_zahl(len(auf), kerne, RAM_JE_KIND_MB // 2))
        for (i, nf), e in zip(auf, E):
            netz[(i, nf)] = (e["V"], e["F"], e["mvz"], e["mfz"], e["nv"])
            if e.get("sw") is not None and ST[i].get("sw") is None: ST[i]["sw"] = e["sw"]   # Schweben des Stufe-1-Netzes fuer weitere Stufen merken
        print(f"{zs()} Stufe 2: {len(auf)} Netze {[(ST[i]['name'][:12], nf) for i, nf in auf]} in {time.time() - t_:.1f} s, aus Cache {sum(e['cache'] for e in E)}", flush=True)

    leiter_boden = lambda: min(LEITER_MIN, max(1, a.dreiecke // 50))

    def leiter(k):
        """Budget der Leiterstufe k je Stand: 0 = --dreiecke (Stufe 1), sonst --dreiecke x LEITER_Q^k, nicht unter dem Boden. Feste Stufen (01.12.):
        ein neuer Stand trifft so die schon gecachten Stufen der alten Staende (frei geschaetzte Budgets waren je Standzahl andere Zahlen -> alles neu)."""
        return a.dreiecke if k == 0 else max(leiter_boden(), int(a.dreiecke * LEITER_Q ** k))

    def netz_k(i, k): return vereinfacht(i, leiter(k))
    nbytes = lambda i, k: len(netz_k(i, k)[2]) + len(netz_k(i, k)[3])
    kann_tiefer = lambda i, k: leiter(k + 1) < leiter(k) and leiter(k + 1) < len(ST[i]["F"])

    def seite(r, n):
        print(f"Seite bauen: Wolke {n}, Dreiecke je Stand <= {[leiter(k) for k in r]}"); staende = []
        stufen_vorbereiten([(i, leiter(k)) for i, k in enumerate(r)])
        for i, s_ in enumerate(ST):
            V, F, mvz, mfz, nv = netz_k(i, r[i])
            ab = ABN[i] if i < len(ABN) else ""
            staende.append(dict(name=s_["name"], herkunft=s_["herkunft"], datei=os.path.basename(s_["pfad"]), pfad=s_["pfad"], n0=s_["n0"], n=len(F), nv=nv, hoehe=round(s_["hoehe"], 2),
                                abnahme=ab, abnahme_klasse=abnahme_klasse(ab),
                                probe=[{k: v for k, v in p.items() if k != "wert_cm"} for p in s_["probe"]], mvz=mvz, mfz=mfz))
        D_ = dict(D, staende=staende, quellen=list(quellen))
        if a.wolke:
            iw = wolke_waehlen(X, Xok, a.voxel, n, rng); Wp = np.asarray(X[iw], float); Cw = np.load(a.farben, mmap_mode="r")[iw] if a.farben else np.full((len(iw), 3), 150)
            Cw = np.asarray(Cw if Cw.max() > 1 else Cw * 255, np.uint8); D_.update(w=cm16(Wp), wc=b64(Cw), wn=len(iw))
            D_["quellen"].insert(1, dict(ebene="Dichte Wolke", text=f"{D['wquelle']}; Anzeige {len(iw)} Punkte (je {a.voxel * 100:.0f}-cm-Voxel einer, dann zufällig), Fotofarben.".replace(".", ",").replace(",npy", ".npy")))
        else: Wp, Cw = np.zeros((0, 3)), np.zeros((0, 3), np.uint8)
        html = tpl.replace("/*__DATA__*/null", json.dumps(D_, ensure_ascii=False)).replace("__NAME__", D["name"])
        return html, Wp, Cw

    def start_stufe(groesse, ziel):
        """Erster Sprung: gemeinsame Leiterstufe aus den Stufe-1-Netzbytes (Seite = Rest + Summe, je Stand ~linear in min(Budget, Dreiecke))."""
        B = [(nbytes(i, 0), len(netz_k(i, 0)[1])) for i in range(len(ST))]; rest = groesse - sum(b for b, _ in B)
        p = lambda x: rest + sum(b * min(x, t) / max(t, 1) for b, t in B)
        k = 0
        while p(leiter(k)) > ziel and leiter(k + 1) < leiter(k): k += 1
        return k

    # Seitengroesse (01.12.): je Stand eine eigene Leiterstufe r[i]. Ist die Seite zu gross, gehen die Staende mit den meisten Netzbytes eine Stufe tiefer
    # (je Runde bis zu so viele, wie Kinder parallel laufen; Cache-Treffer kosten nichts) - der Schweben-Guard kann eine Stufe vergroessern (Verdopplung),
    # darum wird je Stand gemessen statt fuer alle ein gemeinsames Budget zu schaetzen (vorher bis 5 Runden ueber alle Staende, > 15 min).
    r, n = [0] * len(ST), a.n; stufen = []
    for _ in range(60):
        html, Wp, Cw = seite(r, n); groesse = len(html.encode()); mb = groesse / 1e6
        stufen.append(f"Wolke {len(Wp)}, Stufen {r}: {mb:.1f} MB")
        if mb <= a.max_mb: break
        f_ = a.max_mb / mb * 0.97
        if len(Wp) > 150000: n = int(len(Wp) * f_); print(f"Seite {mb:.1f} MB > {a.max_mb} MB -> Wolke {n}"); continue
        ziel = a.max_mb * 1e6 * BUDGET_RESERVE
        if not any(r):
            k0 = start_stufe(groesse, ziel)
            if k0:
                r = [k0 if kann_tiefer(i, k0 - 1) else 0 for i in range(len(ST))]
                stufen_vorbereiten([(i, leiter(k)) for i in range(len(ST)) for k in (r[i], r[i] + 1) if r[i] and leiter(k) < len(ST[i]["F"])])   # Stufe + naechste (vorsorglich)
                print(f"Seite {mb:.1f} MB > {a.max_mb} MB -> gemeinsame Startstufe {k0} ({leiter(k0)} Dreiecke)"); continue
        kand = sorted([i for i in range(len(ST)) if kann_tiefer(i, r[i])], key=lambda i: (-nbytes(i, r[i]), i))
        if not kand: print(f"Seite {mb:.1f} MB > {a.max_mb} MB, kein Stand kann tiefer (Boden {leiter_boden()})"); break
        wahl = kand[:max(1, kinder_zahl(len(kand), kerne, RAM_JE_KIND_MB // 2))]
        stufen_vorbereiten([(i, leiter(r[i] + 1)) for i in wahl])
        zuviel = groesse - ziel
        for i in wahl:                                                          # groesste zuerst, nur so viele wie noetig
            if zuviel <= 0: break
            zuviel -= nbytes(i, r[i]) - nbytes(i, r[i] + 1); r[i] += 1
        print(f"Seite {mb:.1f} MB > {a.max_mb} MB -> Stufen {r}")
    os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True); open(a.aus, "w").write(html); mb = os.path.getsize(a.aus) / 1e6
    print(f"-> {a.aus} ({mb:.2f} MB): {len(ST)} Modellstaende, Wolke {len(Wp)}, Kameras {D.get('kam', {}).get('n', 0)}, Linien {len(D.get('lin', {}).get('p', '')) and len(LT)}, DOM1 {D.get('dn', 0)} ({time.time() - t0:.0f} s)")
    print("  STUFEN", " | ".join(stufen))
    for p in probe: print("  PROBE", p["was"], "|", p["wert"], "|", p.get("urteil", ""))
    for i, s_ in enumerate(ST):
        print(f"  STAND {i} {s_['name']}: {s_['n0']} -> {len(netz_k(i, r[i])[1])} Dreiecke (Stufe {r[i]}), Hoehe {s_['hoehe']:.2f} m, Box-Abweichung zum Bezug {s_['boxdiff']:.2f} m; "
              + "; ".join(f"{p['was']} {p['wert']}" for p in s_["probe"]))
    if a.bilder:
        for i, s_ in enumerate(ST):
            V, F = netz_k(i, r[i])[:2]
            print("Kontrollbilder:", kontrollbilder(a.bilder, V, F, Wp, Cw, KP if a.sparse else np.zeros((0, 3)), KT if a.sparse else np.zeros(0, int),
                                                    LP if a.linien else np.zeros((0, 3)), LT if a.linien else np.zeros(0, int), np.array(D["bruecke"]["ecken"]) if "bruecke" in D else np.zeros((8, 3)), nord, ost,
                                                    f"{D['name']} - Stand {s_['name']}", np.array(D["sichten"].get("nord", nord), float), tag=f"_stand{i}" if len(ST) > 1 else ""))
    return 0 if mb <= a.max_mb else 3


if __name__ == "__main__":
    sys.exit(main())
