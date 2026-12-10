# SPDX-License-Identifier: GPL-3.0-or-later
"""Fast unit tests for logic that does not require a running Blender instance."""

from __future__ import annotations

import importlib
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]


def install_blender_stubs() -> None:
    """Provide the small Blender API surface used while importing core modules."""
    bpy = types.ModuleType("bpy")
    bpy.context = SimpleNamespace(
        preferences=SimpleNamespace(addons={})
    )
    bpy.utils = SimpleNamespace(
        system_resource=lambda _kind: tempfile.gettempdir(),
        user_resource=lambda _kind, create=True: tempfile.gettempdir(),
    )
    sys.modules["bpy"] = bpy

    addon_utils = types.ModuleType("addon_utils")
    addon_utils.modules = lambda refresh=False: []
    addon_utils.check = lambda _module: (None, False)
    sys.modules["addon_utils"] = addon_utils

    package_name = "plugins_manager_test_package"
    package = types.ModuleType(package_name)
    package.__path__ = [str(ROOT)]
    package.__package__ = package_name
    sys.modules[package_name] = package


install_blender_stubs()
config = importlib.import_module("plugins_manager_test_package.config")
discovery = importlib.import_module("plugins_manager_test_package.discovery")
manager = importlib.import_module("plugins_manager_test_package.manager")
installer = importlib.import_module("plugins_manager_test_package.installer")

sys.path.insert(0, str(ROOT / "tools"))
from build_package import build_package, validate_archive, validate_source  # noqa: E402


class ConfigSanitizationTests(unittest.TestCase):
    def test_invalid_and_duplicate_values_are_removed(self):
        raw = {
            "version": 2,
            "favorites": ["alpha", "", 7, "alpha", "beta"],
            "manual": ["beta", None, "beta"],
            "collections": [
                {"id": "same", "name": " Main ", "addons": ["alpha", "alpha", 3]},
                {"id": "same", "name": "Secondary", "addons": [], "suppressed": ["beta"]},
                {"id": "bad", "name": "   ", "addons": ["ignored"]},
                "not-a-dict",
            ],
        }
        result = config._sanitize(raw)
        self.assertEqual(result["favorites"], ["alpha", "beta"])
        self.assertEqual(result["manual"], ["beta"])
        self.assertEqual(len(result["collections"]), 2)
        self.assertEqual(result["collections"][0]["name"], "Main")
        self.assertEqual(result["collections"][0]["addons"], ["alpha"])
        self.assertNotEqual(result["collections"][0]["id"], result["collections"][1]["id"])

    def test_legacy_version_resets_manual_state(self):
        result = config._sanitize({
            "version": 1,
            "manual": ["legacy_addon"],
            "favorites": ["favorite_addon"],
        })
        self.assertEqual(result["manual"], [])
        self.assertEqual(result["favorites"], ["favorite_addon"])


class DiscoveryTests(unittest.TestCase):
    def test_requirement_scan_finds_installed_top_level_imports(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "alpha.py").write_text(
                "import beta\nfrom gamma import feature\nimport os\nimport alpha\n",
                encoding="utf-8",
            )
            infos = {
                "alpha": SimpleNamespace(module="alpha", path=str(root / "alpha.py"), requires=()),
                "beta": SimpleNamespace(module="beta", path="", requires=()),
                "gamma": SimpleNamespace(module="gamma", path="", requires=()),
            }
            discovery._scan_requirements(infos)
            self.assertEqual(infos["alpha"].requires, ("beta", "gamma"))
            self.assertEqual(infos["beta"].requires, ())


class InstallerInspectionTests(unittest.TestCase):
    def test_inspects_single_python_addon(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample_addon.py"
            path.write_text("bl_info = {}", encoding="utf-8")
            result = installer.inspect_package(str(path))
            self.assertEqual(result["kind"], "LEGACY")
            self.assertEqual(result["modules"], ["sample_addon"])

    def test_inspects_legacy_zip(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "legacy.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("legacy_addon.py", "bl_info = {}")
                archive.writestr("package_addon/__init__.py", "bl_info = {}")
            result = installer.inspect_package(str(path))
            self.assertEqual(result["kind"], "LEGACY")
            self.assertEqual(result["modules"], ["legacy_addon", "package_addon"])

    def test_inspects_extension_zip(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "extension.zip"
            manifest = 'schema_version = "1.0.0"\nid = "sample_extension"\nname = "Sample"\ntype = "add-on"\n'
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("blender_manifest.toml", manifest)
            result = installer.inspect_package(str(path))
            self.assertEqual(result["kind"], "EXTENSION")
            self.assertEqual(result["pkg_id"], "sample_extension")

    def test_rejects_zip_without_addon_structure(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "not_addon.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("readme.txt", "not an add-on")
            with self.assertRaises(installer.InstallError):
                installer.inspect_package(str(path))


class CollectionLogicTests(unittest.TestCase):
    def setUp(self):
        config._data = {
            "version": 2,
            "favorites": [],
            "manual": [],
            "collections": [
                {"id": "one", "name": "One", "addons": ["alpha", "beta"],
                 "active": True, "expanded": True, "suppressed": ["beta"]},
                {"id": "two", "name": "Two", "addons": ["alpha"],
                 "active": True, "expanded": True, "suppressed": []},
                {"id": "off", "name": "Off", "addons": ["gamma"],
                 "active": False, "expanded": True, "suppressed": []},
            ],
        }
        discovery._cache = {
            name: SimpleNamespace(name=name)
            for name in ("alpha", "beta", "gamma")
        }

    def test_owners_respects_active_state_suppression_and_exclusion(self):
        self.assertEqual([c["id"] for c in manager.owners("alpha")], ["one", "two"])
        self.assertEqual([c["id"] for c in manager.owners("alpha", exclude_id="one")], ["two"])
        self.assertEqual(manager.owners("beta"), [])
        self.assertEqual(manager.owners("gamma"), [])

    def test_collection_status_counts_only_installed_members(self):
        sys.modules["bpy"].context.preferences.addons.clear()
        sys.modules["bpy"].context.preferences.addons.update({"alpha": object()})
        collection = config.get_collection("one")
        self.assertEqual(manager.collection_status(collection), ("PARTIAL", 1, 2, 2))


class PackageBuildTests(unittest.TestCase):
    def test_manifest_and_sources_validate(self):
        manifest = validate_source(ROOT)
        self.assertEqual(manifest["id"], "plugins_manager")
        self.assertEqual(manifest["type"], "add-on")

    def test_builds_valid_installable_zip(self):
        with tempfile.TemporaryDirectory() as temp:
            output = build_package(Path(temp) / "plugins_manager.zip", ROOT)
            members = validate_archive(output)
            self.assertIn("blender_manifest.toml", members)
            self.assertIn("__init__.py", members)
            self.assertIn("LICENSE", members)
            with zipfile.ZipFile(output) as archive:
                self.assertIsNone(archive.testzip())


if __name__ == "__main__":
    unittest.main(verbosity=2)
