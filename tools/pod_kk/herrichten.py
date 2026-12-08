#!/usr/bin/env python3
"""herrichten.py - AUF DEM POD: Dateibaum einer Kurzkette mit denselben absoluten Pfaden wie lokal herstellen (tools/pod_kurzkette.sh, 07.12.2026).
Nur Standardbibliothek (laeuft mit dem python3 des Images). Volume ist unter /media/oem eingehaengt.
SCHRITTE: (1) Pruefen, ob das Volume duenne Dateien kann (1 GiB truncate -> belegte Bloecke). (2) Ordner aus kopf 'sys_ersetzen'
(/usr/lib/python3/dist-packages ...) des Images beiseite (<ordner>.image) - die lokalen kommen aus den Paketen. (3) Pakete auspacken: vol_*.tar (Pfade unter
/media/oem, einmal, danach geloescht), lokal_*.tar (alle, in Reihenfolge, auf die Pod-Platte). (4) Je Manifest-Eintrag: echt -> vorhanden + Groesse, mtime_ns
setzen; Verknuepfung -> anlegen/richten; Attrappe -> duenn anlegen (Groesse exakt, wenn das Volume duenn kann oder ein Fingerabdruck sie prueft, sonst 0),
mtime setzen, in <attrappen> notieren (jeder Lesezugriff darauf ist ROT, tools/pod_kk/spur_pruefen.py).
Aufruf: herrichten.py --manifest M --kopf K --pakete DIR --bericht B --attrappen A [--ohne_auspacken]
rc 0 ok; 4 Paket nicht auspackbar; 5 echte Dateien fehlen/falsche Groesse (Liste im Bericht) - nie still weiter.
"""
import os, sys, errno, tarfile, json, glob, time, shutil, argparse, subprocess


def duenn_moeglich(ordner):
    """MooseFS (Runpod-Network-Volume, 'mfs#...'): st_blocks zeigt die volle Laenge, die Quota zaehlt aber nur Geschriebenes (gemessen 07.12.2026:
    20-GB-truncate bei ~9 GB freier Quota, danach 50 MB schreiben ging) -> duenn. Sonst: belegte Bloecke einer 1-GiB-Datei."""
    try:
        for z in open("/proc/mounts"):
            q, mp = z.split()[:2]; q = q.replace("\\043", "#")             # /proc/mounts schreibt '#' als \043
            if q.startswith("mfs#") and (ordner == mp or ordner.startswith(mp.rstrip("/") + "/")): return True, -1
    except OSError: pass
    p = os.path.join(ordner, ".duenn_test"); os.makedirs(ordner, exist_ok=True)
    try:
        with open(p, "wb") as f: f.truncate(1 << 30)
        b = os.stat(p).st_blocks * 512
        return b < (1 << 24), b
    finally:
        try: os.unlink(p)
        except OSError: pass


def _real(p, abb=None):
    """realpath; mit abb=(alt, neu) werden ABSOLUTE Linkziele unter alt (/media/oem) nach neu (/vol) umgelenkt - Auspacken aufs Volume,
    wenn es nicht unter /media/oem haengt (08.12.: MooseFS speichert mtime nur in ganzen Sekunden -> /media/oem lokal, Volume unter /vol)."""
    if not abb: return os.path.realpath(p)
    teile, cur, n = p.strip("/").split("/"), "/", 0
    while teile:
        c = teile.pop(0)
        if c in ("", "."): continue
        if c == "..": cur = os.path.dirname(cur); continue
        cand = os.path.join(cur, c)
        if not os.path.islink(cand): cur = cand; continue
        n += 1
        if n > 64: raise OSError(f"Linkschleife {p}")
        t = os.readlink(cand)
        if t.startswith("/"):
            if t == abb[0] or t.startswith(abb[0] + "/"): t = abb[1] + t[len(abb[0]):]
            cur = "/"
        teile = t.strip("/").split("/") + teile
    return cur


def _kanon(p, abb=None):
    """Pfad mit aufgeloesten ELTERN (realpath des Ordners + Name): ein Manifestpfad durch einen Verzeichnis-Link (lg/bilder -> ../bilder,
    scan/rc-park_daten/schwabentor-1122 -> rcdaten/...) landet so am selben Ort wie lokal. GNU tar scheiterte daran (08.12. CPU-Probe:
    'Cannot hard link to' auf sich selbst, 'Cannot open: Not a directory', Link 'triton' gegen echten Ordner 'File exists')."""
    return os.path.join(_real(os.path.dirname(p), abb), os.path.basename(p))


def _umlenken(p, abb):
    return abb[1] + p[len(abb[0]):] if abb and (p == abb[0] or p.startswith(abb[0] + "/")) else p


def _auspacken_eins(t, B, abb=None):
    with tarfile.open(t, "r:") as tf:
        for m in tf:
            p = _umlenken("/" + m.name.lstrip("/"), abb); cp = _kanon(p, abb)
            if cp != p: B["kanonisiert"] += 1
            if m.isdir():
                if not os.path.isdir(cp): os.makedirs(cp, exist_ok=True)       # vorhandener Link auf Ordner bleibt (wie --keep-directory-symlink)
                continue
            os.makedirs(os.path.dirname(cp), exist_ok=True)
            if m.issym():
                if os.path.islink(cp) and os.readlink(cp) == m.linkname: continue
                if os.path.lexists(cp): _weg(cp)          # z. B. echter Ordner 'triton' aus frueherem Auspacken durch den Link
                os.symlink(m.linkname, cp); continue
            if m.islnk():
                q = _kanon(_umlenken("/" + m.linkname.lstrip("/"), abb), abb)
                if os.path.realpath(q) == os.path.realpath(cp): B["selbst_link"] += 1; continue
                if os.path.lexists(cp): _weg(cp)
                shutil.copy2(q, cp); continue
            if not m.isreg(): raise OSError(f"Typ {m.type!r} nicht unterstuetzt: {p}")
            if os.path.islink(cp) or os.path.isdir(cp): _weg(cp)
            with tf.extractfile(m) as src, open(cp + ".kk_tmp", "wb") as dst: shutil.copyfileobj(src, dst, 16 << 20)
            os.replace(cp + ".kk_tmp", cp); os.chmod(cp, m.mode & 0o7777)
            os.utime(cp, ns=(int(m.mtime * 1e9),) * 2)   # exakte mtime_ns setzt der Eintragsdurchgang aus dem Manifest


def auspacken(pakete, muster, loeschen, abb=None):
    """Pakete in Python auspacken (Pfade kanonisiert, s. _kanon). Jeder andere Fehler bleibt hart (rc 4 im Aufrufer)."""
    n = 0
    for t in sorted(glob.glob(os.path.join(pakete, muster))):
        B = dict(kanonisiert=0, selbst_link=0)
        try: _auspacken_eins(t, B, abb)
        except (OSError, tarfile.TarError) as x: return n, f"{os.path.basename(t)}: {type(x).__name__} {x}"[:400]
        if B["kanonisiert"] or B["selbst_link"]:
            print(f"HINWEIS {os.path.basename(t)}: {B['kanonisiert']} Pfade ueber Verzeichnis-Links kanonisiert, {B['selbst_link']} harte Selbst-Links uebersprungen", flush=True)
        n += 1
        if loeschen: os.unlink(t)
    return n, None


def _kopie_noetig(e, vol, abb):
    if e["t"] != "f" or not e.get("v"): return None
    q = os.path.join(vol, e["v"]); q = _real(q, abb) if abb else q; p = e["p"]
    if q == p or not os.path.isfile(q) or os.path.getsize(q) != e["s"]: return None
    if os.path.isfile(p) and os.path.getsize(p) == e["s"]: return None
    return q


def parallel_kopieren(E, vol, abb, n=16):
    """Alle noetigen Kopien Volume -> Ort mit n Faeden (MooseFS liefert je Strom nur ~30 MB/s). Fehler je Datei: der Eintragsdurchgang meldet FEHLT."""
    from concurrent.futures import ThreadPoolExecutor
    J = [(q, e["p"]) for e in E for q in [_kopie_noetig(e, vol, abb)] if q]
    def k(j):
        q, p = j
        try: os.makedirs(os.path.realpath(os.path.dirname(p)), exist_ok=True); shutil.copy(q, p); return 1
        except OSError: return 0
    with ThreadPoolExecutor(n) as X: r = sum(X.map(k, J))
    print(f"KOPIERT: {r}/{len(J)} Dateien vom Volume ({sum(os.path.getsize(p) for _, p in J if os.path.isfile(p)) / 1e9:.1f} GB)", flush=True)
    return r


def _weg(p):
    if os.path.islink(p) or os.path.isfile(p): os.unlink(p)
    elif os.path.isdir(p): shutil.rmtree(p)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--manifest", required=True); ap.add_argument("--kopf", required=True)
    ap.add_argument("--pakete", required=True); ap.add_argument("--bericht", required=True); ap.add_argument("--attrappen", required=True)
    ap.add_argument("--ohne_auspacken", action="store_true"); ap.add_argument("--vol", default="/media/oem", help="Volume-Wurzel (Test)")
    ap.add_argument("--umlenken", help="z. B. /media/oem: Volume haengt unter --vol, Pfade unter UMLENKEN sind lokal (Kopien vom Volume, mtime ns exakt;"
                    " 08.12.: MooseFS speichert mtime nur in ganzen Sekunden -> Fingerabdruecke der Huelle passten nicht)")
    a = ap.parse_args(argv)
    t0 = time.time(); K = json.load(open(a.kopf)); B = dict(fehlt=[], groesse_falsch=[], mtime_gesetzt=0, links=0, attrappen=0)
    abb = (a.umlenken, os.path.realpath(a.vol)) if a.umlenken else None   # Volume nicht unter /media/oem (Pod: /vol) -> vol-Pakete dorthin
    ok_d, belegt = duenn_moeglich(a.pakete if not abb else a.umlenken); B["duenn"] = ok_d; B["duenn_belegt_b"] = belegt
    if not a.ohne_auspacken:
        for d in K.get("sys_ersetzen") or []:
            if os.path.isdir(d) and not os.path.exists(d + ".image"):
                try: os.rename(d, d + ".image")
                except OSError as e:   # 08.12. CPU-Probe: Image-Ordner im unteren overlay-Layer -> EXDEV; dann kopieren + loeschen
                    if e.errno != errno.EXDEV: raise
                    shutil.rmtree(d); os.makedirs(d + ".image")      # keine Kopie (torch 5,9 GB = Platte voll), nur Merker
                os.makedirs(d)
        n1, f1 = auspacken(a.pakete, "vol_*.tar", True, abb)
        n2, f2 = auspacken(a.pakete, "lokal_*.tar", False)
        B["pakete_vol"], B["pakete_lokal"] = n1, n2
        if f1 or f2:
            B["fehler"] = f1 or f2; json.dump(B, open(a.bericht, "w"), indent=1); print(f"FEHLER Auspacken: {f1 or f2}"); return 4
    B["auspacken_s"] = round(time.time() - t0)
    with open(a.attrappen, "w") as AT:
        E = [json.loads(z) for z in open(a.manifest)]
        E.sort(key=lambda e: (e["t"] != "l", e["p"].count("/")))   # erst Verknuepfungen (flach zuerst), dann Dateien durch sie hindurch pruefen
        kopiert = False
        for e in E:
            p = e["p"]
            if e["t"] != "l" and not kopiert:      # nach allen Verknuepfungen: Volume->lokal-Kopien PARALLEL (08.12. A100: seriell 17 min, ~30 MB/s)
                kopiert = True; B["direkt_kopiert"] = parallel_kopieren(E, a.vol, abb)
            if e["t"] == "l":
                ok_l = os.path.islink(p) and os.readlink(p) == e["z"]
                if not ok_l and os.path.lexists(p): _weg(p)
                if not ok_l: os.makedirs(os.path.realpath(os.path.dirname(p)), exist_ok=True); os.symlink(e["z"], p); B["links"] += 1
            elif e["t"] == "a":
                soll = e["s"] if (ok_d or e.get("x")) else 0
                if os.path.islink(p) or (os.path.exists(p) and not os.path.isfile(p)): _weg(p)
                if not os.path.isfile(p) or os.path.getsize(p) != soll:
                    os.makedirs(os.path.realpath(os.path.dirname(p)), exist_ok=True)
                    with open(p, "wb") as f: f.truncate(soll)
                AT.write(p + "\n"); B["attrappen"] += 1
            else:
                schon = os.path.isfile(p) and os.path.getsize(p) == e["s"]
                q = os.path.join(a.vol, e.get("v") or "-")
                if abb and e.get("v") and not schon: q = _real(q, abb)   # _real = lstat je Pfadteil auf FUSE: nur wenn noetig (08.12.: +5 min)          # Volume-Pfad durch Links auf dem Volume (absolute Ziele /media/oem -> /vol)
                if e.get("v") and q != p and os.path.isfile(q) and os.path.getsize(q) == e["s"] and not (os.path.isfile(p) and os.path.getsize(p) == e["s"]):
                    os.makedirs(os.path.realpath(os.path.dirname(p)), exist_ok=True); shutil.copy(q, p); B["direkt_kopiert"] = B.get("direkt_kopiert", 0) + 1
                try: st = os.lstat(p)
                except OSError: B["fehlt"].append(p); continue
                if st.st_size != e["s"]: B["groesse_falsch"].append([p, st.st_size, e["s"]]); continue
                if "o" in e and (st.st_mode & 0o7777) != e["o"]: os.chmod(p, e["o"]); B["modus_gesetzt"] = B.get("modus_gesetzt", 0) + 1
            try:
                if os.lstat(p).st_mtime_ns != e["m"]: os.utime(p, ns=(e["m"], e["m"]), follow_symlinks=False); B["mtime_gesetzt"] += 1
            except OSError as x: B["fehlt"].append(f"{p} (utime: {x})")
    B["sekunden"] = round(time.time() - t0); nf, ng = len(B["fehlt"]), len(B["groesse_falsch"])
    B["fehlt"], B["groesse_falsch"] = B["fehlt"][:200], B["groesse_falsch"][:200]; B["n_fehlt"], B["n_groesse_falsch"] = nf, ng
    json.dump(B, open(a.bericht, "w"), indent=1)
    print(f"HERRICHTEN: Pakete vol {B.get('pakete_vol')} lokal {B.get('pakete_lokal')}, Verknuepfungen neu {B['links']}, Attrappen {B['attrappen']} "
          f"(duenn {'ja' if ok_d else 'NEIN - nicht gepruefte Attrappen 0 Byte'}), mtime gesetzt {B['mtime_gesetzt']}, FEHLT {nf}, GROESSE FALSCH {ng}, {B['sekunden']} s")
    for p in (B["fehlt"] + B["groesse_falsch"])[:10]: print(f"  {p}")
    return 5 if (nf or ng) else 0


if __name__ == "__main__":
    sys.exit(main())
