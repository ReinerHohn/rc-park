#!/usr/bin/env python3
"""hochladen.py - NUR GEAENDERTES aufs Network-Volume (tools/pod_kurzkette.sh, 07.12.2026). Nur Standardbibliothek, laeuft lokal.
WARUM Pakete statt Einzeldateien: Runpod-S3 nimmt keine Verknuepfungen und keine mtime_ns an, jedes Objekt kostet eine Anfrage (112 000 Dateien,
venv allein ~30 000), und ein PutObject laenger als 100 s bricht mit HTTP 524 ab (gemessen 07.12.: 8 x 40 MB parallel bei 2,4 MB/s Upload alle 524).
Darum: geaenderte Eintraege (echt + Verknuepfungen; Vergleich Groesse + mtime_ns gegen die Zustandsdatei) als tar (POSIX/pax: mtime in ns, Verknuepfungen)
in Stuecken <= --paket_gb, gestreamt per `rclone rcat` (Mehrteil-Upload, 16-MB-Teile) nach <ziel>/{vol,lokal}_<zeit>_<n>.tar.
vol   = Pfade unter /media/oem -> der Pod packt sie EINMAL auf das Volume aus und loescht das Paket (tools/pod_kk/herrichten.py).
lokal = Pfade ausserhalb (/home/oem, /usr/lib/python3/dist-packages) -> bleiben auf dem Volume, jeder Pod packt sie beim Start auf seine Platte aus.
GROSSE Dateien (> --gross_mb, Standard 16) gehen NICHT ins tar, sondern einzeln per `rclone copy --files-from-raw` an ihren Volume-Pfad (vol) bzw.
_pod_wurzel/<abs> (lokal; herrichten kopiert sie an Ort) - sonst hielte das Volume Paket + Auspackung doppelt (07.12.: Quota 100 GB voll).
Zustand: <zustand> = {pfad: [groesse, mtime_ns]} der erfolgreich hochgeladenen Eintraege; erst nach rc 0 von tar UND rclone fortgeschrieben (Abbruch = beim
naechsten Mal noch einmal). Ausgabe: <bericht> (JSON: pakete, mb, sekunden, mb_s, unveraendert).
Aufruf: hochladen.py --manifest M --zustand Z --ziel rp:<volume>/_pod_kk/pakete --rclone <rclone-Befehl> [--paket_gb 2] [--bericht B] [--trocken]
rc 0 ok (auch: nichts zu tun), 4 Upload/tar fehlgeschlagen (Grund in der Ausgabe), 3 Aufruf.
"""
import os, sys, json, time, argparse, subprocess, shlex

VOL = "/media/oem/"
ANDERS = "_pod_wurzel"            # = manifest.ANDERS: Volume-Ordner fuer Pfade ausserhalb /media/oem


def laden(p):
    try: return json.load(open(p))
    except (OSError, ValueError): return {}


def speichern(Z, p):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    json.dump(Z, open(p + ".tmp", "w")); os.replace(p + ".tmp", p)


def geaendert(manifest, Z):
    """-> (liste der hochzuladenden Eintraege, anzahl unveraendert). Echt (f) und Verknuepfung (l); Attrappen (a) legt der Pod selbst an."""
    neu, gleich, alle, nach, weg = [], 0, [], 0, 0
    for z in open(manifest):
        e = json.loads(z); alle.append(e)
        if e["t"] not in "fl": continue
        k = [e["s"], e["m"]] if e["t"] == "f" else ["l", e.get("z")]
        if Z.get(e["p"]) == k: gleich += 1; continue
        # Datei seit dem Manifest geaendert (lebendes Haupt-Repo)? -> Eintrag auf den heutigen Stand, Manifest wird neu geschrieben (laut gezaehlt)
        try: st = os.lstat(e["p"])
        except FileNotFoundError:          # 07.12. 23:51: .git/worktrees/int1207e/index verschwand -> ueberspringen, zaehlen, aus dem Manifest
            alle.pop(); weg += 1; continue
        if e["t"] == "f" and (st.st_size != e["s"] or st.st_mtime_ns != e["m"]):
            e["s"], e["m"] = st.st_size, st.st_mtime_ns; k = [e["s"], e["m"]]; nach += 1
        neu.append((e, k))
    if weg: print(f"HINWEIS: {weg} verschwunden seit dem Manifest (uebersprungen)", flush=True)
    if nach or weg:
        with open(manifest + ".tmp", "w") as f:
            for e in alle: f.write(json.dumps(e, ensure_ascii=False) + "\n")
        os.replace(manifest + ".tmp", manifest)
        print(f"HINWEIS: {nach} Dateien seit dem Manifest geaendert - Eintraege nachgefuehrt", flush=True)
    return neu, gleich


def streichen(manifest, weg):
    """Verschwundene Pfade aus dem Manifest nehmen (sonst meldet herrichten.py auf dem Pod rc 5 'fehlt')."""
    E = [json.loads(z) for z in open(manifest)]
    with open(manifest + ".tmp", "w") as f:
        for e in E:
            if e["p"] not in weg: f.write(json.dumps(e, ensure_ascii=False) + "\n")
    os.replace(manifest + ".tmp", manifest)


def da(st, weg):
    """Vor tar/copy erneut lstat: verschwundene Eintraege -> weg (gezaehlt), Rest zurueck."""
    r = []
    for x in st:
        try: os.lstat(x[0]["p"]); r.append(x)
        except FileNotFoundError: weg.add(x[0]["p"])
    return r


def stuecke(E, grenze):
    S, cur, n = [], [], 0
    for x in E:
        if cur and n + x[0]["s"] > grenze: S.append(cur); cur, n = [], 0
        cur.append(x); n += x[0]["s"]
    if cur: S.append(cur)
    return S


def hoch(stueck, ziel, rclone, name, weg):
    """tar (pax, ohne Rekursion, Pfade relativ zu /) | rclone rcat. -> (ok, grund, bytes)."""
    liste = b"\0".join(e["p"].lstrip("/").encode() for e, _ in stueck) + b"\0"
    # --ignore-failed-read: Datei verschwindet zwischen lstat und tar -> Warnung statt rc 2; jede ANDERE Meldung bleibt FEHLER (unten)
    tar = subprocess.Popen(["tar", "--format=posix", "--no-recursion", "--null", "--ignore-failed-read", "-C", "/", "-cf", "-", "-T", "-"],
                           stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ, LC_ALL="C"))
    rc_cmd = shlex.split(rclone) + ["rcat", f"{ziel}/{name}", "--s3-upload-cutoff", "8M", "--s3-chunk-size", "16M", "--s3-upload-concurrency", "2", "--retries", "5",
                                    "--low-level-retries", "20", "--stats", "0"]
    rcl = subprocess.Popen(rc_cmd, stdin=tar.stdout, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    tar.stdout.close()
    tar.stdin.write(liste); tar.stdin.close()
    _, rerr = rcl.communicate(); terr = tar.stderr.read(); tar.wait()
    if rcl.returncode != 0: return False, f"rclone rc {rcl.returncode}: {rerr.decode(errors='replace')[-600:]}", 0
    if tar.returncode != 0: return False, f"tar rc {tar.returncode}: {terr.decode(errors='replace')[-300:]}", 0
    fehlt = set()
    for z in terr.decode(errors="replace").splitlines():
        if z.endswith(": Warning: Cannot stat: No such file or directory"): fehlt.add("/" + z[5:-len(": Warning: Cannot stat: No such file or directory")])
        elif z.strip(): return False, f"tar Meldung: {z[-300:]}", 0
    weg.update(fehlt)
    return True, "", sum(e["s"] for e, _ in stueck if e["p"] not in fehlt)


def direkt(stueck, ziel, rclone, kl):
    """Grosse Dateien einzeln per `rclone copy --files-from` an ihren Volume-Pfad (kein tar: das Volume haelt sonst Paket + Auspackung doppelt,
    07.12.: Quota 100 GB). mtime_ns setzt herrichten.py aus dem Manifest. -> (ok, grund, bytes)."""
    quelle, z = ("/media/oem", ziel) if kl == "vol" else ("/", f"{ziel}/{ANDERS}")
    liste = "".join(os.path.relpath(e["p"], quelle) + "\n" for e, _ in stueck)
    # 07.12. 22:12: 178-MB-STL ging als EIN PutObject (rclone-Grenze upload_cutoff 200M) -> > 100 s -> HTTP 524 nach 5 Versuchen.
    # Darum Mehrteil-Upload fuer JEDE Datei ueber 8 MB erzwingen (Teil 16 MB = ~7 s bei 2,4 MB/s).
    r = subprocess.run(shlex.split(rclone) + ["copy", quelle, z, "--files-from-raw", "-", "--no-traverse", "--s3-upload-cutoff", "8M", "--s3-chunk-size", "16M",
                                              "--s3-upload-concurrency", "2", "--transfers", "2", "--retries", "5", "--low-level-retries", "20", "--stats", "0"],
                       input=liste.encode(), capture_output=True)
    if r.returncode != 0: return False, f"rclone copy rc {r.returncode}: {r.stderr.decode(errors='replace')[-600:]}", 0
    return True, "", sum(e["s"] for e, _ in stueck)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--manifest", required=True); ap.add_argument("--zustand", required=True)
    ap.add_argument("--ziel", required=True); ap.add_argument("--rclone", required=True); ap.add_argument("--paket_gb", type=float, default=2.0)
    ap.add_argument("--bericht"); ap.add_argument("--trocken", action="store_true"); ap.add_argument("--gross_mb", type=float, default=16.0)
    a = ap.parse_args(argv); a.ziel_wurzel = a.ziel.split("/")[0]          # rp:<volume> (Volume-Wurzel = /media/oem auf dem Pod)
    Z = laden(a.zustand); neu, gleich = geaendert(a.manifest, Z)
    gross = lambda x: x[0]["t"] == "f" and x[0]["s"] > a.gross_mb * 1e6
    klassen = {}
    for kl, unter in (("vol", True), ("lokal", False)):
        klassen[kl] = [x for x in neu if x[0]["p"].startswith(VOL) == unter and not gross(x)]
        klassen["direkt_" + kl] = [x for x in neu if x[0]["p"].startswith(VOL) == unter and gross(x)]
    mb = sum(x[0]["s"] for x in neu) / 1e6
    print(f"HOCHLADEN: {len(neu)} geaendert ({mb:.0f} MB; vol {len(klassen['vol'])}, lokal {len(klassen['lokal'])}), unveraendert {gleich}", flush=True)
    B = dict(geaendert=len(neu), mb=round(mb, 1), unveraendert=gleich, pakete=[], sekunden=0)
    if a.trocken or not neu:
        if a.bericht: json.dump(B, open(a.bericht, "w"), indent=1)
        return 0
    t0 = time.time(); stamp = time.strftime("%Y%m%d_%H%M%S"); i = 0; weg = set()
    for kl, E in klassen.items():
        for st in stuecke(E, a.paket_gb * 1e9):
            i += 1; name = f"{kl}_{stamp}_{i:03d}.tar"; t = time.time(); st = da(st, weg)
            if not st: continue
            if kl.startswith("direkt_"): name = f"{kl} {i}"; ok, grund, b = direkt(st, a.ziel_wurzel, a.rclone, kl[7:])
            else: ok, grund, b = hoch(st, a.ziel, a.rclone, name, weg)
            if not ok and "tar rc 1" in grund:          # 'file changed as we read it' (lebendes Haupt-Repo) -> einmal wiederholen
                print(f"  {name}: {grund[:120]} - Wiederholung", flush=True); ok, grund, b = hoch(st, a.ziel, a.rclone, name, weg)
            if not ok:
                print(f"FEHLER Paket {name}: {grund}", flush=True); B["fehler"] = grund
                B["sekunden"] = round(time.time() - t0)
                if a.bericht: json.dump(B, open(a.bericht, "w"), indent=1)
                return 4
            for e, k in st:
                if e["p"] not in weg: Z[e["p"]] = k
            speichern(Z, a.zustand)
            if weg: streichen(a.manifest, weg)
            dt = time.time() - t; B["pakete"].append(dict(name=name, eintraege=len(st), mb=round(b / 1e6, 1), sekunden=round(dt)))
            print(f"  {name}: {len(st)} Eintraege, {b / 1e6:.0f} MB in {dt:.0f} s ({b / 1e6 / max(dt, 1):.2f} MB/s)", flush=True)
    B["verschwunden"] = len(weg)
    if weg: print(f"HINWEIS: {len(weg)} Dateien waehrend des Hochladens verschwunden (uebersprungen, aus dem Manifest)", flush=True)
    B["sekunden"] = round(time.time() - t0); B["mb_s"] = round(mb / max(B["sekunden"], 1), 2)
    if a.bericht: json.dump(B, open(a.bericht, "w"), indent=1)
    print(f"HOCHLADEN fertig: {mb:.0f} MB in {B['sekunden']} s ({B['mb_s']} MB/s)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
