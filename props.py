# SPDX-License-Identifier: GPL-3.0-or-later
"""Window-manager properties (UI state only; nothing important lives here)."""

import bpy
from bpy.props import BoolProperty, StringProperty


def tag_redraw():
    wm = bpy.context.window_manager
    for win in wm.windows:
        for area in win.screen.areas:
            area.tag_redraw()


def _on_change(self, context):
    tag_redraw()


class PLUGINS_MANAGER_Props(bpy.types.PropertyGroup):
    search: StringProperty(
        name="Search",
        description="Filter add-ons by name, module identifier, description, author or category",
        default="",
        update=_on_change,
    )
    show_favorites: BoolProperty(name="Favorites", default=True)
    show_collections: BoolProperty(name="Collections", default=True)
    show_enabled: BoolProperty(name="Enabled", default=True)
    show_disabled: BoolProperty(name="Disabled", default=True)
    hide_grouped: BoolProperty(
        name="Hide add-ons already in Collections",
        description="Do not repeat add-ons that belong to a collection in the Enabled / Disabled lists",
        default=False,
    )


classes = (PLUGINS_MANAGER_Props,)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.plugins_manager = bpy.props.PointerProperty(type=PLUGINS_MANAGER_Props)


def unregister():
    del bpy.types.WindowManager.plugins_manager
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
