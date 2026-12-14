"""These tests import Arena, which is not on PyPI. A venv without it, like CI's, sets them aside; a
new test that needs Arena fails there until it is listed."""

import importlib.util
import os
import sys
from pathlib import Path

import pytest

# ARENA_COMPOSER_TEST_ARENA=<a checkout of another Arena>: test against it in place of the venv's own
# (docs/development.md#tests). The venv's editable install would still serve what the checkout lacks.
if arena := os.environ.get("ARENA_COMPOSER_TEST_ARENA"):
    roots = [Path(arena), Path(arena, "isaaclab_arena_embodiments"), Path(arena, "isaaclab_arena_policies")]
    sys.path[:0] = [str(root) for root in roots if root.is_dir()]
    for name, finder in list(sys.modules.items()):
        if name.startswith("__editable___isaaclab"):
            mapping = getattr(finder, "MAPPING", {})
            for package in [package for package in mapping if package.startswith("isaaclab_arena")]:
                del mapping[package]

if importlib.util.find_spec("isaaclab_arena") is None:
    collect_ignore = [
        "test_catalog.py",
        "test_composed_assets.py",
        "test_mcp_server.py",
        "test_payload.py",
        "test_prim_tree.py",
        "test_resolve_checks.py",
        "test_simready.py",
        "test_spec_edit.py",
        "test_view_requests.py",
        "test_view_watch.py",
    ]


@pytest.fixture(autouse=True, scope="session")
def no_isaac_sim():
    """Importing `isaacsim` runs Kit's EULA check, which a user of the `arena-*` commands never
    accepted, so nothing the tests reach may import it."""
    yield
    assert "isaacsim" not in sys.modules, "something imported isaacsim"


@pytest.fixture
def install_plugins(tmp_path: Path, monkeypatch):
    """`install_plugins({module: source})` installs Arena plugins as a package in Arena's venv does:
    each module, and a `.dist-info` listing it under the `isaaclab_arena.plugins` entry point, on
    `sys.path`. Arena loads its plugins again on its next lookup, and `catalog.catalog()` starts
    over. A test plugin registers assets alone: each registry in Arena's `REGISTRIES` gets its
    components back, but environments, a policy's configs and the caches of `catalog.relations()`,
    `catalog.tasks()` and `payload.kinds()` do not. Restore those before a plugin registers more."""
    import isaaclab_arena.assets.registries as registries

    from arena_composer import catalog

    registries.ensure_assets_registered()
    monkeypatch.setattr(registries, "_assets_registered", False)
    for registry in map(lambda registry_class: registry_class(), registries.REGISTRIES):
        monkeypatch.setattr(registry, "_components", dict(registry._components))
    site = tmp_path / "site"
    site.mkdir()
    monkeypatch.syspath_prepend(site)
    catalog.load_plugins.cache_clear()
    catalog.catalog.cache_clear()

    def install(modules: dict[str, str]) -> None:
        for name, source in modules.items():
            (site / f"{name}.py").write_text(source)
        dist_info = site / "composer_test_plugins-0.1.dist-info"
        dist_info.mkdir()
        (dist_info / "METADATA").write_text("Metadata-Version: 2.1\nName: composer_test_plugins\nVersion: 0.1\n")
        entry_points = "".join(f"{name} = {name}\n" for name in modules)
        (dist_info / "entry_points.txt").write_text(f"[isaaclab_arena.plugins]\n{entry_points}")
        importlib.invalidate_caches()

    yield install
    for name in [name for name in sys.modules if name.startswith("composer_test_")]:
        del sys.modules[name]
    catalog.load_plugins.cache_clear()
    catalog.catalog.cache_clear()
