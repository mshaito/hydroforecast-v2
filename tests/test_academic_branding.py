"""Display-only tests for the actual branding call and both original logos."""
import ast
import base64
from html.parser import HTMLParser
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock

from PIL import Image
from streamlit.testing.v1 import AppTest
import academic_branding as branding

ROOT = Path(__file__).resolve().parents[1]
APP = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
EXPECTED_VERSION = '2.0.0'
EXPECTED_AUTHORS = 'Qianjin Zheng & Adnan Rajib'
EXPECTED_NOTEBOOK = 'https://drive.google.com/file/d/1Tiq1I80VIpKOHQOtek7aHKSMJqswhcU9/view?pli=1'


class LogoParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = {}

    def handle_starttag(self, tag, attrs):
        self.tags[tag] = dict(attrs)


class TestAcademicBranding(unittest.TestCase):
    def test_header_uses_actual_attribution(self):
        # Run the branding call from app.py, not a separately written imitation.
        call = next(n for n in APP.body if isinstance(n, ast.Expr)
                    and isinstance(n.value, ast.Call)
                    and isinstance(n.value.func, ast.Name)
                    and n.value.func.id == "render_academic_branding")
        self.assertLess(call.lineno, next(n.lineno for n in APP.body
            if isinstance(n, ast.With) and "About and how to use" in ast.unparse(n.items[0].context_expr)))
        # Read the original version/notebook constants where the app defines them.
        actual = {}
        sources = [APP]
        if (ROOT / "topotool.py").exists():
            sources.append(ast.parse((ROOT / "topotool.py").read_text(encoding="utf-8")))
        for src in sources:
            for node in src.body:
                if isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name) and target.id in {"APP_VERSION", "SOURCE_NOTEBOOK"}:
                            actual[target.id] = ast.literal_eval(node.value)
        prefix = "\n".join(f"{key} = {value!r}" for key, value in actual.items())
        code = "from academic_branding import render_academic_branding\n" + prefix + "\n" + ast.unparse(call)
        app = AppTest.from_string(code).run(timeout=20)
        self.assertFalse(app.exception)
        markdown = [el.value for el in app.markdown]
        self.assertTrue(any(f"Version {EXPECTED_VERSION}" in t and "CSE@UTA" in t for t in markdown))
        self.assertTrue(any(EXPECTED_AUTHORS in t and EXPECTED_NOTEBOOK in t and branding.H2I_LAB in t for t in markdown))
        self.assertFalse(any("Click the logo to visit the department website" in el.value for el in app.caption))
        self.assertEqual(len([t for t in markdown if "data:image/" in t]), 2)
        for filename, mime, url, label, size in [
            (branding.CSE_FILE, "image/webp", branding.CSE_DEPARTMENT,
             "UTA Department of Computer Science and Engineering", (220, 80)),
            (branding.CIVIL_FILE, "image/png", branding.CIVIL_DEPARTMENT,
             "UTA Department of Civil Engineering", (300, 43)),
        ]:
            markup = next(t for t in markdown if f"data:{mime};base64," in t)
            parser = LogoParser()
            parser.feed(markup)
            a, img = parser.tags["a"], parser.tags["img"]
            self.assertEqual(a["href"], url)
            self.assertEqual(a["target"], "_blank")
            self.assertIn("noopener", a["rel"])
            self.assertEqual(img["alt"], label)
            self.assertIn("box-sizing:border-box", a["style"])
            self.assertIn("width:100%", a["style"])
            self.assertIn("overflow:visible", a["style"])
            self.assertIn("height:auto", img["style"])
            self.assertIn("object-fit:contain", img["style"])
            self.assertEqual(int(img["width"]), size[0])
            path = branding.BRAND_DIR / filename
            self.assertEqual(base64.b64decode(img["src"].split(",", 1)[1]), path.read_bytes())
            with Image.open(path) as image:
                self.assertEqual(image.size, size)

    def test_missing_or_invalid_logo_does_not_break_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / branding.CIVIL_FILE).write_bytes(b"not a PNG")
            st = MagicMock()
            st.columns.return_value = (MagicMock(), MagicMock())
            with patch.object(branding, "BRAND_DIR", root), patch.object(branding, "st", st):
                branding.render_academic_branding(EXPECTED_VERSION, EXPECTED_AUTHORS, EXPECTED_NOTEBOOK)
            self.assertEqual(len(st.markdown.call_args_list), 2)
            self.assertTrue(any(EXPECTED_AUTHORS in c.args[0] for c in st.markdown.call_args_list))


if __name__ == "__main__":
    unittest.main()
