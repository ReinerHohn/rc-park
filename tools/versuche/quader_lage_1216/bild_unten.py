import sys; sys.path.insert(0,'tools'); import numpy as np, cv2
E=dict(np.load('/media/oem/rcdaten/tmp/quader_lage_1216/w05_eingaben.npz'))
zf=E['zf']; r=np.where((zf>-0.05)&(zf<2.4))[0]
o=cv2.cvtColor(E['ortho'],cv2.COLOR_RGB2BGR)[r]; o=cv2.resize(o,None,fx=3,fy=3)
a=np.clip(E['ant'][r]*60+128,0,255).astype(np.uint8); a=cv2.cvtColor(cv2.resize(a,None,fx=3,fy=3),cv2.COLOR_GRAY2BGR)
for z in np.arange(0,2.41,0.1):
  y=int(np.argmin(abs(zf[r]-z))*3)
  for im in (o,a):
    cv2.line(im,(0,y),(25 if round(z*10)%5 else 50,y),(0,255,255),2)
    if round(z*10)%5==0: cv2.putText(im,'%.1f'%z,(55,y+5),0,0.6,(0,255,255),2)
cv2.imwrite('/media/oem/rcdaten/tmp/quader_lage_1216/w05_unten_foto.jpg',np.hstack([o,np.full((o.shape[0],8,3),255,np.uint8),a]))
