// לכל מוצר התמונה הנכונה: node tests/pictures.js
const fs=require('fs'),h=fs.readFileSync(__dirname+'/../docs/index.html','utf8');
const{KINDS,kindPic,partPic}=new Function(h.slice(h.indexOf('const NOCUT='),h.indexOf('const CUTURL='))+';return{KINDS,kindPic,partPic}')();
let bad=0,i=0;const ids=k=>KINDS.filter(x=>x[0]===k).map(x=>x[4]==='-'?'':x[4]||'kind/'+k);
const t=(dept,name,want)=>{const p=['t'+i++,name,dept,0],got=partPic(p)||kindPic(p);const ok=want===''?got==='':want==='breast'?got==='breast':ids(want).includes(got);if(!ok){bad++;console.log('שגוי:',name,'קיבל',got||'כלום','במקום',want||'כלום')}};
t(0,'עגבניות שרי','cherrytom');t(0,'עגבניה','tomato');t(0,'מארז מלפפון 1 ק"ג','cucumber');t(0,'תות שדה 250 גרם','strawberry');t(0,'שיני שום קלופות','garlic');t(0,'פרחי כרובית','cauliflower');t(0,'חסה אייסברג','iceberg');
t(0,'חמצוצים תות 100 גרם','');t(0,'מונסטר מנגו 500 מ"ל','');t(0,'כרטיס להצגה שומר הדרקונים','');
t(1,'חזה עוף טרי ארוז עצמי','breast');t(1,'עצמות מח בקר קפוא','marrow');
t(6,'סוכר לבן 1 ק"ג','sugar');t(6,'שוגי 20% פחות סוכר','');t(6,'שמן קנולה 1 ליטר','oil');t(6,'שמן אמבט לתינוק','');t(6,'תמצית וניל','vanilla');t(6,'גלידת וניל','');
t(11,'סנו סושי מטלית צהובה','microfiber');t(11,'מטליות לחות לרצפה','wipes');t(11,'סנו סושי 25 צלחות','dispplate');t(11,'תרסיס לניקוי אמבטיה','spraycl');
t(12,'ראשים למברשת אורביטול','etooth');t(18,'פח 60 ליטר שחור','trashcan');t(18,'חנוכיית פח לילדים','menorah');t(18,'אייפון 18 פרו','');t(18,'שטיח כניסה 45*75','rug');t(18,'לוקיטוס שטיחים חמוצים','');
// כל קובץ תמונה שכלל מצביע עליו קיים
for(const k of KINDS)if(!k[4]&&!fs.existsSync(__dirname+`/../docs/kind/${k[0]}.jpg`)){bad++;console.log('אין קובץ תמונה:',k[0])}
console.log(bad?bad+' שגיאות':'כל התמונות בבדיקה נכונות ('+i+')');process.exit(bad?1:0);
