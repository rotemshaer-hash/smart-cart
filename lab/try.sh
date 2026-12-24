# ניסיון: בונה פעמיים מאותם קבצים בדיוק, קוד ישן מול חדש
mkdir -p dumps lab/out/old; echo '{}' > docs/fetch-report.json
python -c "import sys;sys.path.insert(0,'pipeline');import keep;keep.main()" | tail -3
cp -r . /tmp/old; cp lab/oldp/*.py /tmp/old/pipeline/
(cd pipeline && timeout 1200 python build.py > /tmp/n.log 2>&1) & (cd /tmp/old/pipeline && timeout 1200 python build.py > /tmp/o.log 2>&1) & wait
tail -3 /tmp/n.log; tail -3 /tmp/o.log
cp docs/data-*.json docs/debug-promos.json lab/out/; cp /tmp/old/docs/data-*.json lab/out/old/
