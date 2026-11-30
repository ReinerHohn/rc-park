#!/usr/bin/env python3
"""test_befund_pruefsatz.py - ABNAHME-BEWEIS der einen Rueckprojektion (tools/rueckprojektion.py) an ECHTEN Nutzerbefunden (29.11.2026, Coordinator:
"der Nutzer will den Beweis, dass die Methode richtig ist"). Pruefsatz: tools/testdaten/befund_pruefsatz.json (Befund, Quelle, Stand, Zone(n), Richtung).
  (a) RECALL       jeder messbare Befund wird an SEINEM Stand automatisch gemeldet, mit der richtigen Richtung (klein/gross/verschlechtert/form).
  (b) NULLKONTROLLE V3 (Kettenrahmen) und vom Nutzer abgenommene Teile (Galerie neu, Laterne neu): hoechstens EINE benannte Falschmeldung.
  (c) TAUSCHTEST   Urteil mit Basis Foto (absolute Befunde) und Basis Referenz (gepaart gegen V3 bzw. Bestand) zeigen dieselbe Richtung.
  VERGLEICHSZAHL   dieselben Befunde mit den ALTEN Toren (endmodell_tor Median-Praezision < 0,5, bestand_tor F1-Rueckschritt, abdeckung GELB) - ohne Richtung.
Messdaten: dreiervergleich-Laeufe am Pod unter /media/oem/rcdaten/tmp (Pfade im Pruefsatz). Fehlen sie: 'uebersprungen' (rc 0) - nie stilles Gruen mit Zahl.
Ausgabe: Zeile 'PRUEFSATZ: neu x/N erkannt, y Falschmeldungen | alt x0/N' + audit-Datei --aus (Standard: keine).
Python: /media/oem/scan/venv-seg/bin/python -I tools/test_befund_pruefsatz.py [--aus J] [--ausfuehrlich]"""
import os, sys, json
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(T); sys.path.insert(0, T)
import rueckprojektion as RP

KLEIN = {"fehlt", "zu klein", "loch", "fein fehlt", "bauart unvollstaendig"}; GROSS = {"erfunden", "zu gross", "fein erfunden"}   # 30.11.: loch = Material fehlt (Modell-Loch, Foto Flaeche)
MAX_FALSCH = 1     # Coordinator 29.11.: an V3/abgenommenen Teilen "keine bzw. hoechstens eine benannte Falschmeldung"


class _Teile(dict):
    """Zonen eines Modells + Ordner der Zonen-STL (teile/<modell>) fuer die Bauart-Invarianten (30.11. Runde 4)."""
    dir = None


def _laden(P):
    M = {}
    for k, d in (P.get("messungen") or {}).items():
        if not os.path.isdir(d): continue
        M[k] = {}
        for f in sorted(os.listdir(d)):
            if f.startswith("mess_") and f.endswith(".json"):
                nm = f[5:-5]; t_ = _Teile(json.load(open(os.path.join(d, f))).get("teile") or {})
                for td in (os.path.join(d, "teile", nm), os.path.join(os.path.dirname(d), "teile", nm)):   # Runde 2 liegt in <dv_einzel>/runde2, Teile eine Ebene hoeher
                    if os.path.isdir(td): t_.dir = td; break
                M[k][nm] = t_
    rd = int(os.environ.get("PRUEFSATZ_RUNDE") or 99)              # spaetere Runde ersetzt fruehere je Modell; PRUEFSATZ_RUNDE=1/2 = Stand dieser Runde (Vergleich)
    for k, vv in (P.get("vorrang") or {}).items():
        if k.startswith("_"): continue
        for i, v in enumerate([vv] if isinstance(vv, str) else vv):
            if i + 2 > rd: break
            if k in M and v in M:
                for nm, T_ in M[v].items(): M[k][nm] = T_
    return M


def _richtung_gepaart(g):
    """gepaart()-Ergebnis -> 'klein'/'gross'/None (welche Seite der Verschlechterung ueberwiegt)."""
    if g.get("urteil") != "schlechter": return None
    r = g.get("richtung") or {}; fe, er = r.get("fehlt", 0.0), r.get("erfunden", 0.0)
    return "klein" if fe >= er else "gross"


_CACHE = {}


def neu_urteil(teile, zone, ref, bestand):
    """Die eine Rueckprojektion je Zone: Befunde (absolut, Ausreisser ueber alle Zonen desselben Modells) + gepaart gegen Referenz (V3) und Bestand."""
    ck = (id(teile), os.environ.get("PRUEFSATZ_OHNE_NULL"))
    if ck not in _CACHE:   # 30.11.: Familienkorrektur Einzelteile; Runde 4: Bauart-Invarianten aus den Zonen-STL (ohne Fotos), abschaltbar PRUEFSATZ_OHNE_BAUART=1
        _CACHE[ck] = RP.bauteile(teile, null=None if os.environ.get("PRUEFSATZ_OHNE_NULL") == "1" else "auto",
                                 teile_dir=None if os.environ.get("PRUEFSATZ_OHNE_BAUART") == "1" else getattr(teile, "dir", None))
    U = _CACHE[ck]
    e = U.get(zone) or dict(befunde=[], urteil="nicht gemessen")
    gv = RP.gepaart(ref.get(zone) or {}, teile.get(zone) or {}) if ref else dict(urteil="kein Urteil")
    m = RP.familie(list(teile)).get(zone, 1)
    if ref and m > 1:   # 30.11. Runde 3: Einzelteil gepaart grob UND fein (volle Aufloesung) = 2 m Tests je Gruppe -> k_familie(2 m, n)
        kk = lambda n_, _m=2 * m: RP.k_familie(_m, n=n_)
        gg = [RP.gepaart(ref.get(zone) or {}, teile.get(zone) or {}, k=kk, fein=fe) for fe in (False, True)]
        gv = next((g for g in gg if g.get("urteil") == "schlechter"), gg[0])
    B = ((bestand.get("zonen") or {}).get(zone) or {}).get("f1")
    gb = RP.gepaart(B, teile.get(zone) or {}) if B else dict(urteil="kein Urteil")
    return dict(befunde=list(e.get("befunde") or []), bauart=e.get("bauart"), urteil=e.get("urteil"), form=(e.get("form") or {}).get("seite"), gepaart_v3=gv.get("urteil"), richtung_v3=_richtung_gepaart(gv),
                gepaart_bestand=gb.get("urteil"), richtung_bestand=_richtung_gepaart(gb), groesse=(e.get("groesse") or {}).get("d_m"))


def alt_urteil(teile, zone, bestand):
    """Die ALTEN Tore auf derselben Messung: endmodell_tor (Median-Praezision aller Fotos < 0,5), bestand_tor (F1 gepaart gegen Bestand), abdeckung GELB."""
    je = teile.get(zone) or {}
    pp = [v["praez"] for f, v in je.items() if not f.startswith("_") and isinstance(v, dict) and "praez" in v]
    out = []
    if len(pp) >= 3 and float(np.median(pp)) < 0.5: out.append("NICHT BELEGT")
    B = ((bestand.get("zonen") or {}).get(zone) or {}).get("f1")
    if B:
        f1n = {f: RP.werte(v)[2] for f, v in je.items() if not f.startswith("_") and isinstance(v, dict) and "praez" in v}
        ff = sorted(set(B) & set(f1n))
        if len(ff) >= 3:
            d = np.array([f1n[f] - B[f] for f in ff]); se = d.std(ddof=1) / np.sqrt(len(d)); nr = np.std([B[f] for f in ff], ddof=1) / np.sqrt(len(ff)) * 2
            if d.mean() < -2 * se and d.mean() < -nr: out.append("RUECKSCHRITT")
    f1z = {z: float(np.median([RP.werte(v)[2] for f, v in j.items() if not f.startswith("_") and isinstance(v, dict) and "praez" in v] or [np.nan])) for z, j in teile.items()}
    f = np.array([v for v in f1z.values() if np.isfinite(v)])
    if len(f) >= 3 and np.isfinite(f1z.get(zone, np.nan)):
        med = np.median(f); s = med - 2 * 1.4826 * np.median(np.abs(f - med))
        if f1z[zone] < s: out.append("GELB")
    return out


def erkannt_neu(u, richtung):
    b = set(u["befunde"])
    if "form falsch" in b:   # Formfamilie (Kruemmungsverlauf): Foto bauchiger = am Modell fehlt etwas, Modell bauchiger = erfunden
        b.add("fehlt" if (u.get("form") or "").startswith("Foto") else "erfunden")
    if richtung == "klein": return bool(b & KLEIN) or "klein" in (u["richtung_v3"], u["richtung_bestand"])
    if richtung == "gross": return bool(b & GROSS) or "gross" in (u["richtung_v3"], u["richtung_bestand"])
    if richtung == "verschlechtert": return u["gepaart_bestand"] == "schlechter" or u["gepaart_v3"] == "schlechter" or "verschlechtert" in b
    return bool(b) or "schlechter" in (u["gepaart_v3"], u["gepaart_bestand"])


def erkannt_alt(a, richtung):
    if richtung == "gross": return "NICHT BELEGT" in a                       # 'gebaute Kanten liegen nicht auf Fotokanten' = erfunden
    if richtung == "verschlechtert": return "RUECKSCHRITT" in a
    if richtung == "form": return bool(a)
    return False                                                               # klein: kein altes Tor kennt eine Richtung 'fehlt/zu klein'


def tausch(u):
    """(c) Richtung aus Basis Foto (absolute Befunde) gegen Basis Referenz (gepaart V3/Bestand): None = eine Seite ohne Richtung (nicht vergleichbar)."""
    b = set(u["befunde"]); foto = "klein" if b & KLEIN and not b & GROSS else ("gross" if b & GROSS and not b & KLEIN else None)
    ref = u["richtung_v3"] or u["richtung_bestand"]
    if foto is None or ref is None: return None
    return foto == ref


def main(argv=None):
    argv = argv or sys.argv[1:]
    P = json.load(open(os.path.join(T, "testdaten", "befund_pruefsatz.json"))); M = _laden(P)
    bp = os.path.join(R0, P["bestand"]); bestand = json.load(open(bp)) if os.path.exists(bp) else {}
    if not M: print("PRUEFSATZ uebersprungen: keine Messdaten (", ", ".join((P.get("messungen") or {}).values()), ")"); return 0
    zeilen = []; n = n_neu = n_alt = 0; nicht_messbar = []; tz = []; strittig = []; nur_alt = []
    for E in P["befunde"]:
        teile = (M.get(E.get("messung")) or {}).get(E["modell"]) if E.get("messung") else None
        if not teile: nicht_messbar.append(f"{E['id']} ({E.get('grund_nicht_messbar') or 'Messung fehlt: ' + str(E.get('messung')) + '/' + E['modell']})"); continue
        if E.get("strittig"): strittig.append(f"{E['id']}: {E['strittig']}"); continue
        ref = (M.get(E["messung"]) or {}).get(P["referenz"]) or {}
        zz = [z for z in E["zonen"] if z in teile]
        if not zz: nicht_messbar.append(f"{E['id']} (Zonen {E['zonen']} nicht gemessen)"); continue
        za = list(zz) + sorted(k for k in teile if "~" in k and k.split("~")[0] in zz)   # + Einzelteil-Zonen (endmodell_tor.einzelteil_zonen) der genannten Zonen
        U = {z: neu_urteil(teile, z, ref, bestand) for z in za}; A = {z: alt_urteil({k: v for k, v in teile.items() if "~" not in k}, z, bestand) for z in zz}   # alte Tore: nur Gruppenzonen
        ok_n = any(erkannt_neu(U[z], E["richtung"]) for z in za); ok_a = any(erkannt_alt(A[z], E["richtung"]) for z in zz)
        if ok_a and not ok_n: nur_alt.append(E["id"])
        tr = [z for z in za if erkannt_neu(U[z], E["richtung"])]
        n += 1; n_neu += ok_n; n_alt += ok_a
        tz += [t for t in (tausch(U[z]) for z in zz) if t is not None]
        zeilen.append(f"  {'ERKANNT ' if ok_n else 'VERFEHLT'} (alt {'ja' if ok_a else 'nein'}) {E['id']} [{E['modell']}, {E['richtung']}]: " +
                      "; ".join(f"{z} {U[z]['befunde'] or '-'} V3 {U[z]['gepaart_v3']}/{U[z]['richtung_v3']} Bestand {U[z]['gepaart_bestand']}/{U[z]['richtung_bestand']} alt {A[z] or '-'}" for z in zz)
                      + (f" | Treffer {', '.join(tr[:6])}" if tr else f" | {len(za) - len(zz)} Einzelteile ohne Treffer"))
    falsch = []; n_null = 0
    for E in P["nullkontrolle"]:
        teile = (M.get(E["messung"]) or {}).get(E["modell"])
        if not teile: zeilen.append(f"  NULLKONTROLLE {E['id']}: Messung fehlt"); continue
        ref = (M.get(E["messung"]) or {}).get(P["referenz"]) or {}
        zz = sorted(teile) if E["zonen"] == "alle" else [z for z in sorted(teile) if z.split("~")[0] in E["zonen"]]
        for z in zz:
            u = neu_urteil(teile, z, ref if E["modell"] != P["referenz"] else {}, bestand if E["modell"] != P["referenz"] else {}); n_null += 1
            if u["befunde"] or (u["gepaart_v3"] == "schlechter"): falsch.append(f"{E['id']}:{z} {u['befunde']}{' gepaart V3 schlechter' if u['gepaart_v3'] == 'schlechter' else ''}")
    print(f"PRUEFSATZ: neu {n_neu}/{n} Befunde erkannt (Richtung), {len(falsch)} Falschmeldungen auf {n_null} Null-Zonen | alt {n_alt}/{n} | "
          f"Tauschtest {sum(tz)}/{len(tz)} gleiche Richtung | nicht messbar {len(nicht_messbar)} | strittig {len(strittig)} | nur alt erkannt {nur_alt}")
    for z_ in zeilen: print(z_)
    for f_ in falsch: print("  FALSCHMELDUNG " + f_)
    for m_ in nicht_messbar: print("  NICHT MESSBAR " + m_)
    for m_ in strittig: print("  STRITTIG (nicht im N) " + m_)
    if "--aus" in argv:
        json.dump(dict(neu=n_neu, alt=n_alt, n=n, strittig=strittig, nur_alt=nur_alt, falsch=falsch, n_null=n_null, tausch=[sum(tz), len(tz)], nicht_messbar=nicht_messbar, zeilen=zeilen),
                  open(argv[argv.index("--aus") + 1], "w"), indent=1, ensure_ascii=False)
    fehler = []
    if n_neu < n: fehler.append(f"(a) RECALL {n_neu}/{n}")
    if len(falsch) > MAX_FALSCH: fehler.append(f"(b) NULLKONTROLLE {len(falsch)} Falschmeldungen > {MAX_FALSCH}")
    if not tz or sum(tz) < len(tz): fehler.append(f"(c) TAUSCHTEST {sum(tz)}/{len(tz)} (nicht belegt)" if not tz else f"(c) TAUSCHTEST {sum(tz)}/{len(tz)}")
    if nur_alt: fehler.append(f"(d) nur vom alten Tor erkannt: {nur_alt} (Coordinator: neu muss alles finden, was alt fand)")
    print("ERGEBNIS:", "OK" if not fehler else "FEHLER " + "; ".join(fehler)); return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
