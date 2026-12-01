"""Render `docs/CODEBASE-MAP.md` as one self-contained HTML page.

The markdown is the source of truth: sections 4 and 5 are generated from the tree by
`scripts/gen_map.py`, and this script turns the result into a page that is easier to
read than 2400 lines of markdown — a sticky contents list, a filter box, real tables,
and every diagram kept verbatim in a monospaced block so the box drawing still lines up.

    uv run python scripts/map_to_html.py

Writes `artifacts/reference/codebase-map.html`. No network, no dependencies: the CSS
and the 30 lines of JavaScript are inlined, so the page works from the file system.
"""

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "CODEBASE-MAP.md"
TARGET = ROOT / "artifacts" / "reference" / "codebase-map.html"

# What kind of thing a name is, and the colour that kind gets. The first match wins, so
# "frozen dataclass" must come before "dataclass".
KINDS = [
    ("frozen dataclass", "value"),
    ("dataclass", "value"),
    ("model", "model"),
    ("protocol", "contract"),
    ("enum", "outcome"),
    ("form", "infra"),
    ("admin", "infra"),
    ("command", "infra"),
    ("middleware", "infra"),
    ("class", "infra"),
    ("dict", "plain"),
    ("tuple", "plain"),
    ("list", "plain"),
    ("set", "plain"),
    ("int", "scalar"),
    ("str", "scalar"),
    ("bool", "scalar"),
    ("float", "scalar"),
    ("decimal", "scalar"),
    ("timedelta", "scalar"),
    ("expression", "scalar"),
    ("queryset", "scalar"),
    ("callable", "scalar"),
    ("python (package marker)", "file"),
    ("python", "file"),
    ("template", "file"),
    ("markdown", "file"),
    ("stylesheet", "file"),
    ("javascript", "file"),
    ("shell script", "file"),
    ("yaml", "file"),
    ("json", "file"),
    ("config", "file"),
    ("lockfile", "file"),
    ("image", "file"),
    ("document", "file"),
    ("certificate", "file"),
    ("example", "file"),
    ("text", "file"),
    ("binary", "file"),
    ("file", "file"),
]


def inline(text: str) -> str:
    """Inline markdown: code, bold, italic, links — in that order, on escaped text."""
    out = html.escape(text, quote=False)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", out)
    out = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', out)
    return out


def badge(kind: str) -> str | None:
    """The coloured label for a kind, when the cell is exactly a kind and nothing else."""
    text = kind.strip().lower()
    for name, family in KINDS:
        if text == name:
            return f'<span class="k k-{family}">{html.escape(kind.strip())}</span>'
    return None


def cells(line: str) -> list[str]:
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    return [part.strip() for part in body.split("|")]


def slug(text: str, seen: dict) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "section"
    seen[base] = seen.get(base, 0) + 1
    return base if seen[base] == 1 else f"{base}-{seen[base]}"


def is_separator(line: str) -> bool:
    return bool(re.fullmatch(r"\|[\s:|-]+\|", line.strip()))


def render_table(block: list[str], number: int) -> str:
    header = cells(block[0])
    rows = [cells(line) for line in block[2:]]
    head = "".join(f"<th>{inline(cell)}</th>" for cell in header)
    body = []
    for row in rows:
        out = []
        for index, cell in enumerate(row):
            mark = badge(cell) if index > 0 else None
            out.append(f"<td>{mark or inline(cell)}</td>")
        body.append("<tr>" + "".join(out) + "</tr>")
    return (
        f'<div class="grid"><table data-table="{number}">'
        f"<thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table></div>"
    )


def render_code(block: list[str]) -> str:
    text = "\n".join(block)
    if re.search(r"\(\d+ lines\)", text):
        kind = "tree"  # the file tree: every leaf carries its line count
    elif any(mark in text for mark in "─│├└┌┐┘▲▼"):
        kind = "diagram"  # box drawing has to stay monospaced or it means nothing
    else:
        kind = "code"
    return f'<pre class="{kind}">{html.escape(text, quote=False)}</pre>'


def render_list(items: list[tuple[int, str]]) -> str:
    """A list with nesting, from (indent, text) pairs; every tag opened is closed."""
    out: list[str] = []
    levels: list[int] = []
    for indent, text in items:
        while levels and indent < levels[-1]:
            out.append("</li></ul>")
            levels.pop()
        if not levels:
            out.append("<ul>")
            levels.append(indent)
            out.append(f"<li>{inline(text)}")
        elif indent > levels[-1]:
            out.append("<ul>")
            levels.append(indent)
            out.append(f"<li>{inline(text)}")
        else:
            out.append(f"</li><li>{inline(text)}")
    while levels:
        out.append("</li></ul>")
        levels.pop()
    return "".join(out)


def convert(markdown: str) -> tuple[str, list[tuple[str, str, list[tuple[str, str]]]]]:
    """Return the body HTML and the contents list (section id, title, subsections)."""
    lines = markdown.splitlines()
    body: list[str] = []
    contents: list[tuple[str, str, str, list[tuple[str, str]]]] = []
    seen: dict = {}
    table_no = 0
    index = 0

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()

        if stripped.startswith("```"):
            block = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith("```"):
                block.append(lines[index])
                index += 1
            index += 1
            body.append(render_code(block))
            continue

        if stripped.startswith("|") and index + 1 < len(lines) and is_separator(lines[index + 1]):
            block = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                block.append(lines[index])
                index += 1
            table_no += 1
            body.append(render_table(block, table_no))
            continue

        if not stripped:
            index += 1
            continue

        if stripped == "---":
            body.append('<hr class="rule">')
            index += 1
            continue

        heading = re.match(r"^(#{1,4}) (.+)$", stripped)
        if heading:
            level, title = len(heading.group(1)), heading.group(2).strip()
            anchor = slug(title, seen)
            if level == 1:
                body.append(f'<h1 id="{anchor}">{inline(title)}</h1>')
            elif level == 2:
                number = re.match(r"^(\d+)\.\s*(.+)$", title)
                label = f'<span class="num">{number.group(1)}</span>' if number else ""
                name = number.group(2) if number else title
                body.append(f'<h2 id="{anchor}">{label}{inline(name)}</h2>')
                contents.append((anchor, number.group(1) if number else "", name, []))
            elif level == 3:
                number = re.match(r"^(\d+\.\d+)\s+(.+)$", title)
                label = f'<span class="num">{number.group(1)}</span>' if number else ""
                name = number.group(2) if number else title
                body.append(f'<h3 id="{anchor}">{label}{inline(name)}</h3>')
                if contents:
                    contents[-1][3].append((anchor, name))
            else:
                body.append(f'<h4 id="{anchor}">{inline(title)}</h4>')
            index += 1
            continue

        # a per-file heading: **`apps/x/y.py`**
        file_heading = re.fullmatch(r"\*\*`([^`]+)`\*\*", stripped)
        if file_heading:
            anchor = slug(file_heading.group(1), seen)
            body.append(
                f'<p class="filehead" id="{anchor}">'
                f'<span class="path">{html.escape(file_heading.group(1))}</span></p>'
            )
            index += 1
            continue

        if stripped.startswith("- "):
            items = []
            while index < len(lines) and lines[index].strip().startswith("- "):
                raw = lines[index]
                items.append((len(raw) - len(raw.lstrip()), raw.strip()[2:]))
                index += 1
            body.append(f'<div class="list">{render_list(items)}</div>')
            continue

        paragraph = []
        while index < len(lines):
            probe = lines[index].strip()
            if not probe or probe.startswith(("#", "```", "|", "- ")) or probe == "---":
                break
            paragraph.append(probe)
            index += 1
        body.append(f"<p>{inline(' '.join(paragraph))}</p>")

    return "\n".join(body), contents


CSS = """
:root{
  --ink:#17202e; --ink2:#3c4859; --muted:#6b7688; --line:#e3e8f1; --bg:#fbfcfe;
  --card:#fff; --accent:#2f6fed; --accent-soft:#ecf2ff;
  --mono:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);
  font:15.5px/1.6 ui-sans-serif,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
a{color:var(--accent)}
code{font-family:var(--mono);font-size:.86em;background:#eef2f9;border-radius:4px;padding:1px 5px}
.layout{display:grid;grid-template-columns:264px minmax(0,1fr);gap:34px;
  max-width:1400px;margin:0 auto;padding:34px 26px 90px}
.side{position:sticky;top:22px;align-self:start;max-height:calc(100vh - 44px);
  overflow:auto;border:1px solid var(--line);background:var(--card);border-radius:14px;
  padding:14px 14px 18px}
.side h2{font-size:11.5px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);
  margin:0 0 10px}
.side ol{list-style:none;margin:0;padding:0}
.side li{margin:0 0 2px}
.side .sec{display:block;font-size:13.5px;font-weight:600;color:var(--ink2);
  text-decoration:none;padding:5px 8px;border-radius:8px}
.side .sec:hover{background:var(--accent-soft);color:var(--accent)}
.side .num{display:inline-block;min-width:16px;color:var(--muted);font-variant-numeric:tabular-nums}
.side .subs{list-style:none;margin:2px 0 8px;padding:0 0 0 22px;
  border-left:1px solid var(--line);margin-left:10px}
.side .subs a{display:block;font-size:12.5px;color:var(--muted);text-decoration:none;
  padding:3px 6px;border-radius:6px}
.side .subs a:hover{background:var(--accent-soft);color:var(--accent)}
main{min-width:0}
h1{font-size:31px;line-height:1.18;letter-spacing:-.02em;margin:0 0 14px}
h2{font-size:22px;letter-spacing:-.015em;margin:52px 0 12px;padding-top:14px;
  border-top:1px solid var(--line);scroll-margin-top:16px}
h2 .num{color:var(--accent);margin-right:10px;font-variant-numeric:tabular-nums}
h3{font-size:17px;margin:34px 0 8px;scroll-margin-top:16px}
h3 .num{color:var(--muted);margin-right:9px;font-variant-numeric:tabular-nums}
h4{font-size:15px;margin:24px 0 6px}
p{margin:0 0 12px;color:var(--ink2);max-width:74ch}
hr.rule{border:0;border-top:1px solid var(--line);margin:34px 0}
.filehead{margin:26px 0 8px;font-size:0}
.filehead .path{font-family:var(--mono);font-size:12.6px;font-weight:600;color:var(--ink);
  background:#eef2f9;border:1px solid var(--line);border-radius:7px;padding:4px 9px;
  display:inline-block;scroll-margin-top:16px}
.list ul{margin:0 0 12px;padding-left:22px}
.list li{color:var(--ink2);margin:0 0 5px;max-width:74ch}
.grid{overflow-x:auto;margin:0 0 16px;border:1px solid var(--line);border-radius:11px;
  background:var(--card)}
table{border-collapse:collapse;width:100%;font-size:13.4px}
thead th{position:sticky;top:0;background:#f6f8fc;text-align:left;font-size:11.5px;
  letter-spacing:.06em;text-transform:uppercase;color:var(--muted);font-weight:700;
  padding:9px 12px;border-bottom:1px solid var(--line);white-space:nowrap}
tbody td{padding:7px 12px;border-bottom:1px solid #f0f3f9;color:var(--ink2);vertical-align:top}
tbody tr:nth-child(even){background:#fcfdff}
tbody tr:hover{background:var(--accent-soft)}
tbody td:first-child{color:var(--ink);font-family:var(--mono);font-size:12.4px}
table[data-table] tbody td:first-child code{background:transparent;padding:0;font-size:12.4px}
pre{font-family:var(--mono);font-size:12.1px;line-height:1.45;background:var(--card);
  border:1px solid var(--line);border-radius:11px;padding:14px 16px;margin:0 0 16px;
  overflow-x:auto;color:var(--ink2);tab-size:2}
pre.diagram,pre.code{background:#fdfefe}
pre.tree{font-size:12px;line-height:1.5;max-height:none}
.k{display:inline-block;font-family:var(--mono);font-size:11.3px;line-height:1.5;
  border-radius:6px;padding:1px 7px;white-space:nowrap;border:1px solid transparent}
.k-model{background:#e6f7f1;color:#0b7a5f;border-color:#bfe9db}
.k-value{background:#f2eafe;color:#6b34b8;border-color:#ded0f7}
.k-outcome{background:#fdf1e2;color:#995c0a;border-color:#f3ddb9}
.k-contract{background:#eaf1ff;color:#2258c9;border-color:#cfdffb}
.k-plain{background:#eef2f9;color:#4b5769;border-color:#dde4ef}
.k-scalar{background:#f6f7f9;color:#5a6577;border-color:#e6e9ef}
.k-infra{background:#ecf7f1;color:#22684a;border-color:#cfe9da}
.k-file{background:#f4f6fa;color:#6b7688;border-color:#e6e9f0}
.filter{display:flex;gap:8px;align-items:center;margin:0 0 12px}
.filter input{flex:1;min-width:0;font:inherit;font-size:13.5px;padding:7px 10px;
  border:1px solid var(--line);border-radius:9px;background:var(--card);color:var(--ink)}
.filter input:focus{outline:2px solid var(--accent-soft);border-color:var(--accent)}
.filter .count{font-size:12px;color:var(--muted);white-space:nowrap;
  font-variant-numeric:tabular-nums}
.hidden{display:none !important}
.top{position:fixed;right:22px;bottom:22px;font-size:12.5px;text-decoration:none;
  background:var(--card);border:1px solid var(--line);border-radius:999px;padding:8px 14px;
  color:var(--ink2);box-shadow:0 2px 10px rgba(20,30,50,.08)}
@media (max-width:1000px){
  .layout{grid-template-columns:1fr;padding:22px 16px 80px}
  .side{position:static;max-height:none;order:2}
  main{order:1}
}
@media print{
  .side,.filter,.top{display:none}
  .layout{display:block;padding:0}
  pre{white-space:pre-wrap}
}
"""

SCRIPT = """
(function(){
  var box = document.getElementById('q');
  var count = document.getElementById('qcount');
  var rows = Array.prototype.slice.call(document.querySelectorAll('tbody tr'));
  var heads = Array.prototype.slice.call(document.querySelectorAll('.filehead'));
  var total = rows.length;

  function run(){
    var term = box.value.trim().toLowerCase();
    var shown = 0;
    rows.forEach(function(row){
      var hit = !term || row.textContent.toLowerCase().indexOf(term) !== -1;
      row.classList.toggle('hidden', !hit);
      if (hit) shown++;
    });
    // a file heading survives when it or the block under it still has a visible row
    heads.forEach(function(head){
      if (!term) { head.classList.remove('hidden'); return; }
      var own = head.textContent.toLowerCase().indexOf(term) !== -1;
      var visible = false;
      var node = head.nextElementSibling;
      while (node && !node.classList.contains('filehead')) {
        if (node.querySelector && node.querySelector('tbody tr:not(.hidden)')) {
          visible = true; break;
        }
        node = node.nextElementSibling;
      }
      head.classList.toggle('hidden', !(own || visible));
    });
    count.textContent = term ? shown + ' of ' + total + ' rows' : total + ' rows';
  }
  if (box) { box.addEventListener('input', run); run(); }
})();
"""


def page(body: str, contents) -> str:
    nav = []
    for anchor, number, title, subs in contents:
        nav.append(
            f'<li><a class="sec" href="#{anchor}"><span class="num">{number}</span>'
            f"{html.escape(title)}</a>"
        )
        if subs:
            nav.append('<ul class="subs">')
            for sub_anchor, sub_title in subs:
                nav.append(f'<li><a href="#{sub_anchor}">{html.escape(sub_title)}</a></li>')
            nav.append("</ul>")
        nav.append("</li>")

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MaaserMart — the codebase map</title>
<style>{CSS}</style>
</head>
<body>
<div class="layout">
  <aside class="side">
    <h2>Contents</h2>
    <ol>{"".join(nav)}</ol>
  </aside>
  <main>
    <div class="filter">
      <input id="q" type="search" placeholder="Filter: a file, a name, a kind, a decision…"
             aria-label="Filter the map">
      <span class="count" id="qcount"></span>
    </div>
{body}
  </main>
</div>
<a class="top" href="#top">↑ top</a>
<script>{SCRIPT}</script>
</body>
</html>
"""


def main() -> None:
    markdown = SOURCE.read_text(encoding="utf-8")
    body, contents = convert(markdown)
    document = page(body, contents)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(document, encoding="utf-8")
    print(
        f"{TARGET.relative_to(ROOT)}: {len(document.splitlines())} lines, {len(contents)} sections"
    )


if __name__ == "__main__":
    main()
