#!/usr/bin/env python3
"""ecken_kontaktbild.py - Kontaktbild (JPG < 500 kB) der gewaehlten Fotoausschnitte mehrerer Klickseiten zur Sichtpruefung (14.12.2026, Plan G1; Messgeraet, aendert nichts).
Je Seite eine Zeile: Uebersicht + die gewaehlten Ausschnitte, beschriftet <Name>#<Nr> mit Foto-Kurzname. Die Bilder stecken base64 in der Seite (id="daten").
Aufruf: tools/py tools/ecken_kontaktbild.py <seite.html> [<seite.html> ...] --aus <kontakt.jpg> [--kachel 300]   rc 0 ok, 2 Eingabefehler.
Verwandt: tools/ecken_klickseite.py (Seitenaufbau), tools/ecken_kantenpruefung.py (seitenfotos), Doku/projekt/pipeline/ecken_klickseite_1214/regel_relevanz.md."""
import sys, os, re, json, base64, argparse
import numpy as np, cv2


def seite_daten(pfad):
    h = open(pfad, encoding="utf-8").read(); m = re.search(r'id="daten">(.*?)</script>', h, re.S)
    if not m: raise ValueError(f"{pfad}: keine Seitendaten (id=daten)")
    return json.loads(m.group(1).replace("<\\/", "</"))


def bild_aus(d):
    for k in ("b64", "jpg", "bild", "img"):
        v = d.get(k) if isinstance(d, dict) else None
        if isinstance(v, str) and len(v) > 100:
            v = v.split(",", 1)[-1]
            return cv2.imdecode(np.frombuffer(base64.b64decode(v), np.uint8), cv2.IMREAD_COLOR)
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("seiten", nargs="+"); ap.add_argument("--aus", required=True); ap.add_argument("--kachel", type=int, default=300)
    a = ap.parse_args(argv); T = a.kachel; zeilen = []
    try:
        for s in a.seiten:
            D = seite_daten(s); sid = os.path.splitext(os.path.basename(s))[0]
            for e in D["ecken"]:
                kach = [(e.get("uebersicht"), f"{sid}#1 Uebersicht")] + [(f, f"{sid}#{j + 2} {f['name'][-26:]}") for j, f in enumerate(e["fotos"])]
                zeilen.append([(bild_aus(b) if b else None, t) for b, t in kach])
    except (ValueError, OSError, KeyError) as x:
        print("KONTAKTBILD FEHLER:", x); return 2
    sp = max(len(z) for z in zeilen); G = np.zeros((len(zeilen) * (T + 16), sp * T, 3), np.uint8)
    for i, z in enumerate(zeilen):
        for j, (im, t) in enumerate(z):
            y, x = i * (T + 16), j * T
            if im is not None:
                s_ = T / max(im.shape[:2]); k = cv2.resize(im, None, fx=s_, fy=s_, interpolation=cv2.INTER_AREA); G[y + 16:y + 16 + k.shape[0], x:x + k.shape[1]] = k
            cv2.putText(G, t, (x + 2, y + 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1, cv2.LINE_AA)
    q = 90
    while True:
        ok, buf = cv2.imencode(".jpg", G, [cv2.IMWRITE_JPEG_QUALITY, q])
        if len(buf) < 500_000 or q <= 40: break
        q -= 10
    open(a.aus, "wb").write(buf.tobytes()); print(f"KONTAKTBILD {len(zeilen)} Zeile(n) -> {a.aus} ({len(buf) / 1024:.0f} kB, Qualitaet {q})"); return 0


if __name__ == "__main__":
    sys.exit(main())
