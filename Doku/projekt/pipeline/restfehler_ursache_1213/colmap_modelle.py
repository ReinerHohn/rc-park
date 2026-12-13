import pycolmap,collections
for d in ("/media/oem/rcdaten/rc-park_daten/schwabentor-1122/pipe/sfm/sparse_dicht",):
    r=pycolmap.Reconstruction(d)
    c=collections.Counter(); ex={}
    for i,cam in r.cameras.items():
        m=str(cam.model); c[m]+=1; ex.setdefault(m,(cam.params.tolist(),cam.width,cam.height))
    print(d,len(r.images),dict(c)); print(ex)
    # ein Foto der Opus-Serie
    for im in r.images.values():
        if "153447" in im.name or "114011" in im.name or "commons_orig2__054" in im.name or "ov_0038" in im.name:
            cam=r.cameras[im.camera_id]; print(im.name,cam.model,cam.params.tolist())
