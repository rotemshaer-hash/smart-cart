# ניסיון: יום שאף רשת לא שלחה כלום. dumps ריק, והכל מגיע מהגיבוי. התאריך מוזז ליומיים קדימה.
mkdir -p dumps lab/out; echo '{}' > docs/fetch-report.json
python - <<'P' | sed 's/^/RES /'
import sys,datetime;sys.path.insert(0,'pipeline')
import keep;keep.TODAY=datetime.date.today()+datetime.timedelta(days=2);keep.main()
P
(cd pipeline && timeout 1200 python build.py 2>&1 | grep -E "main branch|chains ok|Error|error" | sed 's/^/RES /'); echo "RES build $SECONDS"
python pipeline/check.py | sed 's/^/RES check /'
cp docs/data-*.json docs/stores.json lab/out/
cp lab/build_old.py pipeline/build_old.py; (cd pipeline && timeout 1200 python build_old.py > /dev/null 2>&1); mkdir -p lab/out/old; cp docs/data-*.json lab/out/old/; echo "RES old $SECONDS"
