from pathlib import Path
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parents[1]

class Document(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.tabs = set()
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            assert attrs["id"] not in self.ids
            self.ids.add(attrs["id"])
        if "data-tab" in attrs:
            self.tabs.add(attrs["data-tab"])

def test_ui_contract():
    doc = Document()
    html = (ROOT / "web/index.html").read_text()
    doc.feed(html)
    assert doc.tabs == {"discover", "profile", "lab"}
    assert {"search", "query", "genre", "runtime", "year", "method", "heading", "status",
            "results", "catalog", "profile-body", "lab-body"} <= doc.ids
    assert "/assets/logo.svg" in html
    assert (ROOT / "assets/logo.svg").is_file()
