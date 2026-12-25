mkdir -p dumps lab/out/old; echo '{}' > docs/fetch-report.json
python -c "import sys;sys.path.insert(0,'pipeline');import keep;keep.main()" | tail -3
cp -r . /tmp/old; cp lab/oldp/* /tmp/old/pipeline/
(cd pipeline && timeout 1200 python build.py > /tmp/n.log 2>&1) & (cd /tmp/old/pipeline && timeout 1200 python build.py > /tmp/o.log 2>&1) & wait
grep -E "chains ok|Error|branch files|stores loc" /tmp/n.log | sed 's/^/RES /'
cp -r docs/data-*.json docs/stores.json docs/br lab/out/; cp /tmp/old/docs/data-*.json lab/out/old/
