import sys; sys.path.insert(0,'tools'); import numpy as np, cv2
import quader_raster as QR
RUN='/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261216_161602'; R=RUN+'/repo/modelle/schwabentor-1122/relief'; FFN=RUN+'/daten/fassade_fein'
sys.path.insert(0,'tools/versuche/steinoberflaeche_1216'); import vergleich as V
Z=dict(np.load(R+'/w05_foto_q.npz',allow_pickle=True)); Z0=dict(np.load(R+'/w05_foto.npz',allow_pickle=True)) if False else None
F=QR._fassade(Z,FFN); foto=V.foto_im_relief(Z,F,cv2.imread(f"{FFN}/ortho_{F['id']}.png"))
H=Z['rel'].shape[0]; px=float(Z['px']); zz=10+(H-1-np.arange(H)+0.5)*px; r=np.where((zz>=10)&(zz<=22))[0]
lab=Z['stein_id']; ov=foto.copy(); ov[V.rand(lab)]=(0,255,0)
rel=np.asarray(Z['rel'],float); st=cv2.cvtColor(V.streif(rel,px),cv2.COLOR_GRAY2BGR)
k=3; T=[cv2.resize(x[r],None,fx=k,fy=k,interpolation=cv2.INTER_NEAREST) for x in (foto,ov,st)]
for x in T:
  for z in range(10,23):
    y=int(np.argmin(abs(zz[r]-z))*k); cv2.line(x,(0,y),(20,y),(0,255,255),2); cv2.putText(x,str(z),(22,y+5),0,0.5,(0,255,255),1)
cv2.imwrite('/media/oem/rcdaten/tmp/quader_lage_1216/w05_oben_fotostufe.jpg',np.hstack(sum([[x,np.full((x.shape[0],6,3),255,np.uint8)] for x in T],[])[:-1]))
print(F['id'])
