#!/usr/bin/env python3
"""massstab_schild_tor.py <objekt.json> [--normteil JSON] [--tol 0.3] - TOR: traegt das GEBAUTE Modell den Schild-Massstab? (30.11.2026, R2 entschieden)

Entscheidung (Nutzer/Koordinator 30.11.): der Massstab des Kettenrahmens kommt aus dem Normteil-Schild (tools/normteil_massstab.py, k = Norm/gemessen),
nicht aus einem Vor-Ort-Mass. Die Geometrie bleibt im Kamerarahmen (Foto-Messungen); k ist der Rahmenmassstab fuer Hoehe/Druck.
Prueft:
  (1) Modell-Oberseite gegen den Laser NACH k: audit/hoehe_gegen_dom1.json (tools/hoehe_gegen_dom1.py am gebauten STL, Flaechenpixel) ->
      d_k = Median(Modell - Laser) + (k - 1) x Median(Laserhoehe); |d_k| <= tol.
  (2) Bericht nennt die Quelle: audit/turm_massliste.json massstab.massstab_quelle enthaelt 'Normteil-Schild' und dasselbe k.
  Gegenprobe (nur Bericht, sperrt nicht): Wandkopf x k gegen die LoD2-Traufe (audit/massstab_hoehe.json traufe.waende z_lod2), Wolke x k (Veto-Befund).
k-Datei: --normteil, sonst RCPARK_NORMTEIL_JSON, sonst audit/normteil_massstab.json. Schreibt audit/massstab_schild_tor.json.
rc 0 = traegt k, 3 = ROT (Modell ohne k / Quelle fehlt), 2 = Eingabe fehlt.
Verwandt: tools/normteil_massstab.py (misst k), tools/turm_vektor.py (massstab_probe)
"""
import os, sys, json, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tools/entscheidungen.py
import messwert as MW   # 04.12.2026 Klasse NaN: d_k NaN (keine Laserhoehen) = NICHT GEMESSEN = ROT, nie 'traegt k'


def pruefen(od, normteil=None, tol=0.3):
    nj = normteil or os.environ.get("RCPARK_NORMTEIL_JSON") or os.path.join(od, "audit", "normteil_massstab.json")
    hj = os.path.join(od, "audit", "hoehe_gegen_dom1.json"); tj = os.path.join(od, "audit", "turm_massliste.json")
    fehlt = [p for p in (nj, hj) if not os.path.exists(p)]
    if fehlt: return dict(rc=2, urteil="Eingabe fehlt", fehlt=fehlt)
    N = json.load(open(nj)); H = json.load(open(hj))
    if not (N.get("gueltig") and N.get("klasse_eindeutig") and N.get("k")): return dict(rc=2, urteil="Schild ungueltig", datei=nj)
    k = __import__("entscheidungen").massstab_pruefen(N["k"], f"massstab_schild_tor {nj}"); zl = float(np.median(H.get("hoehen_laser") or [np.nan])); d0 = float(H["median_modell_minus_laser_m"])
    dk = d0 + (k - 1.0) * zl
    T = json.load(open(tj)) if os.path.exists(tj) else {}; M = T.get("massstab") or {}
    q_ok = "Normteil-Schild" in str(M.get("massstab_quelle", "")) and M.get("k") is not None and abs(float(M["k"]) - k) < 1e-9
    rot = []
    if MW.endlich(dk) is None: rot.append(MW.zeile("massstab", f"Modell x k am Laser {MW.art(dk)}: Laserhoehen {len(H.get('hoehen_laser') or [])}, Modell-Laser {d0}"))
    elif abs(dk) > tol: rot.append(f"Modell x k {dk:+.2f} m am Laser (> {tol} m; ohne k {d0:+.2f} m) - Modell traegt den Schild-Massstab nicht")
    if not q_ok: rot.append(f"Bericht ohne massstab_quelle Normteil-Schild mit k {k} (turm_massliste.massstab = {M.get('massstab_quelle')}, k {M.get('k')})")
    E = dict(werkzeug="massstab_schild_tor.py", k=k, k_unsicherheit=N.get("k_unsicherheit"), k_datei=nj, massstab_quelle=M.get("massstab_quelle"),
             z_laser_m=MW.endlich(zl), modell_minus_laser_m=MW.endlich(d0), modell_minus_laser_mit_k_m=round(dk, 3) if MW.endlich(dk) is not None else None, tol_m=tol, rot=rot, rc=3 if rot else 0)
    MH = os.path.join(od, "audit", "massstab_hoehe.json")
    if T.get("wandkopf") and os.path.exists(MH):
        zw = [w["z_lod2"] for w in (json.load(open(MH)).get("traufe") or {}).get("waende", []) if w.get("z_lod2") is not None]
        if zw:
            z = float(T["wandkopf"]["z"]); E["gegenprobe_wandkopf"] = dict(wandkopf_z=z, lod2_traufe_median=float(np.median(zw)), ohne_k_m=round(z - float(np.median(zw)), 3),
                                                                         mit_k_m=round(k * z - float(np.median(zw)), 3), hinweis="nur Bericht: LoD2-Traufe ist Gegenprobe, sperrt nicht")
    if M.get("befund_wolke"): E["befund_wolke"] = M["befund_wolke"]
    E["urteil"] = "ROT" if rot else "traegt k"
    return E


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--normteil"); ap.add_argument("--tol", type=float, default=0.3); a = ap.parse_args()
    od = os.path.dirname(os.path.abspath(a.objekt)); E = pruefen(od, a.normteil, a.tol)
    if E["rc"] != 2: json.dump(E, open(os.path.join(od, "audit", "massstab_schild_tor.json"), "w"), indent=1, ensure_ascii=False)
    print(f"MASSSTAB-SCHILD-TOR: {E['urteil']} - k {E.get('k')}, Modell-Laser ohne k {E.get('modell_minus_laser_m')} m, mit k {E.get('modell_minus_laser_mit_k_m')} m (tol {a.tol})"
          + "".join("\n  ROT " + r for r in E.get("rot", [])) + (f"\n  Gegenprobe Wandkopf: {E['gegenprobe_wandkopf']}" if E.get("gegenprobe_wandkopf") else "")
          + (f"\n  Befund: {E['befund_wolke']}" if E.get("befund_wolke") else "") + (f"\n  fehlt: {E['fehlt']}" if E.get("fehlt") else ""))
    return E["rc"]


if __name__ == "__main__":
    sys.exit(main())
