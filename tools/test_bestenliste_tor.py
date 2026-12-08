#!/usr/bin/env python3
"""test_bestenliste_tor.py - Klasse "Rueckschritt gegen den BESTEN frueheren Stand bleibt in keinem Test rot" (07.12.2026, TOR125/TOR126).
Ohne Rendern, ohne GPU (kuenstliche Voxel/Masken):
  1. GEERBT: Vorlauf hat den Fehler schon (gegen Vorlauf keine Aenderung), die Bestenliste-Referenz nicht -> ROT mit Referenzname (Fall kurz1207e
     auf Stand main1207c: Vordach-Ende r04 / Phantom-Balken r06 still geerbt).
  2. ausgenommen-Kasten der Referenz (spaeterer Stand dort mit Beleg gleich gut) -> nicht rot, in 'ausgenommen' (Bestenliste JE REGION).
  3. Laenge unter MELDE_M -> 'unter_schwelle', nicht rot.
  4. Deckung nur ueber Befund-Kennung bestenliste@... im Kasten + deckt_merge (geduldet mit Zitat); widerlegt deckt NICHT; fremder Ort deckt nicht.
  5. Zwei Referenzen sehen denselben Ort -> EIN Eintrag mit beiden Namen.
  6. Masken-Rundung (Cache): gepackt/entpackt identisch fuer alt und neu -> Nullvergleich ohne Aenderungspixel; echte Aenderung bleibt sichtbar.
  7. Kurzkette ruft das Tor (kurzkette.bestenliste_pruefung) und meldet rc 5 als ROT 'BESTENLISTE RUECKSCHRITT', rc 2 als ROT 'KEIN URTEIL'.
  8. merge_sperre.sh liest audit/bestenliste_tor.json (Feld rot) -> GESPERRT.
rc 0 = gruen, 1 = FEHLER."""
import os, sys, json, tempfile, subprocess, datetime as dt
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import aenderung_foto_tor as AT
import bestenliste_tor as BT

fehler = []
def pruef(bed, text):
    if not bed: fehler.append(text); print("FEHLER:", text)

L = 4 * AT.STIMME_M
band = [(5, 24, z) for z in range(22, 26)]                      # ~ x 4 y 19 z 18 (Voxel 0,8 m)
def foto(nr, vox): return dict(nr=nr, voxel=vox)
def fotos_schlechter(n=8, laenge=L): return [foto(f"f{i}", {k: [laenge, 0.0] for k in band}) for i in range(n)]
REF_BEST = dict(name="main1206d", ausgenommen=[]); REF_VOR = dict(name="vorlauf")
gross = 30.0                                                      # je Foto und Voxel -> Region weit ueber MELDE_M

# 1 geerbt
R_best = AT.regionen(fotos_schlechter(laenge=gross)); R_vor = AT.regionen([foto(f"f{i}", {}) for i in range(8)])
E = BT.urteil([(REF_BEST, R_best), (REF_VOR, R_vor)], {"befunde": []})
pruef(len(E["rot"]) == 1 and E["rot"][0]["referenzen"] == ["main1206d"], f"geerbter Rueckschritt gegen Bestenliste nicht ROT: {E['rot']}")
pruef(not R_vor, "gegen Vorlauf duerfte es keine Region geben (Ausgangslage des Falls)")
k_rot = E["rot"][0]["kennung"] if E["rot"] else ""
pruef(k_rot.startswith("bestenliste@x"), f"Kennung falsch: {k_rot}")

# 2 ausgenommen
ref_aus = dict(name="main1206d", ausgenommen=[dict(kasten=[[0, 0, 0], [10, 30, 30]], grund="Stand X dort mit Bild belegt gleich gut", befund="TOR999")])
E = BT.urteil([(ref_aus, R_best)], {"befunde": []})
pruef(not E["rot"] and len(E["ausgenommen"]) == 1, f"ausgenommen-Kasten wirkt nicht: rot {len(E['rot'])}, ausgenommen {len(E['ausgenommen'])}")

# 3 unter Meldeschwelle
R_klein = AT.regionen(fotos_schlechter(n=3, laenge=1.05 * AT.STIMME_M))
E = BT.urteil([(REF_BEST, R_klein)], {"befunde": []})
pruef(R_klein and not E["rot"] and len(E["unter_schwelle"]) == 1, f"kleine Region nicht unter Meldeschwelle: rot {len(E['rot'])} unter {len(E['unter_schwelle'])}")

# 4 Deckung
heute = dt.date.today().isoformat(); jetzt = dt.datetime.now().astimezone().isoformat(timespec="minutes")
def befund(status, kenn, **kw): return dict(id="TOR900", quelle="tor", status=status, erstellt=jetzt, text="x", beleg="b", kennungen=[kenn], **kw)
gd = befund("geduldet", k_rot, bis=heute, zitat="Nutzer 07.12.2026: 'dulden bis Fix'")
E = BT.urteil([(REF_BEST, R_best)], {"befunde": [gd]})
pruef(not E["rot"] and E["gedeckt"] and E["gedeckt"][0]["befund"] == "TOR900", "geduldeter Befund mit Kennung deckt nicht")
E = BT.urteil([(REF_BEST, R_best)], {"befunde": [befund("widerlegt", k_rot)]})
pruef(len(E["rot"]) == 1, "widerlegt darf das Tor nicht stummschalten (Tor reparieren / ausnehmen mit Beleg)")
E = BT.urteil([(REF_BEST, R_best)], {"befunde": [befund("geduldet", "bestenliste@x-20.0y0.0z0.0", bis=heute, zitat="Nutzer 07.12.2026: 'dulden bis Fix'")]})
pruef(len(E["rot"]) == 1, "Befund an fremdem Ort deckt")

# 5 zwei Referenzen, ein Ort
E = BT.urteil([(REF_BEST, R_best), (dict(name="main1206a"), AT.regionen(fotos_schlechter(laenge=gross / 2)))], {"befunde": []})
pruef(len(E["rot"]) == 1 and E["rot"][0]["referenzen"] == ["main1206a", "main1206d"], f"gleicher Ort aus 2 Referenzen nicht zusammengefasst: {[e['referenzen'] for e in E['rot']]}")

# 5b zwei beruehrende Regionen DERSELBEN Referenz (Beweislauf 07.12.: Vordach links r02 + Phantom-Balken r06) bleiben zwei Eintraege
r02 = dict(urteil="schlechter", mitte=[4.25, 12.55, 16.71], kasten=[[3.2, 10.4, 13.6], [5.6, 16.0, 20.8]], laenge_m=455.9, n_schlechter=47, n_besser=24, fotos_schlechter=[])
r06 = dict(urteil="schlechter", mitte=[3.84, 10.56, 11.52], kasten=[[3.2, 8.8, 10.4], [4.8, 12.0, 12.8]], laenge_m=110.0, n_schlechter=33, n_besser=12, fotos_schlechter=[])
E = BT.urteil([(REF_BEST, [r02, r06])], {"befunde": []})
pruef(len(E["rot"]) == 2, f"beruehrende Regionen einer Referenz verschmolzen: {[e['kennung'] for e in E['rot']]}")

# 6 Masken-Rundung + Nullvergleich
H, W = 60, 80; rng = np.random.default_rng(1)
dep = np.full((H, W), np.nan, np.float32); dep[10:50, 10:70] = 23.456 + rng.random((40, 60)).astype(np.float32)
hit = np.isfinite(dep); bad = np.zeros((H, W), bool); bad[20, 10:70] = True; me = np.zeros((H, W), bool); me[30, 10:70] = True
m = dict(hit=hit, dep=dep, bad=bad, me=me, R=np.eye(3), t=np.array([0, 0, 0.0]), P0=dict(W=W, H=H, f=100.0, cx=40.0, cy=30.0))
z = BT.masken_entpacken(BT.masken_packen(m)); z2 = BT.masken_entpacken(BT.masken_packen(m))
pruef((z["bad"] == bad).all() and (z["me"] == me).all() and (z["hit"] == hit).all(), "Packen/Entpacken veraendert Masken")
r, _ = AT.masken_vergleich("f0", z, z2, np.zeros(3), mit_bild=False)
pruef(r["aender_px"] == 0 and not r["voxel"], f"Nullvergleich nach Cache-Rundung nicht leer: {r['aender_px']} px")
m2 = dict(m, dep=np.where(np.arange(W)[None, :] > 40, dep - 2.0, dep).astype(np.float32), bad=bad | (np.arange(H)[:, None] == 40) & hit)
r, _ = AT.masken_vergleich("f0", z, BT.masken_entpacken(BT.masken_packen(m2)), np.zeros(3), mit_bild=False)
pruef(r["aender_px"] > AT.MIN_AENDER_PX and r["voxel"], "echte Aenderung nach Cache-Rundung unsichtbar")

# 7 Kurzkette
import kurzkette as KK
pruef(hasattr(KK, "bestenliste_pruefung"), "kurzkette.bestenliste_pruefung fehlt (Kurzkette prueft nicht gegen die Bestenliste)")
if hasattr(KK, "bestenliste_pruefung"):
    with tempfile.TemporaryDirectory() as td:
        A = os.path.join(td, "audit"); os.makedirs(A)
        def lauf_fn(rc, rot):
            def f(cmd, aus):
                os.makedirs(aus, exist_ok=True)
                json.dump(dict(rot=rot, gedeckt=[], unter_schwelle=[], laufzeit_s=1.0), open(os.path.join(aus, "bestenliste_tor.json"), "w")); return rc
            return f
        ctx = dict(ziel="x", repo=td, stand=td, aus=td, R=td, stl=os.path.join(td, "x.stl"), env=dict(os.environ))
        rot, info = KK.bestenliste_pruefung(ctx, lauf_fn=lauf_fn(5, [dict(kennung="bestenliste@x3.5y19.5z18.4", text="bestenliste@x3.5y19.5z18.4: SCHLECHTER")]))
        pruef(any(x.startswith("BESTENLISTE RUECKSCHRITT") for x in rot), f"Kurzkette meldet rc 5 nicht ROT: {rot}")
        rot, info = KK.bestenliste_pruefung(ctx, lauf_fn=lauf_fn(2, []))
        pruef(any("KEIN URTEIL" in x for x in rot), f"Kurzkette meldet rc 2 (kein Urteil) nicht ROT: {rot}")
        rot, info = KK.bestenliste_pruefung(ctx, lauf_fn=lauf_fn(0, []))
        pruef(not rot, f"Kurzkette meldet rc 0 als ROT: {rot}")

# 8 merge_sperre
with tempfile.TemporaryDirectory() as td:
    A = os.path.join(td, "obj", "audit"); os.makedirs(A)
    json.dump(dict(zeit="2026-12-07 20:00:00", rot=[dict(kennung="bestenliste@x3.5y19.5z18.4", text="bestenliste@x3.5y19.5z18.4: SCHLECHTER")]),
              open(os.path.join(A, "bestenliste_tor.json"), "w"))
    bf = os.path.join(td, "befunde.json"); json.dump({"frist_h": 24, "befunde": []}, open(bf, "w"))
    p = subprocess.run(["bash", os.path.join(HIER, "merge_sperre.sh"), "obj"], capture_output=True, text=True,
                       env=dict(os.environ, RCPARK_MERGE_SPERRE_WURZEL=td, RCPARK_BEFUNDE=bf))
    pruef(any(z.startswith("MERGE GESPERRT") and "bestenliste_tor.json" in z for z in p.stdout.splitlines()), f"merge_sperre liest bestenliste_tor.json nicht: {p.stdout[-400:]}")

# 9 TOR129 (07.12.2026): Kurzkette mit --repo = Worktree OHNE SfM-Daten (messprotokoll/K-*.json sind nicht in git) - das Tor bekam die objekt.json
#   des Worktrees und sagte in JEDER Agenten-Kurzkette 'KEIN URTEIL: keine Kameras'. Kamera-/Objektquelle muss der eingefrorene Stand (ctx R) sein,
#   der Code der des geprueften Stands (R/tools); und fehlen Kameras doch, nennt das Tor den Grund (Ordner, Zahl K-*.json, Fotoordner).
import fotokanten_tor as FK
if hasattr(KK, "bestenliste_pruefung"):
    with tempfile.TemporaryDirectory() as td:
        wt = os.path.join(td, "worktree"); R = os.path.join(td, "kurz", "repo")
        for r_ in (wt, R):
            os.makedirs(os.path.join(r_, "modelle", "x", "messprotokoll")); json.dump(dict(fotos_dir="daten/x/fotos"), open(os.path.join(r_, "modelle", "x", "objekt.json"), "w"))
        os.makedirs(os.path.join(R, "daten", "x", "fotos")); open(os.path.join(R, "daten", "x", "fotos", "0001_a.jpg"), "wb").close()
        json.dump(dict(kamera=dict(rvec=[0, 0, 0], t=[0, 0, 5], f_px=100, bild=[80, 60], sfm_guete=dict(klasse="gut"))),
                  open(os.path.join(R, "modelle", "x", "messprotokoll", "K-0001.json"), "w"))
        os.symlink(HIER, os.path.join(R, "tools"))
        cmds = []
        def f9(cmd, aus): cmds.append(cmd); return 2
        ctx = dict(ziel="x", repo=wt, stand=os.path.join(td, "stand"), aus=os.path.join(td, "kurz"), R=R, stl=os.path.join(R, "x.stl"), env=dict(os.environ))
        KK.bestenliste_pruefung(ctx, lauf_fn=f9)
        objp = cmds[0][cmds[0].index("pruefen") + 1]
        kams, _ = FK.kameras_waehlen(objp, json.load(open(objp)), os.path.dirname(os.path.dirname(os.path.dirname(objp))), 1000)
        pruef(len(kams) == 1, f"Kurzkette gibt dem Bestenlisten-Tor eine objekt.json ohne Kameras ({objp}) - Tor stumm in jeder Agenten-Kurzkette (TOR129)")
        skript = next((c for c in cmds[0] if c.endswith("bestenliste_tor.py")), "")
        pruef(os.path.dirname(skript) == os.path.join(R, "tools"), f"Bestenlisten-Tor laeuft nicht mit dem Code des geprueften Stands ({skript} statt {R}/tools)")
        # Grund statt nacktem 'keine Kameras'
        g = BT.kameras_fehlen_grund(os.path.join(wt, "modelle", "x", "objekt.json"), dict(fotos_dir="daten/x/fotos"), wt) if hasattr(BT, "kameras_fehlen_grund") else ""
        pruef("0 K-*.json" in g and "messprotokoll" in g and "eingefroren" in g, f"fehlende Kameras ohne benannten Grund: '{g}'")
        pruef('"KEIN URTEIL: keine Kameras"' not in open(os.path.join(HIER, "bestenliste_tor.py")).read(), "Bestenlisten-Tor meldet noch nacktes 'KEIN URTEIL: keine Kameras' ohne Grund")

# 10 LAUFZEIT 08.12.2026 (kurz_20261208_105634: 465 s, Referenz-Cache 0/284 Treffer): jede Kurzkette arbeitet in einer eigenen Repo-Kopie; der Cache-
#    Schluessel enthielt Pfade (Foto, Wolke, Himmel-Ordner) -> Referenzen in JEDER Kette neu gerendert. Gleicher Inhalt an anderem Ort = derselbe Schluessel;
#    anderer Himmel-/Segmentierungsinhalt = anderer Schluessel (sonst falsche Masken aus dem Cache).
with tempfile.TemporaryDirectory() as td:
    stl = os.path.join(td, "r.stl"); open(stl, "wb").write(b"solid x\nendsolid x\n")
    wl = os.path.join(td, "wolke.npy"); np.save(wl, np.zeros((5, 3), np.float32))
    def kopie(name, himmel=b"PNG1", seg=b"SEG1"):
        r_ = os.path.join(td, name); hc = os.path.join(r_, "audit", "himmel_cache"); sd = os.path.join(r_, "seg"); fo = os.path.join(r_, "fotos")
        for d in (hc, sd, fo): os.makedirs(d, exist_ok=True)
        open(os.path.join(hc, "umriss_0001_a.png"), "wb").write(himmel); open(os.path.join(sd, "0001_a.png"), "wb").write(seg)
        open(os.path.join(fo, "0001_a.jpg"), "wb").write(b"JPEGDATA")
        wk = os.path.join(r_, "wolke.npy")
        if not os.path.exists(wk): os.symlink(wl, wk)
        U = dict(seg_dir=sd, wolke=wk, hdirs=[hc, os.path.join(td, "himmel_global")], segnamen={1: "sky"}, rv=np.zeros(3))
        cam = dict(nr="0001_a", foto=os.path.join(fo, "0001_a.jpg"), R=np.eye(3), k=dict(t=[0, 0, 5], f_px=100, cx=40, cy=30, k1=0, bild=[80, 60]))
        M = BT.Masken(stl, {}, U, 1280, cache=os.path.join(td, "cache"), objname="x")
        return M.dir, (BT._kam_schluessel(cam, U["rv"], U) if "U" in BT._kam_schluessel.__code__.co_varnames else BT._kam_schluessel(cam, U["rv"]))
    a, b, c, d_ = kopie("kurz_1/repo"), kopie("kurz_2/repo"), kopie("kurz_3/repo", himmel=b"PNG2"), kopie("kurz_4/repo", seg=b"SEG2")
    pruef(a[0] == b[0], f"Cache-Ordner haengt am Pfad der Repo-Kopie ({os.path.basename(a[0])} != {os.path.basename(b[0])}) - Referenzen in jeder Kurzkette neu gerendert")
    pruef(a[1] == b[1], "Kamera-Schluessel haengt am Fotopfad der Repo-Kopie - Referenzen in jeder Kurzkette neu gerendert")
    pruef(a[1] != c[1], "anderer Himmel-Cache-Inhalt ergibt denselben Kamera-Schluessel (veraltete Masken aus dem Cache)")
    pruef(a[1] != d_[1], "anderer Segmentierungs-Inhalt ergibt denselben Kamera-Schluessel (veraltete Masken aus dem Cache)")

print("GRUEN test_bestenliste_tor" if not fehler else f"ROT test_bestenliste_tor: {len(fehler)} Fehler")
sys.exit(1 if fehler else 0)
