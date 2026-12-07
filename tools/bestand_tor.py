#!/usr/bin/env python3
"""bestand_tor.py - BESTAND-TOR: nie schlechter als der beste bisherige Kettenstand (24.11.2026, HART; Nutzer: "wir hatten mal so einen geilen Stand und du machst
KI-Muell" / "sichere das hart ab!").
Verwandt: tools/foto_tor_bezug.py (ganzes Modell je Foto), tools/vorbau_fototor.py (Foto-F1 je Vorbau), tools/teil_fotoform.py (Messung), tools/konvergenz.py (Verlauf).
Vorlaeufer: keiner je Bauteilzone - der Rueckfall Galerie -> Treppenkloetze (Kette 1122z/zb/zc, Hoehenfeld als Gestalt) lief an allen Toren vorbei.

ZONEN kommen aus der Erkennung, nicht von Hand: audit/neben_details.json (tools/neben_details.py; z. B. vorbau_f00, uhr_f00, fenster_f00_2, oeffnung_bogen_f01,
spitze) - Kasten im Fassadenrahmen + Fotoansichten. Kasten und Fotosatz werden beim Anlegen im Bestand EINGEFROREN; Bestand und neuer Stand werden mit demselben
Kasten aus ihrem STL ausgeschnitten (konvergenz.teile_schreiben) und an denselben Fotos gemessen.
MESSUNG (GPU, tools/teil_fotoform.py): Foto-F1 je Zone und Foto (Praezision/Recall der Modellkanten gegen die Fotokanten im sichtbaren Teilbereich).
URTEIL je Zone (gepaart ueber die gemeinsamen Fotos): d_i = F1_neu_i - F1_best_i; Rauschen = Standardfehler sd(d)/sqrt(n) (Nullkontrolle: derselbe Stand gibt
d = 0); RUECKSCHRITT, wenn mean(d) < -k x Standardfehler UND mean(d) < -Nullrauschen (Nullkontrolle = k x Streuung der Bestands-F1 ueber die Fotos / sqrt(n), d. h. wie genau die Zonen-F1 ueberhaupt bekannt ist; bestand.json "nullrauschen" je Zone ueberschreibt), n >= min_fotos.
Keine feste F1-Schwelle. GEGENPROBE (25.11.2026, L38): jede rote Zone wird im VEREINIGTEN Bildbereich (Bestand- + neues Zonen-STL, teil_fotoform --bereich_von) nachgemessen;
nur wenn sie auch dort schlechter ist, bleibt sie rot, sonst Urteil MESSARTEFAKT (Kasten eingefroren, Inhalt in der Tiefe verrutscht - Fall 1122zd fenster_tuer_f04). FORTSCHREIBEN (bestand.json + Bestand-STL/Teile auf der Datenplatte) nur, wenn KEINE Zone schlechter ist (mean(d) >= 0 in allen
beurteilten Zonen) - neue Zonen kommen dann dazu.
Ablage: modelle/<objekt>/bestand/bestand.json (klein, ins Repo); STL und Zonen-STLs: /media/oem/rcdaten/rc-park_bestand/<objekt>/ (gross, nie ins Repo).
Bericht je Lauf: modelle/<objekt>/audit/bestand_tor.json ('rueckschritt': Liste "zone F1 alt->neu") - tools/merge_sperre.sh liest ihn.

Aufruf (GPU, venv-seg):
  bestand_tor.py modelle/<objekt>/objekt.json                      # Tor: aktuelles STL gegen den Bestand
  bestand_tor.py modelle/<objekt>/objekt.json --anlegen --stl S    # Bestand aus einem bekannten guten STL anlegen (z. B. 07:50-Kopie), Zonen aus neben_details
  bestand_tor.py ... --messung M.json                              # Messung aus Datei (teil_fotoform-Format) statt GPU - Tests
EINGANGS-TOR: Kantenpunkte je Ebene / Frontpunkte je Vorbau gegen den Bestwert (bestand.json 'eingang', Maximum), Abfall unter die Haelfte = Rueckschritt
"EINGANG <zone>:<groesse> alt->neu" (die Zonen-F1 kann ein Ersatzbau verdecken, die Belegdichte nicht).
GUT-GEGEN-SCHLECHT-DIFF (25.11.2026, bestand_diff): je Ebene/Vorbau zusaetzlich Kameras im Satz (Bericht), Kameras HINTER der Ebene (Anteil + Zahl, Bestwert = Minimum,
> 1,5 x Bestwert = rot), Referenzfotos mit Punkten + Streben-Punkte (Haelfte), gemessene Masse (Ausladung, Kasten-z, Breite, Konsolenzahl/-z, Strebenfuss; Bestmass
des Bestands 'eingang_masse', Sprung > Toleranz = rot), Bestwert ohne Messung = 'NICHT GEMESSEN' = rot. Ausgabe audit/bestand_diff.json + Zeile 'schlechter als Bestand: ...'.
--nur_eingang = nur dieser Diff (CPU, Kettenstufe 'bestand_diff'); --gegen <objekt.json> = zusaetzlich gegen einen anderen Lauf (z. B. 1120), nur Bericht.
rc: 0 = kein Rueckschritt (ggf. fortgeschrieben), 2 = kein Urteil (kein Bestand -> angelegt, oder < min_fotos), 5 = BESTAND RUECKSCHRITT, 1 = Absturz.
"""
import os as _os
if __name__ == "__main__": _os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # 04.12.2026 (Thread-Ueberbuchung, wie 03.12. LZ1/KET37): OpenBLAS startet sonst 28 spinnende Faeden je Prozess; Kinder erben. Vor numpy setzen.
import sys, os, json, argparse, hashlib, shutil, subprocess, tempfile, time, collections
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(HIER); sys.path.insert(0, HIER)
import rueckprojektion as RP
import messwert as MW   # 04.12.2026 Klasse NaN: None/NaN/inf = NICHT GEMESSEN = rot
DATEN_WURZEL = os.environ.get("RCPARK_BESTAND_DATEN", "/media/oem/rcdaten/rc-park_bestand")
RC_RUECKSCHRITT = 5


def sha(p, n=16):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()[:n]


def f1_von(e):
    """teil_fotoform-Eintrag je Teil+Foto -> F1 (None = nicht beurteilbar)."""
    if not isinstance(e, dict) or "praez" not in e or "recall" not in e: return None
    p, r = float(e["praez"]), float(e["recall"]); return 2 * p * r / (p + r) if p + r > 0 else 0.0


def zonen_f1(messung, zonen=None):
    """teil_fotoform-Bericht {'teile': {zone: {foto: {...}}}} -> {zone: {foto: f1}} (ohne '_gesamt' und nicht beurteilbare Fotos)."""
    out = {}
    for z, je in (messung.get("teile") or {}).items():
        if zonen is not None and z not in zonen: continue
        v = {f: f1_von(e) for f, e in je.items() if not f.startswith("_")}
        v = {f: round(x, 4) for f, x in v.items() if x is not None}
        if v: out[z] = v
    return out


def urteil(bestand, neu, k=2.0, min_fotos=3):
    """REINE Urteilslogik (testbar ohne GPU). bestand = {'zonen': {zone: {'f1': {foto: f1}, 'nullrauschen': x}}}, neu = {zone: {foto: f1}}.
    -> dict(zonen={zone: dict(urteil, alt, neu, d, se, n)}, rueckschritt=[...], alle_mindestens=bool)."""
    erg = {}; rs = []; alle = True
    for z, B in (bestand.get("zonen") or {}).items():
        alt = B.get("f1") or {}; nv = neu.get(z) or {}; ff = sorted(set(alt) & set(nv))
        if len(ff) < min_fotos:
            erg[z] = dict(urteil="kein Urteil", grund=f"{len(ff)} gemeinsame Fotos < {min_fotos}" + (" (Zone fehlt im neuen Modell)" if not nv else ""), n=len(ff))
            if not nv: alle = False                                       # verschwundene Zone: nie fortschreiben (sie koennte das Problem sein)
            continue
        # 29.11.2026: Rechnung in tools/rueckprojektion.gepaart (DIE EINE Rueckprojektion; gleiche Formel: Mittel/SE der Foto-Differenzen, Nullkontrolle Bestand-Streuung)
        G = RP.gepaart(alt, nv, k=k, min_fotos=min_fotos, nullrauschen=B.get("nullrauschen"))
        if G["urteil"] == "NICHT GEMESSEN":                              # 04.12.2026: NaN/inf nie still 'gleich' (vorher: jeder Vergleich False)
            erg[z] = dict(urteil="NICHT GEMESSEN", grund=G["grund"], n=G["n"]); rs.append(MW.zeile(z, G["fehlwert"])); alle = False; continue
        u = {"schlechter": "RUECKSCHRITT", "besser": "besser"}.get(G["urteil"], "gleich")
        erg[z] = dict(urteil=u, **{q: G[q] for q in ("alt", "neu", "d", "se", "schwelle", "n", "streuung", "abstand_streuung")})
        if u == "RUECKSCHRITT": rs.append(f"{z} F1 {G['alt']:.3f}->{G['neu']:.3f}")
        if G["d"] < 0: alle = False
    for z in neu:
        if z not in (bestand.get("zonen") or {}): erg[z] = dict(urteil="neu", neu=round(float(np.mean(list(neu[z].values()))), 4), n=len(neu[z]))
    return dict(zonen=erg, rueckschritt=rs, alle_mindestens=alle and not rs)


def bauteil_luecken(U, zonen_bestand, V):
    """29.11.2026 (Kette 1129b: linkes Nordfenster fehlte, Zone fenster_f00 'kein Urteil'): Bauteil-Waechter (tools/bauteil_bestand_waechter.py) in das Urteil.
    Jedes fehlende Bestandsbauteil ist RUECKSCHRITT (Zeile 'BAUTEIL ... fehlt'); eine Zone mit 'kein Urteil', deren Kasten (gleiche Fassade) ein fehlendes
    Bauteil ueberlappt, wird RUECKSCHRITT (grund = Bauteilzeile) - 'kein Urteil' darf ein verschwundenes Bauteil nicht verdecken. In place, liefert die Zeilen."""
    if not V or not V.get("fehlt"): return []
    for z, e in (U.get("zonen") or {}).items():
        if e.get("urteil") != "kein Urteil": continue
        g = (zonen_bestand.get(z) or {}).get("geo") or {}
        if g.get("art") != "fassade": continue
        hit = [b for b in V["fehlt"] if b.get("fassade") == g.get("fassade") and min(b["u1"], g["u1"]) > max(b["u0"], g["u0"]) and min(b["z1"], g["z1"]) > max(b["z0"], g["z0"])]
        if hit:
            import bauteil_bestand_waechter as BW
            e.update(urteil="RUECKSCHRITT", grund_vorher=e.get("grund"), grund="Bauteil fehlt: " + "; ".join(BW.zeile(b) for b in hit))
    U["rueckschritt"] = list(U.get("rueckschritt") or []) + list(V["rot"]); U["alle_mindestens"] = False
    return list(V["rot"])


def bauteile_bestand_schreiben(bp, op, quelle):
    """Bauteilliste des aktuellen Stands neben bestand.json (bauteile.json) - beim Anlegen/Fortschreiben, gleicher Stand wie das Bestand-STL."""
    try:
        import bauteil_bestand_waechter as BW
        od = os.path.dirname(op); BW.bestand_schreiben(os.path.join(os.path.dirname(bp), "bauteile.json"), os.path.join(od, "audit"), (json.load(open(op)) or {}).get("seiten_konvention"), quelle)
    except Exception as ex: print(f"  Bauteil-Bestand nicht geschrieben ({type(ex).__name__}: {ex})")


def gegenprobe_buendeln(messe, U, gueltig, fotos, messen_viele):
    """04.12.2026 LAUFZEIT (Profil bestand_tor 04.12.: 122 Foto-Auswertungen, davon je roter Zone 2 eigene teil_fotoform-Aufrufe alt/neu mit je ~8 Fotos):
    alle roten Zonen der Gegenprobe in EINEM Aufruf je Seite (alt/neu; je Zone nur ihre Fotos, teil_fotoform --teil_fotos) statt je Zone. Gleiche Werte
    je Zone (teil_fotoform misst jede Zone im eigenen Fenster; test_bestand_tor_buendel Teil 4/5). Scheitert der Buendelaufruf, misst messe je Zone wie bisher.
    Schalter RCPARK_TOR_TEILFOTOS=0 = alter Weg."""
    rot = [z for z, e in (U.get("zonen") or {}).items() if e.get("urteil") == "RUECKSCHRITT" and gueltig(z)]
    if not TEILFOTOS_AN or len(rot) < 2: return messe
    C = {}
    def messe_b(z, s):
        if z not in rot: return messe(z, s)
        if s not in C:
            try: C[s] = messen_viele({z_: fotos(z_) for z_ in rot}, s)
            except Exception as ex: print(f"  Gegenprobe gebuendelt ({s}) fehlgeschlagen ({type(ex).__name__}: {ex}) - je Zone"); C[s] = None
        return messe(z, s) if C[s] is None else (C[s].get(z) or {})
    return messe_b


def gegenprobe_gleicher_bereich(U, messe, k=2.0, min_fotos=3):
    """GEGENPROBE IM GLEICHEN BILDBEREICH (25.11.2026, REZEPT L38 "vorher/nachher nur auf gleichem Bereich"; Befund Kette 1122zd fenster_tuer_f04 0,810 -> 0,702):
    Die Zonen-F1 misst Modell- gegen Fotokanten im SICHTBAREN TEILBEREICH des ausgeschnittenen Zonen-STLs (teil_fotoform). Der Kasten ist eingefroren, aber sein Inhalt
    nicht: rueckt die Traegerflaeche in der Tiefe (Treppenturm r 1,76 -> 1,58 m, Tueroberflaeche w 0,30 -> 0,14 m), liegt im selben w-Fenster ein anderer Teil des Modells
    (Bestand: nur die Tuernische, Flaeche und Gewaende knapp ausserhalb w 0,3; neu: Nische + Turmmantel + Gewaende) -> anderer Bildbereich, F1 nicht vergleichbar.
    Darum wird jede rote Zone ein zweites Mal gemessen: Bestand- UND neues Zonen-STL im VEREINIGTEN Bereich beider (teil_fotoform --bereich_von, je mit seinem ganzen
    STL als Verdecker). Rot bleibt sie nur, wenn sie auch dort schlechter ist (gleiche Urteilslogik). Fehlt die Gegenprobe (Ablage weg, Messung leer), bleibt sie rot.
    messe(zone, 'alt'|'neu') -> {foto: f1} im vereinigten Bereich. Aendert U an Ort und Stelle; -> {zone: Gegenprobe-Eintrag}."""
    gp = {}
    for z, e in list((U.get("zonen") or {}).items()):
        if e.get("urteil") != "RUECKSCHRITT": continue
        try: a_, n_ = messe(z, "alt") or {}, messe(z, "neu") or {}
        except Exception as ex: a_, n_ = {}, {}; print(f"  Gegenprobe {z}: Messung fehlgeschlagen ({ex}) - bleibt rot")
        V = urteil(dict(zonen={z: dict(f1=a_)}), {z: n_}, k=k, min_fotos=min_fotos)["zonen"].get(z) or {}
        gp[z] = dict(V, bereich="vereinigt (Bestand + neu, teil_fotoform --bereich_von)")
        e["gegenprobe"] = gp[z]
        if V.get("urteil") in ("gleich", "besser"):
            e["urteil"] = "MESSARTEFAKT"; e["grund"] = (f"anderer Bildbereich: im vereinigten Bereich F1 {V['alt']:.3f} -> {V['neu']:.3f} ({V['urteil']}); Rueckschritt nur im eigenen Bereich "
                                                       f"{e['alt']:.3f} -> {e['neu']:.3f} (L38)")
            U["rueckschritt"] = [r for r in U["rueckschritt"] if not r.startswith(f"{z} F1 ")]
            print(f"  Gegenprobe {z}: {e['grund']} -> kein Rueckschritt")
        else: print(f"  Gegenprobe {z}: auch im vereinigten Bereich {V.get('urteil')} ({V.get('grund') or ''}{V.get('alt', '')} -> {V.get('neu', '')}) - bleibt rot")
    return gp


def _lokal_uwz(X, geo):
    o, d, n = (np.asarray(geo[k], float) for k in ("o", "d", "n")); x = X[..., :2] - o
    return x @ d, x @ n, X[..., 2]


def front_w(T, geo, U, Z, w_vor=1.5):
    """Vorderste Modellflaeche je (u, z): Strahl von w = +w_vor entlang -n, erster Treffer -> w (nan = kein Treffer). T = Dreiecke (n, 3, 3) in Metern."""
    import trimesh
    uu, ww, zz = _lokal_uwz(T, geo)
    m = (uu.max(1) >= U.min() - 0.2) & (uu.min(1) <= U.max() + 0.2) & (zz.max(1) >= Z.min() - 0.2) & (zz.min(1) <= Z.max() + 0.2) & (ww.max(1) >= -w_vor) & (ww.min(1) <= w_vor)
    out = np.full(U.size, np.nan)
    if not m.any(): return out
    Ts = T[m]; M = trimesh.Trimesh(Ts.reshape(-1, 3), np.arange(len(Ts) * 3).reshape(-1, 3), process=False)
    o, d, n = (np.asarray(geo[k], float) for k in ("o", "d", "n"))
    org = np.c_[o + U.ravel()[:, None] * d + w_vor * n, Z.ravel()]; dirs = np.tile(np.r_[-n, 0.0], (U.size, 1))
    loc, ir, _ = M.ray.intersects_location(org, dirs, multiple_hits=False)
    if len(ir): out[ir] = (loc[:, :2] - o) @ n
    return out


def wolke_w(P, geo, U, Z, zelle, w_vor=1.5, min_n=5):
    """Dichte Wolke je Zelle (u, z): Median der w der Punkte in der Saeule |w| <= w_vor (nan bei < min_n Punkten)."""
    u, w, z = _lokal_uwz(P, geo); k = np.abs(w) <= w_vor; u, w, z = u[k], w[k], z[k]
    out = np.full(U.size, np.nan)
    for i, (uc, zc) in enumerate(zip(U.ravel(), Z.ravel())):
        s = (np.abs(u - uc) <= zelle / 2) & (np.abs(z - zc) <= zelle / 2)
        if s.sum() >= min_n: out[i] = float(np.median(w[s]))
    return out


def lage_vergleich(T_alt, T_neu, geo, P, zelle=0.05, k=2.0, min_zellen=10):
    """LAGE-GEGENPROBE GEGEN DIE WOLKE (25.11.2026, Kette 1122zf fenster_tuer_f04: Bestand 0,81 -> 0,63, die Tuer sass im Bestand 0,28 m VOR der Wolke, neu 0,02 m;
    die Zonen-F1 belohnte den Bestand, weil sein zu weit aussen liegender Nischenumriss in den schraegen Fotos zufaellig auf die Aussenkante des Sandsteingewaendes fiel).
    Je Zelle (u, z) der Zone: |vorderste Modellflaeche - Wolke| fuer Bestand und neu, gepaart: d_i = |alt_i| - |neu_i| (> 0 = neu naeher an der Wolke).
    NUR BERICHT - aendert das Urteil NIE (Wolke ist Lage-Veto, nicht Form; Kernmethode). Zweck: ein Rueckschritt mit 'Lage neu naeher an der Wolke' liegt NICHT an der
    Lage -> Ursache in Form/Kanten suchen statt die Lage zurueckzudrehen. -> dict(alt, neu, d, se, n, urteil)."""
    U, Z = np.meshgrid(np.arange(geo["u0"] + zelle / 2, geo["u1"], zelle), np.arange(geo["z0"] + zelle / 2, geo["z1"], zelle))
    wc = wolke_w(P, geo, U, Z, zelle); wa = front_w(T_alt, geo, U, Z); wn = front_w(T_neu, geo, U, Z)
    ok = np.isfinite(wc) & np.isfinite(wa) & np.isfinite(wn)
    if ok.sum() < min_zellen: return dict(urteil="kein Urteil", grund=f"{int(ok.sum())} Zellen mit Wolke + beiden Modellen < {min_zellen}", n=int(ok.sum()))
    ea, en = np.abs(wa[ok] - wc[ok]), np.abs(wn[ok] - wc[ok]); dd = ea - en; m = float(dd.mean()); se = float(dd.std(ddof=1) / np.sqrt(len(dd)))
    u = "neu naeher an der Wolke" if m > k * se else ("Bestand naeher an der Wolke" if m < -k * se else "gleich nah")
    return dict(urteil=u, alt=round(float(np.median(ea)), 3), neu=round(float(np.median(en)), 3), d=round(m, 3), se=round(se, 3), n=int(ok.sum()),
                w_wolke=round(float(np.median(wc[ok])), 3), w_alt=round(float(np.median(wa[ok])), 3), w_neu=round(float(np.median(wn[ok])), 3))


def lage_gegenprobe(U, B, stl_neu, stl_alt, obj, wolke_pfad):
    """Fuer jede noch rote Fassaden-Zone lage_vergleich anhaengen (e['lage_wolke']) und eine Zeile drucken. Urteil bleibt unveraendert."""
    rot = [z for z, e in (U.get("zonen") or {}).items() if e.get("urteil") == "RUECKSCHRITT" and ((B.get("zonen") or {}).get(z) or {}).get("geo", {}).get("art") == "fassade"]
    if not rot: return {}
    if not (wolke_pfad and os.path.exists(wolke_pfad) and stl_alt and os.path.exists(stl_alt)):
        for z in rot: U["zonen"][z]["lage_wolke"] = dict(urteil="kein Urteil", grund="Wolke oder Bestand-STL fehlt")
        return {}
    import neben_details as ND
    fk = float(obj.get("stl_massstab", 87)) / 1000.0 if obj.get("stl_einheit_mm", True) else 1.0
    TA, TN = ND.stl_laden(stl_alt, fk), ND.stl_laden(stl_neu, fk); Pm = np.load(wolke_pfad, mmap_mode="r"); out = {}
    for z in rot:
        g = B["zonen"][z]["geo"]; sel = []
        for i in range(0, len(Pm), 2_000_000):                                      # Wolke blockweise (16 Mio. Punkte, nur die Zonensaeule behalten)
            p = np.asarray(Pm[i:i + 2_000_000], float); uu, ww, zz = _lokal_uwz(p, g)
            sel.append(p[(uu >= g["u0"] - 0.1) & (uu <= g["u1"] + 0.1) & (zz >= g["z0"] - 0.1) & (zz <= g["z1"] + 0.1) & (np.abs(ww) <= 1.5)])
        try: r = lage_vergleich(TA, TN, g, np.concatenate(sel))
        except Exception as ex: r = dict(urteil="kein Urteil", grund=f"{type(ex).__name__}: {ex}")
        U["zonen"][z]["lage_wolke"] = out[z] = r
        if "alt" in r:
            print(f"  LAGE-GEGENPROBE {z}: {r['urteil']} (|Modell - Wolke| Median Bestand {r['alt']:.2f} m, neu {r['neu']:.2f} m; w Wolke {r['w_wolke']:+.2f}, "
                  f"Bestand {r['w_alt']:+.2f}, neu {r['w_neu']:+.2f}; {r['n']} Zellen)" + (" -> Rueckschritt liegt NICHT an der Lage, Ursache in Form/Kanten suchen" if r["urteil"].startswith("neu") else ""))
        else: print(f"  LAGE-GEGENPROBE {z}: {r.get('grund')}")
    return out


def zonen_einfrieren(od, daten, n=8):
    """ZONEN AUS DER ERKENNUNG: audit/neben_details.json (tools/neben_details.py: je erkanntem Bauteil - Vorbau, Uhr, Fenster, Bogen, Rundkoerper - Kasten im
    Fassadenrahmen bzw. Achse/Radius, dazu die Fotoansichten). -> {zone: dict(geo, fotos)}; geo im Format von konvergenz.bauteile_einfrieren, Fotos = Ansichten
    mit Messkamera (messprotokoll/K-<foto>.json), bis n. Einmal eingefroren (im Bestand gespeichert), danach immer dieselbe Zone + derselbe Fotosatz."""
    import neben_details as ND
    ndp = os.path.join(od, "audit", "neben_details.json")
    if not os.path.exists(ndp): return {}
    rahmen = ND.fassaden_rahmen(os.path.join(od, "audit"), daten); out = {}
    fj = os.path.join(daten or "", "fassade", "fassaden.json"); FA = json.load(open(fj))["fassaden"] if daten and os.path.exists(fj) else []
    FF = {F.get("id", f"f{i:02d}"): [f for f, _ in sorted((F.get("fotos") or {}).items(), key=lambda kv: -kv[1].get("zellen", 0))] for i, F in enumerate(FA)}
    FALLE = [f for f, _ in sorted({f: v.get("zellen", 0) for F in FA for f, v in (F.get("fotos") or {}).items()}.items(), key=lambda kv: -kv[1])]
    for b in json.load(open(ndp)).get("bauteile") or []:
        nm = b.get("name")
        if not nm: continue
        if b.get("art") == "rund": geo = dict(art="rund", achse=b["achse"], r=b["r"], z0=b["z"][0], z1=b["z"][1])
        else:
            fr = rahmen.get(b.get("fassade"))
            if not fr: continue
            geo = dict(art="fassade", fassade=b["fassade"], o=list(map(float, fr["o"])), d=list(map(float, fr["d"])), n=list(map(float, fr["n"])), u0=b["u"][0], u1=b["u"][1],
                       z0=b["z"][0], z1=b["z"][1], w0=b.get("w", [-0.3, 0.3])[0], w1=b.get("w", [-0.3, 0.3])[1])
        ff = []
        for a_ in b.get("ansichten") or []:
            f_ = (a_ or {}).get("foto")
            if f_ and f_ not in ff and os.path.exists(os.path.join(od, "messprotokoll", "K-" + f_ + ".json")): ff.append(f_)
        # Ansichten allein sind 1-2 Fotos (zu wenig fuer ein gepaartes Urteil): auffuellen mit den Fotos derselben Fassade (fassaden.json, meiste Zellen zuerst)
        for f_ in FF.get(b.get("fassade")) or FALLE:
            if len(ff) >= n: break
            if f_ not in ff and os.path.exists(os.path.join(od, "messprotokoll", "K-" + f_ + ".json")): ff.append(f_)
        out[nm] = dict(geo=geo, fotos=ff[:n])
    return out


def _ecke_sicht(kp, p, na, nb, z0, z1):
    """Sieht das Foto (K-Datei: rvec, t, f_px, cx, cy, bild, standort_xyz) die lotrechte Ecklinie p (z0..z1)? -> (beide Waende von vorn, Abstand) oder None.
    Mitte der Ecklinie muss im Bild liegen und vor der Kamera; 'beide' = Kamera vor beiden Wandebenen (Schraegsicht auf die Ecke)."""
    if not os.path.exists(kp): return None
    try:
        k = json.load(open(kp))["kamera"]; C = np.array(k["standort_xyz"], float); r = np.array(k["rvec"], float); t = np.array(k["t"], float)
        th = float(np.linalg.norm(r)); kx = r / th if th > 0 else r; Kx = np.array([[0, -kx[2], kx[1]], [kx[2], 0, -kx[0]], [-kx[1], kx[0], 0]])
        R = np.eye(3) + np.sin(th) * Kx + (1 - np.cos(th)) * Kx @ Kx
        X = np.array([p[0], p[1], 0.5 * (z0 + z1)]); q = R @ X + t
        if q[2] <= 0: return None
        u = k["f_px"] * q[0] / q[2] + k.get("cx", k["bild"][0] / 2); v = k["f_px"] * q[1] / q[2] + k.get("cy", k["bild"][1] / 2)
        if not (0 <= u < k["bild"][0] and 0 <= v < k["bild"][1]): return None
    except Exception: return None
    dv = C[:2] - np.asarray(p, float)[:2]; va = float(dv @ na) > 0; vb = nb is not None and float(dv @ nb) > 0
    if not (va or vb): return None
    return bool(va and vb), float(np.linalg.norm(dv))


def ecken_zonen(od, daten, n=8, halb=0.6, rand=0.3, min_fotos=3, z_rand=0.5):
    """ECKEN-ZONEN (29.11.2026, Grundkoerper aus Fotokanten R3): die Gebaeudeecke direkt am Foto beurteilen statt nur ueber Teile auf der Wand.
    Je Ecke aus audit/grundkoerper_fotokanten.json ('ecken': Foto-Ecke + LoD2-Ecke) eine lotrechte Saeule als Zone im Format 'fassade' (Rahmen der ersten Wand
    der Ecke): Mitte = Mittelpunkt Foto-/LoD2-Ecke, halbe Kantenlaenge = max(halb, Abstand/2 + rand) -> beide Ecklagen (alt/neu) liegen im selben Kasten.
    Hoehe: z_rand .. kleinste Wandhoehe aus den Fotos (waende[].hoehe.z_wand_foto) - z_rand (kein Dach im Kasten). teil_fotoform vergleicht dann die Modellkanten
    der Ecksaeule (Ecklinie, Ortsteine) mit den Fotokanten. Fotos: zuerst solche beider Waende (fassaden.json, meiste Zellen), dann die einer Wand, bis n;
    < min_fotos -> Ecke NICHT als Zone (Meldung in der Rueckgabe). LoD2 liefert hier nur die Ausdehnung des Kastens, nie Gestalt.
    -> ({zone: dict(geo, fotos)}, meldungen)."""
    import neben_details as ND
    gp = os.path.join(od, "audit", "grundkoerper_fotokanten.json")
    if not os.path.exists(gp): return {}, ["keine audit/grundkoerper_fotokanten.json - keine Ecken-Zonen"]
    G = json.load(open(gp)); rahmen = ND.fassaden_rahmen(os.path.join(od, "audit"), daten)
    fj = os.path.join(daten or "", "fassade", "fassaden.json"); FA = json.load(open(fj))["fassaden"] if daten and os.path.exists(fj) else []
    zel = {F.get("id", f"f{i:02d}"): {f: v.get("zellen", 0) for f, v in (F.get("fotos") or {}).items()} for i, F in enumerate(FA)}
    hz = [float((w.get("hoehe") or {}).get("z_wand_foto")) for w in G.get("waende") or [] if (w.get("hoehe") or {}).get("z_wand_foto") is not None]
    if not hz: return {}, ["keine Wandhoehe aus Fotos - keine Ecken-Zonen"]
    z0, z1 = z_rand, min(hz) - z_rand; out = {}; meld = []
    for e in G.get("ecken") or []:
        wa, wb = (e.get("waende") or [None, None])[:2]; fr = rahmen.get(wa)
        if not fr or not e.get("foto_uv"): meld.append(f"Ecke {e.get('ecke')}: kein Rahmen/keine Foto-Ecke"); continue
        p_f = np.array(e["foto_uv"], float); p_l = np.array(e.get("lod2_uv") or e["foto_uv"], float); m_ = 0.5 * (p_f + p_l)
        h_ = max(halb, 0.5 * float(np.linalg.norm(p_f - p_l)) + rand)
        o = np.array(fr["o"], float); d = np.array(fr["d"], float); n_ = np.array(fr["n"], float); um, wm = float((m_ - o) @ d), float((m_ - o) @ n_)
        frb = rahmen.get(wb); nb = np.array(frb["n"], float) if frb else None
        beide, eine = [], []                                                # Fotos mit Messkamera, deren Bild die Ecksaeule zeigt; zuerst Schraegsicht auf BEIDE Waende
        for f in sorted(set(f for v in zel.values() for f in v)):
            S_ = _ecke_sicht(os.path.join(od, "messprotokoll", "K-" + f + ".json"), m_, n_, nb, z0, z1)
            if S_ is None: continue
            (beide if S_[0] else eine).append((S_[1], f))
        beide = [f for _, f in sorted(beide)]; eine = [f for _, f in sorted(eine)]
        ff = (beide + eine)[:n]
        nm = f"ecke_{wa}_{wb}"
        if len(ff) < min_fotos: meld.append(f"{nm}: nur {len(ff)} Fotos mit Messkamera (< {min_fotos}) - keine Zone"); continue
        out[nm] = dict(geo=dict(art="fassade", fassade=wa, o=list(map(float, o)), d=list(map(float, d)), n=list(map(float, n_)), u0=um - h_, u1=um + h_, z0=z0, z1=z1,
                                w0=wm - h_, w1=wm + h_), fotos=ff, ecke=dict(foto_uv=list(map(float, p_f)), lod2_uv=list(map(float, p_l)), fotos_beide_waende=len([f for f in ff if f in beide])))
    return out, meld


def teile_ausschneiden(stl, obj, zonen, td):
    """Zonen-STLs aus dem Modell-STL ausschneiden (gleiche eingefrorene Kaesten fuer Bestand und neuen Stand; konvergenz.teile_schreiben)."""
    import konvergenz as KV
    os.makedirs(td, exist_ok=True); return KV.teile_schreiben(stl, obj, {z: dict(geo=e["geo"]) for z, e in zonen.items()}, td)


def _wand_na(T_):
    """Rahmenunabhaengig: Normale (Kreuzprodukt) und Flaeche je Dreieck."""
    N = np.cross(T_[:, 1] - T_[:, 0], T_[:, 2] - T_[:, 0]); return N, 0.5 * np.linalg.norm(N, axis=1)


def _wand_kenn(T_, o, d, n_, na=None):
    """Kennwerte je Dreieck im Fassadenrahmen (o, d, n): Flaeche, Normale . n, u je Ecke, z je Ecke, mittleres w. na = _wand_na(T_) (Zwischenspeicher je Modell)."""
    N, A = na if na is not None else _wand_na(T_)
    return A, (N[:, :2] @ n_) / (2 * A + 1e-12), (T_[..., :2] - o) @ d, T_[..., 2], ((T_[..., :2] - o) @ n_).mean(1)


def _rahmen(geo):
    return tuple(tuple(float(x) for x in geo[k]) for k in ("o", "d", "n"))


def wand_basis(T, geo, na=None):
    """07.12.2026 LAUFZEIT (Profil bestand_tor Stand 20261207_103053: kenn 62 s = Kreuzprodukt + Projektion ueber ALLE Modelldreiecke je Zone neu; 13 Fassadenzonen
    teilen 4 Rahmen): der zonenunabhaengige Teil von wand_lage (haengt nur von T und dem Rahmen o/d/n ab) einmal je (Modell, Rahmen). Dieselben Rechenschritte wie
    vorher in wand_lage -> BITGLEICH (tools/test_bestand_kasten_wand.py Teil 6). -> (A, nn, u_min, u_max, z_max, z_min, W)."""
    o = np.asarray(geo["o"], float); d = np.asarray(geo["d"], float); n_ = np.asarray(geo["n"], float)
    A, nn, U, Zz, W = _wand_kenn(T, o, d, n_, na)
    return A, nn, U.min(1), U.max(1), Zz.max(1), Zz.min(1), W


def wand_lage(T, geo, streifen=(0.2, 1.5), w_max=3.0, n_min=0.8, flaeche_min=0.5, basis=None):
    """Wandlage (w im Fassadenrahmen) eines Modells NEBEN einer Fassadenzone: flaechengewichteter Median von w der Frontflaechen (Normale . n >= n_min), die die
    Streifen links/rechts der Zone (u0 - 1,5 .. u0 - 0,2 und u1 + 0,2 .. u1 + 1,5) in u und den Zonenbereich in z ueberlappen, |w| <= w_max.
    T = Dreiecke [n,3,3] in Metern; basis = wand_basis(T, geo) (gleicher Rahmen, Zwischenspeicher je Modell). -> (w, Flaeche) oder (None, Flaeche) bei < flaeche_min m2."""
    import konvergenz as KV
    o = np.asarray(geo["o"], float); d = np.asarray(geo["d"], float); n_ = np.asarray(geo["n"], float)
    kenn = lambda T_: _wand_kenn(T_, o, d, n_)
    A, nn, lo, hi, zmax, zmin, W = basis if basis is not None else wand_basis(T, geo)
    seite = ((hi >= geo["u0"] - streifen[1]) & (lo <= geo["u0"] - streifen[0])) | ((hi >= geo["u1"] + streifen[0]) & (lo <= geo["u1"] + streifen[1]))
    m = (nn >= n_min) & seite & (zmax >= geo["z0"]) & (zmin <= geo["z1"]) & (np.abs(W) <= w_max) & (A > 0)
    # grosse Dreiecke (Wand aus wenigen Dreiecken, Flaeche ueber die ganze Breite) zerteilen; es zaehlt nur das Stueck, dessen MITTE im Streifen liegt
    Tc = T[m]
    if len(Tc):
        E_ = np.array([[o[0] + u_ * d[0] + w_ * n_[0], o[1] + u_ * d[1] + w_ * n_[1]] for u_ in (geo["u0"] - streifen[1], geo["u1"] + streifen[1]) for w_ in (-w_max, w_max)])
        Tc = KV.zerteilen(Tc, [*E_.min(0), geo["z0"]], [*E_.max(0), geo["z1"]], kante=0.1)
    if not len(Tc): return None, 0.0
    A, nn, U, Zz, W = kenn(Tc); uc, zc = U.mean(1), Zz.mean(1)
    seite = ((uc >= geo["u0"] - streifen[1]) & (uc <= geo["u0"] - streifen[0])) | ((uc >= geo["u1"] + streifen[0]) & (uc <= geo["u1"] + streifen[1]))
    m = (nn >= n_min) & seite & (zc >= geo["z0"]) & (zc <= geo["z1"]) & (np.abs(W) <= w_max) & (A > 0)
    fl = float(A[m].sum())
    if fl < flaeche_min: return None, round(fl, 3)
    i = np.argsort(W[m]); c = np.cumsum(A[m][i]) / fl
    return float(W[m][i][np.searchsorted(c, 0.5)]), round(fl, 3)


def kaesten_an_wand(stl_neu, stl_bestand, obj, zonen, max_versatz=1.0):
    """06.12.2026 Befund TOR98 (Kette main1206b, oeffnung_bogen_f00 F1 0,332 -> 0,092; Vorlauf a 'kein Urteil (Zone fehlt)'): der eingefrorene Kasten hat die
    Tiefe w0..w1 um die Rahmenebene, in der die Wand des BESTANDS lag. Liegt die Wand des neuen Modells anders (Nordwand 0,40 m dahinter, naeher an der Wolke),
    schneidet derselbe Kasten nichts (still 'kein Urteil') oder nur einen Splitter (Vorsprung) aus -> falsches Urteil. Darum folgt der Kasten des NEUEN Modells
    der Wand: Versatz = wand_lage(neu) - wand_lage(Bestand) (ohne Bestand-STL: Rahmenebene = Bestandswand, Grund im Bericht), |Versatz| <= max_versatz.
    Nur der Ausschnitt wandert, die Geometrie nicht - eine falsche Wandlage misst weiter die Rueckprojektion (Teil an seinem echten Ort) und lage_gegenprobe.
    Ohne Wand-Beleg (zu wenig Frontflaeche neben der Zone) bleibt der Kasten, mit Grund. Test: tools/test_bestand_kasten_wand.py.
    -> (zonen mit verschobenem geo (Kopie), {zone: dict(versatz, wand_neu, wand_bestand, grund)})."""
    import neben_details as ND
    fk = float(obj.get("stl_massstab", 87)) / 1000.0 if obj.get("stl_einheit_mm", True) else 1.0
    Tn = ND.stl_laden(stl_neu, fk)
    Tb = ND.stl_laden(stl_bestand, fk) if stl_bestand and os.path.exists(stl_bestand) else None
    out, info = {}, {}
    for z, e in zonen.items():
        e2 = dict(e); g = dict(e["geo"]); e2["geo"] = g; out[z] = e2
    # 07.12.2026 LAUFZEIT: Zonen nach Rahmen geordnet abarbeiten, wand_basis je (Modell, Rahmen) einmal (nur EIN Rahmen gleichzeitig im Speicher, ~7 Felder je Dreieck)
    fass = [z for z in out if out[z]["geo"].get("art") == "fassade"]
    rahmen = sorted({_rahmen(out[z]["geo"]) for z in fass})
    reihe = sorted(fass, key=lambda z: (rahmen.index(_rahmen(out[z]["geo"])), fass.index(z)))
    r_akt, bn, bb = None, None, None
    na_n = _wand_na(Tn) if fass else None; na_b = _wand_na(Tb) if fass and Tb is not None else None
    for z in reihe:
        g = out[z]["geo"]
        if _rahmen(g) != r_akt:
            r_akt = _rahmen(g); bn = bb = None; bn = wand_basis(Tn, g, na_n); bb = wand_basis(Tb, g, na_b) if Tb is not None else None   # alte Basis vorher frei
        wn, fn = wand_lage(Tn, g, basis=bn)
        if Tb is not None: wb, fb = wand_lage(Tb, g, basis=bb); qb = f"Bestand-STL ({fb} m2 Frontflaeche)"
        else: wb, fb = 0.0, None; qb = "kein Bestand-STL: Rahmenebene als Bestandswand angenommen"
        if wn is None or wb is None:
            info[z] = dict(versatz=0.0, wand_neu=wn, wand_bestand=wb, grund=f"kein Wand-Beleg neben der Zone (neu {fn} m2, Bestand {fb} m2 Frontflaeche) - Kasten unveraendert"); continue
        v = wn - wb
        if abs(v) > max_versatz:
            info[z] = dict(versatz=0.0, wand_neu=round(wn, 3), wand_bestand=round(wb, 3), grund=f"Wandversatz {v:+.2f} m > {max_versatz} m - Kasten unveraendert (Lagefehler, nicht Ausschnitt)"); continue
        g["w0"] = float(g["w0"]) + v; g["w1"] = float(g["w1"]) + v
        info[z] = dict(versatz=round(v, 3), wand_neu=round(wn, 3), wand_bestand=round(wb, 3), grund=qb)
    return out, {z: info[z] for z in fass if z in info}                                 # Reihenfolge wie vorher (Zonenreihenfolge)


TEILFOTOS_AN = os.environ.get("RCPARK_TOR_TEILFOTOS", "1") != "0"


def teil_fotos_arg(td, fotos_z):
    """04.12.2026 LAUFZEIT (Kette 1130d: bestand_tor 9,7 + endmodell_tor 9,6 min, GPU-Raster je Foto aller Zonen): teil_fotoform --teil_fotos = jede Zone
    nur in IHREN Fotos rastern/messen (vorher jede Zone in der Vereinigung aller Fotos, danach weggefiltert). ERGEBNISGLEICH je Zone und Foto
    (tools/test_teil_fotoform_gpu.py 1c: --teil_fotos == voller Lauf eingeschraenkt; Beleg echte Daten im Logbuch Laufzeit 04.12.). Schalter RCPARK_TOR_TEILFOTOS=0.
    04.12.2026 13:40 (Befund Ursache-Agent 1204a: die Datei lag in td = Bestand-Zonenordner der Gegenprobe -> Fingerabdruck "STAND NICHT GESCHLOSSEN"):
    die Zuordnung geht NIE in td (kann ein eingefrorener Bestand sein), sondern in eine eigene Arbeitsdatei (RCPARK_TMP / Datenplatte), die
    teil_fotos_weg() nach dem Aufruf loescht. td bleibt Parameter (Aufrufer unveraendert), wird nicht beschrieben (test_bestand_tor_buendel Teil 6)."""
    if not TEILFOTOS_AN: return []
    import tempfile
    tdir = os.environ.get("RCPARK_TMP") or ("/media/oem/scan/rc-park_tmp" if os.path.isdir("/media/oem/scan/rc-park_tmp") else None)
    fd, p = tempfile.mkstemp(prefix="teil_fotos_", suffix=".json", dir=tdir)
    with os.fdopen(fd, "w") as f_: json.dump({z: list(ff) for z, ff in fotos_z.items()}, f_)
    return ["--teil_fotos", p]


def teil_fotos_weg(arg):
    """Arbeitsdatei aus teil_fotos_arg nach dem teil_fotoform-Aufruf entfernen."""
    if "--teil_fotos" in arg:
        try: os.remove(arg[arg.index("--teil_fotos") + 1])
        except OSError: pass


def messen(obj_pfad, td, stl, fotos_z, bereich_von=None):
    """teil_fotoform -> {zone: {foto: f1}}, je Zone nur auf IHREM Fotosatz.
    25.11.2026 (Kette 1122zd: bestand_tor 42 min, 22 Fotosatz-Gruppen fuer 28 Zonen, je Gruppe ein teil_fotoform-Aufruf ~114 s - dasselbe Foto wurde fuer jede Gruppe neu
    gerendert): EIN Aufruf mit allen Zonen und der Vereinigung der Fotos, danach je Zone auf ihren Satz gefiltert. ERGEBNISGLEICH: Praezision/Recall eines Teils je Foto
    haengen nur von Foto, Gesamtmodell (Verdeckung) und diesem Teil ab (mk/fk/dF/dM aus dem ganzen Bild, Sichtmaske je Teil, Ausschnittrand >= Kappe + 30 px) - nicht
    davon, welche Teile mitgemessen werden (tools/test_bestand_tor_buendel.py vergleicht beide Wege). RCPARK_BESTAND_EINZELN=1 = alter Weg je Gruppe."""
    import teil_fotoform as TF
    gruppen = {}
    for z, ff in fotos_z.items(): gruppen.setdefault(tuple(ff), []).append(z)
    out = {}
    if os.environ.get("RCPARK_BESTAND_EINZELN") == "1":
        for ff, zz in gruppen.items():
            if not ff: continue
            arg = [obj_pfad, "--teile_dir", td, "--nur", ",".join(zz), "--fotos", ",".join(ff), "--stl", stl] + (["--bereich_von", bereich_von] if bereich_von else [])
            out.update(zonen_f1(TF.main(arg), set(zz)))
        return out
    zz = [z for z, ff in fotos_z.items() if ff]; alle = []
    for z in zz:
        alle += [f for f in fotos_z[z] if f not in alle]
    if not zz: return out
    arg = [obj_pfad, "--teile_dir", td, "--nur", ",".join(zz), "--fotos", ",".join(alle), "--stl", stl] + (["--bereich_von", bereich_von] if bereich_von else [])
    arg += teil_fotos_arg(td, {z: fotos_z[z] for z in zz})
    try: M_ = TF.main(arg)
    finally: teil_fotos_weg(arg)
    for z, v in zonen_f1(M_, set(zz)).items():
        v = {f: x for f, x in v.items() if f in set(fotos_z[z])}
        if v: out[z] = v
    return out


def bestand_lesen(p):
    try: return json.load(open(p))
    except Exception: return None


def bestand_schreiben(p, alt, neu, fotos_z, stl, td, objekt, quelle, geos=None, stand=None):
    """Bestand fortschreiben: Zonenwerte, Fotosatz, STL + Zonen-STLs auf die Datenplatte (Zeitstempel-Ordner, alte bleiben)."""
    z_ = time.strftime("%Y-%m-%d_%H%M"); dd = os.path.join(DATEN_WURZEL, objekt, z_)
    try:
        os.makedirs(dd, exist_ok=True); shutil.copy2(stl, os.path.join(dd, os.path.basename(stl)))
        if td and os.path.isdir(td): shutil.copytree(td, os.path.join(dd, "zonen"), dirs_exist_ok=True)
        ablage = dd
    except OSError as e: ablage = f"nicht abgelegt: {e}"
    B = dict(alt or {}); B.setdefault("zonen", {}); B["verlauf"] = (B.get("verlauf") or [])[-20:]
    for z, v in neu.items():
        e = dict(B["zonen"].get(z) or {}); e.update(f1=v, fotos=fotos_z.get(z) or sorted(v), seit=z_)
        if (geos or {}).get(z): e["geo"] = geos[z]
        B["zonen"][z] = e
    B.update(objekt=objekt, stl_sha=sha(stl), stl_ablage=ablage, zeit=z_, quelle=quelle); B["verlauf"].append(dict(zeit=z_, stl_sha=B["stl_sha"], quelle=quelle, **({"code": stand} if stand else {})))
    if stand: B["code"] = stand                                                    # 28.11.2026: Codestand der Bestwerte (Zonen-F1) - siehe code_hinweis()
    os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(B, open(p, "w"), indent=1, ensure_ascii=False)
    return B


def eingang_lesen(od, ebenen_json):
    """EINGANGS-TOR (24.11.2026, P3 PLAN_HANDMODELL_IN_KETTE): Belegdichte je Bauteilzone, bevor gebaut wird - Kantenpunkte je Ebene (ebenen.json 'punkte')
    und Frontpunkte je Vorbau (audit/ebenen_masse.json 'punkte_front'). Rueckfall 1122: f00_vb0 punkte_front 40 902 (1120) -> 11 573 (06:18) -> 2430 (abends)."""
    out = {}
    try:
        for e in json.load(open(ebenen_json)).get("ebenen") or []:
            if e.get("punkte") is not None: out[f"{e['id']}:kantenpunkte"] = int(e["punkte"])
    except Exception: pass
    try:
        for k, v in json.load(open(os.path.join(od, "audit", "ebenen_masse.json"))).items():
            if isinstance(v, dict) and v.get("punkte_front") is not None: out[f"{k}:punkte_front"] = int(v["punkte_front"])
    except Exception: pass
    return out


# ---------------------------------------------------------------- GUT-GEGEN-SCHLECHT-DIFF (25.11.2026)
# Anlass (modelle/ERKENNTNISSE.md 25.11. 'Dokumentierte Ursache war falsch'): die Galerie 1122 war schlechter als 1120; die ins Logbuch geschriebene Ursache
# ('Galerie-Fotos fehlen in kam_wahl') galt fuer 1120 genauso. Die echte Ursache zeigte erst der Vergleich DERSELBEN Messgroessen gut gegen schlecht: Kameras der
# Vorbau-Ebene hinter der Ebene 52 von 104 (1122) gegen 30 von 80 (1120), Kantenpunkte 25 213 gegen 46 552, Frontpunkte 14 044 gegen 40 902, Konsolen 5 gegen 6.
# Darum je Lauf und je Ebene/Vorbau automatisch: Eingang (Kameras, davon hinter der Ebene, Referenzfotos mit Punkten, Kanten-/Front-/Seitenpunkte) + gemessene Masse
# gegen den Bestand -> audit/bestand_diff.json + Worte-Zeile 'schlechter als Bestand: ...'. ROT (Rueckschritt): Zaehlwert unter der Haelfte des Bestwerts (wie das
# Eingangs-Tor), Kameraanteil/-zahl hinter der Ebene > K_HINTER x Bestwert, Mass-Sprung groesser als die Toleranz, Bestwert vorhanden aber Groesse NICHT GEMESSEN.
K_HINTER = 1.5          # Nutzervorgabe 25.11.: Kameraanteil hinter der Ebene > 1,5 x Bestwert = rot
HINTER_SOCKEL = dict(anteil=0.05, kameras=2)    # ANNAHME: kleiner Sockel, damit ein Bestwert 0 nicht jede einzelne Kamera rot macht
MASS_TOL_MIN = 0.10     # m, ANNAHME: Mindesttoleranz fuer Kasten-z/Breite/Strebenfuss (Kantenlinien im 2-cm-Raster, Linienwahl +-1 Linie); Ausladung: Tauschtest-Toleranz (Fotohaelften)
MASSE = (("ausladung", ("ausladung",)), ("kasten_z_unten", ("kasten", "z_unten")), ("kasten_z_oben", ("kasten", "z_oben")), ("breite", ("kasten", "breite")),
         ("konsolen", ("konsolen", "anzahl")), ("konsolen_z", ("konsolen", "z_unten")), ("streben_z_fuss", ("streben", "z_fuss")))


def _tief(v, pfad):
    for k in pfad:
        if not isinstance(v, dict): return None
        v = v.get(k)
    return v


def kameras_je_ebene(ebenen_json, daten):
    """Je Ebene (ebenen.json, sweep.npz 'fotos'/'ref') + Kamerazentren (<daten>/kanten/kam.json 'C'): Kameras im Satz, davon HINTER der Ebene (Zentrum w < w_Ebene, gleiche
    Rechnung wie ebenen_bauplan: w = (C_xy - o) . n), Referenzfotos mit Punkten. -> (zaehl {id:kameras_mit_punkten}, hinter {id:hinter_anteil, id:kameras_hinter}, info {id:kameras})."""
    zaehl, hinter, info = {}, {}, {}
    try: E = json.load(open(ebenen_json)).get("ebenen") or []
    except Exception: return zaehl, hinter, info
    K = None
    try: K = json.load(open(os.path.join(daten, "kanten", "kam.json"))) if daten else None
    except Exception: K = None
    for e in E:
        sw = e.get("sweep")
        if not (sw and os.path.exists(sw)): continue
        try: Z = np.load(sw); fo = [str(f) for f in Z["fotos"]] if "fotos" in Z.files else []; ref = Z["ref"].astype(int) if "ref" in Z.files else None
        except Exception: continue
        if not fo: continue
        info[f"{e['id']}:kameras"] = len(fo)
        if ref is not None and len(ref): zaehl[f"{e['id']}:refs_mit_punkten"] = int((np.bincount(ref[ref >= 0], minlength=len(fo)) > 0).sum())
        if K is not None and e.get("o") and e.get("n"):
            C = np.array([K[f]["C"] for f in fo if f in K and K[f].get("C") is not None], float)
            if len(C):
                w = (C[:, :2] - np.array(e["o"], float)) @ np.array(e["n"], float); nh = int((w < float(e.get("w", 0.0))).sum())
                hinter[f"{e['id']}:kameras_hinter"] = nh; hinter[f"{e['id']}:hinter_anteil"] = round(nh / len(C), 4)
    return zaehl, hinter, info


def masse_lesen(od):
    """Gemessene Masse je Vorbau aus audit/ebenen_masse.json (+ Toleranz der Ausladung aus ihrem Tauschtest-Block) und Tiefe zwischen Wand und Front (Streben-Punkte).
    -> (masse {vb:groesse: wert}, tol {vb:groesse: m}, zaehl {vb:punkte_zwischen})."""
    M, T, Zl = {}, {}, {}
    try: J = json.load(open(os.path.join(od, "audit", "ebenen_masse.json")))
    except Exception: return M, T, Zl
    for vb, v in (J or {}).items():
        if not isinstance(v, dict): continue
        for nm, pf in MASSE:
            x = _tief(v, pf)
            if x is not None: M[f"{vb}:{nm}"] = x
        t_ = _tief(v, ("tauschtest", "ausladung", "toleranz"))
        if t_ is not None: T[f"{vb}:ausladung"] = float(t_)
        pz = _tief(v, ("streben", "punkte_zwischen"))
        if pz is not None: Zl[f"{vb}:punkte_zwischen"] = int(pz)
    return M, T, Zl


VORDACH_MASSE = ("z_traufe", "z_anschluss", "w_traufe")
VORDACH_TEXT_MASS = {"anschluss": "z_anschluss", "traufe": "z_traufe", "ausladung": "w_traufe"}     # Beschriftung im 'annahme'-Text -> Massname


def vordach_masse(od):
    """07.12.2026 TOR124 (Vordach Nord-Galerie 3,2 m flacher seit main1207b, kein Tor rot): Vordach-Gestaltmasse je Vorbau-Gruppe aus audit/vorbauten_auto.json
    (galerie.vordach: z_traufe, z_anschluss, w_traufe) -> Mass-Sprung gegen den Bestand wie die ebenen_masse; dazu die HERKUNFT: ein Abschnitt des 'annahme'-Textes
    mit 'ANNAHME' (vorbauten_bauplan: Anschluss ohne bestaetigte Fotokante = Formel 0,6 x Ausladung) = Gestaltmass ohne Fotokante (SPEC_GESTALT_AUS_FOTOKANTEN).
    -> (masse {f<id>_vb<i>:vordach_<mass>: wert}, annahme {gleicher Schluessel: Text})."""
    M, A = {}, {}
    try: J = json.load(open(os.path.join(od, "audit", "vorbauten_auto.json")))
    except Exception: return M, A
    for Fa in (J or {}).get("fassaden") or []:
        for i, g in enumerate(Fa.get("gruppen") or []):
            V = ((g or {}).get("galerie") or {}).get("vordach") if isinstance(g, dict) else None
            if not isinstance(V, dict): continue
            vb = f"{Fa.get('id')}_vb{i}"
            for nm in VORDACH_MASSE:
                if isinstance(V.get(nm), (int, float)): M[f"{vb}:vordach_{nm}"] = float(V[nm])
            for teil in str(V.get("annahme") or "").split(";"):
                if "ANNAHME" not in teil: continue
                kopf = teil.strip().split(":", 1)[0].strip().lower()
                A[f"{vb}:vordach_{VORDACH_TEXT_MASS.get(kopf, kopf.replace(' ', '_') or 'gestalt')}"] = teil.strip()[:200]
    return M, A


def eingang_voll(od, ebenen_json, daten):
    """Alle Eingangs- und Massgroessen dieses Laufs: zaehl (Bestwert = Maximum, Halbierungs-Regel), hinter (Bestwert = Minimum, K_HINTER-Regel), masse (+ tol), info (nur Bericht),
    annahme (07.12.2026 TOR124: Gestaltmasse, die als ANNAHME statt aus Fotokanten kamen -> rot)."""
    zaehl = dict(eingang_lesen(od, ebenen_json)); z2, hinter, info = kameras_je_ebene(ebenen_json, daten); zaehl.update(z2)
    M, T, Zl = masse_lesen(od); zaehl.update(Zl)
    Mv, Av = vordach_masse(od); M.update(Mv)
    return dict(zaehl=zaehl, hinter=hinter, masse=M, tol=T, info=info, annahme=Av)


def mass_toleranz(k, tol_neu, tol_best):
    """Ausladung: groessere der beiden Tauschtest-Toleranzen (Fotohaelften), sonst MASS_TOL_MIN; Zaehlmasse (konsolen): exakt (0)."""
    if k.endswith(":konsolen"): return 0.0
    t = [x for x in (tol_neu.get(k), tol_best.get(k)) if x is not None]
    return max(t + [0.05]) if k.endswith(":ausladung") and t else MASS_TOL_MIN


def bestand_diff(B, EV, anteil=0.5, k_hinter=K_HINTER, stand=None):
    """GUT-GEGEN-SCHLECHT je Zone/Ebene gegen den Bestand. B = bestand.json ('eingang' Maxima, 'eingang_min' Minima, 'eingang_masse' {werte, tol} des besten Stands),
    EV = eingang_voll(). -> dict(diff {groesse: dict(best, neu, d, urteil, regel)}, schlechter [Worte], rot [Zeilen 'EINGANG ...']).
    stand = code_stand() des Laufs: rote Zeilen, deren Bestwert (B['eingang_herkunft']) aus einem Code stammt, der nicht in diesem Stand ist, bekommen den Zusatz
    '[Bestwert aus Code ... - nicht in diesem Code-Stand ...]' (28.11.2026, Kette 1127b; gleiche Worte wie eingang_urteil)."""
    B = B or {}; bz, bh = B.get("eingang") or {}, B.get("eingang_min") or {}; BM = B.get("eingang_masse") or {}; bm, bt = BM.get("werte") or {}, BM.get("tol") or {}
    D, schl, rot = {}, [], []; her = B.get("eingang_herkunft") or {}
    def setze(k, best, neu, urteil, regel, wort=None, nan=None):
        D[k] = dict(best=best, neu=neu, d=(round(float(neu) - float(best), 4) if isinstance(neu, (int, float)) and isinstance(best, (int, float)) else None), urteil=urteil, regel=regel)
        if urteil in ("schlechter", "NICHT GEMESSEN"):
            z = f"EINGANG {k} {best}->{neu}" if urteil == "schlechter" else MW.zeile(f"EINGANG {k}", f"{nan}, Bestwert {best}" if nan and best is not None else nan or f"Bestwert {best}"); h = her.get(k)
            if stand is not None and h and not code_enthalten(h, stand):
                z += f" [Bestwert aus Code {h.get('wurzel')} @{str(h.get('commit'))[:9]} ({h.get('zeit')}) - nicht in diesem Code-Stand {stand.get('wurzel')} @{str(stand.get('commit'))[:9]}]"
            schl.append(wort or f"{k} {best} -> {neu}"); rot.append(z)
    def ungemessen(k, best, neu, *weitere):   # 04.12.2026 Klasse NaN: NaN/inf in neu, Bestwert oder Toleranz -> jeder Vergleich False -> frueher still 'gleich'/'weniger'
        f = next((f"{n} {MW.art(x)}" for n, x in (("neu", neu), ("Bestwert", best)) + weitere if MW.endlich(x) is None), None)
        if f: setze(k, best if MW.endlich(best) is not None else None, None, "NICHT GEMESSEN", f"{f} - nicht vergleichbar = rot", f"{k} nicht gemessen ({f})", nan=f)
        return bool(f)
    for k, best in sorted(bz.items()):
        neu = EV["zaehl"].get(k)
        if neu is None: setze(k, best, None, "NICHT GEMESSEN", "Bestwert vorhanden, Groesse fehlt in diesem Lauf", f"{k} nicht gemessen (Bestand {best})"); continue
        if ungemessen(k, best, neu): continue
        u = "schlechter" if best and neu < anteil * float(best) else "gleich/besser" if neu >= float(best) else "weniger (ueber der Haelfte)"
        setze(k, best, neu, u, f"Zaehlwert < {anteil:g} x Bestwert = rot", f"{k} {int(best)} -> {int(neu)} (unter der Haelfte)")
    for k, neu in sorted(EV["zaehl"].items()):
        if k not in bz: setze(k, None, neu, "neu", "kein Bestwert")
    for k, best in sorted(bh.items()):
        neu = EV["hinter"].get(k)
        if neu is None: setze(k, best, None, "NICHT GEMESSEN", "Bestwert vorhanden, Kameralage fehlt in diesem Lauf", f"{k} nicht gemessen (Bestand {best})"); continue
        if ungemessen(k, best, neu): continue
        sockel = HINTER_SOCKEL["anteil"] if k.endswith(":hinter_anteil") else HINTER_SOCKEL["kameras"]
        sch = float(neu) > k_hinter * float(best) + sockel
        wort = (f"{k.split(':')[0]}: Kameras hinter der Ebene {neu:.0%} statt {best:.0%}" if k.endswith(":hinter_anteil") else f"{k.split(':')[0]}: {int(neu)} statt {int(best)} Kameras hinter der Ebene")
        setze(k, best, neu, "schlechter" if sch else "gleich/besser" if neu <= best else "mehr (unter der Grenze)", f"> {k_hinter:g} x Bestwert + {sockel} = rot", wort)
    for k, neu in sorted(EV["hinter"].items()):
        if k not in bh: setze(k, None, neu, "neu", "kein Bestwert")
    for k, best in sorted(bm.items()):
        neu = EV["masse"].get(k); t = mass_toleranz(k, EV.get("tol") or {}, bt)
        if neu is None: setze(k, best, None, "NICHT GEMESSEN", "Bestmass vorhanden, im Lauf nicht gemessen", f"{k} nicht gemessen (Bestand {best})"); continue
        if ungemessen(k, best, neu, ("Toleranz", t)): continue
        sp = abs(float(neu) - float(best)) > t + 1e-9
        setze(k, best, neu, "schlechter" if sp else "gleich", f"|d| > {t:g} = Mass-Sprung" + (" (Anzahl exakt)" if t == 0 else ""), f"{k} {best} -> {neu} (Sprung {float(neu) - float(best):+.2f}, Toleranz {t:g})")
    for k, neu in sorted(EV["masse"].items()):
        if k not in bm: setze(k, None, neu, "neu", "kein Bestmass")
    for k, txt in sorted((EV.get("annahme") or {}).items()):     # 07.12.2026 TOR124: Gestaltmass als ANNAHME - unabhaengig vom Bestand rot (kein Bestmass = kein Freibrief)
        neu = EV["masse"].get(k); D[k + "#herkunft"] = dict(best=None, neu=neu, d=None, urteil="ANNAHME", regel="Gestaltmass ohne Fotokante (ANNAHME) = rot")
        schl.append(f"{k} {neu} ist ANNAHME statt Fotokante"); rot.append(f"EINGANG {k} = {neu}: Gestalt aus ANNAHME statt Fotokante ({txt[:140]})")
    for k, v in sorted((EV.get("info") or {}).items()): D.setdefault(k, dict(best=None, neu=v, d=None, urteil="info", regel="nur Bericht (mehr Kameras ist nicht besser)"))
    return dict(diff=D, schlechter=schl, rot=rot)


def bestwerte_fortschreiben(B, EV, masse_auch=False, stand=None):
    """Bestwerte: Zaehlwerte = Maximum, Kameras hinter = Minimum (ein Rueckfall verdeckt den Bestwert nie); Masse nur, wenn der Stand als Bestand angelegt/fortgeschrieben wird.
    stand (code_stand()): je neu erreichtem Zaehl-Maximum die Herkunft (Code-Stand, Zeit) in B['eingang_herkunft'] (eingang_fortschreiben)."""
    if stand is not None: eingang_fortschreiben(B, EV["zaehl"], stand)
    B["eingang"] = {k: max(int(v), int((B.get("eingang") or {}).get(k) or 0)) for k, v in {**(B.get("eingang") or {}), **EV["zaehl"]}.items()}
    B["eingang_min"] = {k: min(float(v), float((B.get("eingang_min") or {}).get(k, v))) for k, v in {**(B.get("eingang_min") or {}), **EV["hinter"]}.items()}
    if masse_auch and EV["masse"]: B["eingang_masse"] = dict(werte=dict(EV["masse"]), tol=dict(EV.get("tol") or {}), zeit=time.strftime("%Y-%m-%d_%H%M"))
    return B


def diff_schreiben(pfad, Dd, gegen=None):
    os.makedirs(os.path.dirname(os.path.abspath(pfad)), exist_ok=True)
    zeile = "schlechter als Bestand: " + ("; ".join(Dd["schlechter"]) if Dd["schlechter"] else "nichts")
    J = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), zeile=zeile, schlechter=Dd["schlechter"], rot=Dd["rot"], diff=Dd["diff"])
    if gegen is not None: J["gegen_lauf"] = gegen
    json.dump(J, open(pfad, "w"), indent=1, ensure_ascii=False); print(zeile)
    if gegen is not None: print(f"schlechter als {gegen['lauf']}: " + ("; ".join(gegen["schlechter"]) if gegen["schlechter"] else "nichts"))
    return J


def gegen_lauf(od_ref, daten_ref, EV):
    """Direkter Gut-gegen-Schlecht-Vergleich mit einem anderen Lauf (z. B. modelle/schwabentor-1120): dessen Werte als 'Bestand' (Zaehl-/Kamera-/Masswerte) - nur Bericht."""
    ej = os.path.join(daten_ref, "ebenen", "ebenen.json"); R = eingang_voll(od_ref, ej, daten_ref)
    Bp = dict(eingang=R["zaehl"], eingang_min=R["hinter"], eingang_masse=dict(werte=R["masse"], tol=R["tol"]))
    Dd = bestand_diff(Bp, EV); return dict(lauf=os.path.basename(od_ref), schlechter=Dd["schlechter"], diff=Dd["diff"])


def code_stand(wurzel=R0):
    """Code, mit dem dieser Lauf rechnet: Repo-Wurzel der Werkzeuge + HEAD (None ohne git)."""
    try: c = subprocess.run(["git", "-C", wurzel, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=20).stdout.strip() or None
    except Exception: c = None
    return dict(wurzel=os.path.realpath(wurzel), commit=c)


def code_enthalten(alt, stand, wurzel=R0):
    """Ist der Code-Stand 'alt' (Herkunft eines Bestwerts) im laufenden Stand enthalten? Gleiche Wurzel+Commit oder Commit ist Vorfahr von HEAD."""
    if not alt or not alt.get("commit"): return True                                   # Herkunft unbekannt (Altbestand) -> kein Hinweis
    if alt.get("commit") == stand.get("commit") and alt.get("wurzel") == stand.get("wurzel"): return True
    if not stand.get("commit"): return False
    try: return subprocess.run(["git", "-C", wurzel, "merge-base", "--is-ancestor", alt["commit"], stand["commit"]], capture_output=True, timeout=20).returncode == 0
    except Exception: return False


def eingang_urteil(best, neu, anteil=0.5, herkunft=None, stand=None):
    """Abfall unter 'anteil' x Bestwert (Nutzervorgabe 'Abfall > Haelfte') = rot. -> Liste 'EINGANG <zone>:<groesse> alt->neu'.
    28.11.2026 (Kette 1127b, Exit 6): die Bestwerte f01/f02/f03_wand stammten aus Laeufen mit Code merge_probe34 (Kamerawahl je Zone 36f69b8e7, nie auf main);
    der Lauf von main rechnete die Ebenen nach altem Weg -> Zusatz '[Bestwert aus Code ... - nicht in diesem Code-Stand]' nennt die Ursache gleich mit."""
    out = []
    for k, v in sorted(neu.items()):
        if not (best.get(k) and v < anteil * float(best[k])): continue
        z = f"EINGANG {k} {int(best[k])}->{int(v)}"; h = (herkunft or {}).get(k)
        if stand is not None and h and not code_enthalten(h, stand):
            z += f" [Bestwert aus Code {h.get('wurzel')} @{str(h.get('commit'))[:9]} ({h.get('zeit')}) - nicht in diesem Code-Stand {stand.get('wurzel')} @{str(stand.get('commit'))[:9]}]"
        out.append(z)
    return out


def eingang_fortschreiben(B_, EIN, stand):
    """Bestwerte = Maximum; je neu erreichtem Maximum die Herkunft (Code-Stand, Zeit) mitschreiben."""
    alt = B_.get("eingang") or {}; her = B_.setdefault("eingang_herkunft", {})
    for k, v in EIN.items():
        if int(v) > int(alt.get(k) or 0) or (k not in her and int(v) == int(alt.get(k) or -1)): her[k] = dict(wert=int(v), zeit=time.strftime("%Y-%m-%d %H:%M"), **stand)
    B_["eingang"] = {k: max(int(v), int(alt.get(k) or 0)) for k, v in {**alt, **EIN}.items()}
    return B_


def code_hinweis(B, stand, herkunft_rs=()):
    """28.11.2026 (Kette 1128e/f aus main ohne Integrationszweig merge-1128, ~2 h verloren): Codestand des Bestands gegen den des Laufs.
    -> Hinweistext (leer = Bestand-Code im Lauf enthalten). Ein Codestand-Unterschied ist die ERSTE Ursache, die eine Rueckschrittmeldung nennen muss."""
    bc = (B or {}).get("code")
    if bc and bc.get("commit") and not code_enthalten(bc, stand):
        return (f"Lauf ohne Commit {bc['commit'][:9]} des Bestands ({bc.get('wurzel')}) - Lauf rechnet mit {stand.get('wurzel')} @{str(stand.get('commit'))[:9]}; "
                f"zuerst Codestand angleichen (git merge-base --is-ancestor {bc['commit'][:9]} HEAD, tools/zweige_inventur.py), dann erst Bauteil-Ursache suchen")
    if herkunft_rs: return "Eingangs-Bestwerte aus fremdem Codestand (siehe [Bestwert aus Code ...]) - zuerst Codestand angleichen"
    if B and not bc: return "Bestand ohne Codestand (vor 28.11.2026 angelegt) - Herkunft der Zonen-F1 unbekannt; beim naechsten Fortschreiben wird sie mitgeschrieben"
    return ""


def main(argv=None):
    """Arbeitsordner (Zonen-STLs) lebt bis zum Ende von main und wird danach IMMER entfernt (auch bei Ausnahme/SIGTERM); bestand_schreiben kopiert ihn vorher in die Ablage."""
    global _ARBEIT
    import contextlib
    with contextlib.ExitStack() as _ARBEIT:
        return _main(argv)


_ARBEIT = None


def _main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--stl"); ap.add_argument("--bestand"); ap.add_argument("--aus")
    ap.add_argument("--anlegen", action="store_true", help="Bestand aus --stl anlegen/ueberschreiben (ohne Vergleich) - nur fuer einen nachweislich guten Stand")
    ap.add_argument("--messung", help="teil_fotoform-Bericht des neuen Stands (statt GPU-Messung; Tests)"); ap.add_argument("--teile_dir")
    ap.add_argument("--messung_gegenprobe", help="Tests: {'alt': Bericht, 'neu': Bericht} der Gegenprobe im vereinigten Bereich (statt GPU)")
    ap.add_argument("--daten", help="Datenordner des Objekts (Fassadenrahmen; Standard /media/oem/scan/rc-park_daten/<objekt>)"); ap.add_argument("--fotos", type=int, default=8)
    ap.add_argument("--k", type=float, default=2.0, help="Rauschfaktor (Standardfehler der gepaarten Differenz)"); ap.add_argument("--min_fotos", type=int, default=3)
    ap.add_argument("--ebenen", help="ebenen.json fuer das Eingangs-Tor (Standard <daten>/ebenen/ebenen.json)")
    ap.add_argument("--nur_eingang", action="store_true", help="nur Eingangs-/Massdiff gegen den Bestand (CPU, Sekunden) -> audit/bestand_diff.json; keine Zonen-F1")
    ap.add_argument("--diff_aus", help="Standard audit/bestand_diff.json"); ap.add_argument("--gegen", help="objekt.json eines anderen (guten) Laufs: zusaetzlicher Gut-gegen-Schlecht-Vergleich (nur Bericht)")
    ap.add_argument("--gegen_daten", help="Datenordner des --gegen-Laufs (Standard /media/oem/scan/rc-park_daten/<name>)")
    ap.add_argument("--nur_zonen", help="Komma-Liste von Zonen-Praefixen (TEILBAU, tools/bauteil_schleife.py): nur diese Zonen messen und urteilen")
    ap.add_argument("--max_fotos", type=int, default=0, help="nur mit --teilbau (Kurzkette): die ersten N Fotos des eingefrorenen Fotosatzes je Zone messen (0 = alle)")
    ap.add_argument("--teilbau", help="TEILBAU-Marke (Bauteil): Bestand/Bestwerte werden NIE fortgeschrieben, Berichte tragen 'teilbau' (merge_sperre wertet sie nie als vollen Lauf)")
    a = ap.parse_args(argv)
    wahl_ = (lambda z: any(z.startswith(p_) for p_ in a.nur_zonen.split(",") if p_)) if a.nur_zonen is not None else (lambda z: True)
    TB_ = dict(bauteil=a.teilbau, zonen=a.nur_zonen, hinweis="TEILBAU - kein Ersatz fuer den vollen Lauf") if a.teilbau else None
    op = os.path.abspath(a.objekt); od = os.path.dirname(op); objekt = os.path.basename(od); obj = json.load(open(op))
    stl = a.stl or os.path.join(R0, obj.get("stl") or f"modelle/stl/{objekt}_1-87.stl")
    bp = a.bestand or os.path.join(od, "bestand", "bestand.json"); aus = a.aus or os.path.join(od, "audit", "bestand_tor.json")
    a.daten = a.daten or os.path.join("/media/oem/scan/rc-park_daten", objekt)
    B = bestand_lesen(bp)
    EV = eingang_voll(od, a.ebenen or os.path.join(a.daten, "ebenen", "ebenen.json"), a.daten); EIN = EV["zaehl"]
    STAND = code_stand()                                                             # 28.11.2026: Codestand des Laufs (Herkunft der Bestwerte, code_hinweis)
    DD = bestand_diff(B, EV, stand=STAND); ein_rs = list(DD["rot"])                                  # 25.11.2026: Eingangs-Tor + Gut-gegen-Schlecht-Diff (Kameras hinter der Ebene, Masse, NICHT GEMESSEN)
    GL = None
    if a.gegen:
        try: GL = gegen_lauf(os.path.dirname(os.path.abspath(a.gegen)), a.gegen_daten or os.path.join("/media/oem/scan/rc-park_daten", os.path.basename(os.path.dirname(os.path.abspath(a.gegen)))), EV)
        except Exception as ex: GL = dict(lauf=a.gegen, schlechter=[f"Vergleich nicht moeglich ({type(ex).__name__}: {ex})"], diff={})
    dp_ = a.diff_aus or os.path.join(od, "audit", "bestand_diff.json"); diff_schreiben(dp_, DD, GL)
    if TB_: J_ = json.load(open(dp_)); J_["teilbau"] = TB_; json.dump(J_, open(dp_, "w"), indent=1, ensure_ascii=False)
    if a.nur_eingang:
        if B is not None and not TB_: bestwerte_fortschreiben(B, EV, stand=STAND); json.dump(B, open(bp, "w"), indent=1, ensure_ascii=False)
        for r in ein_rs: print("BESTAND RUECKSCHRITT: " + r, flush=True)
        return RC_RUECKSCHRITT if ein_rs else (0 if B is not None else 2)
    td = a.teile_dir
    geos = {}; KWV = {}
    if a.messung:
        neu = zonen_f1(json.load(open(a.messung))); fotos_z = {z: sorted(v) for z, v in neu.items()}
    else:
        Z_ = zonen_einfrieren(od, a.daten, a.fotos)                                   # Erkennung dieses Laufs
        if not a.anlegen:                                                             # eingefrorene Zonen des Bestands haben Vorrang (gleicher Kasten, gleicher Fotosatz)
            import zonen_namen_pruefen as ZN                                          # 29.11.2026: Zuordnung ueber den KASTEN, nicht den Namen (fenster_f03 = zwei Fenster)
            Z_, umb_ = ZN.zonen_zuordnen(Z_, (B or {}).get("zonen") or {})
            for z0_, z1_ in umb_.items(): print(f"Zone {z0_} -> {z1_} (Zuordnung ueber den Kasten)")
        Z_ = {z: e for z, e in Z_.items() if wahl_(z)}                               # --nur_zonen (Teilbau)
        if B and not a.anlegen:                                                       # 06.12.2026 TOR98: Kastentiefe folgt der Wand des neuen Modells
            ab_ = B.get("stl_ablage") or ""
            stl_b0 = next((os.path.join(ab_, f) for f in sorted(os.listdir(ab_)) if f.endswith(".stl")), None) if os.path.isdir(ab_) else None
            Z_, KWV = kaesten_an_wand(stl, stl_b0, obj, Z_)
            for z_, e_ in sorted(KWV.items()):
                if e_["versatz"] or "unveraendert" in e_["grund"]: print(f"  Kasten {z_}: w-Versatz {e_['versatz']:+.3f} m (Wand neu {e_['wand_neu']}, Bestand {e_['wand_bestand']}) - {e_['grund']}")
        if not td: td = _ARBEIT.enter_context(__import__("pfade").arbeitsordner("bestand_zonen_"))   # 29.11.2026: Datenplatte + immer aufraeumen (vorher /tmp, liegengeblieben)
        nt = teile_ausschneiden(stl, obj, Z_, td)
        print(f"Zonen aus der Erkennung: {len(Z_)}, im Modell ausgeschnitten {nt}")
        fotos_z = {z: e["fotos"] for z, e in Z_.items()}; geos = {z: e["geo"] for z, e in Z_.items()}
        if a.max_fotos and TB_:   # 30.11.2026 KURZKETTE (tools/kurzkette.py), nur im Teilbau: je Zone die N Fotos ihres Satzes, die in den meisten Zonen vorkommen (Vereinigung 23 -> 15 Fotos = weniger Renderings)
            h_ = collections.Counter(f for ff in fotos_z.values() for f in ff)
            fotos_z = {z: sorted(ff, key=lambda f: (-h_[f], f))[:a.max_fotos] for z, ff in fotos_z.items()}
        neu = messen(op, td, stl, fotos_z)
    if a.messung: neu = {z: v for z, v in neu.items() if wahl_(z)}; fotos_z = {z: v for z, v in fotos_z.items() if wahl_(z)}
    if TB_ and (a.anlegen or not B):
        json.dump(dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stl=stl, urteil="kein Bestand", rueckschritt=[], teilbau=TB_), open(aus, "w"), indent=1, ensure_ascii=False)
        print("TEILBAU: kein Bestand - KEIN Urteil, nichts angelegt"); return 2
    if a.anlegen or not B:
        B2 = bestand_schreiben(bp, None if a.anlegen else B, neu, fotos_z, stl, td, objekt, "angelegt" + (f" aus {a.stl}" if a.stl else ""), geos, stand=STAND)
        bericht = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stl=stl, stl_sha=sha(stl), urteil="angelegt", rueckschritt=[], zonen={z: dict(urteil="neu", n=len(v)) for z, v in neu.items()})
        if a.anlegen: B2.pop("eingang", None); B2.pop("eingang_min", None); B2.pop("eingang_herkunft", None)               # --anlegen: Bestwerte = dieser Stand
        bestwerte_fortschreiben(B2, EV, masse_auch=True, stand=STAND); json.dump(B2, open(bp, "w"), indent=1, ensure_ascii=False)
        bauteile_bestand_schreiben(bp, op, B2.get("quelle") or "angelegt")
        json.dump(bericht, open(aus, "w"), indent=1, ensure_ascii=False)
        print(f"BESTAND angelegt: {len(neu)} Zonen -> {bp}" + ("" if a.anlegen else " (kein Bestand vorhanden - KEIN Urteil in diesem Lauf)")); return 0 if a.anlegen else 2
    U = urteil(dict(B, zonen={z: e for z, e in (B.get("zonen") or {}).items() if wahl_(z)}), neu, k=a.k, min_fotos=a.min_fotos)
    if U["rueckschritt"]:                                                            # 25.11.2026: rote Zonen im GLEICHEN Bildbereich nachmessen (L38, gegenprobe_gleicher_bereich)
        if a.messung_gegenprobe:                                                     # Tests: {'alt': teil_fotoform-Bericht, 'neu': ...} statt GPU
            GJ = json.load(open(a.messung_gegenprobe)); GA, GN = zonen_f1(GJ.get("alt") or {}), zonen_f1(GJ.get("neu") or {})
            messe = lambda z, s: (GA if s == "alt" else GN).get(z) or {}
        elif not a.messung:
            ab = B.get("stl_ablage") or ""; zb = os.path.join(ab, "zonen")
            stl_b = next((os.path.join(ab, f) for f in sorted(os.listdir(ab)) if f.endswith(".stl")), None) if os.path.isdir(ab) else None
            def messe(z, s):
                if not (stl_b and os.path.exists(os.path.join(zb, z + ".stl")) and os.path.exists(os.path.join(td, z + ".stl"))): return {}
                ff = fotos_z.get(z) or (B["zonen"].get(z) or {}).get("fotos") or []
                return (messen(op, zb, stl_b, {z: ff}, bereich_von=td) if s == "alt" else messen(op, td, stl, {z: ff}, bereich_von=zb)).get(z) or {}
            messe = gegenprobe_buendeln(messe, U, lambda z: bool(stl_b and os.path.exists(os.path.join(zb, z + ".stl")) and os.path.exists(os.path.join(td, z + ".stl"))),
                                        lambda z: fotos_z.get(z) or (B["zonen"].get(z) or {}).get("fotos") or [],
                                        lambda FZ, s: messen(op, zb, stl_b, FZ, bereich_von=td) if s == "alt" else messen(op, td, stl, FZ, bereich_von=zb))
        else: messe = None
        if messe: U["gegenprobe"] = gegenprobe_gleicher_bereich(U, messe, k=a.k, min_fotos=a.min_fotos)
        if not a.messung and not a.messung_gegenprobe and U["rueckschritt"]:            # 25.11.2026: Lage-Gegenprobe gegen die Wolke (nur Bericht, Urteil bleibt)
            wp = next((p for p in (os.path.join(a.daten, "wolke_anzeige", f"punkte_modell_{objekt}.npy"), os.path.join(od, "sfm", f"punkte_modell_{objekt}.npy")) if os.path.exists(p)), None)
            try: lage_gegenprobe(U, B, stl, stl_b, obj, wp)
            except Exception as ex: print(f"  LAGE-GEGENPROBE fehlgeschlagen ({type(ex).__name__}: {ex}) - Urteil unveraendert")
    try:                                                                             # 29.11.2026: Bauteil-Waechter (Zahl + Lage der gebauten Bauteile gegen den Bestand)
        import bauteil_bestand_waechter as BW
        V_ = BW.pruefen(op, bestand=os.path.join(os.path.dirname(bp), "bauteile.json"))
    except Exception as ex: V_ = None; print(f"  BAUTEIL-WAECHTER fehlgeschlagen ({type(ex).__name__}: {ex})")
    if V_ is None: print("  BAUTEIL-WAECHTER: kein Bauteil-Bestand (bestand/bauteile.json) - kein Urteil ueber fehlende Bauteile")
    else:
        U["bauteil_waechter"] = dict(bestand=V_["bestand"], bestand_zeit=V_.get("bestand_zeit"), passt=len(V_["passt"]), fehlt=len(V_["fehlt"]), neu=len(V_["neu"]),
                                     ersetzt=V_.get("ersetzt_zeilen") or []); bauteil_luecken(U, B.get("zonen") or {}, V_)
        for z_ in V_.get("ersetzt_zeilen") or []: print("BESTAND ERSETZT (widerlegt, kein Rueckschritt): " + z_, flush=True)
    U["rueckschritt"] = list(U["rueckschritt"]) + ein_rs; U["eingang"] = EIN; U["alle_mindestens"] = U["alle_mindestens"] and not ein_rs
    bericht = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stl=stl, stl_sha=sha(stl), bestand_sha=B.get("stl_sha"), bestand_zeit=B.get("zeit"), k=a.k, schlechter_als_bestand=DD["schlechter"], **U, **({"teilbau": TB_} if TB_ else {}))
    bericht["kasten_w_versatz"] = KWV                                                # 06.12.2026 TOR98: Kastentiefe je Zone an der Wand des neuen Modells
    bericht["code"] = STAND; bericht["bestand_code"] = B.get("code"); bericht["code_hinweis"] = code_hinweis(B, STAND, [r for r in ein_rs if "[Bestwert aus Code" in r])
    if bericht["code_hinweis"] and U["rueckschritt"]: print("CODESTAND-HINWEIS (erste Ursache pruefen): " + bericht["code_hinweis"], flush=True)
    for z, e in sorted(U["zonen"].items()):
        print(f"  {z}: {e['urteil']}" + (f"  F1 {e['alt']:.3f} -> {e['neu']:.3f} (d {e['d']:+.3f}, Schwelle {e['schwelle']:+.3f}, Abstand/Streuung {e.get('abstand_streuung')}, {e['n']} Fotos)" if "d" in e else f"  {e.get('grund', '')}"))
    for r in U["rueckschritt"]: print("BESTAND RUECKSCHRITT: " + r, flush=True)
    beurteilt = [e for e in U["zonen"].values() if "d" in e]
    if not U["rueckschritt"] and U["alle_mindestens"] and beurteilt and not TB_:
        bestand_schreiben(bp, B, neu, fotos_z, stl, td, objekt, "fortgeschrieben (alle Zonen >= Bestand)", geos, stand=STAND); bericht["fortgeschrieben"] = True
        bauteile_bestand_schreiben(bp, op, "fortgeschrieben (alle Zonen >= Bestand)")
        print("BESTAND fortgeschrieben (alle Zonen mindestens so gut)")
    if not TB_:                                                                      # Teilbau: Bestand nie fortschreiben
        B_ = bestand_lesen(bp) or {}; bestwerte_fortschreiben(B_, EV, masse_auch=bool(bericht.get("fortgeschrieben")), stand=STAND)
        json.dump(B_, open(bp, "w"), indent=1, ensure_ascii=False)                       # Eingangs-Bestwerte = Maximum (kann einen Rueckfall nie verdecken)
    json.dump(bericht, open(aus, "w"), indent=1, ensure_ascii=False); print("->", aus)
    if U["rueckschritt"]: return RC_RUECKSCHRITT
    return 0 if beurteilt else 2


if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception as e:
        import traceback; traceback.print_exc(); sys.exit(1)
