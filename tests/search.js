// ניסוח חופשי בחיפוש: node tests/search.js
const fs=require('fs'),h=fs.readFileSync(__dirname+'/../docs/index.html','utf8');const D=__dirname+'/../docs/';
const all=['center','sharon','shfela','jerusalem','north','south'].map(r=>JSON.parse(fs.readFileSync(D+`data-${r}.json`)));
const src=h.slice(h.indexOf('const OPENER='),h.indexOf('const qclean='));const{ask,askQ}=new Function('DATA',src+';return{ask,askQ}')({p:all.flatMap(d=>d.p)});
let bad=0;const eq=(f,a,b)=>{const g=f(a);if(g!==b){bad++;console.log('שגוי:',a,'→',g,'במקום',b)}};
for(const[a,b]of[['תמצא לי גבינת עיזים','גבינת עיזים'],['אני צריך חלב','חלב'],['אני צריכה גם ביצים','ביצים'],['חפש לי טחינה','טחינה'],['תוסיף לי עוד במבה לסל בבקשה','במבה'],['היי, אפשר להוסיף חומוס?','חומוס'],['תמצאי לי את החלב','חלב'],['תוסיף את הודו','הודו'],['יש לכם קמח כוסמין?','קמח כוסמין'],['כמה עולה קוטג\'','קוטג\''],['תוסיף 2 לחם','לחם'],['נגמר לי סוכר','סוכר'],['תן לי מים','מים'],
 ['גבינת עיזים','גבינת עיזים'],['תן צ\'אפ','תן צ\'אפ'],['תמצא לי','תמצא לי'],['"יש" אורז','"יש" אורז']])eq(askQ,a,b);
eq(ask,'תוסיף 2 לחם','2 לחם');
// אף שם של מוצר אמיתי לא נפגע
const N=new Set(all.flatMap(d=>d.p.map(p=>p[1].trim())));let hurt=0;for(const n of N)if(/^(?:תמצא|מצא|אני|תן|שים|בא|יש|כמה|צריך|רוצה|הוס|תוס|חפש|היי?|אז|שלום|תודה|איפה|קנ|לק|אפשר|נגמר|חסר|מה|אם|ת|ל|מ|ה)/.test(n)&&ask(n)!==n){hurt++;if(hurt<15)console.log('נפגע:',n,'→',ask(n))}
console.log(N.size,'שמות מוצרים, נפגעו',hurt);process.exit(bad||hurt?1:0);
