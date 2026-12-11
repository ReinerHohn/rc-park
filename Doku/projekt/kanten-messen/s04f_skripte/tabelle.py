import json,sys
d=json.load(open(sys.argv[1]))
for o,R in d.items():
  print(o, R['fotos'], 'Fotos', R['punkte'], 'Punkte')
  for v,x in R['varianten'].items(): print(' ',o,v,x.get('trennschaerfe'),'gipfel',x.get('gipfel'),'zufall',x.get('zufall'),'n',x['punkte'],x['urteil'],('| kasten %s %s/%s'%(R['koerper'][v].get('trennschaerfe'),R['koerper'][v].get('gipfel'),R['koerper'][v].get('zufall'))) if 'koerper' in R else '')
