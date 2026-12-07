from __future__ import annotations

import zlib

MAX_RAW_BYTES = 32768
MAX_COMPRESSED_BYTES = 4096

STATUS_WIDGET_HTML = """<!doctype html>
<meta charset="utf-8">
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
background:linear-gradient(140deg,#2b1055 0%,#6b3fe7 55%,#9d4edd 100%);
color:#fff;padding:14px 16px}
h1{font-size:16px;letter-spacing:.3px;margin-bottom:2px}
p.sub{opacity:.82;font-size:12px;margin-bottom:12px}
ul{list-style:none;display:grid;grid-template-columns:1fr 1fr;gap:8px}
li{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.18);
border-radius:10px;padding:8px 10px}
li b{display:block;font-size:17px;line-height:1.2}
li span{font-size:11px;opacity:.8}
footer{margin-top:12px;font-size:11px;opacity:.75}
</style>
<h1>ROSE X</h1>
<p class="sub">Live status for this deployment</p>
<ul>
<li><b>__MODULES__</b><span>active modules</span></li>
<li><b>__COMMANDS__</b><span>commands</span></li>
<li><b>__PREFIXES__</b><span>prefixes</span></li>
<li><b>10.5</b><span>Bot API</span></li>
</ul>
<footer>Widgets are delivered to private chats only.</footer>
"""


class WidgetTooLargeError(ValueError):
    pass


def build_status_widget(
    module_count: int,
    command_count: int,
    prefix_count: int,
) -> str:
    html = (
        STATUS_WIDGET_HTML
        .replace("__MODULES__", str(module_count))
        .replace("__COMMANDS__", str(command_count))
        .replace("__PREFIXES__", str(prefix_count))
    )

    validate_widget(html)
    return html


def validate_widget(html: str) -> None:
    raw = html.encode("utf-8")

    if not 1 <= len(raw) <= MAX_RAW_BYTES:
        raise WidgetTooLargeError(
            f"Widget HTML must be 1-{MAX_RAW_BYTES} bytes, got {len(raw)}."
        )

    compressed = zlib.compress(raw, 9)

    if len(compressed) > MAX_COMPRESSED_BYTES:
        raise WidgetTooLargeError(
            "Widget HTML must compress to at most "
            f"{MAX_COMPRESSED_BYTES} bytes, got {len(compressed)}."
        )
