#!/usr/bin/env python3
"""ausrichtung_lot_korrigieren.py <SFM-AUSRICHTUNG.json> <lot.json> [--drehpunkt x y z] [--aus NEU.json] [--wolke W.npy [--wolke_aus W2.npy]] [--korrekturen schleife_korrekturen.json]
- Rahmen starr so drehen, dass das Foto-Lot = z wird.

Lehre Schwabentor v3 15.11.2026 (Nutzer: "Fotowolke passt nicht ganz auf das Modell"): Die uebertragene Ausrichtung stand 0,77 Grad schief. Zwei unabhaengige
Belege: (1) Fluchtpunkte der Senkrechten in 84 Fotos (tools/lot_aus_fotos.py): up = (0,0123 / -0,0056 / 0,9999); (2) Wolkenwaende aller vier Turmseiten
wandern mit der Hoehe in dieselbe Richtung (+x, -y) um 0,3-0,4 m auf 30 m. Ursache: Lot aus der Kameraebene - die Strasse am Schwabentor steigt an.
Rechnung: Rt = kleinste Drehung, die up_welt auf (0,0,1) bringt; X' = Rt (X - c) + c mit Drehpunkt c (dort bleibt die Lage unveraendert - Hoehe waehlen,
in der Wolke und LoD2 schon passen). 'transformation' (X_m = R^T (X_sfm - t) / s) und alle 'kameras' (standort, R, t) werden umgerechnet; s bleibt.
09.12.2026 KET144: lot.json darf auch die Entscheidung von tools/lot_wandneigung.py --korrektur-aus sein (up_welt + drehpunkt aus den Fotokanten, Wolke nur Veto;
'korrigieren' false -> nichts tun, rc 0). --wolke dreht die Wolke (npy, Spalten 0-2) mit DERSELBEN Drehung (Sicherung <W>.vor_lot.npy einmalig),
--korrekturen rechnet die Messflaechen-Korrekturen (art messflaeche_anzug) in den neuen Rahmen um (lot_wandneigung.korrekturen_drehen). Die Ausrichtung traegt
'lotkorrektur' (+ Liste 'lotkorrekturen') mit foto_signatur -> dieselbe Messung wird nie zweimal angewandt. Kein cv2 mehr (Rodrigues in numpy, jede Python-Umgebung).
Danach: kameras_aus_buendel.py --ueberschreiben, Tore und Fotomasse wiederholen (die Kette ruft die Tore erneut: Stufe 'lot_korrektur' in tools/gesamtkette.py).
Funktionen: rodrigues(v), rvec_aus(R), drehung(up, c) -> (Rt, d), ausrichtung_drehen(A, Rt, d), wolke_drehen(X, Rt, d). Test: tools/test_lot_korrektur.py.
"""
import os, sys, json, argparse, time, shutil
import numpy as np


def rodrigues(v):
    v = np.asarray(v, float); w = float(np.linalg.norm(v))
    if w < 1e-15: return np.eye(3)
    k = v / w; Kx = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(w) * Kx + (1 - np.cos(w)) * (Kx @ Kx)


def rvec_aus(R):
    R = np.asarray(R, float); c = np.clip((np.trace(R) - 1) / 2, -1, 1); w = float(np.arccos(c))
    if w < 1e-12: return np.zeros(3)
    if np.pi - w < 1e-6:                                                         # 180 Grad: Achse aus R + I
        M = (R + np.eye(3)) / 2; i = int(np.argmax(np.diag(M))); a = M[:, i] / np.sqrt(M[i, i]); return a * w
    a = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / (2 * np.sin(w)); return a * w


def drehung(up, c):
    """Kleinste Drehung Rt mit Rt up = z, um den Drehpunkt c: X' = Rt X + d. -> (Rt, d)."""
    up = np.asarray(up, float); up = up / np.linalg.norm(up); z = np.array([0, 0, 1.0]); ax = np.cross(up, z); s = float(np.linalg.norm(ax))
    w = float(np.arctan2(s, float(up @ z))); Rt = rodrigues(ax / (s + 1e-300) * w) if s > 1e-15 else np.eye(3); c = np.asarray(c, float)
    return Rt, c - Rt @ c


def ausrichtung_drehen(A, Rt, d):
    """Transformation und alle Kameras der Ausrichtung in den gedrehten Rahmen (X' = Rt X + d); Projektion jeder Kamera bleibt gleich."""
    T = A.get("transformation")
    if T:
        s = T["s"]; R = rodrigues(T["rvec"]); t = np.array(T["t"], float); R2 = R @ Rt.T; t2 = t - s * (R2 @ d)
        A["transformation"] = dict(T, rvec=rvec_aus(R2).tolist(), t=t2.tolist())
    for k in (A.get("kameras") or {}).values():
        Rc = np.array(k["R"], float); tc = np.array(k["t"], float); Rc2 = Rc @ Rt.T; k["R"] = Rc2.tolist(); k["t"] = (tc - Rc2 @ d).tolist()
        if k.get("standort") is not None: k["standort"] = [round(float(v), 3) for v in (Rt @ np.array(k["standort"], float) + d)]
    if "kamerahoehen" in A and isinstance(A["kamerahoehen"], dict): A["kamerahoehen"]["hinweis_lot"] = "vor der Lotkorrektur berechnet"
    return A


def wolke_drehen(X, Rt, d):
    X = np.array(X, copy=True); X[:, :3] = (X[:, :3].astype(float) @ Rt.T + d).astype(X.dtype); return X


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ausrichtung"); ap.add_argument("lot"); ap.add_argument("--drehpunkt", nargs=3, type=float); ap.add_argument("--aus", default="")
    ap.add_argument("--wolke", default=""); ap.add_argument("--wolke_aus", default=""); ap.add_argument("--korrekturen", default=""); a = ap.parse_args()
    L = json.load(open(a.lot))
    if L.get("korrigieren") is False: print("Lotkorrektur: nichts zu tun -", L.get("grund")); return 0
    A = json.load(open(a.ausrichtung)); up = np.array(L["up_welt"], float); up /= np.linalg.norm(up)
    sig_ = L.get("foto_signatur")
    if sig_ is not None and (A.get("lotkorrektur") or {}).get("foto_signatur") == sig_: print("Lotkorrektur: bereits angewandt (gleiche Fotokanten-Signatur) - nichts zu tun"); return 0
    c = np.array(a.drehpunkt if a.drehpunkt else L["drehpunkt"], float); Rt, d = drehung(up, c); w = float(np.degrees(np.arccos(np.clip(up[2], -1, 1))))
    ausrichtung_drehen(A, Rt, d)
    eintrag = dict(werkzeug="ausrichtung_lot_korrigieren.py", up_welt_vorher=up.tolist(), t_cm_m=[round(float(x), 3) for x in up[:2] / up[2] * 100], winkel_grad=round(w, 4),
                   drehpunkt=c.tolist(), quelle=a.lot, foto_signatur=sig_, zeit=time.strftime("%Y-%m-%d %H:%M"), wolke=a.wolke or None)
    A["lotkorrektur"] = eintrag; A.setdefault("lotkorrekturen", []).append(eintrag)
    A["verfahren"] = A.get("verfahren", "") + f" | Lotkorrektur {w:.3f} Grad ({'Fotokanten, tools/lot_wandneigung.py' if sig_ is not None else 'Foto-Vertikalen, lot_aus_fotos.py'}), Drehpunkt {c.tolist()}"
    if a.wolke:
        X = np.load(a.wolke); ziel = a.wolke_aus or a.wolke; sich = a.wolke[:-4] + ".vor_lot.npy"
        if ziel == a.wolke and not os.path.exists(sich): shutil.copy2(a.wolke, sich)
        tmp = ziel + ".tmp.npy"; np.save(tmp, wolke_drehen(X, Rt, d)); os.replace(tmp, ziel); print(f"Wolke gedreht: {len(X)} Punkte -> {ziel}" + (f" (Sicherung {sich})" if ziel == a.wolke else ""))
    if a.korrekturen and os.path.isfile(a.korrekturen):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import lot_wandneigung as LW
        KJ = json.load(open(a.korrekturen)); LW.korrekturen_drehen(KJ.get("korrekturen", []), dict(L, korrigieren=True, up_welt=up.tolist(), drehpunkt=c.tolist()))
        tmp = a.korrekturen + ".tmp"; json.dump(KJ, open(tmp, "w"), indent=1, ensure_ascii=False); os.replace(tmp, a.korrekturen); print(f"Messflaechen-Korrekturen in den neuen Rahmen umgerechnet: {a.korrekturen}")
    json.dump(A, open(a.aus or a.ausrichtung, "w"), indent=1, ensure_ascii=False); print(f"Lotkorrektur {w:.3f} Grad um {c.tolist()}; {len(A.get('kameras', {}))} Kameras umgerechnet -> {a.aus or a.ausrichtung}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
