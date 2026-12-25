mkdir -p lab/out
python - <<'P' | sed 's/^/RES /'
import json,urllib.request,time,sys,gzip,zipfile,io
sys.path.insert(0,'pipeline')
from parse import parse_prices
B="http://supersapir.binaprojects.com"
def get(u,t=100): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=t).read()
for f in ("PriceFull7290058156016-002-088-20261223-053430","PriceFull7290058156016-002-088-20261224-063951","PriceFull7290058156016-002-088-20261225-063942","PromoFull7290058156016-002-088-20261225-063942","PriceFull7290058156016-001-190-20261225-063942"):
    t=time.time()
    try:
        sp=json.loads(get(B+"/Download.aspx?FileNm="+f+".GZ"))[0]["SPath"]; b=get(sp)
        x=gzip.decompress(b) if b[:2]==b'\x1f\x8b' else zipfile.ZipFile(io.BytesIO(b)).read(zipfile.ZipFile(io.BytesIO(b)).namelist()[0]) if b[:2]==b'PK' else b
        open('/tmp/x.xml','wb').write(x)
        n=len(parse_prices('/tmp/x.xml')) if 'Price' in f else '-'
        print(f,len(b),b[:2],len(x),'items',n,round(time.time()-t,1),'s',x[:0] if n else x[:400])
    except Exception as e: print(f,type(e).__name__,str(e)[:200],round(time.time()-t,1),'s')
P
