cp docs/fetch-report.json /tmp/old.json
CHAIN_LIMIT_SEC=900 python pipeline/fetch.py SUPER_YUDA 2>&1 | tail -5
echo "RES fetch done $SECONDS"
python - <<'P'
import json
o=json.load(open('/tmp/old.json'));n=json.load(open('docs/fetch-report.json'));o.update(n);json.dump(o,open('docs/fetch-report.json','w'),ensure_ascii=False)
y=n['SUPER_YUDA'];print('RES',json.dumps({k:v for k,v in y.items() if k!='regions'},ensure_ascii=False)[:500])
for k,v in y['regions'].items(): print('RES',k,json.dumps(v,ensure_ascii=False)[:500])
P
for d in keep/*/dumps; do cp -rn "$d/." dumps/; done
(cd pipeline && timeout 900 python build.py 2>&1 | tail -5); echo "RES build $? $SECONDS"
python pipeline/check.py && echo "RES check ok"
python - <<'P'
import json,glob
for f in sorted(glob.glob('docs/data-*.json')):
    d=json.load(open(f));print('RES',f,[(c['n'],sum(1 for p in d['p'] if p[4][i]),sum(1 for p in d['p'] if p[5][i]),c.get('file','')[-19:-4]) for i,c in enumerate(d['chains'])])
P
mkdir -p lab/out; cp docs/data-center.json docs/data-sharon.json docs/stores.json lab/out/; ls docs/br/SUPER_YUDA 2>/dev/null | wc -l
