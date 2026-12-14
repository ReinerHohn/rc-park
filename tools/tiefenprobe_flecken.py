#!/usr/bin/env python3
"""tiefenprobe_flecken.py - NACHPROBE JE FINDER-FLECK mit der Kanten-Tiefenprobe (Nahkameras) + RAUSCHBAND der Probe (11.12.2026, Plan P-J, MM79).
Synonyme: Tiefenprobe Nachprobe, Fleck-Nachprobe, Rauschband Tiefenprobe, Gegenprobe passende Kanten, Finder-Luecke Torbogen-Scheitel, Tiefenfehler im Fernbild.
Verwandt: tools/kanten_tiefenprobe_nah.py (die Probe selbst), tools/abweichungsfinder.py (Flecken, abweichungen_liste.json), tools/abweichung_rauschen.py
(Rauschband des Finders - Vorbild fuer tools/tiefenprobe_rauschen.json).

WARUM: Der Finder vergleicht Kanten IM BILD; ein Tiefenfehler einer Kante, die im Fernbild auf einer echten Fotokante anderer Tiefe liegt (Sued-Torbogen
kurz_20261210_230349: Scheitel 0,34 m daneben, Finder nur 'zuviel' 0,08-0,10 m), bleibt klein gewichtet. Die Tiefenprobe misst die Kante in voller
Aufloesung mit Nahkameras - bisher nur von Hand mit Kasten. Dieses Werkzeug haengt sie AN DIE FLECKEN: je Fleck mit Kantenart (zuviel_kante,
umriss_innen, versetzt) ein Kasten = Fleck-Kasten + KT.ABSCHNITT_M Rand, Probe, Urteil gegen das Rauschband -> neue Spalte 'tiefenprobe' je Befund.
NUR PRUEFUNG: baut keine Gestalt (OBERSTE REGEL), aendert weder Flecken noch Schwere noch finder_version (kein Linealwechsel, Spalte additiv).

UNTERBEFEHLE
  gegenprobe OBJ --liste L --stl S --aus DIR [--n 8] [--kasten x0 x1 y0 y1 z0 z1 --name N ...]
      Waehlt automatisch Kaesten an Modellkanten OHNE Finder-Fleck (jede Art, Fleck-Kasten + Rand) - ANNAHME: dort passt das Modell - und misst sie
      mit der Probe (ohne Rauschband). Kastengroesse = Median der Fleck-Kaesten (mit Rand) der Kantenarten dieser Liste (aus den Daten, keine Zahl).
      Gitter ueber die Modellhuelle, je Wandrichtung reihum, nur Kaesten mit >= RP.MIN_FOTOS Nahkameras. Zusaetzliche Handkaesten mit --kasten/--name.
  rauschband DIR/gegenprobe.json [...] --aus tools/tiefenprobe_rauschen.json
      band.abschnitt_m      = QUANTIL_ABSCHNITT der |Versatz| aller belegten Abschnitte (Urteil passt/abweichung/unsicher) der Gegenproben
                              -> Urteil je Abschnitt in kanten_tiefenprobe_nah.auswerten (schwelle_m).
      band.kasten_versatz_m = groesster SYSTEMATISCHER Versatz (Median tiefe/quer mit Vorzeichen, siehe systematik) unter den Gegenproben mit
                              >= MIN_ABSCHNITTE belegten Abschnitten -> Urteil je Fleck. (Erster Entwurf Median |Versatz| verworfen: Gegenproben 0,05-0,26,
                              das Rauschen je Abschnitt ist gross, aber ohne Richtung - Sued-Torbogen alt waere im Band verschwunden.)
  nachprobe OBJ --liste L --stl S --aus DIR [--aus_liste L2] [--rauschen R] [--nur 61,65]
      je Fleck der KANTENARTEN: Kasten, Probe (Rauschband je Abschnitt), fleck_urteil -> 'tiefenprobe' {urteil passt|abweichung|unbestimmt, versatz_m,
      grund, ...}. Schreibt die ganze Liste mit der neuen Spalte nach --aus_liste (Standard: DIR/abweichungen_liste_tiefenprobe.json; NIE in einen
      fremden Laufordner, ausser --aus_liste zeigt ausdruecklich dorthin) und DIR/nachprobe.json. Logzeilen 'TIEFENPROBE_FLECK <nr> <art> <urteil> ...'.
      Kopf 'tiefenprobe_nachprobe' traegt stl_sha1 + liste_sha1 (Frische per Inhalt, MM71) und zaehlung {kantenflecken, gemessen, nicht_messbar, Gruende};
      nicht messbare Kantenflecken (kein Kasten / zu wenig Nahkameras / < MIN_ABSCHNITTE) laut 'TIEFENPROBE_FLECK NICHT_MESSBAR' + eingabe_zaehlung.
      KETTE (11.12.2026, MM79 automatisch): tools/kurzkette.py tiefenprobe_kurz nach der Finder-Stufe (Ausgabe <kurzlauf>/tiefenprobe + Kopie
      <kurzlauf>/repo/modelle/<ziel>/audit/tiefenprobe/); tools/gesamtkette.py nach dem abweichungsfinder (<daten>/tiefenprobe). arbeitsliste_ordnen = Anzeige.
fleck_urteil: belegte Abschnitte (passt/abweichung/unsicher) < MIN_ABSCHNITTE -> 'unbestimmt'; systematischer Versatz > band.kasten_versatz_m -> 'abweichung', sonst 'passt'.
GPU: wie kanten_tiefenprobe_nah (kante_gpu.geraet_flexibel; Budget gpu_budget.txt). Test: tools/test_tiefenprobe_flecken.py (ohne GPU).
rc 0 = fertig, 2 = keine Kaesten/kein Rauschband, 1 = Absturz."""
import os, sys, json, math, argparse, time, hashlib
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
if HIER not in sys.path: sys.path.insert(0, HIER)
import kanten_tiefenprobe_nah as KT

KANTENARTEN = ("zuviel_kante", "umriss_innen", "versetzt")   # A Fleckarten, die eine MODELLKANTE am Ort haben (fehlt_* = keine Modellkante zum Proben)
MIN_ABSCHNITTE = 3        # A Median je Kasten erst ab 3 belegten Abschnitten (darunter ist ein Median ein Einzelwert)
QUANTIL_ABSCHNITT = 0.9   # B Rauschband je Abschnitt: 90 % der Abschnitte an passenden Kanten liegen darunter (1 von 10 schlaegt an Rauschen an)
N_GEGENPROBE = 8          # A Rechenaufwand: Zahl automatisch gewaehlter Gegenproben-Kaesten (je ~30-60 s)
BELEGT = ("passt", "abweichung", "unsicher")


# ------------------------------------------------------------------------------------------------ Kaesten
def fleck_kasten(b, rand=None):
    """Fleck-Kasten [[lo],[hi]] -> [x0 x1 y0 y1 z0 z1] mit Rand KT.ABSCHNITT_M (ein Abschnitt ueber das Fleckende, flache Kaesten bekommen Dicke)."""
    r = KT.ABSCHNITT_M if rand is None else rand
    lo, hi = np.asarray(b["kasten"][0], float) - r, np.asarray(b["kasten"][1], float) + r
    return [float(v) for p in zip(lo, hi) for v in p]


def _schneidet(k1, k2):
    return all(k1[2 * i] <= k2[2 * i + 1] and k2[2 * i] <= k1[2 * i + 1] for i in range(3))


def aussen_normale(mesh, kasten):
    """Wandnormale eines Kastens aus den Flaechen, die NACH AUSSEN zeigen (weg von der Modellmitte, waagrecht) - ohne Kameras.
    Grund: ohne Blickpunkt gewinnen in Kaesten am Torbogen die Laibungsflaechen (Normale +-y statt -x, Gegenprobe-Lauf 11.12.)."""
    lo, hi = np.asarray(kasten[0::2], float), np.asarray(kasten[1::2], float); c = 0.5 * (lo + hi); m = mesh.bounds.mean(0)
    d = c - m; d[2] = 0.0
    if np.linalg.norm(d) < 1e-6: return KT.hauptnormale(mesh, kasten)
    return KT.hauptnormale(mesh, kasten, kam_mitte=c + 1e3 * KT._norm(d))


def fleck_normale(mesh, kasten, b, kams):
    """Wandnormale eines Fleck-Kastens = aussen_normale (GLEICHES Lineal wie die Gegenproben des Rauschbands); nur ohne Aussenflaeche die Flaechen,
    die zu den Fotos des Flecks zeigen. Erster Entwurf (Fotos zuerst) verworfen, Lauf 11.12.: Mittel der Fleck-Fotostandorte gab schraege Normalen
    (Nord-Bogen Fleck 39 [0,84 -0,54], Fleck 70 [0,72 0,70]) bzw. die Laibung (Sued Fleck 61/65 -y) statt der Wand."""
    N = aussen_normale(mesh, kasten)
    if N is not None: return N
    C = [kams[n].C for n in b.get("fotos", []) if n in kams]
    return KT.hauptnormale(mesh, kasten, kam_mitte=np.mean(C, 0)) if C else None


def gegenprobe_kaesten(mesh, befunde, n=N_GEGENPROBE, z_max=None, ausschluss=()):
    """Kaesten an Modellkanten ohne jeden Finder-Fleck und ausserhalb der ausschluss-Kaesten (bekannte Befunde, Beweis-Kaesten: nie im eigenen Band).
    Groesse = Median der Fleck-Kaesten (Kantenarten, mit Rand) je Achse, Wandachsen gleich. Normale = aussen_normale.
    -> Liste (name, kasten, normale) in fester Reihenfolge (Hoehe aufwaerts, je Wandrichtung reihum)."""
    ks = [fleck_kasten(b) for b in befunde if b.get("art") in KANTENARTEN and b.get("kasten")]
    if not ks: return []
    ext = np.median(np.array([[k[1] - k[0], k[3] - k[2], k[5] - k[4]] for k in ks]), axis=0)
    w = float(max(ext[0], ext[1])); h = float(ext[2])            # waagrechte Kastenbreite (Wandrichtung unbekannt) = groessere der beiden Achsen
    alle = [fleck_kasten(b) for b in befunde if b.get("kasten")] + [list(map(float, k)) for k in ausschluss]
    lo, hi = mesh.bounds; zt = hi[2] if z_max is None else min(hi[2], z_max)
    kand = {}
    for z0 in np.arange(lo[2], zt - h + 1e-9, h):
        for x0 in np.arange(lo[0], hi[0] - w + 1e-9, w):
            for y0 in np.arange(lo[1], hi[1] - w + 1e-9, w):
                k = [float(x0), float(x0 + w), float(y0), float(y0 + w), float(z0), float(z0 + h)]
                if any(_schneidet(k, f) for f in alle): continue
                N = aussen_normale(mesh, k)
                if N is None: continue
                az = int(((math.degrees(math.atan2(N[1], N[0])) + 45) % 360) // 90)       # Wandrichtung (4 Klassen)
                kand.setdefault(az, []).append((round(float(z0), 3), k, N))
    out, i = [], 0
    reihen = [sorted(v, key=lambda e: (e[0], e[1])) for _, v in sorted(kand.items())]
    while len(out) < n and any(reihen):
        r = reihen[i % len(reihen)]
        if r: z, k, N = r.pop(0); out.append((f"g{len(out):02d}_w{sorted(kand)[i % len(reihen)]}", k, N))
        i += 1
    return out


# ------------------------------------------------------------------------------------------------ Probe je Kasten
class Bildspeicher:
    """Graubilder in voller Aufloesung, ueber Kaesten geteilt (begrenzt: aelteste fliegen raus)."""
    def __init__(self, n_max=80): self.d, self.n_max = {}, n_max
    def holen(self, name, bl):
        if name not in self.d:
            if len(self.d) >= self.n_max: self.d.pop(next(iter(self.d)))
            self.d[name] = bl(name)
        return self.d[name]


def kasten_proben(objp, mesh, kasten, speicher, dev, schwelle_m=None, normale=None, n_max=12):
    """Probe in einem Kasten -> dict(status, abschnitte, kameras, normale). status: ok | keine Flaeche | keine Modellkante | zu wenig Nahkameras."""
    import rueckprojektion as RP
    N = KT._norm(normale) if normale is not None else KT.hauptnormale(mesh, kasten)
    if N is None: return dict(status="keine Flaeche", abschnitte=[], kameras=[])
    pr = KT.kanten_proben(mesh, kasten, N)
    if pr is None: return dict(status="keine Modellkante", abschnitte=[], kameras=[], normale=N.tolist())
    kams, bl, wahl = KT.nahkameras(objp, kasten, N, None, n_max)
    if len(kams) < RP.MIN_FOTOS: return dict(status="zu wenig Nahkameras", abschnitte=[], kameras=list(kams), normale=N.tolist())
    bilder = {n: speicher.holen(n, bl) for n in kams}
    mess = KT.proben_messen(pr, kams, bilder, mesh, dev=dev)
    ab = KT.auswerten(pr, mess, schwelle_m=schwelle_m); KT.zusammenfassen(ab)
    return dict(status="ok", abschnitte=ab, kameras=list(kams), normale=[round(float(x), 4) for x in N], _pr=pr, _kams=kams, _bilder=bilder, _sicht=mess["sicht"])


def fleck_bilder(r, pfad_vorn, n=3):
    """Ueberlagerungsbilder (Modellkanten ROT, triangulierte Fotokante GRUEN) fuer die n Fotos mit den meisten sichtbaren Proben -> Pfadliste."""
    pr, kams = r.get("_pr"), r.get("_kams") or {}
    if pr is None: return []
    def im_bild(nm):
        k = kams[nm]; x, y, z = k.proj(pr["P"]); return float(((z > 0.3) & (x >= 0) & (x < k.W) & (y >= 0) & (y < k.H)).mean()) * r["_sicht"].get(nm, 0.0)
    out = []
    for nm in sorted(kams, key=lambda q: (-im_bild(q), q))[:n]:
        p = f"{pfad_vorn}_{nm}.jpg"
        if KT.bild_ueberlagerung(p, r["_bilder"][nm], kams[nm], pr, r["abschnitte"]): out.append(p)
    return out


def systematik(abschnitte):
    """Belegte Abschnitte -> (systematischer Versatz m, Median |Versatz| m, Median tiefe, Median quer, Liste |Versatz|).
    Systematisch = Betrag aus Median tiefe (nur Abschnitte mit bestimmter Tiefe) und Median quer MIT VORZEICHEN: Rauschen der Probe streut je Abschnitt
    in beide Richtungen und mittelt sich weg (Gegenproben 11.12.: Median quer -0,07..+0,10, Q90 |Versatz| 0,16-0,50), ein Formfehler zieht alle
    Abschnitte einer Kante in dieselbe Richtung (Sued-Torbogen alt: quer +0,32). Quer-Vorzeichen: KT (+ = hoeher bzw. weg von der Kastenmitte)."""
    bel = [e for e in abschnitte if e.get("urteil") in BELEGT]
    if not bel: return None, None, None, None, []
    bt = sorted(float(e["betrag_m"]) for e in bel)
    dt = sorted(float(e["versatz_tiefe_m"]) for e in bel if e.get("tiefe_bestimmt")); dq = sorted(float(e["versatz_quer_m"]) for e in bel)
    mt = float(np.median(dt)) if dt else 0.0; mq = float(np.median(dq))
    return math.hypot(mt, mq), float(np.median(bt)), (mt if dt else None), mq, bt


def fleck_urteil(abschnitte, band, status="ok"):
    """Urteil je Fleck aus den Abschnitten seines Kastens (reihenfolgeunabhaengig). band = tiefenprobe_rauschen.json['band'] oder None.
    'abweichung', wenn der SYSTEMATISCHE Versatz (systematik) ueber band.kasten_versatz_m liegt.
    -> dict(urteil passt|abweichung|unbestimmt, grund, versatz_m (systematisch), median_betrag_m, n_abschnitte, n_belegt, n_ueber_band, median_tiefe_m, median_quer_m)."""
    bel = [e for e in abschnitte if e.get("urteil") in BELEGT]
    out = dict(n_abschnitte=len(abschnitte), n_belegt=len(bel))
    if status != "ok": return dict(out, urteil="unbestimmt", grund=status, versatz_m=None)
    if band is None: return dict(out, urteil="unbestimmt", grund="kein Rauschband", versatz_m=None)
    if len(bel) < MIN_ABSCHNITTE: return dict(out, urteil="unbestimmt", grund=f"nur {len(bel)} belegte Abschnitte (< {MIN_ABSCHNITTE})", versatz_m=None)
    sv, mb, mt, mq, bt = systematik(bel)
    n_ueber = int(sum(b > band["abschnitt_m"] for b in bt)); anteil_ueber = n_ueber / len(bt)
    # 14.12.2026 S03 (RECALL, Fleck stein1212#3 Umgang-Kaesten ohne Fotokante: systematischer Versatz 0,064 'passt', aber 29 von 69 belegten Abschnitten ueber dem
    # Abschnittsband, Median |Versatz| 0,295 > alle Gegenproben): der gerichtete Versatz MITTELT SICH WEG, wenn ein Teil der Abschnitte nach +, ein Teil nach - liegt
    # oder die Modellkante nur stellenweise auf einer Fotokante sitzt. Die Streuung (Anteil Abschnitte ueber dem Band) hat die Gegenprobe-Obergrenze ueber_anteil_max.
    streu = band.get("ueber_anteil_max") is not None and n_ueber >= MIN_ABSCHNITTE and anteil_ueber > band["ueber_anteil_max"]
    u = "abweichung" if (sv > band["kasten_versatz_m"] or streu) else "passt"
    grund = f"systematischer Versatz {sv:.3f} {'>' if sv > band['kasten_versatz_m'] else '<='} Band {band['kasten_versatz_m']}"
    if streu: grund += f"; STREUUNG {n_ueber}/{len(bt)} Abschnitte ueber {band['abschnitt_m']} m = {anteil_ueber:.2f} > Gegenprobe-Maximum {band['ueber_anteil_max']}"
    return dict(out, urteil=u, grund=grund, streuung=bool(streu),
                versatz_m=round(sv, 3), median_betrag_m=round(mb, 3), max_m=round(max(bt), 3), n_ueber_band=n_ueber,
                median_tiefe_m=round(mt, 3) if mt is not None else None, median_quer_m=round(mq, 3))


def rauschband_herleiten(kaesten):
    """kaesten: Liste dict(name, abschnitte) der Gegenproben (Probe ohne Rauschband) -> (band, je Kasten).
    abschnitt_m = QUANTIL_ABSCHNITT der |Versatz| aller belegten Abschnitte; kasten_versatz_m = groesster systematischer Versatz unter den Kaesten
    mit >= MIN_ABSCHNITTE belegten Abschnitten (jeder passende Kasten muss 'passt' ergeben). ueber_anteil_max (14.12.2026 S03) = groesster Anteil der belegten
    Abschnitte ueber abschnitt_m in einem Gegenproben-Kasten (Streuung, siehe fleck_urteil)."""
    alle, je, je_bt = [], [], []
    for k in kaesten:
        sv, mb, mt, mq, bt = systematik(k["abschnitte"])
        alle += bt; je_bt.append(dict(bt=bt))
        je.append(dict(name=k["name"], n_belegt=len(bt), versatz_m=round(sv, 3) if sv is not None else None, median_betrag_m=round(mb, 3) if mb is not None else None,
                       median_tiefe_m=round(mt, 3) if mt is not None else None, median_quer_m=round(mq, 3) if mq is not None else None))
    nutz = [j for j in je if j["n_belegt"] >= MIN_ABSCHNITTE]
    if len(alle) < MIN_ABSCHNITTE or not nutz: return None, je
    q_ = float(np.quantile(alle, QUANTIL_ABSCHNITT)); ue = [float(np.mean(np.array(k["bt"]) > q_)) for k in je_bt if len(k["bt"]) >= MIN_ABSCHNITTE]
    band = dict(abschnitt_m=round(q_, 3), kasten_versatz_m=round(max(j["versatz_m"] for j in nutz), 3), ueber_anteil_max=round(max(ue), 3) if ue else None,
                kasten_median_betrag_max_m=round(max(j["median_betrag_m"] for j in nutz), 3),
                n_abschnitte=len(alle), n_kaesten=len(nutz), median_aller_m=round(float(np.median(alle)), 3))
    return band, je


# ------------------------------------------------------------------------------------------------ Befehle
def _laden(a):
    import fotokanten_tor as FK
    obj = json.load(open(a.objekt)); mesh = FK.stl_laden(a.stl, obj.get("stl_massstab", 87) / 1000.0)
    L = json.load(open(a.liste)); return mesh, L


def cmd_gegenprobe(a):
    mesh, L = _laden(a); os.makedirs(a.aus, exist_ok=True); dev = KT._geraet(); sp = Bildspeicher()
    kk = [(f"hand_{n}", k, None) for n, k in zip(a.name or [], [a.kasten[i:i + 6] for i in range(0, len(a.kasten or []), 6)])]
    aus_k = [a.ausschluss[i:i + 6] for i in range(0, len(a.ausschluss or []), 6)]
    for k in aus_k: print(f"GEGENPROBE Ausschluss {k}", flush=True)
    nh = len(kk); kk += gegenprobe_kaesten(mesh, L["befunde"], 10 ** 6, a.z_max, aus_k)
    print(f"GEGENPROBE {len(kk) - nh} Kandidaten (ohne Finder-Fleck) + {nh} Handkaesten, Ziel {a.n} gemessene, STL {a.stl}, Geraet {dev}", flush=True)
    erg = []
    for j, (n, k, N) in enumerate(kk):
        if j >= nh and sum(e["status"] == "ok" for e in erg[nh:]) >= a.n: break
        t = time.time(); r = kasten_proben(a.objekt, mesh, k, sp, dev, None, N)
        bt = [e["betrag_m"] for e in r["abschnitte"] if e.get("urteil") in BELEGT]
        print(f"GEGENPROBE {n} kasten {[round(x, 2) for x in k]}: {r['status']}, Kameras {len(r['kameras'])}, Abschnitte {len(r['abschnitte'])}, belegt {len(bt)}, "
              f"Median |Versatz| {np.median(bt) if bt else float('nan'):.3f} ({time.time() - t:.0f} s)", flush=True)
        erg.append(dict(name=n, kasten=k, **{q: v for q, v in r.items() if not q.startswith("_")}))
    json.dump(dict(werkzeug="tools/tiefenprobe_flecken.py gegenprobe", stl=os.path.abspath(a.stl), liste=os.path.abspath(a.liste), kaesten=erg),
              open(os.path.join(a.aus, "gegenprobe.json"), "w"), indent=1)
    return 0


def cmd_rauschband(a):
    ks, quellen = [], []
    for p in a.gegenprobe:
        g = json.load(open(p)); quellen.append(dict(datei=os.path.abspath(p), stl=g.get("stl")))
        ks += [k for k in g["kaesten"] if k.get("status") == "ok"]
    band, je = rauschband_herleiten(ks)
    for j in je: print(f"RAUSCHBAND Kasten {j['name']}: belegt {j['n_belegt']}, systematisch {j['versatz_m']} (tiefe {j['median_tiefe_m']}, quer {j['median_quer_m']}), Median |Versatz| {j['median_betrag_m']}", flush=True)
    if band is None: print("RAUSCHBAND zu wenig Gegenproben - nichts geschrieben", flush=True); return 2
    print(f"RAUSCHBAND abschnitt_m {band['abschnitt_m']} (Q{QUANTIL_ABSCHNITT}), kasten_versatz_m {band['kasten_versatz_m']} (max von {band['n_kaesten']} Kaesten), "
          f"{band['n_abschnitte']} Abschnitte, Median aller {band['median_aller_m']}", flush=True)
    json.dump(dict(datum=time.strftime("%Y-%m-%d %H:%M"), werkzeug="tools/tiefenprobe_flecken.py rauschband", band=band, kaesten=je, quellen=quellen,
                   konstanten=dict(QUANTIL_ABSCHNITT=QUANTIL_ABSCHNITT, MIN_ABSCHNITTE=MIN_ABSCHNITTE, ABSCHNITT_M=KT.ABSCHNITT_M, PROBE_M=KT.PROBE_M),
                   annahme="Gegenproben-Kaesten ohne Finder-Fleck gelten als passend; ein verborgener Fehler dort hebt das Band (konservativ)"),
              open(a.aus, "w"), indent=1)
    return 0


def cmd_nachprobe(a):
    mesh, L = _laden(a); os.makedirs(a.aus, exist_ok=True)
    rb = KT.rauschband_laden(a.rauschen)
    if rb is None: print("TIEFENPROBE_FLECK kein Rauschband (tools/tiefenprobe_rauschen.json) - Abbruch", flush=True); return 2
    band = rb["band"]; dev = KT._geraet(); sp = Bildspeicher(); nur = {int(x) for x in a.nur.split(",")} if a.nur else None
    print(f"TIEFENPROBE_FLECK Rauschband Abschnitt {band['abschnitt_m']} / Kasten-Versatz {band['kasten_versatz_m']} m, Geraet {dev}", flush=True)
    import fotowahl as FW
    alle_k, _, _ = FW.kameras_kdateien(a.objekt)
    zeilen = []
    kant = [i for i, b in enumerate(L["befunde"]) if b.get("art") in KANTENARTEN and (nur is None or i in nur)]
    ohne_k = [i for i in kant if not b_kasten(L["befunde"][i])]
    for i in ohne_k: print(f"TIEFENPROBE_FLECK {i} {L['befunde'][i].get('art')}: NICHT_MESSBAR (kein Fleck-Kasten in der Finder-Liste)", flush=True)
    for i, b in enumerate(L["befunde"]):
        if b.get("art") not in KANTENARTEN or not b.get("kasten") or (nur is not None and i not in nur): continue
        t = time.time(); k = fleck_kasten(b)
        r = kasten_proben(a.objekt, mesh, k, sp, dev, band["abschnitt_m"], fleck_normale(mesh, k, b, alle_k))
        u = fleck_urteil(r["abschnitte"], band, r["status"])
        if a.bilder and (u["urteil"] == "abweichung" or nur is not None):
            u["bilder"] = fleck_bilder(r, os.path.join(a.aus, f"fleck{i:03d}"), a.bilder)
        u.update(kasten=[round(x, 3) for x in k], n_kameras=len(r["kameras"]), normale=r.get("normale"), rauschband=dict(abschnitt_m=band["abschnitt_m"], kasten_versatz_m=band["kasten_versatz_m"]))
        b["tiefenprobe"] = u
        print(f"TIEFENPROBE_FLECK {i} {b['art']} mitte {[round(float(x), 2) for x in b.get('mitte', [])]} S {b.get('schwere')}: {u['urteil']} "
              f"versatz {u['versatz_m']} ({u['grund']}), belegt {u['n_belegt']}/{u['n_abschnitte']}, Kameras {u['n_kameras']} ({time.time() - t:.0f} s)", flush=True)
        zeilen.append(dict(nr=i, art=b["art"], mitte=b.get("mitte"), schwere=b.get("schwere"), tiefenprobe=u,
                           abschnitte=[{k_: e.get(k_) for k_ in ("mitte", "klasse", "tiefe_m", "urteil", "betrag_m", "versatz_tiefe_m", "versatz_quer_m", "tiefe_bestimmt", "n_kameras")} for e in r["abschnitte"]]))
    from collections import Counter
    c = Counter(z["tiefenprobe"]["urteil"] for z in zeilen)
    nm = Counter("zu wenig belegte Abschnitte" if z["tiefenprobe"]["grund"].startswith("nur ") else z["tiefenprobe"]["grund"]
                 for z in zeilen if z["tiefenprobe"]["urteil"] == "unbestimmt")
    nm.update({"kein Fleck-Kasten": len(ohne_k)} if ohne_k else {})
    zaehl = dict(kantenflecken=len(kant), gemessen=len(zeilen) - c.get("unbestimmt", 0), nicht_messbar=sum(nm.values()), nicht_messbar_gruende=dict(sorted(nm.items())),
                 urteile=dict(sorted(c.items())))
    # 11.12.2026 Klassen-Absicherung (4) STILLER EINGABEVERLUST: Kantenflecken ohne Urteil (kein Kasten, zu wenig Nahkameras/Abschnitte) laut + eingabe_zaehlung
    import eingabe_zaehlung as EZ
    EZ.lade(len(kant), zaehl["gemessen"], "tiefenprobe_flecken.nachprobe", audit=None, was="Kantenflecken (Urteil passt/abweichung)", art="vorfilter",
            grund="nicht_messbar: " + ", ".join(f"{k} {v}" for k, v in sorted(nm.items())) if nm else "", leer_rot=False)
    if zaehl["nicht_messbar"]:
        print(f"TIEFENPROBE_FLECK NICHT_MESSBAR {zaehl['nicht_messbar']} von {len(kant)} Kantenflecken: {dict(sorted(nm.items()))}", flush=True)
    sha = lambda p: hashlib.sha1(open(p, "rb").read()).hexdigest()
    # Frische per INHALT (Klasse MM71): Verbraucher (kurzkette.tiefenprobe_kurz) pruefen stl_sha1/liste_sha1 gegen IHR STL und IHRE Finder-Liste
    L["tiefenprobe_nachprobe"] = dict(werkzeug="tools/tiefenprobe_flecken.py nachprobe", datum=time.strftime("%Y-%m-%d %H:%M:%S"),  # Sekunden: ergebnis_wiederverwendung._ZEIT normalisiert nur mit Sekunden (12.12.)
                                       stl=os.path.abspath(a.stl),
                                      stl_sha1=sha(a.stl), liste=os.path.abspath(a.liste), liste_sha1=__import__("abweichung_bilanz").liste_sha1(a.liste),
                                      rauschband=band, arten=list(KANTENARTEN), n=len(zeilen), zaehlung=zaehl)
    ziel = a.aus_liste or os.path.join(a.aus, "abweichungen_liste_tiefenprobe.json")
    json.dump(L, open(ziel, "w"), indent=1)
    json.dump(dict(rauschband=band, zaehlung=zaehl, flecken=zeilen), open(os.path.join(a.aus, "nachprobe.json"), "w"), indent=1)
    print(f"TIEFENPROBE_FLECK fertig: {len(zeilen)} Flecken, {dict(c)} -> {ziel}", flush=True)
    return 0


def b_kasten(b):
    return bool(b.get("kasten"))


def arbeitsliste_ordnen(befunde):
    """ANZEIGE-REIHENFOLGE der Arbeitsliste (auto_schleife, lauf-auswerten): Flecken mit tiefenprobe.urteil == 'abweichung' VOR der Schwere-Ordnung, sonst
    Schwere absteigend (stabil). Aendert keine Schwere und keinen Befund - nur die Reihenfolge der zurueckgegebenen (neuen) Liste."""
    return sorted(befunde, key=lambda b: (0 if (b.get("tiefenprobe") or {}).get("urteil") == "abweichung" else 1, -float(b.get("schwere") or 0),
                                          str(b.get("id", "")), str(b.get("art", "")), [float(x) for x in b.get("mitte") or []]))    # Gleichstand: Inhalt, nie Eingabeplatz


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gegenprobe"); g.add_argument("objekt"); g.add_argument("--liste", required=True); g.add_argument("--stl", required=True); g.add_argument("--aus", required=True)
    g.add_argument("--n", type=int, default=N_GEGENPROBE); g.add_argument("--z_max", type=float); g.add_argument("--kasten", type=float, nargs="+"); g.add_argument("--name", action="append")
    g.add_argument("--ausschluss", type=float, nargs="+", help="je 6 Zahlen: Kasten bekannter Befunde/Beweis-Kaesten, nie Gegenprobe")
    r = sub.add_parser("rauschband"); r.add_argument("gegenprobe", nargs="+"); r.add_argument("--aus", required=True)
    n = sub.add_parser("nachprobe"); n.add_argument("objekt"); n.add_argument("--liste", required=True); n.add_argument("--stl", required=True); n.add_argument("--aus", required=True)
    n.add_argument("--aus_liste"); n.add_argument("--rauschen"); n.add_argument("--nur")
    n.add_argument("--bilder", type=int, default=3, help="Ueberlagerungsbilder je Fleck mit 'abweichung' (bzw. je --nur-Fleck); 0 = keine")
    a = ap.parse_args(argv)
    return dict(gegenprobe=cmd_gegenprobe, rauschband=cmd_rauschband, nachprobe=cmd_nachprobe)[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
