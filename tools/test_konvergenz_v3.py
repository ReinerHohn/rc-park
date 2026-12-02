#!/usr/bin/env python3
"""test_konvergenz_v3.py - KET52: konvergierende Schleife gegen den Bezug (tools/konvergenz_v3.py) an einer SYNTHETISCHEN Welt mit bekannter Wahrheit.

Die Welt hat drei Teile (neutrale Namen t1..t3) mit Bau-Eingaben als JSON-Eintraegen (Kasten u0..z1 + Messwerte), wie sie Mess-Bausteine schreiben.
Foto-F1 je Foto = 1 - Abweichung der Parameter von der (versteckten) Wahrheit + festes Foto-Rauschen (gepaart ueber Zustaende).
Prueft:
 (A) Varianten NUR aus den Daten (generisch, kein Bauteilname): '<x>_vorher' tauschen, Messwert gleichen Namens im Untereintrag, Bauart ohne Unterteil.
 (B) Schleife findet die Wahrheit wieder (Parameter = Wahrheit), F1 steigt monoton, Konvergenz mit Abbruchregel, jsonl-Zeile je Runde und Teil
     (runde, teil, f1_vorher, f1_nachher, bezug, behalten, ursache).
 (C) Annahmeregel: ein Umbau, der sein Teil hebt, aber ein ANDERES Teil senkt, wird verworfen (Ursache nennt das andere Teil).
 (D) Bezug (V3) ist NUR Massstab: anderer Bezug -> gleiche Endparameter (Annahme haengt nur an den Fotos).
 (E) Nicht-Konvergenz (Kennzahl steigt in jeder Runde weiter bis zum Rundenlimit) und Zyklus -> laut: Status nicht_konvergiert / zyklus, rc 4, Meldung.
 (F) Rauschen allein (Gewinn < k x SE) wird nie angenommen.
 (G) Zonen <-> Eintraege nur ueber Lage (Fassaden-Id + Kastenueberlappung), keine Namen; Werkzeug enthaelt keinen Bauteilnamen.
"""
import os, sys, json, copy, io, contextlib, re
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from pfade import temp_ordner
FEHLER = []


def pruef(ok, txt):
    print(("ok    " if ok else "FEHLER ") + txt)
    if not ok: FEHLER.append(txt)


import konvergenz_v3 as KV3

FOTOS = [f"foto{i:02d}" for i in range(12)]
RAUSCH = {f: float(x) for f, x in zip(FOTOS, np.random.default_rng(7).normal(0, 0.01, len(FOTOS)))}


def eingabe_start():
    """Bau-Eingaben wie ein Mess-Baustein sie schreibt: je Fassade eine Liste Eintraege mit Kasten und Messwerten."""
    return {"bausteine.json": {
        "f01": {"eintraege": [
            # t1: Tiefe 0,12 ist ANNAHME, die Laibung hat aus Fotos 0,45 gemessen (Wahrheit 0,45)
            dict(u0=0.0, u1=1.0, z0=0.0, z1=2.0, tiefe=0.12, laibung=dict(tiefe_ab_wand=0.45, fotos=9), rahmen=dict(u0=-0.2, u1=1.2, z0=-0.1, z1=2.2)),
            # t2: Form aktuell 'b', frueher aus Fotos 'a' gemessen (Wahrheit 'a'); Unterteil 'kranz' ist erfunden (Wahrheit: ohne)
            dict(u0=3.0, u1=4.0, z0=0.0, z1=2.0, form="b", form_vorher="a", kranz=dict(u0=2.8, u1=4.2, z0=2.0, z1=2.3)),
        ]},
        "f02": {"eintraege": [
            # t3: schon richtig; einzige Variante (ohne rahmen) ist schlecht
            dict(u0=0.0, u1=1.0, z0=0.0, z1=1.0, tiefe=0.30, rahmen=dict(u0=-0.1, u1=1.1, z0=-0.1, z1=1.1)),
        ]},
    }}


ZONEN = {"t1": dict(art="fassade", fassade="f01", u0=-0.1, u1=1.1, z0=0.0, z1=2.1),
         "t2": dict(art="fassade", fassade="f01", u0=2.9, u1=4.1, z0=0.0, z1=2.4),
         "t3": dict(art="fassade", fassade="f02", u0=0.0, u1=1.0, z0=0.0, z1=1.0)}


class SynthWelt:
    """Welt fuer die Schleife: Eingaben (dict), Kandidaten aus KV3.varianten, Messung = Abstand zur versteckten Wahrheit."""
    def __init__(self, kopplung=True, t3_ohne_rahmen_gut=False):
        self.E = eingabe_start(); self.kopplung = kopplung; self.versucht = {}; self.messungen = 0; self.t3_gut = t3_ohne_rahmen_gut

    def _eintraege(self):
        return KV3.eintraege_finden(self.E)

    def teile(self): return list(ZONEN)

    def fingerabdruck(self): return KV3.hash_json(self.E)

    def _par(self):
        L = {z: [e for e in self._eintraege() if KV3.eintrag_in_zone(e, ZONEN[z])] for z in ZONEN}
        return {z: (L[z][0]["eintrag"] if L[z] else None) for z in ZONEN}

    def messen(self):
        self.messungen += 1; P = self._par(); out = {}
        for z in ZONEN:
            e = P[z]; ab = 0.0
            if z == "t1": ab = abs(e["tiefe"] - 0.45) * 0.8 + (0.0 if "rahmen" in e else 0.15)
            if z == "t2": ab = (0.0 if e.get("form") == "a" else 0.2) + (0.1 if "kranz" in e else 0.0)
            if z == "t3": ab = abs(e["tiefe"] - 0.30) + (0.0 if "rahmen" in e else (-0.05 if self.t3_gut else 0.25))
            out[z] = {f: round(max(0.0, 0.9 - ab + RAUSCH[f]), 4) for f in FOTOS}
        if self.kopplung and "rahmen" not in P["t3"]:                                   # Kopplung: t3 ohne rahmen senkt t1 (Verdeckung)
            out["t1"] = {f: round(v - 0.08, 4) for f, v in out["t1"].items()}
        return out

    def naechster_kandidat(self, teil):
        A = self._eintraege()
        return KV3.kandidat_waehlen(teil, [e for e in A if KV3.eintrag_in_zone(e, ZONEN[teil])], self.versucht, alle=A)

    def anwenden(self, K):
        for k in K: KV3.patch_anwenden(self.E, k)

    def zuruecknehmen(self, K):
        for k in reversed(K): KV3.patch_anwenden(self.E, KV3.patch_umkehr(k))

    def zurueckstellen(self, k):
        self.versucht.pop(k["sig"], None)


def lauf(welt, bezug, aus, **cfg):
    p = os.path.join(aus, "konvergenz_v3.jsonl")
    if os.path.exists(p): os.remove(p)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): erg = KV3.schleife(welt, bezug, protokoll=p, cfg=cfg)
    Z = [json.loads(l) for l in open(p)] if os.path.exists(p) else []
    return erg, Z, buf.getvalue()


def main():
    aus = temp_ordner("kv3_")
    # (A) Varianten nur aus Daten
    E = eingabe_start(); L = KV3.eintraege_finden(E)
    pruef(len(L) == 3, f"(A) 3 Eintraege mit Kasten gefunden (Untereintraege 'rahmen'/'kranz' NICHT als eigene Eintraege): {len(L)}")
    V1 = KV3.varianten(L[0], L); V2 = KV3.varianten(L[1], L)
    pruef(any(v["op"] == "setze" and v["schluessel"] == "tiefe" and abs(v["wert"] - 0.45) < 1e-9 for v in V1), "(A) Messwert gleichen Namens (laibung.tiefe_ab_wand 0,45) als Variante fuer 'tiefe'")
    pruef(any(v["op"] == "tausche" and v["schluessel"] == "form" for v in V2), "(A) '<x>_vorher' -> Tausch-Variante")
    pruef(any(v["op"] == "loesche" and v["schluessel"] == "kranz" for v in V2), "(A) Bauart ohne Unterteil 'kranz' (Geschwister ohne)")
    pruef(not any(v["schluessel"] in ("u0", "u1", "z0", "z1") for v in V1 + V2), "(A) Lage (Kasten) wird nie geraten")
    k = V1[0]; E2 = copy.deepcopy(E); KV3.patch_anwenden(E2, k); KV3.patch_anwenden(E2, KV3.patch_umkehr(k))
    pruef(KV3.hash_json(E2) == KV3.hash_json(E), "(A) Patch + Umkehr = Ausgangsstand (bitgleich)")

    # (B) Wiederfinden + Konvergenz
    bezug = {"t1": 0.88, "t2": 0.89, "t3": 0.90}
    w = SynthWelt(); erg, Z, txt = lauf(w, bezug, aus)
    P = w._par()
    pruef(abs(P["t1"]["tiefe"] - 0.45) < 1e-9, f"(B) t1 tiefe wiedergefunden: {P['t1']['tiefe']}")
    pruef(P["t2"].get("form") == "a" and "kranz" not in P["t2"], f"(B) t2 form 'a' und ohne kranz: {P['t2'].get('form')} kranz={'kranz' in P['t2']}")
    pruef("rahmen" in P["t3"] and "rahmen" in P["t1"], "(B) t3/t1 behalten 'rahmen' (Variante verworfen)")
    pruef(erg["status"] in ("konvergiert", "erschoepft", "erreicht"), f"(B) Status {erg['status']} (rc {erg['rc']})")
    pruef(erg["rc"] == 0, "(B) rc 0")
    med = [v["median"] for v in erg["verlauf"]]; worst = [v["schlechtestes"] for v in erg["verlauf"]]
    pruef(all(b >= a - 1e-9 for a, b in zip(med, med[1:])) and med[-1] > med[0] + 0.1, f"(B) Median F1 steigt monoton: {med}")
    pruef(all(b >= a - 1e-9 for a, b in zip(worst, worst[1:])), f"(B) schlechtestes Teil steigt monoton: {worst}")
    T_ = [z for z in Z if z.get("art") == "teil"]
    pflicht = ("runde", "teil", "f1_vorher", "f1_nachher", "bezug", "behalten", "ursache")
    pruef(T_ and all(all(q in z for q in pflicht) for z in T_), f"(B) jsonl: {len(T_)} Teil-Zeilen mit {pflicht}")
    pruef(any(z.get("art") == "runde" for z in Z) and any(z.get("art") == "ende" for z in Z), "(B) jsonl: Runden- und Endzeile")

    # (C) Annahmeregel: t3 'ohne rahmen' senkt t1 -> verworfen mit Ursache
    v3_ = [z for z in T_ if z["teil"] == "t3" and z.get("kandidat", {}).get("schluessel") == "rahmen"]
    pruef(bool(v3_) and all(not z["behalten"] for z in v3_), "(C) t3 'ohne rahmen' verworfen")
    pruef(any("t1" in z["ursache"] for z in v3_) or any("t3" in z["ursache"] and "steigt nicht" in z["ursache"] for z in v3_),
          f"(C) Ursache nennt das gesunkene Teil bzw. fehlenden Gewinn: {[z['ursache'][:90] for z in v3_]}")
    w2 = SynthWelt(t3_ohne_rahmen_gut=True); w2.E["bausteine.json"]["f02"]["eintraege"][0]["tiefe"] = 0.10           # t3 hat jetzt einen echten Gewinn (tiefe), rahmen-Variante senkt t1
    w2.E["bausteine.json"]["f02"]["eintraege"][0]["messung"] = dict(tiefe=0.30)
    erg2, Z2, _ = lauf(w2, bezug, aus)
    r_ = [z for z in Z2 if z.get("art") == "teil" and z["teil"] == "t3" and z.get("kandidat", {}).get("schluessel") == "rahmen"]
    pruef(abs(w2._par()["t3"]["tiefe"] - 0.30) < 1e-9 and "rahmen" in w2._par()["t3"], "(C) t3 tiefe angenommen, 'ohne rahmen' (hebt t3 um 0,05, senkt t1 um 0,08) nicht")
    pruef(any("sinkt" in z["ursache"] and "t1" in z["ursache"] for z in r_) or any("Sammelprobe" in z["ursache"] for z in r_),
          f"(C) Ursache 'anderes Teil sinkt' nennt t1: {[z['ursache'][:100] for z in r_]}")

    # (D) Bezug nur Massstab
    w3 = SynthWelt(); erg3, _, _ = lauf(w3, {"t1": 0.99, "t2": 0.5, "t3": 0.99}, aus)
    w4 = SynthWelt(); erg4, _, _ = lauf(w4, None, aus)
    pruef(KV3.hash_json(w3.E) == KV3.hash_json(w.E) == KV3.hash_json(w4.E), "(D) anderer Bezug / ohne Bezug (bezugsfrei) -> gleiche Endparameter")

    # (E1) Nicht-Konvergenz: jede Runde ein weiterer Gewinn bis zum Limit
    class Drift(SynthWelt):
        def __init__(s): super().__init__(); s.n = 0
        def naechster_kandidat(s, teil):
            if teil != "t1": return None
            s.n += 1; return dict(datei="bausteine.json", pfad=["f01", "eintraege", 0], op="setze", schluessel="tiefe", wert=0.12 + 0.01 * s.n, sig=f"d{s.n}", teil="t1", ursache="Drift")
        def anwenden(s, K):
            for k in K: k["alt"] = s.E["bausteine.json"]["f01"]["eintraege"][0]["tiefe"]; s.E["bausteine.json"]["f01"]["eintraege"][0]["tiefe"] = k["wert"]
        def zuruecknehmen(s, K):
            for k in K: s.E["bausteine.json"]["f01"]["eintraege"][0]["tiefe"] = k["alt"]
        def messen(s):
            t = s.E["bausteine.json"]["f01"]["eintraege"][0]["tiefe"]
            return {"t1": {f: round(0.2 + 3.0 * t + RAUSCH[f] * 0.1, 4) for f in FOTOS}, "t2": {f: 0.5 for f in FOTOS}, "t3": {f: 0.5 for f in FOTOS}}
    w5 = Drift(); erg5, Z5, txt5 = lauf(w5, {"t1": 5.0, "t2": 0.5, "t3": 0.5}, aus, RUNDEN_MAX=4)
    pruef(erg5["status"] == "nicht_konvergiert" and erg5["rc"] == 4, f"(E) Nicht-Konvergenz laut: status {erg5['status']} rc {erg5['rc']}")
    pruef("NICHT KONVERGIERT" in txt5, "(E) Meldung 'NICHT KONVERGIERT' ausgegeben")
    # (E2) Zyklus: Variante A->B->A wird erkannt
    class Zyklus(SynthWelt):
        def __init__(s): super().__init__(); s.i = 0
        def naechster_kandidat(s, teil):
            if teil != "t1": return None
            s.i += 1; return dict(datei="bausteine.json", pfad=["f01", "eintraege", 0], op="setze", schluessel="tiefe", wert=(0.45 if s.i % 2 else 0.12), sig=f"z{s.i}", teil="t1", ursache="Zyklus")
        def anwenden(s, K):
            for k in K: k["alt"] = s.E["bausteine.json"]["f01"]["eintraege"][0]["tiefe"]; s.E["bausteine.json"]["f01"]["eintraege"][0]["tiefe"] = k["wert"]
        def zuruecknehmen(s, K):
            for k in K: s.E["bausteine.json"]["f01"]["eintraege"][0]["tiefe"] = k["alt"]
        def messen(s):
            s.messungen += 1; t = s.E["bausteine.json"]["f01"]["eintraege"][0]["tiefe"]
            return {"t1": {f: round(0.3 + 0.2 * s.messungen + RAUSCH[f] * 0.1, 4) for f in FOTOS}, "t2": {f: 0.5 for f in FOTOS}, "t3": {f: 0.5 for f in FOTOS}}
    w6 = Zyklus(); erg6, _, txt6 = lauf(w6, {"t1": 9.0, "t2": 0.5, "t3": 0.5}, aus, RUNDEN_MAX=8)
    pruef(erg6["status"] == "zyklus" and erg6["rc"] == 4 and "ZYKLUS" in txt6, f"(E) Zyklus laut: status {erg6['status']} rc {erg6['rc']}")

    # (F) Rauschen allein nie angenommen
    a = {f: 0.5 for f in FOTOS}; b = {f: 0.5 + RAUSCH[f] for f in FOTOS}
    ok_, d_, se_, n_, _ = KV3.gewinn_pruefen(a, b)
    pruef(not ok_, f"(F) reines Foto-Rauschen nicht angenommen (d {d_:+.4f}, SE {se_:.4f}, n {n_})")
    ok2, *_ = KV3.gewinn_pruefen(a, {f: v + 0.05 for f, v in b.items()})
    pruef(ok2, "(F) echter Gewinn +0,05 ueber dem Rauschen angenommen")
    ok3, *_ = KV3.gewinn_pruefen({f: 0.5 for f in FOTOS[:2]}, {f: 0.9 for f in FOTOS[:2]})
    pruef(not ok3, "(F) < 3 gemeinsame Fotos -> kein Urteil (nie angenommen)")

    # (G) Zone <-> Eintrag nur ueber Lage; keine Bauteilnamen im Werkzeug
    pruef(KV3.eintrag_in_zone(L[0], ZONEN["t1"]) and not KV3.eintrag_in_zone(L[0], ZONEN["t2"]) and not KV3.eintrag_in_zone(L[0], ZONEN["t3"]),
          "(G) Eintrag gehoert nur zur Zone mit gleicher Fassade und Kastenueberlappung")
    src = open(os.path.join(T, "konvergenz_v3.py"), encoding="utf-8").read()
    code_ohne_doku = re.sub(r'"""[\s\S]*?"""', "", src); code_ohne_doku = "\n".join(l.split("#")[0] for l in code_ohne_doku.splitlines())
    namen = ("fenster", "tuer", "uhr", "galerie", "laterne", "gesims", "vordach", "zeltdach", "gewaende", "sohlbank", "nische", "bogen", "laibung", "schwab", "martin", "kaufhaus")
    treffer = [n for n in namen if re.search(r"[\"'][^\"'\n]*" + n + r"[^\"'\n]*[\"']", code_ohne_doku, re.I)]
    pruef(not treffer, f"(G) keine Bauteil-/Objektnamen als Zeichenkette im Code von konvergenz_v3.py: {treffer}")

    # (H) KET51-Fall (Kurzkette 1201y: Zone f04 F1 0,756 -> 0,587 auf altem Stand, Generator gleich): Vorlauf-Vergleich nennt die Ursache selbst,
    #     Rauschen allein ist KEIN Rueckschritt (kein Falschalarm)
    alt = dict(gelesen=["/s/a.json", "/s/zyl.json"], zonen={"t1": dict(f1_je_foto={f: 0.756 for f in FOTOS}, eintraege=["e1"])})
    tief = {f: 0.587 + RAUSCH[f] for f in FOTOS}; gleich = {f: 0.756 + RAUSCH[f] for f in FOTOS}
    v1 = KV3.vorlauf_pruefen(alt, {"t1": tief}, ["/s/a.json"], {"t1": ["e1"]})
    pruef(len(v1) == 1 and "Eingabe fehlt" in v1[0]["ursache"] and "zyl.json" in v1[0]["ursache"], f"(H) Rueckschritt + fehlende Eingabe benannt: {v1}")
    v2 = KV3.vorlauf_pruefen(alt, {"t1": tief}, ["/s/a.json", "/s/zyl.json"], {"t1": ["e1"]})
    pruef(len(v2) == 1 and "Code" in v2[0]["ursache"], f"(H) gleiche Eingaben -> Code als Ursache: {v2[:1]}")
    v3 = KV3.vorlauf_pruefen(alt, {"t1": gleich}, ["/s/a.json"], {"t1": ["e1"]})
    pruef(v3 == [], "(H) nur Foto-Rauschen -> kein Rueckschritt gemeldet (kein Falschalarm)")

    # (I) VARIANTENGENERATOR R4 (02.12.2026): Zone OHNE Kandidat in den Eingaben (kein _vorher, kein Messwert, kein Unterteil); Kasten 0,25 m je Seite zu gross
    #     (Wahrheit bekannt). Der einzige Weg ist das Mass aus den FOTOKANTEN (vorzeichenbehafteter Kantenversatz d_m je Foto, teil_fotoform 'groesse').
    class WeltR4(SynthWelt):
        WAHR = dict(u0=0.25, u1=0.75, z0=0.25, z1=1.75)
        def __init__(self, fotomass=True):
            super().__init__(kopplung=False); self.fm = fotomass
            self.E = {"bausteine.json": {"f05": {"eintraege": [dict(u0=0.0, u1=1.0, z0=0.0, z1=2.0, tiefe=0.2)]}}}
        def teile(self): return ["t4"]
        def _e(self): return KV3.eintraege_finden(self.E)[0]["eintrag"]
        def messen(self):
            self.messungen += 1; e = self._e(); ab = sum(abs(e[k] - v) for k, v in self.WAHR.items())
            return {"t4": {f: round(max(0.0, 0.9 - ab + RAUSCH[f]), 4) for f in FOTOS}}
        def fotomass(self, teil):   # Modellkante minus Fotokante (m, > 0 = zu gross), je Foto mit Messrauschen
            if not self.fm: return {}
            e = self._e(); d = ((self.WAHR["u0"] - e["u0"]) + (e["u1"] - self.WAHR["u1"]) + (self.WAHR["z0"] - e["z0"]) + (e["z1"] - self.WAHR["z1"])) / 4
            return {f: d + 0.5 * RAUSCH[f] for f in FOTOS}
        def naechster_kandidat(self, teil):
            A = self._eintraege(); z = dict(art="fassade", fassade="f05", u0=0.0, u1=1.0, z0=0.0, z1=2.0)
            return KV3.kandidat_waehlen(teil, [e for e in A if KV3.eintrag_in_zone(e, z)], self.versucht, alle=A, fotomass=self.fotomass(teil))
    w0 = WeltR4(fotomass=False)
    e0, Z0, _ = lauf(w0, {"t4": {f: 0.9 for f in FOTOS}}, aus)
    pruef(e0["status"] == "erschoepft" and not e0["angenommen"], f"(I) ohne Fotomass: keine Variante in den Eingaben -> erschoepft ({e0['status']})")
    w4 = WeltR4()
    e4, Z4, _ = lauf(w4, {"t4": {f: 0.9 for f in FOTOS}}, aus)
    k4 = w4._e(); fehl = max(abs(k4[k] - v) for k, v in WeltR4.WAHR.items())
    pruef(e4["angenommen"] and all(a["op"] == "kasten" for a in e4["angenommen"]), f"(I) R4 Mass aus Fotokanten angenommen: {[a['ursache'][:60] for a in e4['angenommen']]}")
    pruef(fehl < 0.03, f"(I) Kasten auf die Wahrheit gefittet (Restfehler {fehl:.3f} m)")
    pruef(KV3.fotomass_varianten({"datei": "x", "pfad": [0], "eintrag": dict(u0=0, u1=1, z0=0, z1=1)}, {f: (0.2 if i % 2 else -0.2) for i, f in enumerate(FOTOS)}) == [],
          "(I) Fotos uneins (Vorzeichen wechselt) -> kein Kandidat")
    pruef(KV3.fotomass_varianten({"datei": "x", "pfad": [0], "eintrag": dict(u0=0, u1=1, z0=0, z1=1)}, {f: 0.3 for f in FOTOS[:2]}) == [],
          "(I) < 3 Fotos -> kein Kandidat")

    # (J) R2 nur physikalisch moegliche Werte (02.12.2026, Befund Lauf h2: alle 6 R2-Kandidaten waren <= 0 oder ein Versatz statt Absolutmass):
    #     Ersatzwert > 0 UND im Bereich der Geschwisterwerte desselben Feldes im selben Baustein; sonst kein Kandidat (= keine Messung)
    gesch = [dict(u0=5.0 + i, u1=5.5 + i, z0=0, z1=1, tiefe=t) for i, t in enumerate((0.20, 0.30, 0.40))]
    def r2(e):
        alle = [{"datei": "b.json", "pfad": [i], "eintrag": x, "fassade": "f09"} for i, x in enumerate(gesch + [e])]
        return [k for k in KV3.varianten(alle[-1], alle) if k["op"] == "setze"]
    pruef(r2(dict(u0=0, u1=1, z0=0, z1=1, tiefe=0.25, a=dict(tiefe=-0.05))) == [], "(J) negativer Messwert -> kein R2-Kandidat")
    pruef(r2(dict(u0=0, u1=1, z0=0, z1=1, tiefe=0.25, a=dict(tiefe=0.0))) == [], "(J) Null -> kein R2-Kandidat")
    pruef(r2(dict(u0=0, u1=1, z0=0, z1=1, tiefe=0.25, a=dict(tiefe=0.9))) == [], "(J) ausserhalb der Geschwisterwerte 0,20..0,40 -> kein R2-Kandidat")
    k_ = r2(dict(u0=0, u1=1, z0=0, z1=1, tiefe=0.25, a=dict(tiefe=0.35)))
    pruef(len(k_) == 1 and abs(k_[0]["wert"] - 0.35) < 1e-9, "(J) 0,35 im Geschwisterbereich -> Kandidat")

    print(f"\n{len(FEHLER)} FEHLER" if FEHLER else "\nalle Pruefungen bestanden")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
