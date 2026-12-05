#!/bin/sh
# Builds index.html: page.html with engine.js placed inside it, so the published game runs exactly the tested engine.
cd "$(dirname "$0")"
python3 - <<'E'
page = open('page.html').read(); eng = open('engine.js').read()
assert '/*ENGINE*/' in page
open('index.html', 'w').write(page.replace('/*ENGINE*/', eng))
E
echo "built index.html"
