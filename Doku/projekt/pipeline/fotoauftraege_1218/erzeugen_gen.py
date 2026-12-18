import json, math, os, sys
R = '/home/oem/git/rc-park/.claude/worktrees/wf_6013a2af-ca3-2'
sys.path.insert(0, R + '/tools')
from seiten_luecken import utm32_nach_geo
o = json.load(open(R + '/modelle/schwabentor-1122/objekt.json'))['rahmen']
M = o['mitte_utm']; X = o['xhat_utm']; Y = o['yhat_utm']
F = 2793.1  # f_px der Handykamera (fotoauftrag_rundum_1211.json)

def geo(x, y):
    return utm32_nach_geo(M[0] + x * X[0] + y * Y[0], M[1] + x * X[1] + y * Y[1])

def az(vx, vy):  # Kompasswinkel eines Modellvektors
    e = vx * X[0] + vy * Y[0]; n = vx * X[1] + vy * Y[1]
    return math.degrees(math.atan2(e, n)) % 360

RICHT = ["N", "NO", "O", "SO", "S", "SW", "W", "NW"]
def hr(a): return RICHT[int(((a % 360) + 22.5) // 45) % 8]

def stand(ziel, ang_deg, basis, d, h, zz, name):
    """Standpunkt im Abstand d vom Ziel; Richtung = basis (Einheitsvektor, vom Ziel weg) um ang_deg gedreht (positiv: Richtung +y)."""
    a = math.radians(ang_deg); bx, by = basis
    vx = bx * math.cos(a) - by * math.sin(a); vy = bx * math.sin(a) + by * math.cos(a)
    p = (ziel[0] + d * vx, ziel[1] + d * vy)
    blick = az(-vx, -vy)
    nick = math.degrees(math.atan2(zz - h, d))
    la, lo = geo(*p)
    return dict(name=name, xy=p, lat=la, lon=lo, blick=blick, nick=nick, d=d, h=h, mpp_mm=d / F * 1000)

if __name__ == '__main__':
    # Gegenprobe der Umrechnung gegen vorhandenen Standpunkt 1 (-13.46, 19.01) -> 47.992808 7.854113
    print(geo(-13.46, 19.01), az(13.46 - 8.7, 0))
    print(geo(-8, 8.9), geo(-8, 21))
