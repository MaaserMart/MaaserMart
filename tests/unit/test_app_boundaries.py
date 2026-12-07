"""The app boundary is a rule the build checks, not a convention (AQ2).

D-006 and CLAUDE.md say an app reaches another only through
`from apps.<other> import services as <alias>`. Never its models, never a
service module directly (issue #83). The drift AQ1 found went unnoticed because
nothing ran this rule; this test is the rule, over the source rather than the
running app, so a new import fails here instead of in review.

D-022's exceptions are dev tooling: the seed command may create any app's rows.
Migrations are excluded too — they run once against the project schema, not as
runtime code.
"""

import ast
from pathlib import Path

from django.conf import settings

APPS = Path(settings.BASE_DIR) / "apps"
# The one file allowed to import another app's models and services directly.
SEED = Path("apps/dashboards/management/commands/seed.py")


def _source_files():
    for path in sorted(APPS.glob("**/*.py")):
        if "__pycache__" in path.parts or "migrations" in path.parts:
            continue
        yield path


def _cross_app_violations():
    """Every import that uses another app's internals, as `file: statement`."""
    violations = []
    for path in _source_files():
        relative = path.relative_to(settings.BASE_DIR)
        if relative == SEED:
            continue  # D-022: dev tooling may create any app's rows.
        self_app = relative.parts[1]
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(relative))
        for node in ast.walk(tree):
            imported = []
            if isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module)
            elif isinstance(node, ast.Import):
                imported.extend(alias.name for alias in node.names)
            for module in imported:
                parts = module.split(".")
                if parts[0] != "apps" or len(parts) < 2 or parts[1] == self_app:
                    continue
                names = (
                    [alias.name for alias in node.names] if isinstance(node, ast.ImportFrom) else []
                )
                # `from apps.charities import services` (module, no submodule),
                # nothing else. The alias form is what D-006 asks callers to use.
                if len(parts) == 2 and names == ["services"]:
                    continue
                violations.append(f"{relative}: {ast.unparse(node)}")
    return violations


def test_every_cross_app_import_goes_through_the_services_alias():
    violations = _cross_app_violations()

    assert not violations, "Cross-app import bypasses services:\n" + "\n".join(violations)
