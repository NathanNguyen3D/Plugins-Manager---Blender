# SPDX-License-Identifier: GPL-3.0-or-later
"""Install / uninstall add-ons using Blender's own operators.

* Extension packages (zip containing blender_manifest.toml) -> bpy.ops.extensions.package_install_files
  into the local "User Default" repository, removed with bpy.ops.extensions.package_uninstall.
* Legacy add-ons (.py or zip with bl_info)                -> bpy.ops.preferences.addon_install /
  bpy.ops.preferences.addon_remove (scripts/addons).
Core add-ons shipped with Blender and the read-only System repository are never removed.
"""

import os
import zipfile

import bpy

from . import discovery, manager


class InstallError(Exception):
    pass


def _toml_load(raw):
    import tomllib
    return tomllib.loads(raw.decode("utf-8"))


def inspect_package(path):
    """Describe a file before installing it. Raises InstallError if unusable."""
    if not path or not os.path.isfile(path):
        raise InstallError("File not found: {}".format(path))
    ext = os.path.splitext(path)[1].lower()
    if ext == ".py":
        stem = os.path.splitext(os.path.basename(path))[0]
        return {"kind": "LEGACY", "modules": [stem], "name": stem}
    if not zipfile.is_zipfile(path):
        raise InstallError("Unsupported file. Choose a .zip or .py add-on file.")
    try:
        with zipfile.ZipFile(path) as z:
            if z.testzip() is not None:
                raise InstallError("The zip file is corrupt.")
            names = [n for n in z.namelist() if not n.startswith("__MACOSX")]
            if "blender_manifest.toml" in names:
                try:
                    manifest = _toml_load(z.read("blender_manifest.toml"))
                except Exception as ex:
                    raise InstallError("Invalid blender_manifest.toml: {}".format(ex))
                if manifest.get("type", "add-on") != "add-on":
                    raise InstallError("This extension is a '{}', only add-ons are handled here."
                                       .format(manifest.get("type")))
                pkg_id = manifest.get("id")
                if not pkg_id:
                    raise InstallError("blender_manifest.toml has no 'id'.")
                return {"kind": "EXTENSION", "pkg_id": pkg_id, "name": manifest.get("name", pkg_id),
                        "modules": []}
            modules = []
            for n in names:
                parts = n.split("/")
                if len(parts) == 1 and n.endswith(".py"):
                    modules.append(n[:-3])
                elif len(parts) >= 2 and parts[1] == "__init__.py" and parts[0] not in modules:
                    modules.append(parts[0])
            if not modules:
                raise InstallError("This zip does not look like an add-on "
                                   "(no blender_manifest.toml, no package with __init__.py).")
            return {"kind": "LEGACY", "modules": modules, "name": modules[0]}
    except zipfile.BadZipFile:
        raise InstallError("The zip file is corrupt.")


def _local_repo():
    """The writable local repository extensions are installed into."""
    repos = list(bpy.context.preferences.extensions.repos)
    for r in repos:
        if r.module == "user_default":
            return r
    for r in repos:
        if not r.use_remote_url and r.module != "system" and r.enabled:
            return r
    return None


def _repo_index(module):
    for i, r in enumerate(bpy.context.preferences.extensions.repos):
        if r.module == module:
            return i
    return -1


def _call(op, **kw):
    """Call an operator, turning the usual RuntimeError into a readable message."""
    try:
        result = op(**kw)
    except Exception as ex:
        raise InstallError(str(ex).strip().splitlines()[-1] if str(ex).strip() else "operator failed")
    if 'CANCELLED' in result:
        raise InstallError("Blender cancelled the operation (see the System Console).")
    return result


def install(path, overwrite=False, enable=False):
    """-> (level, message, new_modules)"""
    try:
        pkg = inspect_package(path)
        discovery.refresh(rescan=True)
        before = set(discovery.get_all())
        was_enabled = False

        if pkg["kind"] == "EXTENSION":
            repo = _local_repo()
            if repo is None:
                raise InstallError("No local extension repository available (User Default is missing).")
            expected = ["bl_ext.{}.{}".format(repo.module, pkg["pkg_id"])]
            dup = expected[0] in before
            if dup and not overwrite:
                raise InstallError("'{}' is already installed. Tick Overwrite to replace it.".format(pkg["name"]))
            if dup:
                was_enabled = manager.is_enabled(expected[0])
                _call(bpy.ops.extensions.package_uninstall,
                      repo_index=_repo_index(repo.module), pkg_id=pkg["pkg_id"])
            _call(bpy.ops.extensions.package_install_files,
                  filepath=path, repo=repo.module, enable_on_install=False)
        else:
            expected = pkg["modules"]
            dups = [m for m in expected if m in before]
            if dups and not overwrite:
                raise InstallError("'{}' is already installed. Tick Overwrite to replace it.".format(dups[0]))
            for m in dups:
                if manager.is_enabled(m):
                    was_enabled = True
                    manager.disable_modules([m])
            _call(bpy.ops.preferences.addon_install, filepath=path, overwrite=True,
                  enable_on_install=False, target='DEFAULT')

        discovery.refresh(rescan=True)
        after = set(discovery.get_all())
        found = [m for m in expected if m in after]
        if not found:
            raise InstallError("Installation finished but the add-on was not found afterwards "
                               "(see the System Console).")
        new = sorted(after - before) or found
        msg = "Installed {}".format(", ".join(manager.display_name(m) for m in found))
        level = 'INFO'
        if enable or was_enabled:
            for m in found:
                lvl, text = manager.set_addon_state(m, True)
                if lvl == 'ERROR':
                    level, msg = 'WARNING', msg + ". " + text
                else:
                    msg += ". Enabled."
        else:
            msg += ". Click its checkbox to enable it."
        return level, msg, new
    except InstallError as ex:
        return 'ERROR', "Install failed: {}".format(ex), []
    except Exception as ex:
        return 'ERROR', "Install failed unexpectedly: {}".format(ex), []


def uninstall(module):
    """-> (level, message). Removes files, then cleans favorites / collections."""
    if module == manager.SELF:
        return 'ERROR', "Plugins Manager cannot uninstall itself. Use Blender Preferences."
    info = discovery.get(module)
    if info is None:
        return 'ERROR', "'{}' is not installed.".format(module)
    if not info.removable:
        return 'ERROR', "{} is built into Blender (or a read-only repository) and cannot be uninstalled. " \
                        "You can still disable it.".format(info.name)
    name = info.name
    try:
        if info.is_extension:
            idx = _repo_index(info.repo_module)
            if idx < 0:
                raise InstallError("Repository '{}' not found.".format(info.repo_module))
            _call(bpy.ops.extensions.package_uninstall, repo_index=idx, pkg_id=info.pkg_id)
        else:
            _call(bpy.ops.preferences.addon_remove, module=module)
    except InstallError as ex:
        return 'ERROR', "Could not uninstall {}: {}".format(name, ex)
    except Exception as ex:
        return 'ERROR', "Could not uninstall {}: {}".format(name, ex)
    discovery.refresh(rescan=True)
    manager.purge(module)
    if discovery.get(module) is not None:
        return 'WARNING', ("{} was disabled and marked for removal, but some files are still in use. "
                           "They will be deleted when Blender restarts.").format(name)
    return 'INFO', "Uninstalled {} and removed it from Favorites and Collections.".format(name)
