import ast
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent / "app"


def _get_imports(py_file: Path) -> set[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)
    return imports


def test_api_layer_does_not_bypass_services():
    for py_file in (APP_DIR / "api").glob("*.py"):
        for mod in _get_imports(py_file):
            assert not mod.startswith("app.models"), f"{py_file.name} imports ORM models directly: {mod}"
            assert not mod.startswith("app.adapters"), f"{py_file.name} imports external adapters directly: {mod}"


def test_services_layer_is_independent_of_web_framework():
    for py_file in (APP_DIR / "services").glob("*.py"):
        for mod in _get_imports(py_file):
            assert not mod.startswith("fastapi"), f"Service {py_file.name} depends on FastAPI: {mod}"
            assert not mod.startswith("app.api"), f"Service {py_file.name} depends on API layer: {mod}"


def test_repositories_do_not_depend_on_services_or_api():
    for py_file in (APP_DIR / "repositories").glob("*.py"):
        for mod in _get_imports(py_file):
            assert not mod.startswith("app.services"), f"Repo {py_file.name} depends on services: {mod}"
            assert not mod.startswith("app.api"), f"Repo {py_file.name} depends on API: {mod}"


def test_adapters_are_leaf_components():
    for py_file in (APP_DIR / "adapters").glob("*.py"):
        for mod in _get_imports(py_file):
            assert not mod.startswith("app.services"), f"Adapter {py_file.name} depends on services: {mod}"
            assert not mod.startswith("app.repositories"), f"Adapter {py_file.name} depends on repositories: {mod}"
            assert not mod.startswith("app.api"), f"Adapter {py_file.name} depends on API: {mod}"