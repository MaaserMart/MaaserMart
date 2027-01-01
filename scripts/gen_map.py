"""Regenerate the generated half of the codebase map: the tree (section 4) and the
reference (section 5).

Sections 1 to 3 and 6 of `docs/CODEBASE-MAP.md` are written by hand; sections 4 and 5
are read off the tree with `git ls-files`, each module's docstring and its AST, so they
cannot drift into being pretty fiction. Run this instead of editing those two sections:

    uv run python scripts/gen_map.py            # rewrite sections 4 and 5 in place
    uv run python scripts/gen_map.py --print    # print them, change nothing

Then render the page:

    uv run python scripts/map_to_html.py
"""

import argparse
import ast
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "docs" / "CODEBASE-MAP.md"
TREE_MARKER = "## 4. The tree"
KEEP_MARKER = "## 6. Keeping it true"


def tracked():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout
    return sorted(p for p in out.splitlines() if p)


KIND_BY_SUFFIX = {
    ".py": "python",
    ".html": "template",
    ".md": "markdown",
    ".sh": "shell script",
    ".svg": "image",
    ".css": "stylesheet",
    ".js": "javascript",
    ".json": "json",
    ".docx": "document",
    ".example": "example",
    ".pem": "certificate",
    ".yml": "yaml",
    ".toml": "config",
    ".lock": "lockfile",
    ".txt": "text",
    ".version": "text",
}

BINARY = (".docx", ".pem", ".png", ".jpg", ".gif", ".woff", ".woff2", ".ttf")


def line_count(path):
    if path.endswith(BINARY):
        return 0
    try:
        return sum(1 for _ in (ROOT / path).open(encoding="utf-8", errors="replace"))
    except (OSError, UnicodeDecodeError):
        return 0


NO_DOCSTRING = {
    "apps.py": "Django's app configuration for this app.",
    "admin.py": "Django admin registration for this app's tables.",
    "__init__.py": "package marker.",
}


def html_summary(path):
    """The template's own comment or title, so a template row says what it renders."""
    import re

    text = (ROOT / path).read_text(encoding="utf-8", errors="replace")
    comment = re.search(r"\{%\s*comment\s*%\}(.*?)\{%\s*endcomment\s*%\}", text, re.S)
    if comment:
        first = " ".join(comment.group(1).split())
        if first:
            return first[:150]
    title = re.search(r"\{%\s*block title\s*%\}(.*?)\{%\s*endblock", text, re.S)
    if title:
        return "page: " + " ".join(title.group(1).split())[:140]
    return "template"


def first_sentence(path):
    if path.endswith(".html"):
        return html_summary(path)
    if not path.endswith(".py"):
        if "/migrations/" in path:
            return "migration: one schema change; never edited after it is merged (D-007)."
        return ""
    try:
        tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        return ""
    doc = " ".join((ast.get_docstring(tree) or "").split())
    if not doc:
        name = path.rsplit("/", 1)[-1]
        if name in NO_DOCSTRING:
            return NO_DOCSTRING[name]
        if "/migrations/" in path:
            return "migration: one schema change; never edited after it is merged (D-007)."
        return ""
    head = doc.split(". ")[0]
    return head if head.endswith(".") else head + "."


def class_kind(node):
    bases = {ast.unparse(b) for b in node.bases}
    decos = {ast.unparse(d) for d in node.decorator_list}
    if any(b.endswith("Model") or b == "AbstractUser" for b in bases):
        return "model"
    if "Protocol" in bases:
        return "protocol"
    if any("dataclass" in d for d in decos):
        return "dataclass"
    if any(b.endswith("Enum") or b.endswith("TextChoices") for b in bases):
        return "enum"
    if any(b.endswith("Form") or b.endswith("ModelForm") for b in bases):
        return "form"
    if any(b.endswith("ModelAdmin") for b in bases):
        return "admin"
    if any(b.endswith("MiddlewareMixin") for b in bases):
        return "middleware"
    if any(b.endswith("Command") for b in bases):
        return "command"
    return "class"


def value_kind(node):
    if isinstance(node, ast.Dict):
        return "dict"
    if isinstance(node, ast.Tuple):
        return "tuple"
    if isinstance(node, ast.List):
        return "list"
    if isinstance(node, ast.Set):
        return "set"
    if isinstance(node, ast.Call):
        return ast.unparse(node.func).split(".")[-1].lower()
    if isinstance(node, ast.Constant):
        return type(node.value).__name__
    if isinstance(node, ast.UnaryOp) and isinstance(node.operand, ast.Constant):
        return type(node.operand.value).__name__
    if isinstance(node, ast.BinOp):
        guessed = value_kind(node.left)
        return guessed if guessed != "value" else "expression"
    return "expression"


def fields_of(node):
    """Field name: annotation for a dataclass body, skipping anything with a default only."""
    out = []
    for stmt in node.body:
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            out.append(f"{stmt.target.id}: {ast.unparse(stmt.annotation)}")
    return out


def scan(path):
    """Objects, functions and tables defined at the top level of one module."""
    try:
        tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        return [], [], []
    objects, functions, tables = [], [], []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            args = [a.arg for a in node.args.args if a.arg not in ("self", "cls")]
            returns = ast.unparse(node.returns) if node.returns else ""
            functions.append((node.name, ", ".join(args), returns))
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            kind = class_kind(node)
            objects.append((node.name, kind, fields_of(node) if kind == "dataclass" else []))
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id.isupper():
                tables.append((target.id, value_kind(node.value)))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id.isupper():
                tables.append(
                    (
                        node.target.id,
                        value_kind(node.value) if node.value else ast.unparse(node.annotation),
                    )
                )
    return objects, functions, tables


def tree_lines(paths):
    """A directory tree of every tracked file, with a line count per file."""
    entries = {}
    for path in paths:
        parts = path.split("/")
        node = entries
        for part in parts[:-1]:
            node = node.setdefault(part + "/", {})
        node[parts[-1]] = path

    out = []

    def walk(node, prefix=""):
        keys = sorted(node, key=lambda k: (not k.endswith("/"), k.lower()))
        for index, key in enumerate(keys):
            last = index == len(keys) - 1
            branch = "└── " if last else "├── "
            if key.endswith("/"):
                out.append(f"{prefix}{branch}{key}")
                walk(node[key], prefix + ("    " if last else "│   "))
            else:
                count = line_count(node[key])
                size = "binary" if node[key].endswith(BINARY) else f"{count} lines"
                out.append(f"{prefix}{branch}{key}  ({size})")

    walk(entries)
    return "\n".join(out)


if __name__ == "__main__":
    files = tracked()


AREA_TITLES = {
    "apps/accounts": "accounts — people and login",
    "apps/charities": "charities — the directory",
    "apps/events": "events — the activity log",
    "apps/approvals": "approvals — the decision queue",
    "apps/support": "support — help, reports, tickets, the nav",
    "apps/tools": "tools — the maaser calculator",
    "apps/recommendations": "recommendations — ranking",
    "apps/chatbot": "chatbot — the panel, the tools, the provider",
    "apps/dashboards": "dashboards — the landing pages",
    "common": "common — the two pieces two apps share",
    "config": "config — settings, URLs, Celery, WSGI",
    "templates": "templates — the files no app owns",
    "static": "static — CSS, JS, vendor, images",
    "tests": "tests — unit, integration, factories, support",
    "docs": "docs — decisions, notes, the design document",
    "deploy": "deploy — Caddy, the container's start and predeploy",
    "scripts": "scripts — the map's generator and the page's renderer",
}


def emit_tree(files):
    print("\n## 4. The tree\n")
    print("Every tracked file, with its line count. `manage.py` and the root files come first,")
    print("then the areas in the order the rest of this map reads them.\n")
    print("```")
    print(tree_lines(files))
    print("```")


def area_of(path):
    head = path.split("/")[0]
    areas = (
        "apps",
        "config",
        "common",
        "templates",
        "static",
        "tests",
        "docs",
        "deploy",
        "scripts",
    )
    if "/" in path and head in areas:
        if head == "apps":
            return "/".join(path.split("/")[:2])
        return head
    return "root"


def emit_reference(files):
    print("\n## 5. Reference: every file, with what kind of thing it is\n")
    print("One table per area: the file, what kind it is, how long, and what it is for. Then the")
    print("objects, functions and tables each module defines, with the kind of each name.\n")
    areas = {}
    for path in files:
        areas.setdefault(area_of(path), []).append(path)

    order = ["root"] + list(AREA_TITLES)
    for area in order:
        if area not in areas:
            continue
        title = AREA_TITLES.get(area, "the repository root")
        print(f"### 5.{order.index(area) + 1} {title}\n")
        print("| File | Kind | Lines | What it is |")
        print("|---|---|---|---|")
        for path in areas[area]:
            suffix = "." + path.rsplit(".", 1)[-1] if "." in path else ""
            kind = KIND_BY_SUFFIX.get(suffix, "file")
            if path.endswith(".py"):
                kind = "python" if not path.endswith("__init__.py") else "python (package marker)"
            text = first_sentence(path)
            if not text and path.endswith(".html"):
                text = "template"
            print(f"| `{path}` | {kind} | {line_count(path)} | {text} |")
        print()

        # objects, functions and tables defined in this area
        for path in areas[area]:
            if area in ("tests",) or not path.endswith(".py") or path.endswith("__init__.py"):
                continue
            objects, functions, tables = scan(path)
            if not (objects or functions or tables):
                continue
            print(f"**`{path}`**\n")
            if objects:
                print("| Name | Kind | Fields / notes |")
                print("|---|---|---|")
                for name, kind, fields in objects:
                    note = ", ".join(f"`{field}`" for field in fields) if fields else ""
                    print(f"| `{name}` | {kind} | {note} |")
                print()
            if functions:
                print("| Function | Takes | Returns |")
                print("|---|---|---|")
                for name, args, returns in functions:
                    print(f"| `{name}` | {args or '—'} | {returns or '—'} |")
                print()
            if tables:
                print("| Name | Kind |")
                print("|---|---|")
                for name, kind in tables:
                    print(f"| `{name}` | {kind} |")
                print()


def generated(files) -> str:
    """Sections 4 and 5, as markdown, ready to splice back into the map."""
    import contextlib
    import io

    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        emit_tree(files)
        emit_reference(files)
    return buffer.getvalue()


def splice(text: str, section: str) -> str:
    """Replace everything between section 4 and section 6 with the freshly generated text."""
    start = text.index(TREE_MARKER)
    end = text.index(KEEP_MARKER)
    # keep the horizontal rule and blank lines that separate section 5 from section 6
    tail = text[end:]
    text = text[:start] + section.strip("\n") + "\n\n---\n\n" + tail
    # the tree lists this file, so its own line count has to be right too
    count = len(text.splitlines())
    return re.sub(
        r"CODEBASE-MAP\.md  \(\d+ lines\)", f"CODEBASE-MAP.md  ({count} lines)", text, count=1
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--print", action="store_true", help="print sections 4 and 5, write nothing"
    )
    args = parser.parse_args()

    files = tracked()
    section = generated(files)
    if args.print:
        print(section, end="")
        return

    updated = splice(MAP.read_text(encoding="utf-8"), section)
    MAP.write_text(updated, encoding="utf-8")
    # and again, because writing changed the line count the tree quotes
    MAP.write_text(splice(MAP.read_text(encoding="utf-8"), section), encoding="utf-8")
    print(f"{len(files)} files, sections 4 and 5 rewritten in {MAP.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
