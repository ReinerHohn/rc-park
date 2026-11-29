import sys, json, numpy as np
sys.path.insert(0, sys.argv[1] + "/tools")
import fassaden_kette as FK
from trimesh.ray.ray_triangle import RayMeshIntersector
wp, nb = FK.lod2_netze("/home/oem/git/rc-park/modelle/schwabentor-1122/objekt.json")
K = json.load(open("/media/oem/scan/rc-park_daten/schwabentor-1122/kanten/kam.json"))
Z = np.array([[x, 9.4, z] for x in np.linspace(-7, 3.5, 8) for z in np.linspace(18, 23.5, 6)])
RI = RayMeshIntersector(nb)
for f in sys.argv[2:]:
    C = np.array(K[f]["C"]); d = Z - C; L = np.linalg.norm(d, axis=1); D = d / L[:, None]
    loc, ir, it = RI.intersects_location(np.repeat(C[None], len(Z), 0), D, multiple_hits=False)
    frei = np.ones(len(Z), bool)
    for p, i in zip(loc, ir):
        if np.linalg.norm(p - C) < L[i] - 0.3: frei[i] = False
    print(f, np.round(C, 1).tolist(), "frei", frei.mean().round(2), "je z:", [(round(z, 1), frei[Z[:, 2] == z].mean().round(2)) for z in np.unique(Z[:, 2])])
