"""Prüflauf: Erreicht der bestehende Wandübergriff die Wand an den Foto-Endpunkten?"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import manifold3d
import numpy as np
import trimesh
from shapely.geometry import LineString, MultiLineString, Point
from shapely.ops import nearest_points
from trimesh.ray.ray_pyembree import RayMeshIntersector


def solid_mesh(solid):
    raw = solid.to_mesh()
    return trimesh.Trimesh(raw.vert_properties[:, :3], raw.tri_verts, process=True)


def trial_roof(record, am, minimum):
    """Zwei Dachhälften, je drei Profile: verdeckter Übergriff, Fotopunkt, Kegelsitz."""
    axis = np.r_[record["achse"], 0.]
    wall = np.r_[record["wand"]["fuss"], 0.]
    normal = np.r_[record["wand"]["d"], 0.]
    tangent = np.r_[record["wand"]["e"], 0.]
    picks = record["ecken"]["ecke"]
    ridge = (picks["B"]["punkt"] if record["ecken"]["first"]["quelle"] == "peilung"
             else record["punkte"]["B"])
    measured = np.array([picks["L"]["punkt"], ridge, picks["R"]["punkt"]])
    radius = am.r_koerper({"dach": record["kegel"], "profil": record["schaft_profil"],
                           "kreis": {"r": record["kegel"]["r_traufe"]}})
    # Unterseite und Kegelsitz wie im bestehenden Baustein.
    heights = np.array([measured[0, 2], measured[2, 2]])
    positions = (measured - wall) @ tangent
    underside = np.interp(positions, positions[[0, 2]], heights) - minimum
    section = np.vstack([measured, measured.copy()])
    section[3:, 2] = underside
    cone = []
    for p in section:
        lateral = (p - wall) @ tangent
        seat = np.sign(lateral) * min(abs(lateral), max(float(radius(p[2])) - .01, minimum / 2))
        cone.append(axis + seat * tangent + [0, 0, p[2]])
    rings = [section + am.EIN * normal, section, np.array(cone)]
    solids = []
    for a, b in zip(rings, rings[1:]):
        for i in [0, 1]:
            indices = [i, i + 1, i + 4, i + 3]
            solids.append(manifold3d.Manifold.hull_points(np.vstack([a[indices], b[indices]])))
    roof = solid_mesh(manifold3d.Manifold.batch_boolean(solids, manifold3d.OpType.Add))
    assert roof.is_volume and roof.is_watertight
    return roof, measured


def cut(mesh, point):
    # Unverbundene Segmente berücksichtigen; eine offene STL muss keine geschlossenen Ringe liefern.
    return trimesh.intersections.mesh_plane(mesh, [0, 0, 1], point)


def wall_test(mesh, point, normal, overlap):
    segments = cut(mesh, point)
    contour = MultiLineString(segments[:, :, :2].tolist())
    start = Point(point[:2])
    line = LineString([point[:2], (point + normal * overlap)[:2]])
    location = nearest_points(start, contour)[1]
    tracer = RayMeshIntersector(mesh)
    hits = tracer.intersects_location([point - normal * 3], [normal], multiple_hits=True)[0]
    forward = (hits - point) @ normal
    ahead = sorted(forward[forward >= 0])
    return {"abstand_kontur_m": start.distance(contour), "naechste_kontur_xy": list(location.coords[0]),
            "abstand_uebergriff_kontur_m": line.distance(contour),
            "uebergriff_schneidet_kontur": line.intersects(contour),
            "erster_treffer_vorwaerts_m": float(ahead[0]) if ahead else None}


def plot(report, files, scale, points, normal, overlap, roof, save):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    right = points[2]
    fig, axes = plt.subplots(1, len(files), figsize=(10, 4.8), sharex=True, sharey=True)
    for ax, path, result in zip(axes, files, report["staende"]):
        mesh = trimesh.load(path, force="mesh")
        mesh.apply_scale(scale)
        ax.add_collection(LineCollection(cut(mesh, right)[:, :, :2], colors="#202b3a", linewidths=1.5))
        # Ein Zehntelmillimeter unter der Oberkante, um koplanare Dreiecke zu vermeiden.
        ax.add_collection(LineCollection(cut(roof, right - [0, 0, .0001])[:, :, :2], colors="#16877b", linewidths=2))
        end = right + overlap * normal
        ax.plot(*np.array([right[:2], end[:2]]).T, '--', color="#f07d17", lw=3, label="30 cm Übergriff")
        ax.scatter(*right[:2], color="#9b279c", marker="x", s=65, zorder=5, label="Fotopunkt")
        near = np.array(result["punkte"]["R"]["naechste_kontur_xy"])
        ax.plot(*np.array([near, right[:2]]).T, ':', color="#414954")
        ax.set_title(result["stand"]); ax.set_aspect("equal")
        ax.set_xlim(right[0]-.75,right[0]+.38); ax.set_ylim(right[1]-.7,right[1]+.45)
        ax.set_xlabel("x im Modell [m]"); ax.grid(alpha=.18)
    axes[0].set_ylabel("y im Modell [m]")
    axes[0].legend(loc="upper left", fontsize=8)
    fig.suptitle("Rechte Traufe · Horizontalschnitt am Fotopunkt")
    fig.text(.5,.015,"Dunkel: vorhandenes STL     Grün: gebautes Versuchsdach",ha="center")
    fig.tight_layout(rect=(0,.06,1,.97)); fig.savefig(save, dpi=145); plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("tools", "messung", "objekt", "kurzstl", "steinstl", "aus"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    args.aus.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(args.tools.resolve()))
    import anschlussdach_mass as am
    doc = json.loads(args.messung.read_text())
    record, = doc["daecher"]
    assert doc["gueltig"] and all(record["ecken"]["ecke"][k]["gueltig"] for k in ("L", "R"))
    scale = json.loads(args.objekt.read_text()).get("stl_massstab",87)/1000.
    roof, points = trial_roof(record, am, .8*scale)
    roof_mm = roof.copy(); roof_mm.apply_scale(1/scale); roof_mm.export(args.aus/"dachversuch_h0.stl")
    normal = np.r_[record["wand"]["d"], 0.]
    report = {"hoehe_rechts_m": points[2, 2], "uebergriff_m": am.EIN,
              "versuchsdach_geschlossen": roof.is_watertight, "dachvolumen_m3": roof.volume,
              "massstab_m_pro_stl_mm": scale, "staende":[]}
    files = [args.kurzstl, args.steinstl]
    for name, path in zip(["Kurzkette 13.12.", "stein1212"], files):
        mesh=trimesh.load(path, force="mesh"); mesh.apply_scale(scale)
        report["staende"].append({"stand":name, "stl_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                                  "punkte":{k:wall_test(mesh,p,normal,am.EIN) for k,p in zip("LBR",points)}})
    (args.aus/"wandkontakt.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    plot(report,files,scale,points,normal,am.EIN,roof,args.aus/"wandkontakt.png")
    print(json.dumps(report,indent=2))


if __name__ == "__main__":
    main()
