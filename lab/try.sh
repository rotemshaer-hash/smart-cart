mkdir -p lab/out; export CHAIN_LIMIT_SEC=900 TOTAL_LIMIT_SEC=1000
time python pipeline/fetch.py SUPER_SAPIR NETO_HISACHON BAREKET 2>&1 | grep -v "Logger" | tail -8 | cut -c1-600 | sed 's/^/RES /'
echo "RES sec $SECONDS"
for k in SUPER_SAPIR NETO_HISACHON BAREKET; do echo "RES $k br now $(ls dumps/_br/$k 2>/dev/null | wc -l) kept $(ls keep/$k/dumps/_br/$k 2>/dev/null | wc -l)"; done
python - <<'P' | sed 's/^/RES /'
import json,os
for k in ('SUPER_SAPIR','NETO_HISACHON','BAREKET'):
    a,b=f'dumps/_br/{k}',f'keep/{k}/dumps/_br/{k}'
    f=lambda d:{x[:-5]:len(json.load(open(f'{d}/{x}'))) for x in os.listdir(d)} if os.path.isdir(d) else {}
    A,B=f(a),f(b); st={str(s['id']) for s in json.load(open(f'dumps/_stores/{k}.json'))}
    print(k,'of its stores: now',sum(s in A for s in st),'before',sum(s in B for s in st),'thin now',{s:(A[s],B.get(s)) for s in st if s in A and A[s]<900},'only before',{s:B[s] for s in st if s in B and s not in A})
P
