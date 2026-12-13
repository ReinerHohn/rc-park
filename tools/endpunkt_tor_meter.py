"""Verwandt: tools/ecken_peilung_tor.py, tools/anschlussdach_mass.py (Projektion), Doku/projekt/pipeline/restfehler_ursache_1213. Unabhaengiges Endpunkt-Tor (Abnahme, nicht Eingabe) MIT Meter-Ausgabe (13.12.2026, Plan F): gemessene Punkte B/L/R der Anschlussdach-Stufe gegen Codex' Fotomarken.
Kopie von /media/oem/rcdaten/tmp/anschlussdach_1213/endpunkt_tor.py (Pfade als Argumente statt fest); px-Zeile und px-Tor UNVERAENDERT (Grenze max(15, 2*leave-one-out)),
dazu je Punkt eine Zeile in Metern am Objekt (tools/tor_meter.py, Tor <= METER_TOR).
Aufruf: tools/py tools/endpunkt_tor_meter.py <anschlussdach.json> <fotomarken.json> <messprotokoll-ordner>. rc 0 = px-Tor alle gruen, sonst 1 (Meter-Tor ohne rc-Wirkung)."""
import sys, json, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anschlussdach_mass as AM, fassade_ein_foto as FE, tor_meter as TM


def messpunkte(D):
    """gemessene Punkte (auch bei ungueltiger Messung: Bestform), aus wand + seiten"""
    W0 = np.array(D["wand"]["fuss"] + [0.0]); e = np.array(D["wand"]["e"] + [0.0]); S = D.get("seiten") or {}
    mess = dict(B=W0 + [0, 0, D["z_B"]])
    for k in "LR":
        if k in S: mess[k] = W0 + (-1 if k == "L" else 1) * S[k]["w"] * e + [0, 0, S[k]["z_E"]]
    return mess


def auswerten(D, M, mp, ausgabe=print):
    """-> Liste dict(name, px, entf_m, meter, px_gruen, meter_gruen); gibt je Punkt eine px- und eine Meter-Zeile aus."""
    mess = messpunkte(D); erg = []
    for k, v in M.items():
        if k not in mess: continue
        ds, dt, loo, Ks = [], [], [], []
        for c in v["kameras"]:
            K = FE.kamera(os.path.join(mp, f"K-{c['foto']}.json")); _, _, pr = AM.projektion(K); Ks.append(K)
            u, vv, _ = pr(np.array([mess[k]])); ds.append(float(np.hypot(u[0] - c["markiert_px"][0], vv[0] - c["markiert_px"][1])))
            dt.append(c["triangulation_abstand_px"]); loo.append(c["triangulation_ohne_prueffoto_px"])
        ab = float(np.linalg.norm(np.array(mess[k]) - np.array(v["trianguliert_m"])))
        gr = max(15.0, 2 * float(np.median(loo))); pxg = bool(np.median(ds) <= gr)
        ausgabe(f"{k} ({v['bedeutung']}): gemessen {np.round(mess[k], 2).tolist()} vs Marken-Triangulation {np.round(v['trianguliert_m'], 2).tolist()} ({ab:.2f} m); "
                f"Median {np.median(ds):.1f} px an {len(ds)} Marken (Triangulation {np.median(dt):.1f}, leave-one-out {np.median(loo):.1f}; Tor <= {gr:.1f} px) -> {'GRUEN' if pxg else 'ROT'}")
        mm, md, _ = TM.meter_median(Ks, mess[k], ds); mg = mm <= TM.METER_TOR
        ausgabe(f"   in Metern: Median {mm:.3f} m bei Entfernung {md:.1f} m (Meter-Tor <= {TM.METER_TOR:.2f} m, nur Arbeitswert) -> {'GRUEN' if mg else 'ROT'}")
        erg.append(dict(name=k, px=float(np.median(ds)), entf_m=md, meter=mm, px_gruen=pxg, meter_gruen=bool(mg)))
    return erg


def main(a):
    J = json.load(open(a[0])); D = J["daecher"][0] if "daecher" in J else J
    erg = auswerten(D, json.load(open(a[1]))["punkte"], a[2])
    return 0 if all(e["px_gruen"] for e in erg) else 1


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
