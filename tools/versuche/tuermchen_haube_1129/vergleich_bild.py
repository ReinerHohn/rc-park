#!/usr/bin/env python3
"""vergleich_bild.py - Pruefbild Foto | V3 | alt | neu je Foto aus den dreiervergleich-Bildern (bilder/<modell>/<zone>_<foto>_fein.jpg) (29.11.2026, Tuermchenhaube).
Foto-Feld: Originalfoto, Ausschnitt per Bildvergleich (normierte Kreuzkorrelation, verkleinert) im Original gesucht - die Messbilder sind abgedunkelt + Linien.
Aufruf: venv-seg python -I vergleich_bild.py --mess <dv-aus> --fotos <fotoordner> --zone rund_x1y23_dach --foto A --foto B ... --aus bild.jpg"""
import sys, os, argparse, cv2, numpy as np


def foto_ausschnitt(roh, ref):
    """Ausschnitt von roh, der ref (gleiche Pixelgroesse, abgedunkelt) am besten entspricht."""
    g = lambda b: cv2.cvtColor(b, cv2.COLOR_BGR2GRAY).astype(np.float32)
    for s in (0.25, 0.5):
        R = cv2.resize(g(roh), None, fx=s, fy=s); T = cv2.resize(g(ref), None, fx=s, fy=s)
        if T.shape[0] < R.shape[0] and T.shape[1] < R.shape[1]:
            _, w, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(R, T, cv2.TM_CCOEFF_NORMED)); x, y = int(x / s), int(y / s); h_, w_ = ref.shape[:2]
            return roh[y:y + h_, x:x + w_], w
    return None, 0


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--mess", required=True); ap.add_argument("--fotos", required=True); ap.add_argument("--zone", required=True)
    ap.add_argument("--foto", action="append", required=True); ap.add_argument("--modelle", default="v3_a,alt,neu"); ap.add_argument("--hoehe", type=int, default=420)
    ap.add_argument("--aus", required=True); a = ap.parse_args(argv); zeilen = []
    for f in a.foto:
        B = [cv2.imread(os.path.join(a.mess, "bilder", m, f"{a.zone}_{f}_fein.jpg")) for m in a.modelle.split(",")]
        if any(b is None for b in B): print("fehlt", f); continue
        roh = cv2.imread(os.path.join(a.fotos, f + ".jpg")); fo, w = foto_ausschnitt(roh, B[-1]) if roh is not None else (None, 0)
        if fo is None or fo.shape[:2] != B[-1].shape[:2]: fo = np.zeros_like(B[-1])
        felder = []
        for t, b in zip(["Foto" + (f" (Ausschnitt NCC {w:.2f})" if w else "")] + a.modelle.split(","), [fo] + B):
            s = a.hoehe / b.shape[0]; b = cv2.resize(b, None, fx=s, fy=s); cv2.putText(b, t, (8, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2); felder.append(b)
        z = np.hstack(felder); cv2.putText(z, f, (8, a.hoehe - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2); zeilen.append(z)
    bmax = max(z.shape[1] for z in zeilen); zeilen = [np.pad(z, ((0, 0), (0, bmax - z.shape[1]), (0, 0))) for z in zeilen]
    cv2.imwrite(a.aus, np.vstack(zeilen), [cv2.IMWRITE_JPEG_QUALITY, 85]); print(a.aus, len(zeilen), "Zeilen"); return 0


if __name__ == "__main__":
    sys.exit(main())
