# SPDX-License-Identifier: GPL-3.0-or-later
"""N-panel user interface (3D Viewport > Sidebar > "Plugins Manager")."""

import textwrap

import bpy

from . import config, discovery, manager

OP = "plugins_manager."


def _wrap(layout, text, width_chars, icon='NONE'):
    lines = textwrap.wrap(text, max(18, width_chars)) or [""]
    for i, line in enumerate(lines):
        layout.label(text=line, icon=icon if i == 0 else 'NONE')


def _tokens(query):
    return [t for t in query.lower().split() if t]


def _match(info, tokens):
    return all(t in info.blob for t in tokens)


class _View:
    """Everything one redraw needs, computed once."""

    def __init__(self, context):
        wm = context.window_manager
        self.pm = wm.plugins_manager
        self.infos = discovery.get_all()
        self.enabled = set(context.preferences.addons.keys())
        data = config.data()
        self.favorites = data["favorites"]
        self.fav_set = set(self.favorites)
        self.collections = data["collections"]
        self.tokens = _tokens(self.pm.search)
        self.searching = bool(self.tokens)
        self.chars = int(context.region.width / (7.0 * max(0.5, context.preferences.system.ui_scale)))
        self.grouped = {m for c in self.collections for m in c["addons"]}

    def visible(self, module):
        info = self.infos.get(module)
        return info is not None and module != manager.SELF and (not self.tokens or _match(info, self.tokens))

    def sort_key(self, module):
        """Priority 1 favorites, 2 enabled, 3 disabled; alphabetical inside each level."""
        info = self.infos[module]
        level = 0 if module in self.fav_set else (1 if module in self.enabled else 2)
        return (level, info.name.lower(), module)


def _header(layout, pm, prop, icon, title, count):
    row = layout.row(align=True)
    row.label(text="", icon=icon)
    row.prop(pm, prop, icon='TRIA_DOWN' if getattr(pm, prop) else 'TRIA_RIGHT',
             emboss=False, text="{} ({})".format(title, count))
    return getattr(pm, prop)


def _draw_info(layout, view, info):
    box = layout.box()
    col = box.column(align=True)
    col.scale_y = 0.85
    _wrap(col, info.description or "No description available.", view.chars)
    col.separator()
    col.label(text="Module: " + info.module)
    if info.version:
        col.label(text="Version: " + info.version)
    if info.author:
        _wrap(col, "Author: " + info.author, view.chars)
    if info.category:
        col.label(text="Category: " + info.category)
    kind = "Extension ({})".format(info.repo_module) if info.is_extension else "Legacy add-on"
    col.label(text="Type: " + kind + (" - " + info.support.title() if info.support else ""))
    if info.warning:
        _wrap(col, info.warning, view.chars, icon='ERROR')
    if info.blender_min and info.blender_min > bpy.app.version:
        col.label(text="Written for Blender {}.{}.{}+".format(*info.blender_min), icon='ERROR')
    if info.requires:
        col.label(text="Uses: " + ", ".join(manager.display_name(r) for r in info.requires))
    member_of = [c["name"] for c in view.collections if info.module in c["addons"]]
    if member_of:
        _wrap(col, "Collections: " + ", ".join(member_of), view.chars)
    row = box.row(align=True)
    if info.doc_url:
        row.operator("wm.url_open", text="Docs", icon='HELP').url = info.doc_url
    if info.tracker_url:
        row.operator("wm.url_open", text="Report Bug", icon='URL').url = info.tracker_url
    if info.removable:
        sub = row.row(align=True)
        sub.alert = True
        sub.operator(OP + "uninstall_addon", text="Uninstall", icon='TRASH').module = info.module
    else:
        row.label(text="Built-in: cannot be uninstalled", icon='LOCKED')


def _draw_addon(layout, view, module, collection=None):
    info = view.infos[module]
    on = module in view.enabled
    row = layout.row(align=True)
    fav = module in view.fav_set
    row.operator(OP + "toggle_favorite", text="", icon='SOLO_ON' if fav else 'SOLO_OFF',
                 emboss=False).module = module
    sub = row.row(align=True)
    sub.active = on                       # disabled add-ons are greyed out
    broken = on and not manager.is_loaded(module)
    icon = 'ERROR' if broken else ('CHECKBOX_HLT' if on else 'CHECKBOX_DEHLT')
    sub.operator(OP + "toggle_addon", text=info.name, icon=icon, emboss=False).module = module
    opened = module in manager.expanded_info
    row.operator(OP + "toggle_info", text="", icon='TRIA_DOWN' if opened else 'TRIA_RIGHT',
                 emboss=False).module = module
    row.operator(OP + "collection_menu", text="", icon='COLLECTION_NEW', emboss=False).module = module
    if collection is not None:
        op = row.operator(OP + "collection_member", text="", icon='X', emboss=False)
        op.cid, op.module, op.action = collection["id"], module, 'REMOVE'
    if opened:
        _draw_info(layout, view, info)


def _draw_missing(layout, module, collection=None):
    row = layout.row(align=True)
    row.alert = True
    row.label(text="{} (not installed)".format(module), icon='QUESTION')
    row.alert = False
    if collection is None:
        row.operator(OP + "toggle_favorite", text="", icon='X', emboss=False).module = module
    else:
        op = row.operator(OP + "collection_member", text="", icon='X', emboss=False)
        op.cid, op.module, op.action = collection["id"], module, 'REMOVE'


def _draw_favorites(layout, view):
    mods = [m for m in view.favorites if view.visible(m)]
    mods.sort(key=lambda m: (m not in view.enabled, view.infos[m].name.lower()))
    box = layout.box()
    if not _header(box, view.pm, "show_favorites", 'SOLO_ON', "Favorites", len(mods)):
        return
    col = box.column(align=True)
    for m in mods:
        _draw_addon(col, view, m)
    if not view.searching:
        for m in view.favorites:
            if m not in view.infos and m != manager.SELF:
                _draw_missing(col, m)
    if not mods and not view.searching:
        col.label(text="Click the star next to an add-on to pin it here.")
    elif not mods:
        col.label(text="No favorites match.")


def _draw_collection(layout, view, c):
    state, on, installed, total = manager.collection_status(c)
    members = [m for m in c["addons"] if view.visible(m)]
    name_hit = view.searching and all(t in c["name"].lower() for t in view.tokens)
    if view.searching and not members and not name_hit:
        return False
    if name_hit and not members:
        members = [m for m in c["addons"] if m in view.infos and m != manager.SELF]
    members.sort(key=view.sort_key)
    box = layout.box()
    row = box.row(align=True)
    open_ = c["expanded"]
    row.operator(OP + "collection_expand", text="", icon='TRIA_DOWN' if open_ else 'TRIA_RIGHT',
                 emboss=False).cid = c["id"]
    icon = {'ON': 'CHECKBOX_HLT', 'PARTIAL': 'REMOVE', 'OFF': 'CHECKBOX_DEHLT'}[state]
    sub = row.row(align=True)
    sub.active = state != 'OFF'
    sub.operator(OP + "collection_toggle", text="{}  ({}/{})".format(c["name"], on, total),
                 icon=icon, emboss=False).cid = c["id"]
    row.operator(OP + "collection_rename", text="", icon='GREASEPENCIL', emboss=False).cid = c["id"]
    row.operator(OP + "collection_delete", text="", icon='TRASH', emboss=False).cid = c["id"]
    if state == 'PARTIAL':
        box.label(text="Partially enabled: click the box to restore all.", icon='INFO')
    if open_:
        col = box.column(align=True)
        for m in members:
            _draw_addon(col, view, m, collection=c)
        if not view.searching:
            for m in c["addons"]:
                if m not in view.infos and m != manager.SELF:
                    _draw_missing(col, m, collection=c)
        if not c["addons"]:
            col.label(text="Empty: use the collection icon on an add-on.")
    return True


def _draw_collections(layout, view):
    box = layout.box()
    if not _header(box, view.pm, "show_collections", 'OUTLINER_COLLECTION', "Addon Collections",
                   len(view.collections)):
        return
    shown = 0
    for c in view.collections:
        if _draw_collection(box, view, c):
            shown += 1
    if view.searching and shown == 0:
        box.label(text="No collection matches.")
    box.operator(OP + "collection_create", text="Create Collection", icon='ADD')


def _draw_list(layout, view, prop, icon, title, mods):
    box = layout.box()
    if not _header(box, view.pm, prop, icon, title, len(mods)):
        return
    col = box.column(align=True)
    for m in mods:
        _draw_addon(col, view, m)
    if not mods:
        col.label(text="No add-ons." if not view.searching else "No matches.")


class PLUGINS_MANAGER_PT_main(bpy.types.Panel):
    bl_label = "Plugins Manager"
    bl_idname = "PLUGINS_MANAGER_PT_main"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Plugins Manager"

    def draw(self, context):
        layout = self.layout
        view = _View(context)
        pm = view.pm

        row = layout.row(align=True)
        row.prop(pm, "search", text="", icon='VIEWZOOM')
        if pm.search:
            row.operator(OP + "clear_search", text="", icon='X')

        rest = [m for m in view.infos if view.visible(m) and m not in view.fav_set]
        if pm.hide_grouped:
            rest = [m for m in rest if m not in view.grouped]
        enabled = sorted((m for m in rest if m in view.enabled), key=view.sort_key)
        disabled = sorted((m for m in rest if m not in view.enabled), key=view.sort_key)

        _draw_favorites(layout, view)
        _draw_collections(layout, view)
        _draw_list(layout, view, "show_enabled", 'CHECKBOX_HLT', "Enabled Addons", enabled)
        _draw_list(layout, view, "show_disabled", 'CHECKBOX_DEHLT', "Disabled Addons", disabled)

        row = layout.row(align=True)
        row.operator(OP + "install_addon", text="Install Addon", icon='IMPORT')
        row.operator(OP + "refresh", text="Refresh", icon='FILE_REFRESH')
        layout.prop(pm, "hide_grouped")


classes = (PLUGINS_MANAGER_PT_main,)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
