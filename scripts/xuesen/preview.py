"""Bundle the public viewer and model as a single offline file."""

import base64
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[2]
folder = root / "assets/models"
out = root / "ignore/preview/學森外觀3D.html"
out.parent.mkdir(parents=True, exist_ok=True)
html = (folder / "viewer.html").read_text()
style = '<link rel="stylesheet" href="../../css/solar.css">'
module = re.search(
    r"""<script type="module">import\('\./viewer\.js(?:\?v=\d+)?'\)\.catch\(showModelError\)</script>""", html
)
assert style in html and module
html = html.replace(style, "<style>" + (root / "css/solar.css").read_text() + "</style>")
body = base64.b64encode((folder / "xuesen.glb").read_bytes()).decode()
data = f'<script type="application/octet-stream" id="data">{body}</script>'
js = subprocess.check_output(["esbuild", str(folder / "viewer.js"), "--bundle", "--minify"], text=True)
licence = (root / "assets/vendor/three/LICENSE").read_text()
script = (
    "<script>/*"
    + licence
    + "*/\ntry{"
    + js.replace("</script", "<\\/script")
    + "}catch(e){showModelError(e)}</script>"
)
out.write_text(html.replace(module.group(), data + script))
print(out)
