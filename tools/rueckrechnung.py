#!/usr/bin/env python3
"""rueckrechnung.py - RUECKRECHNUNG BAUT MASS (03.12.2026, Interview 03.12. abends: "Rueckrechnung baut Mass"; Hauptziel PLAN_HANDMODELL_IN_KETTE).
Synonyme: Mass-Schleife, Konvergenzschleife je Mass, Wirkprobe-Schleife, Eichung, Newton-Schritt am Foto, Massrueckrechnung, Selbstkorrektur.
Verwandt: tools/rueckrechnung_kette.py (Kettenseite), tools/bauteil_korrektur.py (Probe-Bau, Parameter, Fotowahl), tools/kante_signiert.py (Messung, wirkprobe_schaetzung), tools/rueckprojektion.py (Nullniveau, Kamera-Lage-Tor). Vorlaeufer: tools/konvergenz_v3.py (KET52, verworfen 03.12.: aenderte Teilezahl, Schritt ohne SE).

WARUM: die signierte Kantenmessung (tools/kante_signiert.py) urteilt nur ('zu gross / zu klein / passt'); die Kette korrigiert ein Bauteilmass nie selbst.
Die Wirkprobe (kante_signiert.wirkprobe_schaetzung, Synthetik W1/W2: Gewaende 0,04 -> 0,095, Laibung 0,20 -> 0,352) rechnet aus Modell p und p + delta je Foto
und Richtung die Empfindlichkeit s und schaetzt Delta = -sum(s d)/sum(s^2) [m]. Hier die SCHLEIFE darum: messen -> Korrektur -> Modell anpassen -> erneut messen,
bis |Korrektur| < K_SE x SE. Generisch: die Messung ist eine Funktion mess(p) -> wirkprobe-dict (Synthetik: tests/synth_3d_befund.py R1; Kette: kette-Modus
unten mit Probe-Bau in der Schattenkopie aus tools/bauteil_korrektur.py und Messung mit dem dreiervergleich an denselben Fotos/Zonen).

LEHRE KET52 (03.12. ABGELEHNT, tools/konvergenz_v3.py): nahm Umbauten allein nach Foto-F1 an, loeschte fotosichtbares Gewaende, schrumpfte verdachung_f00 ohne
Konvergenz. Darum hier HART: (1) nur ein MASS aendert sich (Zahl in der Massliste), nie Teil loeschen/hinzufuegen/Bauart tauschen; (2) Annahme nur aus der
signierten Messung mit SE (nie F1); (3) Abbruch bei Nicht-Konvergenz -> Startwert bleibt; (4) Endwert nur, wenn die LETZTE Messung am Endwert selbst
'passt' sagt (|k| < K_SE SE) - nie ein ungemessener Sprung; (5) Bild neben Bestand bleibt Pflicht (Kette/abnahme, nicht hier).

REGELN der Schleife (schleife()):
  Schritt i: w = mess(p_i). 'unmessbar' (keine Empfindlichkeit / < 3 Fotos-Richtungen) -> i = 0: 'kein Urteil' (Start bleibt, keine Wanderung); i > 0: Abbruch.
  |k| < K_SE x SE: nur mit SE <= SE_MAX_M -> i = 0 'bestaetigt', sonst 'konvergiert' (Endwert = p_i); mit groesserem SE -> 'kein Urteil' bzw. Abbruch (Start
  bleibt: 'passt' aus einer unscharfen Messung ist keine Bestaetigung - Synthetik R1: Gewaende 0,04 statt 0,10 'bestaetigt' bei SE 0,013).
  NULLNIVEAU (paare_mit_null): ein Lagefehler der Kamera verschiebt das ganze Foto (links +s, rechts -s) - genau wie die Parallaxe einer Ausladung. Je Foto und
  Richtung wird der Versatz eines REFERENZTEILS (unveraendert durch p, z. B. die Wand bzw. die anderen Zonen des Fotos) abgezogen (wie rueckprojektion.
  nullniveau_richtung); die Empfindlichkeit s bleibt (Differenz). Synthetik: Gewaende 0,04 mit Lage 0,1 Grad + f 1,2 %: ohne 0,028 +-0,010, mit 0,058 +-0,005 (wahr 0,06).
  Sonst p_{i+1} = p_i + clip(k, +-SPRUNG_MAX x |delta|) (Vertrauensbereich: die Wirkprobe ist linear um p), Grenzen (positiv bei Groessen; Guard) -> am Rand = Abbruch.
  |k| waechst zweimal hintereinander (oder Schrittzahl erschoepft) -> 'nicht konvergiert' (Start bleibt). Probe-Richtung: p + delta, an der Obergrenze p - delta.
"""
import os, sys, json, math

HIER = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HIER)
if HIER not in sys.path: sys.path.insert(0, HIER)

K_SE = 2.0          # Konvergenz/Bestaetigung |Korrektur| < 2 SE (wie kante_signiert.K_SE und bestand_tor k = 2)
SE_MAX_M = 0.0085   # Endwert/Bestaetigung nur mit 2 SE <= 1,7 cm = 0,2 mm im H0-Modell (Nutzer-Schwelle Genauigkeit, synthetik-befund.md 'Schwellen'); erster Ansatz
                    # 0,035 (halbes Druckmass) liess Synthetik R1 falsch 'konvergieren' (Laibung 0,50 -> 0,418 bei SE 0,024, Rundturm 2,20 -> 2,05 bei SE 0,023)
SPRUNG_MAX = 3.0    # Schritt hoechstens 3 x |delta|: Wirkprobe linearisiert um p (W2 Synthetik brauchte 2,7 delta im ersten Schritt)
SCHRITTE_MAX = 6    # Messungen je Mass (W1/W2: <= 5 bis Konvergenz)
WACHS_MAX = 2       # |k| waechst so oft hintereinander -> nicht konvergiert
KLEIN_M = 0.001     # Korrektur unter 1 mm (0,01 mm im H0-Modell, unter jeder Druckaufloesung) = passt, auch bei SE ~ 0 (rauschfreie Synthetik)


def schleife(mess, p0, delta, unten=None, oben=None, schritte=SCHRITTE_MAX, k_se=K_SE, se_max=SE_MAX_M, sprung=SPRUNG_MAX, protokoll=None):
    """mess(p, delta) -> wirkprobe-dict (kante_signiert.wirkprobe_schaetzung: urteil, korrektur_m, se_m, n). -> dict(status, p_start, p_end, geaendert, weg, ...).
    status: 'bestaetigt' (Start passt), 'konvergiert' (p_end = letzter gemessener Wert mit |k| < k_se SE), 'kein Urteil' (Start unmessbar/zu unsicher),
    'nicht konvergiert' / 'abgebrochen: ...' (p_end = p_start). Nie geschaetzter Wert ohne Messung am Wert selbst."""
    p = float(p0); weg = []; wachs = 0; k_alt = None
    def ende(status, p_end, grund):
        r = dict(status=status, p_start=round(float(p0), 4), p_end=round(float(p_end), 4), geaendert=bool(abs(p_end - p0) > 1e-9), grund=grund,
                 schritte=len(weg), weg=weg, konstanten=dict(K_SE=k_se, SE_MAX_M=se_max, SPRUNG_MAX=sprung, SCHRITTE_MAX=schritte, WACHS_MAX=WACHS_MAX, KLEIN_M=KLEIN_M))
        if protokoll is not None: protokoll.append(r)
        return r
    for i in range(int(schritte)):
        d = delta if (oben is None or p + delta <= oben) else -delta                  # Probe nach innen
        w = mess(p, d) or {}
        k, se = w.get("korrektur_m"), w.get("se_m")
        weg.append(dict(p=round(p, 4), delta=d, urteil=w.get("urteil"), korrektur_m=k, se_m=se, n=w.get("n")))
        if w.get("urteil") != "messbar" or k is None or se is None:
            u_ = f" [{w.get('urteil')}]" if w.get("urteil") else ""          # Grund der Messung (bau/messung fehlgeschlagen, wirkungslos ...) sichtbar, nie still
            return ende("kein Urteil", p0, f"unmessbar am Start (keine Empfindlichkeit/zu wenige Fotos){u_} - Start bleibt") if i == 0 else \
                ende("abgebrochen: unmessbar", p0, f"nach {i} Schritten unmessbar{u_} - Start bleibt (kein ungemessener Endwert)")
        if abs(k) < max(k_se * se, KLEIN_M):
            if se > se_max:
                return ende("kein Urteil", p0, f"|Korrektur| {abs(k):.4f} < {k_se:g} SE, aber SE {se:.4f} m > {se_max} m (Messung zu unscharf fuer ein Mass) - Start bleibt") if i == 0 else \
                    ende("abgebrochen: unsicher", p0, f"nach {i} Schritten |Korrektur| < {k_se:g} SE, aber SE {se:.4f} m > {se_max} m - Start bleibt")
            return ende("bestaetigt" if i == 0 else "konvergiert", p, f"|Korrektur| {abs(k):.4f} < {k_se:g} x SE {se:.4f} am Wert {p:.4f}")
        if k_alt is not None and abs(k) >= abs(k_alt):
            wachs += 1
            if wachs >= WACHS_MAX: return ende("nicht konvergiert", p0, f"|Korrektur| waechst {wachs}x hintereinander ({abs(k_alt):.4f} -> {abs(k):.4f}) - Start bleibt")
        else: wachs = 0
        k_alt = k
        s = max(-sprung * abs(delta), min(sprung * abs(delta), k)); q = p + s
        if unten is not None and q < unten: q = unten
        if oben is not None and q > oben: q = oben
        if abs(q - p) < 1e-9: return ende("abgebrochen: am Rand", p0, f"Korrektur {k:+.4f} zeigt ueber die Grenze [{unten}, {oben}] - Start bleibt")
        weg[-1]["schritt_m"] = round(q - p, 4); weg[-1]["gekappt"] = bool(abs(s) < abs(k))
        p = q
    return ende("nicht konvergiert", p0, f"{schritte} Messungen ohne |Korrektur| < {k_se:g} SE - Start bleibt")


RICHTUNGEN = ("oben", "unten", "links", "rechts")


def null_aus_messung(e):
    """Ein kante_signiert.messen-Ergebnis (bzw. groesse-Feld) eines REFERENZTEILS -> {richtung: d_m} (Nullniveau dieses Fotos je Richtung)."""
    jr = (e or {}).get("je_richtung") or {}
    return {r: float(v["d_m"]) for r, v in jr.items() if isinstance(v, dict) and v.get("d_m") is not None}


def _verschoben(e, nl):
    if not e or not nl: return e
    out = dict(e)
    for feld in ("je_richtung", "je_richtung_stueck"):
        if isinstance(e.get(feld), dict):
            out[feld] = {r: (dict(v, d_m=v["d_m"] - nl[r], null_m=nl[r]) if isinstance(v, dict) and v.get("d_m") is not None and r in nl else v) for r, v in e[feld].items()}
    if isinstance(e.get("je_kante"), dict):   # 03.12.2026 Bauart-Kanten: Nullniveau der Bildrichtung der Kante (Feld richtung)
        out["je_kante"] = {k: (dict(v, d_m=v["d_m"] - nl[v.get("richtung")], null_m=nl[v.get("richtung")])
                               if isinstance(v, dict) and v.get("d_m") is not None and v.get("richtung") in nl else v) for k, v in e["je_kante"].items()}
    return out


def paare_mit_null(paare, null):
    """paare {foto: (basis, probe)} minus Nullniveau {foto: {richtung: d_m}} (beide Glieder gleich -> Empfindlichkeit unveraendert). Fotos ohne Nullniveau bleiben."""
    if not null: return paare
    return {f: (_verschoben(a, null.get(f)), _verschoben(b, null.get(f))) for f, (a, b) in paare.items()}


def wirkprobe(paare, delta, null=None):
    """kante_signiert.wirkprobe_schaetzung nach Abzug des Nullniveaus (paare_mit_null)."""
    import kante_signiert as KS
    return KS.wirkprobe_schaetzung(paare_mit_null(paare, null), delta)


# ====================================================================================== Kette (echte Fotos)
# Massliste-Parameter (bauteil_korrektur.parameter_kandidaten: Familie, Zone o/d/n + u0..z1) -> Probe-STL p / p + delta in der Schattenkopie
# (bauteil_korrektur.schatten_anlegen, Objekt unberuehrt, Waechter mtime) -> dreiervergleich (gleiche Fotos/Kameras/Zonen, Stoermaske, sigma fest aus
# EINEM Referenz-STL) misst je Zone und Foto das Feld 'groesse' (kante_signiert.messen) -> wirkprobe_schaetzung ueber die Fotos der Parameter-Zone.

def zone_von_parameter(p, rand_m=0.3, w_vorn=1.5, sprung_m=0.2):
    """Massliste-Zone (Fassade o/d/n, Kasten u0..z1, w) -> dreiervergleich-Zone 'fassade' (Kasten + rand_m, Tiefe w-0,5 .. w+w_vorn). Generisch, kein Name.
    Der Kasten umfasst auch den Parameterwert selbst +- sprung_m (Lage-Parameter u0/u1/u/z.. eines Unterteils, z. B. Nischenrand ausserhalb des Fensterkastens),
    Ausladungen reichen bis w + Wert + 0,5 m."""
    z = p["zone"]; u0, u1, z0, z1 = z["zone"]; w = float(z.get("w") or 0.0); k = str(p["pfad"]).split("/")[-1]; v = p.get("wert")
    w1 = w + w_vorn
    if isinstance(v, (int, float)):
        if k in ("u0", "u1", "u", "uc", "u_mitte"): u0, u1 = min(u0, v - sprung_m), max(u1, v + sprung_m)
        elif p.get("familie") == "hoehenlage": z0, z1 = min(z0, v - sprung_m), max(z1, v + sprung_m)
        elif p.get("familie") == "ausladung": w1 = max(w1, w + v + 0.5)
    return dict(art="fassade", o=list(z["o"]), d=list(z["d"]), n=list(z["n"]), u0=round(u0 - rand_m, 3), u1=round(u1 + rand_m, 3),
                z0=round(z0 - rand_m, 3), z1=round(z1 + rand_m, 3), w0=round(w - 0.5, 3), w1=round(w1, 3))


def paare_aus_messung(mess_a, mess_b, zone, fotos=None):
    """Zwei teil_fotoform-Berichte (dreiervergleich mess_<stl>.json) -> {foto: (groesse_a, groesse_b)} fuer wirkprobe_schaetzung (Kamera-Lage-Tor wie urteil_aus_bericht)."""
    import rueckprojektion as RP
    A = (mess_a.get("teile") or mess_a).get(zone) or {}; B = (mess_b.get("teile") or mess_b).get(zone) or {}
    out = {}
    for f, ea in A.items():
        eb = B.get(f)
        if f.startswith("_") or not isinstance(ea, dict) or not isinstance(eb, dict) or (fotos is not None and f not in fotos): continue
        if RP.kamera_zu_ungenau(ea) or RP.kamera_zu_ungenau(eb): continue
        if ea.get("groesse") and eb.get("groesse"): out[f] = (ea["groesse"], eb["groesse"])
    return out


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("kette", help="Massliste-Parameter am echten Objekt: Probe-Bau + dreiervergleich + Wirkprobe-Schleife (GPU, lang -> job_start/Pod)")
    k.add_argument("objekt"); k.add_argument("--nur", required=True, help="Regex auf <datei>:<pfad> der Massliste (bauteil_korrektur.parameter_kandidaten)")
    k.add_argument("--aus", required=True); k.add_argument("--delta", type=float, default=0.05, help="Probe-Verschiebung [m] (Synthetik 0,03-0,05)")
    k.add_argument("--saat", help="dreiervergleich-Ordner mit zonen.json + sigma/ (gleiche Fotos/Referenz wie Pruefsatz)")
    k.add_argument("--fotos", type=int, default=8); k.add_argument("--uebernehmen", action="store_true"); k.add_argument("--trocken", action="store_true")
    k.add_argument("--max-param", type=int, default=5); k.add_argument("--schritte", type=int, default=SCHRITTE_MAX)
    k.add_argument("--daten", help="Datenordner (kanten/kam.json); Standard /media/oem/scan/rc-park_daten/<objekt>")
    k.add_argument("--null", choices=["an", "aus"], default="an", help="Nullniveau je Foto/Richtung aus den Saat-Zonen derselben Fassade (beides wird protokolliert)")
    k.add_argument("--stoermaske", choices=["an", "aus"], default="an")
    k.add_argument("--bauart_kanten", choices=["an", "aus"], default="an", help="03.12.: erwartete Kanten je Baustein (tools/bauart_kanten.py) in der Messung (nur --messer lokal)")
    k.add_argument("--messer", choices=["lokal", "pod"], default="lokal", help="dreiervergleich lokal (GPU-Buchung) oder auf einem Runpod-Pod (tools/pod_dreiervergleich.sh)")
    k.add_argument("--pod_gpu", default="NVIDIA L4=0.69,NVIDIA GeForce RTX 4090=0.89,NVIDIA RTX PRO 4500 Blackwell=0.72", help="wie pod_dreiervergleich --gpu (Preise vorher lesen)")
    k.add_argument("--max_usd", type=float, default=1.0, help="Kostenbremse JE Pod-Runde"); k.add_argument("--pod_trocken", action="store_true", help="pod_dreiervergleich --trocken (kein Pod)")
    k.add_argument("--pod_stoermaske", default="/media/oem/rcdaten/tmp/pod_mess_1129/stoermasken_v2")
    a = ap.parse_args(argv)
    import rueckrechnung_kette as RK
    return RK.kette(a)


if __name__ == "__main__":
    sys.exit(main())
