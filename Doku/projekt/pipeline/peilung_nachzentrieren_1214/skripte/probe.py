"""Stabilitaets- und Zufallsprobe Nachzentrieren (Zweig peilung-nachzentrieren-1214). Aufruf (je Aufgabe ein Prozess, nice):
  tools/py probe.py stab <stelle> <ausdir>   : 3 Fotozahlen x 5 zufaellige Teilmengen (Seed 1214), je ein Durchgang mit nachzentrieren=True (liefert AUS = erster Durchgang und AN)
  tools/py probe.py null <id> <ausdir>       : Standard-Fotowahl 24 und 60 Fotos (fotos_laden), je AUS/AN
Stellen: kette_L, kette_R (Fensterregel, Hypothese der Kette) und echt_* aus stellen.json (nur Positionen). Ergebnis <ausdir>/<art>_<stelle>.json."""
import sys, os, json, random, zlib
import numpy as np, cv2
W = "/home/oem/git/rc-park/.claude/worktrees/agent-a7594e260366e1990"; sys.path.insert(0, W + "/tools")
import ecken_peilung as EP, anschlussdach_mass as AM
K_ = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261214_084218/repo"
OD = K_ + "/modelle/schwabentor-1122"; FD = K_ + "/daten/schwabentor-1122/fotos"
HYP = K_ + "/modelle/schwabentor-1122/audit/anschlussdach.json"
STELLEN = json.load(open(W + "/Doku/projekt/pipeline/ecken_zufall_1213/stellen.json"))["stellen"]
SEED, NS, ZAHLEN = 1214, 5, (24, 40, 60)


def fenster(name):
    if name.startswith("kette_"):
        D = json.load(open(HYP)); D = D["daecher"][0] if "daecher" in D else D; return EP.fenster_aus_hypothese(D, name[-1])
    s = [x for x in STELLEN if x["id"] == name][0]; return s["zentrum"], s["rh"], s["rv"]


def kurz(o):
    return dict(gueltig=bool(o["gueltig"]), grund=o["grund"][:90], punkt=o["punkt"], n=o["n_fotos"], z=(o.get("zufall") or {}).get("z"))


def lauf(name, fotos):
    z, rh, rv = fenster(name); o = EP.peilen(fotos, z, rh, radius_z=rv, nachzentrieren=True); nz = o.get("nachzentrieren", {})
    aus = nz.get("erster_durchgang") or dict(gueltig=o["gueltig"], grund=o["grund"], punkt=o["punkt"], n_fotos=o["n_fotos"])
    aus = dict(gueltig=bool(aus["gueltig"]), grund=aus["grund"][:90], punkt=aus["punkt"], n=aus["n_fotos"])
    an = kurz(o); an["nachz"] = dict(angewandt=nz.get("angewandt"), grund=nz.get("grund"), norm=nz.get("norm"), abstand_m=nz.get("abstand_m"))
    return dict(aus=aus, an=an)


def teilmenge(kand, n, rng):
    idx = list(range(len(kand))); rng.shuffle(idx); gew = []
    for i in idx:
        C = kand[i][3]
        if any(np.linalg.norm(C - kand[j][3]) < AM.DOPPEL_M for j in gew): continue
        gew.append(i)
        if len(gew) >= n: break
    return [dict(name=kand[i][4], K=kand[i][5], gray=cv2.imread(kand[i][6], cv2.IMREAD_GRAYSCALE)) for i in gew]


def main():
    art, name, aus = sys.argv[1:4]; os.makedirs(aus, exist_ok=True); res = []
    z, rh, rv = fenster(name)
    if art == "stab":
        kand, zz = EP.sicht_kandidaten(OD, FD, z, rh, radius_z=rv)
        for n in ZAHLEN:
            for k in range(NS):
                rng = random.Random(SEED * 1000 + zlib.crc32(name.encode()) % 997 * 10 + n * 7 + k); fo = teilmenge(kand, n, rng)
                r = lauf(name, fo); r.update(n_soll=n, k=k, n_fotos_gewaehlt=len(fo), sehen=len(kand)); res.append(r); print(name, n, k, r["aus"]["gueltig"], r["an"]["gueltig"], flush=True)
    else:
        for n in (24, 60):
            fo = EP.fotos_laden(OD, FD, z, rh, n, None, log=lambda *a: None, radius_z=rv); r = lauf(name, fo); r.update(n_soll=n, n_fotos_gewaehlt=len(fo)); res.append(r)
            print(name, n, r["aus"]["gueltig"], r["an"]["gueltig"], flush=True)
    json.dump(dict(stelle=name, art=art, zentrum=list(map(float, z)), rh=rh, rv=rv, laeufe=res), open(f"{aus}/{art}_{name}.json", "w"), indent=1)


main()
