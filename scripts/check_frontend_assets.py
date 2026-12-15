"""Verify local script delivery in Flask and the generated static site.
Run after genealogy_builder.py site, from any working directory.
"""
from html.parser import HTMLParser
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.flask_app import app


class Scripts(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.sources = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == 'script':
            src = dict(attrs).get('src')
            if src:
                self.sources.append(src)


with app.test_client() as client:
    sources = Scripts(client.get('/').get_data(as_text=True)).sources
    assert sources.index('/static/vendor/cytoscape.min.js') < sources.index('/static/app.js')
    for src in sources:
        assert src.startswith('/static/'), src
        assert client.get(src).status_code == 200, src

site = ROOT / '_site'
sources = Scripts((site / 'index.html').read_text()).sources
assert sources.index('./vendor/cytoscape.min.js') < sources.index('./static_api.js') < sources.index('./app.js')
for src in sources:
    assert src.startswith('./'), src
    assert (site / src).is_file(), src
assert (site / 'vendor/cytoscape.min.js').read_bytes() == (ROOT / 'app/static/vendor/cytoscape.min.js').read_bytes()
for name in ('cytoscape.min.js', 'dagre.min.js', 'cytoscape-dagre.js'):
    assert (ROOT / 'app/components/clickable_cytoscape/vendor' / name).is_file(), name
print('Local frontend assets verified for Flask, static site, and Streamlit.')
