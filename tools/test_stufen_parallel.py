#!/usr/bin/env python3
"""Test tools/stufen_parallel.py + gesamtkette.lauf (28.11.2026, Parallelgruppen der Kette), < 30 s, ohne GPU, Dummy-Stufen (sleep + Dateien):
A  Schalter aus -> {} (alter sequentieller Weg)
B  parallel = gleiche Ausgabedateien wie sequentiell (bitgleich), Wandzeit kuerzer, Bericht-Eintraege in Gruppenreihenfolge, Log-Bloecke je Stufe zusammen
C  Schreib-Schreib-Kollision und Lesen-nach-Schreiben -> {} + Notiz (sequentiell)
D  Fehler einer Stufe (Python-Absturz) wird gemeldet wie sequentiell (ok False, fehler 'Python-Absturz'), die anderen laufen fertig
E  Budget zu klein -> {} ; Platztor in der Gruppe -> SystemExit(3) im Hauptfaden, Abschluss genau einmal
F  echte Endgruppe der Kette (gesamtkette.ende_auftraege) hat KEINE Kollision und die alte Reihenfolge; Graph nennt jede Stufe der Gruppe
G  laufzeit_bericht: Wandzeit aus Start/Sekunden (Parallelgruppe), Auslastung/Leerlauf/Kosten aus Proben, Top-5 'parallelisierbar', Regression gegen letzten Lauf
I  Schalter AUS == alter Weg: ende_auftraege gegen woertliche Kopie des alten sequentiellen Codes (TEILLAUF, Teilbau, Umgebung, Generator)
J  Ueberholen: Gruppenstufe, die Dateien einer Zwischenstufe (stufigkeit_tor, bestand_diff, freiraum_tor, tauschtest, schwellen_beleg) beruehrt, bleibt sequentiell
K  Gruppe 'tor' (bestand_tor + konvergenz an der Stelle von bestand_tor): Plan aus ende_gruppen, Schluessel-Ausnahme schwellen_beleg nur mit Beleg (Waechter: kein
   'schwellen_herleitung' in konvergenz.py/wiederholstreuung.py), Gegenproben (ohne Ausnahme / konvergenz liest freiraum_tor.json -> keine Gruppe)
L  Zurueckhalten + Nachreichen (Dummy): bt || kv, dann Zwischenstufe z (liest den Bericht von Platte), dann kv nachgereicht == sequentiell bt, z, kv
   (Dateien bitgleich, Bericht ohne Zeiten gleich, z sah KEINEN kv-Eintrag, Log-Bloecke in alter Reihenfolge); Gegenprobe ohne Zurueckhalten sieht z den kv-Eintrag
"""
import os, sys, io, json, time, hashlib, shutil, tempfile, contextlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ["RCPARK_PLATZ_TOR"] = "test_ersetzt"; os.environ["RCPARK_SPEICHER_WIEDERHOL"] = "0"
import gesamtkette as GK, stufen_parallel as SP, laufzeit_bericht as LB

F = 0
def pruef(b, t):
    global F
    print(("    ok    " if b else "    FEHLER ") + t); F += (not b)

wurzel = tempfile.mkdtemp(prefix="test_stufen_parallel_", dir="/media/oem/scan/rc-park_tmp" if os.path.isdir("/media/oem/scan/rc-park_tmp") else None)
PYX = sys.executable


def stufe(name, aus, s=1.5, absturz=False, liest=()):
    code = (f"import time, sys, hashlib; time.sleep({s}); print('arbeite {name}', flush=True); "
            + ("raise ValueError('kaputt')" if absturz else
               f"open({aus!r}, 'wb').write(hashlib.sha256(b'{name}').digest() * 1000); print('fertig {name}')"))
    return dict(name=name, cmd=[PYX, "-c", code], ok=(0,), schreibt=[aus], liest=list(liest), ram_mb=10, gpu_mb=0)


def B_neu(d):
    return dict(schritte=[], _pfad=os.path.join(d, "bericht.json"))


def sequentiell(d, auftraege):
    B = B_neu(d); log = os.path.join(d, "k.log"); t = time.time()
    for A in auftraege: GK.lauf(B, A["name"], A["cmd"], log, ok=A["ok"])
    return B, time.time() - t, log


def parallel(d, auftraege, env=None, halter=None):
    B = B_neu(d); log = os.path.join(d, "k.log"); t = time.time()
    r = SP.ausfuehren(B, "test", auftraege, log, GK.lauf, GK.notiz, halter, env=dict(os.environ, RCPARK_STUFEN_PARALLEL="1", RCPARK_RAM_MB="9000", RCPARK_GPU_MB="1000", **(env or {})))
    return B, time.time() - t, log, r


def dateien(d):
    return {f: hashlib.sha256(open(os.path.join(d, f), "rb").read()).hexdigest() for f in sorted(os.listdir(d)) if f.endswith(".bin")}


def ohne_zeit(S):
    return [{k: v for k, v in e.items() if k not in ("sekunden", "start", "parallel")} for e in S if "rc" in e]


still = contextlib.redirect_stdout(io.StringIO())
# A
dA = os.path.join(wurzel, "a"); os.makedirs(dA)
with still: r = SP.ausfuehren(B_neu(dA), "t", [stufe("x", os.path.join(dA, "x.bin")), stufe("y", os.path.join(dA, "y.bin"))], os.path.join(dA, "k.log"), GK.lauf, GK.notiz, env={})
pruef(r == {} and not os.path.exists(os.path.join(dA, "x.bin")), "A Schalter aus -> {} und nichts gelaufen (alter Weg)")
# B
dS, dP = os.path.join(wurzel, "seq"), os.path.join(wurzel, "par"); os.makedirs(dS); os.makedirs(dP)
mk = lambda d: [stufe(n, os.path.join(d, n + ".bin")) for n in ("s1", "s2", "s3")]
with still: Bs, ts, ls = sequentiell(dS, mk(dS))
buf = io.StringIO()
with contextlib.redirect_stdout(buf): Bp, tp, lp, rp = parallel(dP, mk(dP))
pruef(dateien(dS) == dateien(dP) and len(dateien(dP)) == 3, f"B Ausgabedateien bitgleich parallel/sequentiell ({len(dateien(dP))} Dateien)")
pruef(tp < 0.75 * ts, f"B parallel kuerzer: {tp:.1f} s gegen {ts:.1f} s sequentiell")
pruef(ohne_zeit(Bs["schritte"]) == ohne_zeit(Bp["schritte"]), "B Bericht-Eintraege (ohne Zeiten) gleich und in Gruppenreihenfolge")
pruef(sorted(rp) == ["s1", "s2", "s3"] and all(rp[n][0] == 0 for n in rp), "B Rueckgabe je Stufe (rc 0)")
L = open(lp).read(); bl = [L.index(f"=== {n}") for n in ("s1", "s2", "s3")]
pruef(bl == sorted(bl) and all(L.index(f"fertig {n}") < (bl[i + 1] if i < 2 else len(L)) and L.index(f"fertig {n}") > bl[i] for i, n in enumerate(("s1", "s2", "s3"))),
      "B Kettenlog: Block je Stufe zusammen, Reihenfolge wie sequentiell")
o = buf.getvalue(); kz = [o.index(f"] {n}:") for n in ("s1", "s2", "s3")]; rcz = [o.index("rc 0", k) for k in kz]
pruef(kz == sorted(kz) and all(kz[i] < rcz[i] < (kz[i + 1] if i < 2 else len(o)) for i in range(3)), "B stdout: '[hh:mm:ss] stufe:' + 'rc'-Zeile je Stufe zusammen (laufzeit_bericht liest das Job-Log)")
pruef(not [f for f in os.listdir(dP) if f.endswith(".teil") or f.endswith(".bericht.json")], "B Teil-Logs/Teilberichte aufgeraeumt")
pruef(any(e.get("stufe") == "parallel_test" and e.get("ersparnis_s", -1) >= 0 for e in Bp["schritte"]), "B Notiz parallel_test mit Wandzeit/Ersparnis")
# C
dC = os.path.join(wurzel, "c"); os.makedirs(dC); gem = os.path.join(dC, "gemeinsam.bin")
with still: Bc, _, _, rc_ = parallel(dC, [stufe("c1", gem), stufe("c2", gem)])
pruef(rc_ == {} and any("Kollision" in (e.get("hinweis") or "") for e in Bc["schritte"]) and not os.path.exists(gem), "C Schreib-Schreib-Kollision -> {} (sequentiell), Notiz, nichts parallel gestartet")
with still: Bc2, _, _, rc2 = parallel(dC, [stufe("c3", os.path.join(dC, "u", "z.bin")), stufe("c4", os.path.join(dC, "w.bin"), liest=[os.path.join(dC, "u")])])
pruef(rc2 == {} and SP.konflikte([dict(name="a", schreibt=[os.path.join(dC, "m_*.jpg")]), dict(name="b", liest=[os.path.join(dC, "m_f00.jpg")])]),
      "C Lesen-nach-Schreiben (Ordner und Muster) -> Kollision erkannt")
pruef(not SP.konflikte([dict(name="a", schreibt=["/x/a.json"], liest=["/x/l"]), dict(name="b", schreibt=["/x/b.json"], liest=["/x/l"])]), "C gemeinsames Lesen ist keine Kollision")
# D
dD, dD2 = os.path.join(wurzel, "d"), os.path.join(wurzel, "d2"); os.makedirs(dD); os.makedirs(dD2)
mkD = lambda d: [stufe("d1", os.path.join(d, "d1.bin"), 0.5), stufe("d2", os.path.join(d, "d2.bin"), 0.3, absturz=True), stufe("d3", os.path.join(d, "d3.bin"), 0.5)]
with still: Bd_s, _, _ = sequentiell(dD, mkD(dD))
with still: Bd, _, _, rd = parallel(dD2, mkD(dD2))
e2 = [e for e in Bd["schritte"] if e.get("stufe") == "d2"]
pruef(rd["d2"][0] == 1 and e2 and e2[0]["ok"] is False and e2[0].get("fehler", "").startswith("Python-Absturz"), f"D Absturz gemeldet wie sequentiell: {e2[0].get('fehler') if e2 else None}")
pruef(ohne_zeit(Bd_s["schritte"]) == ohne_zeit(Bd["schritte"]) and dateien(dD) == dateien(dD2), "D Bericht und Dateien gleich wie sequentiell (andere Stufen fertig)")
# E
dE = os.path.join(wurzel, "e"); os.makedirs(dE)
with still: Be, _, _, re_ = parallel(dE, [dict(stufe("e1", os.path.join(dE, "e1.bin")), ram_mb=6000), dict(stufe("e2", os.path.join(dE, "e2.bin")), ram_mb=6000)])
pruef(re_ == {} and any("Budget" in (e.get("hinweis") or "") for e in Be["schritte"]), "E RAM-Budget (Buchung 9000 - 1500) zu klein fuer 2 x 6000 -> sequentiell")
with still: Be2, _, _, re2 = parallel(dE, [dict(stufe("e3", os.path.join(dE, "e3.bin")), gpu_mb=800), dict(stufe("e4", os.path.join(dE, "e4.bin")), gpu_mb=800)])
pruef(re2 == {}, "E VRAM-Budget (Buchung 1000) zu klein fuer 2 x 800 -> sequentiell")
aufrufe = []; alt_pt = GK.platz_tor_rc; GK.platz_tor_rc = lambda: 3
halter = [lambda rc: aufrufe.append(rc)]
try:
    with still: parallel(dE, [stufe("p1", os.path.join(dE, "p1.bin"), 0.1), stufe("p2", os.path.join(dE, "p2.bin"), 0.1)], halter=halter)
    pe = None
except SystemExit as ex: pe = ex.code
finally: GK.platz_tor_rc = alt_pt
pruef(pe == 3 and aufrufe == [3] and halter[0] is not None, f"E Platztor in der Gruppe -> SystemExit(3) im Hauptfaden, Abschluss einmal ({aufrufe})")
# F
dF = os.path.join(wurzel, "f"); Z = os.path.join(dF, "modelle", "obj"); D = os.path.join(dF, "daten"); os.makedirs(os.path.join(Z, "audit")); os.makedirs(os.path.join(D, "fassade_fein"))
ZJ = os.path.join(Z, "objekt.json"); json.dump(dict(stl="modelle/stl/obj_1-87.stl"), open(ZJ, "w")); gp = os.path.join(dF, "obj_gen.py"); open(gp, "w").write("#")
A_ = GK.ende_auftraege(Z, D, ZJ, "modelle/obj/objekt.json", "obj", gp, os.path.join(D, "fassade_fein"), "lauf_x")
pruef([a["name"] for a in A_] == ["malplan", "bestand_tor", "konvergenz"], f"F Endgruppe in alter Reihenfolge: {[a['name'] for a in A_]}")
pruef(SP.konflikte(A_) == [], f"F echte Endgruppe ohne Kollision: {SP.konflikte(A_)[:2]}")
pruef(all(a["name"] in SP.GRAPH for a in A_) and not set(SP.GRAPH) & set(SP.NICHT_PARALLEL), "F jede Gruppenstufe im Graph, keine zugleich 'nicht parallel'")
A2 = [dict(a) for a in A_]; A2[2] = dict(A2[2], schreibt=A2[2]["schreibt"] + [os.path.join(Z, "audit", "neben_details.json")])
pruef(bool(SP.konflikte(A2)), "F schriebe konvergenz neben_details.json, das bestand_tor liest -> Kollision (Gegenprobe)")
pruef(GK.ende_auftraege(Z, D, ZJ, "x", "obj", gp, None, "l", teillauf=True) == [], "F Teillauf -> keine Endstufen (wie vorher)")
# I  Schalter AUS == alter Weg: ende_auftraege() gegen eine WOERTLICHE Kopie der alten sequentiellen Bedingungen/Befehle (merge-1128 f9ad05f9d, gesamtkette.py
#    malplan/bestand_tor/konvergenz) fuer TEILLAUF an/aus x Teilbau aus/mit Zonen/ohne Zonen x malplan-Eingang x OHNE_BESTAND_TOR x KONVERGENZ_GROB x Generator da/fehlt
def alt_weg(Z, D, ZR, ziel, gp_, _mp_ein, lid_, TEILLAUF, _TB, env):
    PY = GK.PY; out = []
    if _mp_ein and os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB:
        out.append(("malplan", [PY, "-W", "ignore", "-I", "tools/malplan.py", _mp_ein, "--aus", os.path.join(Z, "audit"), "--objekt", ziel], (0, 3), None))
    _bt_laeuft = os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and os.path.exists(gp_) and env.get("OHNE_BESTAND_TOR") != "1" and not (_TB and not _TB["zonen"])
    if _bt_laeuft:
        out.append(("bestand_tor", [PY, "-W", "ignore", "-I", "tools/bestand_tor.py", ZR, "--daten", D] + (["--nur_zonen", ",".join(_TB["zonen"]), "--teilbau", _TB["bauteil"]] if _TB else []), (0, 2, 5), 3600))
    if os.path.isdir(os.path.join(Z, "audit")) and not TEILLAUF and not _TB:
        out.append(("konvergenz", [PY, "-W", "ignore", "-I", "tools/konvergenz.py", ZR, "--lauf", lid_, "--daten", D, "--grob", env.get("KONVERGENZ_GROB") or "auto"], (0, 3), 3600))
    return out
n_i, abw = 0, []
for tl in (False, True):
    for tb in (None, dict(zonen=["galerie", "vordach"], bauteil="galerie"), dict(zonen=[], bauteil="uhr")):
        for mp in (None, os.path.join(D, "fassade_fein")):
            for env_ in ({}, {"OHNE_BESTAND_TOR": "1"}, {"KONVERGENZ_GROB": "aus"}):
                for gp_ in (gp, gp + ".fehlt"):
                    neu = [(x["name"], x["cmd"], tuple(x["ok"]), x.get("timeout")) for x in GK.ende_auftraege(Z, D, ZJ, "modelle/obj/objekt.json", "obj", gp_, mp, "lauf_x", tl, env=env_, tb=tb)]
                    alt = alt_weg(Z, D, "modelle/obj/objekt.json", "obj", gp_, mp, "lauf_x", tl, tb, env_); n_i += 1
                    if neu != alt: abw.append((tl, tb, mp, env_, gp_, neu, alt))
pruef(not abw, f"I Schalter AUS: ende_auftraege == alter sequentieller Code in {n_i} Faellen (TEILLAUF x Teilbau x malplan x Umgebung x Generator){'' if not abw else ': ' + str(abw[0])[:300]}")
pruef(any(c[0] == "bestand_tor" and "--nur_zonen" in c[1] for c in alt_weg(Z, D, "x", "obj", gp, None, "l", False, dict(zonen=["g"], bauteil="g"), {})), "I Gegenprobe: Teilbau mit Zonen -> bestand_tor mit --nur_zonen/--teilbau")
# J  Ueberholen: Gruppe startet vor stufigkeit_tor/bestand_diff/freiraum_tor/tauschtest/schwellen_beleg; wer deren Dateien beruehrt, bleibt an alter Stelle
ende_z = GK.ende_zwischen(Z, D, ZJ, "obj")
gr_, gruende_ = SP.ueberholt(A_, ende_z, reihe=("malplan", "bestand_tor", "konvergenz"))
pruef([x["name"] for x in gr_] == ["malplan", "konvergenz"] and any(g.startswith("bestand_tor bleibt") and "bestand" in g for g in gruende_),
      f"J bestand_tor (schreibt bestand/, das stufigkeit_tor/bestand_diff vorher lesen) bleibt; konvergenz darf ueberholen (Schluessel-Ausnahme schwellen_beleg, K): {gruende_}")
pruef(SP.ueberholt(A_, [], reihe=("malplan", "bestand_tor", "konvergenz"))[0] == A_, "J ohne Zwischenstufen bleibt die Gruppe ganz (Verhalten wie vor dem Merge)")
ohne_bt = [x for x in A_ if x["name"] != "bestand_tor"]
pruef([x["name"] for x in SP.ueberholt(ohne_bt, [dict(name="s", vor="bestand_tor", liest=[os.path.join(Z, "audit", "konvergenz.jsonl")], schreibt=[])], reihe=("malplan", "bestand_tor", "konvergenz"))[0]] == ["malplan"],
      "J Zwischenstufe vor einer in diesem Lauf FEHLENDEN Gruppenstufe wird trotzdem als ueberholt erkannt")
pruef(GK.ende_zwischen(Z, D, ZJ, "obj", teillauf=True) == [] and GK.ende_zwischen(Z, D, ZJ, "obj", tb=dict(zonen=["g"], bauteil="g")) == [], "J Teillauf/Teilbau: keine Zwischenstufen (laufen dort nicht)")
# K  Gruppe 'tor'
e_, t_, gk_ = SP.ende_gruppen(A_, ende_z)
pruef(e_ == [] and [x["name"] for x in t_] == ["bestand_tor", "konvergenz"] and any("wartet auf Gruppe 'tor'" in g for g in gk_),
      f"K volle Endstufen: Gruppe 'ende' leer (malplan allein), Gruppe 'tor' = bestand_tor + konvergenz: {[x['name'] for x in e_]} / {[x['name'] for x in t_]}")
pruef([x["name"] for x in SP.ende_gruppen(A_, [])[0]] == ["malplan", "bestand_tor", "konvergenz"] and SP.ende_gruppen(A_, [])[1] == [],
      "K ohne Zwischenstufen: Gruppe 'ende' wie bisher ganz, keine Gruppe 'tor'")
kv_ohne = [dict(x, ohne_schluessel=()) if x["name"] == "konvergenz" else x for x in A_]
pruef(SP.ende_gruppen(kv_ohne, ende_z)[1] == [], "K Gegenprobe: ohne Schluessel-Beleg sperrt schwellen_beleg (audit/*.json) das Ueberholen -> keine Gruppe 'tor'")
kv_fr = [dict(x, liest=x["liest"] + [os.path.join(Z, "audit", "freiraum_tor.json")]) if x["name"] == "konvergenz" else x for x in A_]
pruef(SP.ende_gruppen(kv_fr, ende_z)[1] == [], "K Gegenprobe: laese konvergenz audit/freiraum_tor.json -> Ueberhol-Sperre, keine Gruppe 'tor'")
bt_ohne = [x for x in A_ if x["name"] != "bestand_tor"]
pruef(SP.ende_gruppen(bt_ohne, ende_z)[1] == [], "K ohne bestand_tor (OHNE_BESTAND_TOR / Generator fehlt) keine Gruppe 'tor'")
wae = [f for f in ("konvergenz.py", "wiederholstreuung.py") if "schwellen_herleitung" in open(os.path.join(HIER, f), encoding="utf-8").read()]
pruef(not wae, f"K Waechter: konvergenz schreibt keinen Block 'schwellen_herleitung' nach audit/ (sonst Ausnahme in ende_auftraege streichen): {wae}")
kvA = [x for x in A_ if x["name"] == "konvergenz"][0]
pruef(os.path.join(Z, "audit", "wiederholstreuung.json") in kvA["schreibt"], "K konvergenz-Schreibmenge nennt audit/wiederholstreuung.json (konvergenz.py:876)")
# L  Zurueckhalten + Nachreichen
def stufe_z(aus, bericht):
    code = (f"import json; S = json.load(open({bericht!r}))['schritte']; open({aus!r}, 'w').write(str(sum(1 for e in S if e.get('stufe') == 'kv')))")
    return dict(name="z", cmd=[PYX, "-c", code], ok=(0,), schreibt=[aus], liest=[bericht])
def lauf_L(d, modus):
    B = B_neu(d); log = os.path.join(d, "k.log"); t = time.time(); bt_, kv_ = stufe("bt", os.path.join(d, "bt.bin"), 1.5), stufe("kv", os.path.join(d, "kv.bin"), 1.5)
    z_ = stufe_z(os.path.join(d, "z.txt"), B["_pfad"])
    if modus == "seq":
        for A in (bt_, z_, kv_): GK.lauf(B, A["name"], A["cmd"], log, ok=A["ok"])
        return B, log, time.time() - t
    r = SP.ausfuehren(B, "tor", [bt_, kv_], log, GK.lauf, GK.notiz, None, env=dict(os.environ, RCPARK_STUFEN_PARALLEL="1", RCPARK_RAM_MB="9000", RCPARK_GPU_MB="1000"),
                      zurueck=("kv",) if modus == "zurueck" else ())
    GK.lauf(B, "z", z_["cmd"], log, ok=z_["ok"])
    if len(r.get("kv", ())) > 3: SP.nachreichen(B, log, r["kv"][3]); SP.nachreichen(B, log, r["kv"][3])      # zweimal: nur einmal angehaengt
    return B, log, time.time() - t
dLs, dLp, dLg = (os.path.join(wurzel, n) for n in ("ls", "lp", "lg")); [os.makedirs(x) for x in (dLs, dLp, dLg)]
with still: BLs, lLs, tLs = lauf_L(dLs, "seq")
bufL = io.StringIO()
with contextlib.redirect_stdout(bufL): BLp, lLp, tLp = lauf_L(dLp, "zurueck")
with still: BLg, _, _ = lauf_L(dLg, "ohne")
fz = lambda d: {f: open(os.path.join(d, f), "rb").read() for f in sorted(os.listdir(d)) if f.endswith((".bin", ".txt"))}
pruef(fz(dLs) == fz(dLp) and len(fz(dLp)) == 3 and open(os.path.join(dLp, "z.txt")).read() == "0",
      f"L Dateien bitgleich sequentiell/Gruppe 'tor', Zwischenstufe sah keinen kv-Eintrag (z.txt {open(os.path.join(dLp, 'z.txt')).read()})")
pruef(ohne_zeit(BLs["schritte"]) == ohne_zeit(BLp["schritte"]), f"L Bericht ohne Zeiten gleich (bt, z, kv): {[e['stufe'] for e in BLp['schritte']]}")
pruef(tLp < tLs - 1.0, f"L kuerzer: {tLp:.1f} s gegen {tLs:.1f} s")
LL = open(lLp).read(); pos_ = [LL.index(f"=== {n}") for n in ("bt", "z", "kv")]
pruef(pos_ == sorted(pos_) and LL.index("fertig kv") > pos_[2], "L Kettenlog: Bloecke bt, z, kv in alter Reihenfolge, kv-Block zusammen")
oL = bufL.getvalue(); pruef(oL.index("] z:") < oL.index("] kv:"), "L stdout: kv erst an seiner alten Stelle (nach z)")
pruef(not [f for f in os.listdir(dLp) if f.endswith(".teil") or f.endswith(".bericht.json")], "L Teil-Logs aufgeraeumt")
pruef(open(os.path.join(dLg, "z.txt")).read() == "1", "L Gegenprobe: ohne Zurueckhalten saehe die Zwischenstufe den kv-Eintrag (darum zurueck=('konvergenz',))")
# G
dG = os.path.join(wurzel, "g"); os.makedirs(dG); t0 = 1_800_000_000.0
S = [dict(stufe="LAUF_START", ok=True), dict(stufe="sfm", rc=0, ok=True, sekunden=600, start=t0),
     dict(stufe="bestand_tor", rc=0, ok=True, sekunden=1200, start=t0 + 600, parallel="ende"), dict(stufe="konvergenz", rc=0, ok=True, sekunden=900, start=t0 + 600, parallel="ende"),
     dict(stufe="parallel_ende", ok=True, wand_s=1200, summe_s=2100, ersparnis_s=900)]
bp = os.path.join(dG, "b.json"); json.dump(dict(schritte=S), open(bp, "w"))
ap = os.path.join(dG, "a.jsonl")
with open(ap, "w") as f_:
    for i in range(0, 1801, 10): f_.write(json.dumps(dict(t=t0 + i, kerne=1.0 if i <= 600 else 8.0, gpu=0.0 if i <= 600 else 50.0, vram_mb=3000, ram_frei_mb=5000)) + "\n")
lg = os.path.join(dG, "k.log"); open(lg, "w").write("=== sfm  [2026-11-28 10:00:00]\n")
aus = os.path.join(dG, "laufzeit.json"); json.dump(dict(zeit="vorher", wand_min=10.0, summe_min=10.0), open(aus, "w"))
with still: LB.main([lg, "--bericht", bp, "--ab-schritt", "1", "--auslastung", ap, "--aus", aus])
R = json.load(open(aus)); G_ = R["auslastung"]
pruef(R["wand_min"] == 30.0 and R["rechen_min"] == 45.0 and R["summe_min"] == 45.0, f"G Wandzeit 30 min (Gruppe parallel), Rechenzeit 45 min: {R['wand_min']} / {R['rechen_min']}")
pruef(abs(G_["leerlauf_anteil"] - 1 / 3) < 0.02 and abs(G_["gpu_stunden"] - 1200 * 0.5 / 3600) < 0.01 and G_["kern_stunden"] > 0, f"G Leerlauf 1/3, GPU-h 1200 s x 50 % = 0,17, Kern-h: {G_}")
pruef(R["top5"][0]["stufe"] == "bestand_tor" and R["top5"][0]["parallelisierbar"].startswith("ja") and "lief parallel" in R["top5"][0]["parallelisierbar"]
      and R["top5"][2]["parallelisierbar"].startswith("ungeprueft"), "G Top-5 mit 'parallelisierbar' aus dem Graph")
pruef(R["parallel_gemessen"].get("parallel_ende", {}).get("ersparnis_s") == 900 and not R["parallel_schaetzung"], "G gemessene Ersparnis aus der Notiz, keine Schaetzung fuer gelaufene Gruppe")
pruef(any(h.startswith("REGRESSION Laufzeit: 10.0 -> 30.0") for h in R["hinweise"]), f"G Regression gegen letzten Lauf gemeldet: {R['hinweise']}")
# H  Auslastungsmessung endet mit dem Elternprozess (kein Zeitplan), schreibt Proben
import subprocess
el = subprocess.Popen(["sleep", "1.2"]); hp = os.path.join(dG, "h", "a.jsonl"); t_h = time.time()
mp = subprocess.Popen([PYX, "-I", os.path.join(HIER, "auslastung_messen.py"), hp, "--eltern", str(el.pid), "--takt", "0.2"]); el.wait()
try: rc_h = mp.wait(timeout=15)
except subprocess.TimeoutExpired: mp.kill(); rc_h = None
P_ = LB.auslastung_lesen(hp)
pruef(rc_h == 0 and time.time() - t_h < 10 and len(P_) >= 3 and all(0 <= p["kerne"] <= (os.cpu_count() or 1) + 0.5 for p in P_), f"H Messung endet mit dem Elternprozess, {len(P_)} Proben, Kerne im Bereich")
shutil.rmtree(wurzel, ignore_errors=True)
print("ALLE TESTS BESTANDEN" if F == 0 else f"{F} FEHLER"); sys.exit(1 if F else 0)
