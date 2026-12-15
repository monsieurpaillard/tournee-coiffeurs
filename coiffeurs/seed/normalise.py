import csv,io,json,re,sys,unicodedata
src=sys.argv[1]
t=open(src,encoding='utf-8').read().split('## Sheet name:')[1]
rows=[r for r in csv.reader(io.StringIO(t.split('\n',1)[1])) if r][1:]
def n(s): return unicodedata.normalize('NFD',s.lower()).encode('ascii','ignore').decode()
RULES=[('saint-cloud|saint cloud|92210','Camille Albane Saint-Cloud'),('levallois','Dessange Levallois'),
('chevalier|honore|paris 1\\b','Dessange Paris 1 Saint-Honoré'),('republique','Dessange République'),('roquette','Camille Albane Roquette'),
('nation','Camille Albane Nation'),('henri','Camille Albane Paris 4 Henri IV'),('monge','Camille Albane Monge'),('gobelins','Camille Albane Paris 13 Gobelins'),
('germain','Camille Albane Paris 5 Saint-Germain'),('vog','Vog Coiffure Saint Dominique'),('faure','Camille Albane Paris 15 Félix Faure'),
('charles','Dessange Paris 15 Saint-Charles'),('mozart','Camille Albane Paris 16 Mozart'),('remusat','Camille Albane Paris 16 Rémusat'),
('passy|toni|tony','Toni & Guy Passy'),('beaulieu|baulieu','Salon Beaulieu'),('demours','Camille Albane Paris 17 Pierre Demours'),
('courcelle','Le Courcelles Coiffure'),('mona','Mona Coiffure')]
hist=[];unm=[];variants={}
for r in rows:
    b=int(re.search(r'\d+',r[0]).group())
    for c in range(4,len(r)):
        v=r[c].strip()
        if not v: continue
        s=next((name for pat,name in RULES if re.search(pat,n(v))),None)
        if s: hist.append({'bouquet':b,'tournee':c-3,'salon':s,'brut':v}); variants.setdefault(s,set()).add(v)
        else: unm.append((b,c-3,v))
json.dump(hist,open('data/historique.json','w'),ensure_ascii=False,indent=1)
print(len(hist),'placements,',len(variants),'salons,',sum(len(v) for v in variants.values()),'ecritures')
print('hors salons:',unm)
from collections import Counter,defaultdict
d=defaultdict(list)
for h in hist: d[(h['salon'],h['bouquet'])].append(h['tournee'])
rep=[(s,b,t) for (s,b),t in d.items() if len(t)>1]
print(len(rep),'doublons salon/bouquet'); [print(' ',x) for x in sorted(rep)]
per=defaultdict(lambda:Counter())
for h in hist: per[h['salon']][h['tournee']]+=1
for s in sorted(per): print(f"{s:42s}",' '.join(str(per[s].get(k,'.')) for k in range(1,13)))
flag=[h for h in hist if ('essai' in n(h['brut'])) or ('dessange felix' in n(h['brut'])) or ('camille albane paris saint hon' in n(h['brut']))]
print('a verifier:',[(h['bouquet'],h['tournee'],h['brut']) for h in flag])
