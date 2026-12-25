# בדיקה: אילו קבצים סופר ספיר ונטו פרסמו לכל סניף, ומאיזה תאריך
mkdir -p lab/out
python - <<'P' | sed 's/^/RES /'
import json,urllib.request,re,collections,datetime
def get(day,t):
    u=f"http://supersapir.binaprojects.com/MainIO_Hok.aspx?_=1&WStore=0&WDate={day}&WFileType={t}"
    return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=60).read())
for t in (4,2):
    for label,day in [('none','')]+[(d,(datetime.date(2026,12,25)-datetime.timedelta(days=d)).strftime('%d/%m/%Y')) for d in (0,1,2)]:
        try:
            r=[x['FileNm'] for x in get(day,t)]
            c=collections.Counter(re.search(r'-(20\d{6})',f)[1] for f in r if re.search(r'-(20\d{6})',f))
            print(t,label,day,len(r),sorted(c.items())[-5:],'88:',sorted(f for f in r if '-088-' in f)[-4:], 'stores',len({f.split('-')[2] for f in r if f.count('-')>3}))
        except Exception as e: print(t,label,type(e).__name__,str(e)[:150])
P
