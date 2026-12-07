#!/usr/bin/env python3
"""test_schlitze_lokal_versatz.py - Befund TOR42 (Kette 1201c gegen Bestand, 01.12.2026): Schlitzfenster f01 Sued u -3,05 z 34,3 'fehlt gegenueber Bestand'.
Verwandt/Vorlaeufer: tests/test_schlitze_bestandsschutz.py (gleiche synthetische Wand), tests/test_schlitze_grob.py.

Ursache (Klasse): der Kandidatenkasten kommt aus dem Mosaik (ortho_<fid>_fein.png = Homographie aufs Bezugsfoto; darueber das grobe Mosaik, nur GLOBAL
ausgerichtet). Die Einzelfotos werden ebenfalls nur global aufs Mosaik verschoben. Oben am Turm lag das Mosaik 0,3-0,4 m hoeher als alle Einzelfotos
(Schlitze und Zifferblatt gleich verschoben, Wandbild ortho_f01.png gegen ortho_f01_fein.png). bestaetigen() verlangt den Schwerpunkt der Einzelfoto-
Komponente IM Mosaikkasten -> 'sieht die Zone, kein dunkles Loch' in 4 von 5 Fotos -> Formfamilie 1 < 3, echtes Fenster verworfen (hart, kein Bestandsschutz).
Fix: schlitze_wandbild.lokaler_versatz - Kasten an den Einzelfotos nachausrichten (formgleiche dunkle Komponente im Umkreis, Konsens mehrerer Fotos, nur bei
eindeutigem Umkreis), Urteil danach unveraendert (Formfamilie >= 3, Mehrheit).
Synthetische Wand 8 x 14 m (wie test_schlitze_bestandsschutz): grobe Einzelfotos zeigen die Luke an ihrer echten Stelle, das GROBE MOSAIK 0,45 m hoeher.
  1. Luke gebaut, Kanten an der echten Stelle (Einzelfotos), Eintrag nennt die Nachausrichtung.   ROT-Probe alter Code: Luke verworfen ('Formfamilie').
  2. Gegenprobe: dunkler Fleck NUR im Mosaik (in keinem Einzelfoto) bleibt verworfen.
  3. Gegenprobe Mauerwerk: mehrere dunkle Steine gleicher Form im Umkreis (mehrdeutig) -> keine Nachausrichtung (Kandidat neben einem Stein bleibt verworfen).
Aufruf: python3 tests/test_schlitze_lokal_versatz.py (venv mit scipy/PIL; < 30 s). SCHLITZE_MODUL=<pfad.py> testet eine andere Fassung (Rot-Probe).
"""
import sys, os, json, importlib.util, numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); T = os.path.join(os.path.dirname(HIER), "tools"); sys.path.insert(0, T)
from pfade import temp_ordner
from PIL import Image
_m = os.environ.get("SCHLITZE_MODUL")
if _m:
    _s = importlib.util.spec_from_file_location("schlitze_wandbild", _m); SW = importlib.util.module_from_spec(_s); _s.loader.exec_module(SW)
else:
    import schlitze_wandbild as SW
n_ok = 0; n_f = 0


def ok(b, t):
    global n_ok, n_f
    print(("    ok " if b else "FEHLER: ") + t); n_ok += bool(b); n_f += not b


UW, ZW, M = 8.0, 14.0, 0.5
U0, Z1 = -M, ZW + M
LUKE = (5.4, 5.8, 11.4, 12.0); FENSTER = (1.6, 2.4, 5.0, 6.4); VERSATZ = 0.45       # Mosaik liegt 0,45 m HOEHER (mehr als halbe Lukenhoehe: Schwerpunkt ausserhalb; 1201c f01: 0,24-0,31 bei 0,93 m)
FLECK = (2.6, 3.0, 11.4, 12.0)                                                       # nur im Mosaik dunkel (Gegenprobe 2)
STEINE = [(0.9, 1.3, 9.0 + 0.9 * i, 9.6 + 0.9 * i) for i in range(3)]               # drei dunkle Steine gleicher Form uebereinander (Gegenprobe 3)


def malen(c, zmax=None, luken=(), seed=0, versatz=(0.0, 0.0)):
    rng = np.random.default_rng(seed)
    nu, nz = int(round((UW + 2 * M) / c)), int(round((ZW + 2 * M) / c))
    U, Z = np.meshgrid(U0 + (np.arange(nu) + 0.5) * c - versatz[0], Z1 - (np.arange(nz) + 0.5) * c - versatz[1])
    a = np.zeros((nz, nu, 3), np.float32); a[:] = (150, 190, 235)
    wand = (U >= 0) & (U <= UW) & (Z >= 0) & (Z <= ZW); a[wand] = (232, 232, 226)
    box = lambda b: (U >= b[0]) & (U <= b[1]) & (Z >= b[2]) & (Z <= b[3])
    a[box(FENSTER)] = (30, 30, 34)
    for b_ in luken: a[box(b_)] = (28, 26, 30)
    a += rng.normal(0, 4, a.shape); a = np.clip(a, 0, 255).astype(np.uint8)
    if zmax is not None: a[Z > zmax] = 0
    return a


def anlegen(mosaik_luken, foto_luken, n_fotos=6, versatz=None, mit_luke=None, bestand=None):
    versatz = VERSATZ if versatz is None else versatz; mit_luke = n_fotos if mit_luke is None else mit_luke
    w = temp_ordner("schlitze_lv_"); ob = os.path.join(w, "obj"); au = os.path.join(ob, "audit"); os.makedirs(au)
    fe, gr = os.path.join(ob, "daten", "fassade_fein"), os.path.join(ob, "daten", "fassade")
    os.makedirs(os.path.join(fe, "ortho_f00_einzeln")); os.makedirs(os.path.join(gr, "ortho_f00_einzeln"))
    F = dict(id="f00", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], u=[0.0, UW], z=[0.0, ZW], polys_uz=[[[0, 0], [UW, 0], [UW, ZW], [0, ZW]]])
    for d_, c in ((fe, 0.01), (gr, 0.05)):
        nu, nz = int(round((UW + 2 * M) / c)), int(round((ZW + 2 * M) / c))
        json.dump(dict(fassaden=[dict(F, raster=dict(u0=U0, z1=Z1, nu=nu, nz=nz, zelle=c))]), open(os.path.join(d_, "fassaden.json"), "w"))
    json.dump({"f00": dict(fotos=[dict(foto=f"p{i}", rolle="ausgerichtet") for i in range(4)])}, open(os.path.join(fe, "fein.json"), "w"))
    Image.fromarray(malen(0.01, zmax=9.0)).save(os.path.join(fe, "ortho_f00_fein.png"))
    for i in range(4): Image.fromarray(malen(0.01, zmax=9.0, seed=10 + i, versatz=(0.02 * i, 0.0))).save(os.path.join(fe, "ortho_f00_einzeln", f"p{i}.png"))
    # grobes Mosaik: Oeffnungen oben (ueber dem feinen Bild) VERSATZ HOEHER gemalt als in den Einzelfotos - der oertliche Mosaikfehler
    Image.fromarray(malen(0.05, seed=5, luken=[(b[0], b[1], b[2] + versatz, b[3] + versatz) for b in mosaik_luken])).save(os.path.join(gr, "ortho_f00.png"))
    for i in range(n_fotos): Image.fromarray(malen(0.05, luken=foto_luken if i < mit_luke else (), seed=20 + i, versatz=(0.0, 0.05 * (i % 2)))).save(os.path.join(gr, "ortho_f00_einzeln", f"p{i}.png"))
    fa = os.path.join(au, "fenster_auto.json")
    json.dump({"f00": dict(o=F["o"], d=F["d"], n=F["n"], fenster=[dict(u0=FENSTER[0], u1=FENSTER[1], z0=FENSTER[2], z1=FENSTER[3], teiler=[], kaempfer=None, scheiben=1, stimmen_min=5, sprossen=[])])}, open(fa, "w"))
    if bestand is not None:                                                         # wie tests/test_schlitze_bestandsschutz.py; Rueckprojektion ohne Zone = kein Urteil
        os.makedirs(os.path.join(ob, "bestand")); ba = os.path.join(w, "bestand_audit"); os.makedirs(ba)
        json.dump(dict(audit=ba, bauteile=[dict(familie="fenster", fassade="f00", seite="Nord", u0=b[0], u1=b[1], z0=b[2], z1=b[3], quelle="fenster_bau.json") for b in bestand]),
                  open(os.path.join(ob, "bestand", "bauteile.json"), "w"))
        json.dump(dict(zonen={}), open(os.path.join(ba, "endmodell_tor.json"), "w"))
    return fa, gr, fe, au


def neue(fa): return [e for e in json.load(open(fa))["f00"]["fenster"] if "schlitze_wandbild" in e.get("quelle", "")]
def nahe(e, b, tol): return all(abs(e[k] - b[i]) <= tol for i, k in enumerate(("u0", "u1", "z0", "z1")))
def bericht(au): return json.load(open(os.path.join(au, "schlitze_wandbild.json")))["f00"]


# 1. Luke: Mosaik 0,45 m hoeher als die Einzelfotos
fa, gr, fe, au = anlegen([LUKE], [LUKE]); SW.main([fa, gr, fe, "--bestand", ""]); B = bericht(au)
N = [e for e in neue(fa) if nahe(e, LUKE, 0.12)]
ok(len(N) == 1, f"1 ROT-PROBE: Luke trotz Mosaikversatz gebaut, an der Stelle der Einzelfotos ({[(round(e['z0'], 2), round(e['z1'], 2)) for e in neue(fa)]}; "
                f"verworfen: {[(round(x['z0'], 2), x['grund'][:60]) for x in B['verworfen'] if abs(x['u0'] - LUKE[0]) < 0.3]})")
ok(bool(N) and "nachausgerichtet" in N[0].get("form_quelle", ""), "1 Eintrag nennt die lokale Nachausrichtung (form_quelle)")

# 2. Gegenprobe: dunkler Fleck nur im Mosaik
fa, gr, fe, au = anlegen([FLECK], []); SW.main([fa, gr, fe, "--bestand", ""]); B = bericht(au)
ok(not [e for e in neue(fa) if abs(e["u0"] - FLECK[0]) < 0.3], "2 Fleck nur im Mosaik (in keinem Einzelfoto): nicht gebaut")

# 3. Gegenprobe Mauerwerk: Mosaik-Kandidat zwischen drei formgleichen dunklen Steinen der Einzelfotos (mehrdeutig) -> keine Nachausrichtung
MITTE = (0.9, 1.3, 9.45, 10.05)         # im Mosaik genau zwischen Stein 0 (Mitte 9,3) und Stein 1 (Mitte 10,2): kein Schwerpunkt im Kasten, beide 0,45 m entfernt
fa, gr, fe, au = anlegen([(MITTE[0], MITTE[1], MITTE[2] - VERSATZ, MITTE[3] - VERSATZ)], STEINE); SW.main([fa, gr, fe, "--bestand", ""]); B = bericht(au)
gebaut = [e for e in neue(fa) if abs(e["u0"] - 0.9) < 0.3]
ok(not gebaut, f"3 mehrdeutiger Umkreis (2 formgleiche dunkle Komponenten je Foto): nichts eingefangen ({[(e['z0'], e['z1'], e.get('form_quelle', '')[-80:]) for e in gebaut]}; "
               f"verworfen {[(x['z0'], x.get('lokal_versatz')) for x in B['verworfen'] if abs(x['u0'] - 0.9) < 0.3]})")
# 4. (07.12.2026, Sammel-Kurzkette 1207a, Sued f01 u 2,5 z 33,8 'fehlt'): Mosaik nur 0,25 m versetzt (weniger als halbe Lukenhoehe) - die Einzelfotos bestaetigen
#    den Kasten an BEIDEN Lagen gleich oft. Die Lage gehoert trotzdem den Einzelfotos (Konsens), nicht dem Mosaik (sonst Bestandsschutz-IoU verfehlt).
#    Dazu nur 3 von 6 Fotos mit Luke (Mehrheit verfehlt) + Bestand an der Fotolage: Bestandsschutz muss am Fotokasten greifen (Mosaikkasten IoU < 0,39).
L4 = (5.4, 5.8, 10.0, 11.0)
fa, gr, fe, au = anlegen([L4], [L4], versatz=0.45, mit_luke=3, bestand=[L4]); SW.main([fa, gr, fe])
N = [e for e in neue(fa) if abs(e["u0"] - L4[0]) < 0.3]; V = [x for x in bericht(au)["verworfen"] if abs(x["u0"] - L4[0]) < 0.3]
ok(len(N) == 1 and abs(N[0]["z0"] - L4[2]) <= 0.12 and abs(N[0]["z1"] - L4[3]) <= 0.12,
   f"4 ROT-PROBE Mosaikversatz 0,45 m (Schwerpunkt noch im Kasten = gleiche Bestaetigung), Mehrheit verfehlt, Bestand an der Fotolage: Bestandsschutz am "
   f"Fotokasten -> gebaut z {L4[2]}-{L4[3]} (gebaut {[(round(e['z0'], 2), round(e['z1'], 2)) for e in N]}; verworfen "
   f"{[(x['z0'], x['z1'], x.get('lokal_versatz'), x['grund'][:70]) for x in V]})")
print(f"test_schlitze_lokal_versatz: {n_ok} ok, {n_f} Fehler"); sys.exit(1 if n_f else 0)
