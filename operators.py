# SPDX-License-Identifier: GPL-3.0-or-later
"""Operators behind every button of the panel. Each one reports a clear message."""

import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty

from . import config, discovery, installer, manager
from .props import tag_redraw

OP = "plugins_manager."


def _report(op, level, msg):
    if level != 'INFO':
        print("Plugins Manager [{}]: {}".format(level, msg))
    op.report({level}, msg[:600])
    tag_redraw()


def _dialog(op, context, width=420, confirm=None):
    wm = context.window_manager
    if confirm:
        try:
            return wm.invoke_props_dialog(op, width=width, confirm_text=confirm)
        except TypeError:
            pass
    return wm.invoke_props_dialog(op, width=width)


class PLUGINS_MANAGER_OT_toggle_addon(bpy.types.Operator):
    bl_idname = OP + "toggle_addon"
    bl_label = "Enable / Disable Add-on"
    bl_description = "Turn this add-on on or off (changes the real Blender add-on state)"
    bl_options = {'INTERNAL'}

    module: StringProperty()

    def invoke(self, context, event):
        if manager.is_enabled(self.module) and manager.enabled_dependents(self.module):
            return _dialog(self, context, 460, "Disable Anyway")
        return self.execute(context)

    def draw(self, context):
        col = self.layout.column()
        col.label(text="{} is used by other enabled add-ons:".format(manager.display_name(self.module)),
                  icon='ERROR')
        for m in manager.enabled_dependents(self.module):
            col.label(text="    " + manager.display_name(m))
        col.label(text="Disabling it may break them. Continue?")

    def execute(self, context):
        want = not manager.is_enabled(self.module)
        level, msg = manager.set_addon_state(self.module, want)
        _report(self, level, msg)
        return {'FINISHED'}


class PLUGINS_MANAGER_OT_toggle_favorite(bpy.types.Operator):
    bl_idname = OP + "toggle_favorite"
    bl_label = "Toggle Favorite"
    bl_description = "Add or remove this add-on from Favorites (independent of enabled state)"
    bl_options = {'INTERNAL'}

    module: StringProperty()

    def execute(self, context):
        level, msg = manager.toggle_favorite(self.module)
        _report(self, 'INFO' if level == 'INFO' else level, msg)
        return {'FINISHED'}


class PLUGINS_MANAGER_OT_toggle_info(bpy.types.Operator):
    bl_idname = OP + "toggle_info"
    bl_label = "Show Details"
    bl_description = "Show or hide description and details of this add-on"
    bl_options = {'INTERNAL'}

    module: StringProperty()

    def execute(self, context):
        s = manager.expanded_info
        s.discard(self.module) if self.module in s else s.add(self.module)
        tag_redraw()
        return {'FINISHED'}


class PLUGINS_MANAGER_OT_collection_menu(bpy.types.Operator):
    bl_idname = OP + "collection_menu"
    bl_label = "Collections"
    bl_description = "Add this add-on to, or remove it from, your collections"
    bl_options = {'INTERNAL'}

    module: StringProperty()

    def invoke(self, context, event):
        module = self.module

        def draw(menu, _ctx):
            layout = menu.layout
            cols = config.data()["collections"]
            for c in cols:
                member = module in c["addons"]
                op = layout.operator(OP + "collection_member", text=c["name"],
                                     icon='CHECKBOX_HLT' if member else 'CHECKBOX_DEHLT')
                op.cid, op.module, op.action = c["id"], module, 'TOGGLE'
            if cols:
                layout.separator()
            op = layout.operator(OP + "collection_create", text="New Collection...", icon='ADD')
            op.module = module

        context.window_manager.popup_menu(
            draw, title="Collections: " + manager.display_name(module), icon='COLLECTION_NEW')
        return {'FINISHED'}


class PLUGINS_MANAGER_OT_collection_member(bpy.types.Operator):
    bl_idname = OP + "collection_member"
    bl_label = "Collection Membership"
    bl_description = "Add or remove this add-on from the collection"
    bl_options = {'INTERNAL'}

    cid: StringProperty()
    module: StringProperty()
    action: EnumProperty(items=[('TOGGLE', "Toggle", ""), ('REMOVE', "Remove", "")], default='TOGGLE')

    def execute(self, context):
        if self.action == 'REMOVE':
            level, msg = manager.remove_from_collection(self.cid, self.module)
        else:
            level, msg = manager.toggle_membership(self.cid, self.module)
        _report(self, level, msg)
        return {'FINISHED'}


class PLUGINS_MANAGER_OT_collection_create(bpy.types.Operator):
    bl_idname = OP + "collection_create"
    bl_label = "Create Collection"
    bl_description = "Create a new add-on collection"
    bl_options = {'INTERNAL'}

    name: StringProperty(name="Name", default="New Collection")
    module: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    def invoke(self, context, event):
        return _dialog(self, context, 320, "Create")

    def draw(self, context):
        self.layout.prop(self, "name")

    def execute(self, context):
        level, msg, cid = manager.create_collection(self.name)
        if cid and self.module:
            level2, msg2 = manager.add_to_collection(cid, self.module)
            msg += ". " + msg2
            level = level2 if level2 != 'INFO' else level
        _report(self, level, msg)
        return {'FINISHED'} if cid else {'CANCELLED'}


class PLUGINS_MANAGER_OT_collection_rename(bpy.types.Operator):
    bl_idname = OP + "collection_rename"
    bl_label = "Rename Collection"
    bl_description = "Rename this collection"
    bl_options = {'INTERNAL'}

    cid: StringProperty()
    name: StringProperty(name="Name")

    def invoke(self, context, event):
        c = config.get_collection(self.cid)
        if c:
            self.name = c["name"]
        return _dialog(self, context, 320, "Rename")

    def draw(self, context):
        self.layout.prop(self, "name")

    def execute(self, context):
        level, msg = manager.rename_collection(self.cid, self.name)
        _report(self, level, msg)
        return {'FINISHED'} if level != 'ERROR' else {'CANCELLED'}


class PLUGINS_MANAGER_OT_collection_delete(bpy.types.Operator):
    bl_idname = OP + "collection_delete"
    bl_label = "Delete Collection"
    bl_description = "Delete this collection (add-ons are not uninstalled)"
    bl_options = {'INTERNAL'}

    cid: StringProperty()

    def invoke(self, context, event):
        return _dialog(self, context, 420, "Delete")

    def draw(self, context):
        c = config.get_collection(self.cid)
        col = self.layout.column()
        if c is None:
            col.label(text="Collection no longer exists.")
            return
        col.label(text="Delete collection '{}' ({} add-ons)?".format(c["name"], len(c["addons"])))
        col.label(text="Add-ons stay installed.")
        if c["active"]:
            col.label(text="It is enabled: add-ons only it requires will be disabled.", icon='ERROR')

    def execute(self, context):
        level, msg = manager.delete_collection(self.cid)
        _report(self, level, msg)
        return {'FINISHED'}


class PLUGINS_MANAGER_OT_collection_toggle(bpy.types.Operator):
    bl_idname = OP + "collection_toggle"
    bl_label = "Enable / Disable Collection"
    bl_description = ("Master switch: enable every add-on of the collection, or disable those "
                      "that no other active collection or manual choice needs")
    bl_options = {'INTERNAL'}

    cid: StringProperty()

    def execute(self, context):
        level, msg = manager.toggle_collection(self.cid)
        _report(self, level, msg)
        return {'FINISHED'}


class PLUGINS_MANAGER_OT_collection_expand(bpy.types.Operator):
    bl_idname = OP + "collection_expand"
    bl_label = "Expand / Collapse"
    bl_description = "Expand or collapse this collection"
    bl_options = {'INTERNAL'}

    cid: StringProperty()

    def execute(self, context):
        c = config.get_collection(self.cid)
        if c:
            c["expanded"] = not c["expanded"]
            config.save()
        tag_redraw()
        return {'FINISHED'}


class PLUGINS_MANAGER_OT_refresh(bpy.types.Operator):
    bl_idname = OP + "refresh"
    bl_label = "Refresh"
    bl_description = "Rescan add-on folders and extension repositories"

    def execute(self, context):
        infos = discovery.refresh(rescan=True)
        _report(self, 'INFO', "Found {} add-ons".format(len(infos)))
        return {'FINISHED'}


class PLUGINS_MANAGER_OT_clear_search(bpy.types.Operator):
    bl_idname = OP + "clear_search"
    bl_label = "Clear Search"
    bl_description = "Clear the search field"
    bl_options = {'INTERNAL'}

    def execute(self, context):
        context.window_manager.plugins_manager.search = ""
        return {'FINISHED'}


class PLUGINS_MANAGER_OT_install_addon(bpy.types.Operator):
    bl_idname = OP + "install_addon"
    bl_label = "Install Add-on"
    bl_description = "Install an add-on from a .zip (extension or legacy) or .py file"

    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.zip;*.py", options={'HIDDEN'})
    overwrite: BoolProperty(name="Overwrite", default=False,
                            description="Replace the add-on if it is already installed")
    enable_on_install: BoolProperty(name="Enable after install", default=True)

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        level, msg, _new = installer.install(self.filepath, self.overwrite, self.enable_on_install)
        _report(self, level, msg)
        return {'FINISHED'} if level != 'ERROR' else {'CANCELLED'}


class PLUGINS_MANAGER_OT_uninstall_addon(bpy.types.Operator):
    bl_idname = OP + "uninstall_addon"
    bl_label = "Uninstall Add-on"
    bl_description = "Permanently delete this add-on from disk (not the same as disabling it)"
    bl_options = {'INTERNAL'}

    module: StringProperty()

    def invoke(self, context, event):
        return _dialog(self, context, 480, "Uninstall")

    def draw(self, context):
        info = discovery.get(self.module)
        col = self.layout.column()
        if info is None:
            col.label(text="Add-on not found.", icon='ERROR')
            return
        col.label(text="Permanently uninstall '{}'?".format(info.name), icon='TRASH')
        col.label(text="Module: " + info.module)
        col.label(text="Its files will be deleted from disk. This cannot be undone.")
        col.label(text="It will also be removed from Favorites and all Collections.")
        col.label(text="(To just turn it off, use the checkbox instead.)")

    def execute(self, context):
        level, msg = installer.uninstall(self.module)
        _report(self, level, msg)
        return {'FINISHED'} if level != 'ERROR' else {'CANCELLED'}


classes = (
    PLUGINS_MANAGER_OT_toggle_addon,
    PLUGINS_MANAGER_OT_toggle_favorite,
    PLUGINS_MANAGER_OT_toggle_info,
    PLUGINS_MANAGER_OT_collection_menu,
    PLUGINS_MANAGER_OT_collection_member,
    PLUGINS_MANAGER_OT_collection_create,
    PLUGINS_MANAGER_OT_collection_rename,
    PLUGINS_MANAGER_OT_collection_delete,
    PLUGINS_MANAGER_OT_collection_toggle,
    PLUGINS_MANAGER_OT_collection_expand,
    PLUGINS_MANAGER_OT_refresh,
    PLUGINS_MANAGER_OT_clear_search,
    PLUGINS_MANAGER_OT_install_addon,
    PLUGINS_MANAGER_OT_uninstall_addon,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
