# SPDX-License-Identifier: GPL-3.0-or-later
bl_info = {
    "name": "Plugins Manager",
    "author": "Nathan Nguyen",
    "version": (1, 0, 1),
    "blender": (4, 2, 0),
    "location": "3D Viewport > Sidebar (N) > Plugins Manager",
    "description": "Manage add-ons from the N-panel: enable, install, uninstall, search, favorites and collections",
    "category": "System",
}

import bpy

if "bpy" in locals() and "manager" in locals():          # support Reload Scripts
    import importlib
    for _m in (config, discovery, manager, installer, props, operators, ui):
        importlib.reload(_m)
else:
    from . import config, discovery, manager, installer, props, operators, ui

_timer_registered = False


def _startup():
    """Runs shortly after registration so enabling other add-ons never happens mid-register."""
    global _timer_registered
    _timer_registered = False
    try:
        discovery.refresh(rescan=False)
        manager.reconcile()
    except Exception as ex:
        print("Plugins Manager: start-up reconcile failed: {}".format(ex))
    props.tag_redraw()
    return None


def register():
    global _timer_registered
    config.load(force=True)
    props.register()
    operators.register()
    ui.register()
    bpy.app.timers.register(_startup, first_interval=1.5)
    _timer_registered = True


def unregister():
    global _timer_registered
    if _timer_registered and bpy.app.timers.is_registered(_startup):
        bpy.app.timers.unregister(_startup)
    _timer_registered = False
    ui.unregister()
    operators.unregister()
    props.unregister()
    discovery.clear()
