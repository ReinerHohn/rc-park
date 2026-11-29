import trimesh,numpy as np,json
W='/media/oem/rcdaten/tmp/agent_traufe_1129/'
for k,f in (('a','/media/oem/rcdaten/tmp/stl_staende/schwabentor-1122_1129a_2026-11-29_0510.stl'),('b','/media/oem/rcdaten/tmp/stl_staende/schwabentor-1122_1129b_2026-11-29_1409.stl')):
    D=json.load(open(W+k+'/dach_profil.json')); o=np.array(D['o']); d=np.array(D['d']); n=np.array(D['n']); h=D['wand_halb'][0]
    E=D['traufe_foto']['seiten']['+d']; m=trimesh.load(f); m.apply_scale(0.087)
    ts=np.arange(-6.5,6.6,1.0)
    for w in (h+E['a_aussen']-0.05, h+E['a_aussen']-0.4):
        P=np.array([[*(o+w*d+t*n),34.0] for t in ts]); loc,ri,_=m.ray.intersects_location(P,np.tile([0,0,1.],(len(ts),1)),multiple_hits=False)
        zu=np.full(len(ts),np.nan); zu[ri]=loc[:,2]
        P2=P.copy(); P2[:,2]=60; loc,ri,_=m.ray.intersects_location(P2,np.tile([0,0,-1.],(len(ts),1)),multiple_hits=False); zo=np.full(len(ts),np.nan); zo[ri]=loc[:,2]
        print(k,'+d w=%.2f'%w,'unten',np.round(zu,2).tolist(),'| oben',np.round(zo,2).tolist())
print('t',ts.tolist())
