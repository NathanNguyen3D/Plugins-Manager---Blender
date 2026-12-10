# SPDX-License-Identifier: GPL-3.0-or-later
"""Smoke-test the add-on inside a real Blender background process."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import bpy


ROOT = Path(__file__).resolve().parents[1]
ADDON_NAME = "plugins_manager_ci"

def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    check(bpy.app.version >= (4, 2, 0), "Blender 4.2.0 or newer is required.")
    spec = importlib.util.spec_from_file_location(
        ADDON_NAME,
        ROOT / "__init__.py",
        submodule_search_locations=[str(ROOT)],
    )
    check(spec is not None and spec.loader is not None, "Could not load add-on package.")
    addon = importlib.util.module_from_spec(spec)
    sys.modules[ADDON_NAME] = addon

    registered = False
    try:
        spec.loader.exec_module(addon)
        addon.register()
        registered = True

        check(hasattr(bpy.types.WindowManager, "plugins_manager"),
              "WindowManager.plugins_manager property was not registered.")
        check(bpy.context.window_manager.plugins_manager.search == "",
              "Search property did not initialize with its default value.")
        check(bpy.app.timers.is_registered(addon._startup),
              "Startup reconciliation timer was not registered.")

        for module, base_type in (
            (addon.props, bpy.types.PropertyGroup),
            (addon.operators, bpy.types.Operator),
            (addon.ui, bpy.types.Panel),
        ):
            for cls in module.classes:
                registered_class = base_type.bl_rna_get_subclass_py(cls.__name__, None)
                check(registered_class is cls,
                      "Blender did not register class: " + cls.__name__)

        result = bpy.ops.plugins_manager.refresh()
        check("FINISHED" in result, "Refresh operator did not finish successfully.")
    finally:
        if registered:
            addon.unregister()
        sys.modules.pop(ADDON_NAME, None)

    check(not hasattr(bpy.types.WindowManager, "plugins_manager"),
          "WindowManager.plugins_manager property remained after unregister.")
    check(not bpy.app.timers.is_registered(addon._startup),
          "Startup reconciliation timer remained after unregister.")
    for module, base_type in (
        (addon.props, bpy.types.PropertyGroup),
        (addon.operators, bpy.types.Operator),
        (addon.ui, bpy.types.Panel),
    ):
        for cls in module.classes:
            check(base_type.bl_rna_get_subclass_py(cls.__name__, None) is None,
                  "Blender class remained registered after unregister: " + cls.__name__)

    print("PLUGINS_MANAGER_BLENDER_INTEGRATION_OK "
          + ".".join(str(part) for part in bpy.app.version))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
