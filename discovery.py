# SPDX-License-Identifier: GPL-3.0-or-later
"""Add-on / extension discovery and metadata cache.

The cache is rebuilt only on explicit refresh (start-up, install, uninstall,
Refresh button) so panel redraws never rescan the disk. Enabled state is *not*
cached; it is read live from the preferences, which is cheap and always correct.
"""

import os
import re

import addon_utils
import bpy

_cache = None

_IMPORT_RE = re.compile(r"^\s*(?:from|import)\s+([A-Za-z_][\w.]*)", re.M)


class AddonInfo:
    __slots__ = (
        "module", "name", "description", "version", "author", "category",
        "support", "warning", "doc_url", "tracker_url", "is_extension",
        "repo_module", "pkg_id", "path", "removable", "blender_min", "blob",
        "requires",
    )


def _version_str(v):
    try:
        return ".".join(str(int(x)) for x in v)
    except Exception:
        return str(v) if v else ""


def _build(mod, system_scripts):
    name = mod.__name__
    bl = addon_utils.module_bl_info(mod)
    parts = name.split(".")
    is_ext = name.startswith("bl_ext.") and len(parts) >= 3
    file = getattr(mod, "__file__", "") or ""
    path = os.path.dirname(file) if os.path.basename(file) == "__init__.py" else file
    norm = os.path.normcase(os.path.abspath(path)) if path else ""
    is_core = bool(norm) and norm.startswith(system_scripts + os.sep)
    repo = parts[1] if is_ext else ""

    info = AddonInfo()
    info.module = name
    info.name = str(bl.get("name") or parts[-1])
    info.description = str(bl.get("description") or "")
    info.version = _version_str(bl.get("version"))
    info.author = str(bl.get("author") or "")
    info.category = str(bl.get("category") or "")
    info.support = str(bl.get("support") or "")
    info.warning = str(bl.get("warning") or "")
    info.doc_url = str(bl.get("doc_url") or bl.get("wiki_url") or "")
    info.tracker_url = str(bl.get("tracker_url") or "")
    info.is_extension = is_ext
    info.repo_module = repo
    info.pkg_id = parts[2] if is_ext else ""
    info.path = path
    info.removable = bool(path) and not is_core and repo != "system"
    info.blender_min = tuple(bl.get("blender") or ())
    info.blob = " ".join((name, info.name, info.description, info.author, info.category)).lower()
    info.requires = ()
    return info


def _scan_requirements(infos):
    """Heuristic dependency detection: top-level imports of other installed add-ons."""
    names = set(infos)
    for info in infos.values():
        if not info.path:
            continue
        target = os.path.join(info.path, "__init__.py") if os.path.isdir(info.path) else info.path
        try:
            with open(target, "r", encoding="utf-8", errors="ignore") as fh:
                text = fh.read(300000)
        except OSError:
            continue
        found = []
        for m in _IMPORT_RE.finditer(text):
            parts = m.group(1).split(".")
            cand = ".".join(parts[:3]) if parts[0] == "bl_ext" else parts[0]
            if cand != info.module and cand in names and cand not in found:
                found.append(cand)
        info.requires = tuple(found)


def refresh(rescan=True):
    """Rebuild the cache. One broken add-on never breaks the whole list."""
    global _cache
    try:
        mods = addon_utils.modules(refresh=rescan)
    except Exception as ex:
        print("Plugins Manager: add-on scan failed: {}".format(ex))
        return _cache or {}
    system_scripts = os.path.normcase(os.path.abspath(bpy.utils.system_resource('SCRIPTS')))
    infos = {}
    for mod in mods:
        try:
            infos[mod.__name__] = _build(mod, system_scripts)
        except Exception as ex:
            print("Plugins Manager: skipped {!r}: {}".format(getattr(mod, "__name__", "?"), ex))
    _scan_requirements(infos)
    _cache = infos
    return infos


def get_all():
    if _cache is None:
        refresh(rescan=False)
    return _cache


def get(module):
    return get_all().get(module)


def dependents(module):
    """Installed add-ons that (heuristically) import `module`."""
    return [m for m, i in get_all().items() if module in i.requires]


def clear():
    global _cache
    _cache = None
