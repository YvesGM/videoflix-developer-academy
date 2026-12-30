"""Enforce Academy source conventions for authored Python code."""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRECTORIES = ("core", "apps", "tests", "scripts")
MAX_FILE_LINES = 400
MAX_FUNCTION_LINES = 14
MAX_LINE_LENGTH = 79


def python_files():
    """Yield the project entrypoint and authored source files."""
    yield ROOT / "manage.py"
    for directory in DIRECTORIES:
        for path in sorted((ROOT / directory).rglob("*.py")):
            if "migrations" not in path.parts or path.name == "__init__.py":
                yield path


def check_nodes(path, tree):
    """Check documentation, function lengths and prohibited debug prints."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                             ast.AsyncFunctionDef)):
            if not ast.get_docstring(node):
                yield f"{path}:{getattr(node, 'lineno', 1)} missing docstring"
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            length = node.end_lineno - node.lineno + 1
            if length > MAX_FUNCTION_LINES:
                yield f"{path}:{node.lineno} {node.name}: {length} lines"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "print":
                yield f"{path}:{node.lineno} prohibited print()"


def check_file(path):
    """Check physical line counts and parse the authored source."""
    source = path.read_text(encoding="utf-8")
    relative = path.relative_to(ROOT)
    lines = source.splitlines()
    if len(lines) > MAX_FILE_LINES:
        yield f"{relative}: {len(lines)} lines exceeds file limit"
    for number, line in enumerate(lines, 1):
        if len(line) > MAX_LINE_LENGTH:
            yield f"{relative}:{number} exceeds {MAX_LINE_LENGTH} characters"
    yield from check_nodes(relative, ast.parse(source))


def main():
    """Return nonzero if any convention has been violated."""
    files = list(python_files())
    issues = [issue for path in files for issue in check_file(path)]
    if issues:
        sys.stderr.write("\n".join(issues) + "\n")
        return 1
    sys.stdout.write(f"Source checks passed for {len(files)} Python files.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
