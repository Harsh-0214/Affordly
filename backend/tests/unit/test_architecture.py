import ast
import sys
from pathlib import Path

DOMAIN = Path(__file__).parents[2] / "src" / "affordly" / "domain"


def test_domain_code_only_uses_the_standard_library() -> None:
    for path in DOMAIN.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            for name in names:
                allowed = name.startswith("affordly.domain") or (
                    name.partition(".")[0] in sys.stdlib_module_names
                )
                assert allowed, f"{path.name} imports {name}"


def test_domain_code_never_uses_floats_or_the_clock() -> None:
    for path in DOMAIN.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Name):
                assert node.id != "float", f"{path.name} uses float"
            if isinstance(node, ast.Attribute):
                assert node.attr not in {"now", "today", "utcnow"}, f"{path.name} reads the clock"
