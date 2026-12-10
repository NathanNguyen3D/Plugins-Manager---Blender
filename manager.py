# SPDX-License-Identifier: GPL-3.0-or-later
"""State management: enabling/disabling, favorites and collection ownership.

OWNERSHIP MODEL
---------------
An add-on may be switched on for two independent reasons:

* MANUAL     - the user turned it on (or it was already on when a collection
               claimed it).  Stored in config["manual"].
* COLLECTION - at least one *active* collection lists it (and the user has not
               suppressed it inside that collection).  This is a reference count
               computed from the collections, so it can never drift.

An add-on is only switched off by a collection when it is neither MANUAL nor
required by any other active collection.  Every function returns
``(level, message)`` with level in INFO / WARNING / ERROR so the UI can always
tell the user what actually happened.
"""

import addon_utils
import bpy

from . import config, discovery

SELF = __package__          # this add-on never manages itself
expanded_info = set()       # runtime-only UI state: add-ons whose info box is open


# --------------------------------------------------------------------------- state
def is_enabled(module):
    return module in bpy.context.preferences.addons


def is_loaded(module):
    try:
        return bool(addon_utils.check(module)[1])
    except Exception:
        return False


def display_name(module):
    info = discovery.get(module)
    return info.name if info else module


def _err_text(ex):
    text = str(ex).strip()
    return (text.splitlines()[-1] if text else type(ex).__name__)[:240]


def enabled_dependents(module):
    return [m for m in discovery.dependents(module) if is_enabled(m) and m != SELF]


# --------------------------------------------------------------------------- low level
def _dependency_order(mods):
    """Requirements first. Pulls in disabled, installed requirements of each add-on."""
    out, seen = [], set()

    def visit(m):
        if m in seen:
            return
        seen.add(m)
        info = discovery.get(m)
        if info:
            for r in info.requires:
                if r != SELF and not is_enabled(r):
                    visit(r)
        out.append(m)

    for m in mods:
        visit(m)
    return out


def enable_modules(mods):
    """Enable add-ons through Blender's real API. Returns (enabled, errors)."""
    order = [m for m in _dependency_order(mods) if not is_enabled(m)]
    errors, enabled = {}, []
    pending = [m for m in order if m.startswith("bl_ext.")]

    def collector(m):
        def cb(ex):
            errors[m] = _err_text(ex)
        return cb

    if pending:
        try:
            # One refresh for all extensions instead of one per add-on (much faster).
            addon_utils.extensions_refresh(
                addon_modules_pending=pending,
                handle_error=lambda ex: print("Plugins Manager: extensions refresh:", ex),
            )
        except Exception as ex:
            print("Plugins Manager: extensions refresh failed:", ex)
    for m in order:
        try:
            mod = addon_utils.enable(m, default_set=True, refresh_handled=(m in pending),
                                     handle_error=collector(m))
        except Exception as ex:
            mod = None
            errors[m] = _err_text(ex)
        if mod is None or not is_enabled(m):
            errors.setdefault(m, "could not be enabled (see the System Console for details)")
        else:
            enabled.append(m)
    if pending and errors:
        try:
            addon_utils.extensions_refresh(handle_error=lambda ex: None)
        except Exception:
            pass
    return enabled, errors


def disable_modules(mods):
    """Disable add-ons through Blender's real API. Returns (disabled, errors)."""
    errors, done = {}, []
    for m in mods:
        if not is_enabled(m):
            continue

        def cb(ex, m=m):
            errors[m] = _err_text(ex)

        try:
            addon_utils.disable(m, default_set=True, handle_error=cb)
        except Exception as ex:
            errors[m] = _err_text(ex)
        if is_enabled(m):
            errors.setdefault(m, "is still enabled after disabling")
        else:
            done.append(m)
    return done, errors


def _names(mods):
    return ", ".join(display_name(m) for m in mods)


def _errtxt(errors):
    return "; ".join("{} {}".format(display_name(m), e) for m, e in errors.items())


def _save_note():
    return "" if config.save() else " (warning: settings could not be written to disk)"


# --------------------------------------------------------------------------- ownership
def owners(module, exclude_id=None):
    """Active collections that currently require `module` (the reference count)."""
    return [c for c in config.data()["collections"]
            if c["active"] and c["id"] != exclude_id
            and module in c["addons"] and module not in c["suppressed"]]


def is_manual(module):
    return module in config.data()["manual"]


def _set_manual(module, value):
    manual = config.data()["manual"]
    if value and module not in manual:
        manual.append(module)
    elif not value and module in manual:
        manual.remove(module)


# --------------------------------------------------------------------------- single add-on
def set_addon_state(module, want):
    if module == SELF:
        return 'ERROR', "Plugins Manager cannot enable or disable itself."
    info = discovery.get(module)
    if info is None:
        return 'ERROR', "'{}' is not installed any more. Press Refresh.".format(module)
    name = info.name
    data = config.data()

    if want:
        enabled, errors = enable_modules([module])
        if module in errors:
            return 'ERROR', "Could not enable {}: {}".format(name, errors[module])
        for c in data["collections"]:
            if module in c["suppressed"]:
                c["suppressed"].remove(module)
        if not owners(module):
            # Only an explicit click counts as "manual". If an active collection owns it,
            # the collection keeps managing it (so its master switch can still turn it off).
            _set_manual(module, True)
        note = _save_note()
        extra = [m for m in enabled if m != module]
        msg = "Enabled {}".format(name)
        if extra:
            msg += " (also enabled required add-on(s): {})".format(_names(extra))
        other = {m: e for m, e in errors.items() if m != module}
        if other:
            return 'WARNING', msg + ". Problems: " + _errtxt(other) + note
        return 'INFO', msg + note

    held_by = owners(module)
    done, errors = disable_modules([module])
    if module in errors:
        return 'ERROR', "Could not disable {}: {}".format(name, errors[module])
    _set_manual(module, False)
    for c in data["collections"]:
        if c["active"] and module in c["addons"] and module not in c["suppressed"]:
            c["suppressed"].append(module)
    note = _save_note()
    if held_by:
        return 'WARNING', ("Disabled {} although active collection(s) {} include it. "
                           "Those collections are now partially enabled; toggle the collection "
                           "again to restore it.").format(name, ", ".join(c["name"] for c in held_by)) + note
    return 'INFO', "Disabled {}".format(name) + note


def toggle_favorite(module):
    favs = config.data()["favorites"]
    if module in favs:
        favs.remove(module)
        msg = "Removed {} from Favorites".format(display_name(module))
    else:
        favs.append(module)
        msg = "Added {} to Favorites".format(display_name(module))
    return 'INFO', msg + _save_note()


# --------------------------------------------------------------------------- collections
def collection_status(c):
    """-> (state, enabled_count, installed_count, total). state: OFF / PARTIAL / ON"""
    installed = [m for m in c["addons"] if discovery.get(m)]
    on = sum(1 for m in installed if is_enabled(m))
    if not c["active"]:
        state = 'OFF'
    elif on == len(installed):
        state = 'ON'
    else:
        state = 'PARTIAL'
    return state, on, len(installed), len(c["addons"])


def _unique_name(name, ignore_id=None):
    low = name.strip().lower()
    return not any(c["name"].lower() == low and c["id"] != ignore_id
                   for c in config.data()["collections"])


def create_collection(name):
    name = (name or "").strip()
    if not name:
        return 'ERROR', "Collection name cannot be empty.", None
    if not _unique_name(name):
        return 'ERROR', "A collection named '{}' already exists.".format(name), None
    cid = config.new_id()
    config.data()["collections"].append(
        {"id": cid, "name": name, "addons": [], "active": False, "expanded": True, "suppressed": []})
    return 'INFO', "Created collection '{}'".format(name) + _save_note(), cid


def rename_collection(cid, name):
    c = config.get_collection(cid)
    name = (name or "").strip()
    if c is None:
        return 'ERROR', "Collection no longer exists."
    if not name:
        return 'ERROR', "Collection name cannot be empty."
    if not _unique_name(name, ignore_id=cid):
        return 'ERROR', "A collection named '{}' already exists.".format(name)
    c["name"] = name
    return 'INFO', "Renamed collection to '{}'".format(name) + _save_note()


def _release(mods, keep_ids=()):
    """Disable `mods` that nothing owns any more. Returns (level, text-parts)."""
    candidates = [m for m in mods if is_enabled(m) and m != SELF
                  and not is_manual(m) and not owners(m)]
    cand_set = set(candidates)
    to_disable, kept = [], []
    for m in candidates:
        blockers = [d for d in enabled_dependents(m) if d not in cand_set]
        if blockers:
            kept.append("{} (needed by {})".format(display_name(m), _names(blockers)))
        else:
            to_disable.append(m)
    done, errors = disable_modules(to_disable)
    return done, errors, kept


def activate_collection(cid):
    c = config.get_collection(cid)
    if c is None:
        return 'ERROR', "Collection no longer exists."
    mods = [m for m in c["addons"] if m != SELF and discovery.get(m)]
    missing = [m for m in c["addons"] if not discovery.get(m)]
    # Add-ons that are already on simply become owned by the collection, so the master
    # switch turns them off again. Only add-ons you ticked yourself stay "manual".
    c["active"] = True
    c["suppressed"] = []
    enabled, errors = enable_modules([m for m in mods if not is_enabled(m)])
    note = _save_note()
    msg = "Collection '{}' enabled ({} add-on(s) switched on)".format(c["name"], len(enabled))
    problems = []
    if errors:
        problems.append("failed: " + _errtxt(errors))
    if missing:
        problems.append("not installed: " + ", ".join(missing))
    if problems:
        return 'WARNING', msg + ". " + "; ".join(problems) + note
    return 'INFO', msg + note


def deactivate_collection(cid):
    c = config.get_collection(cid)
    if c is None:
        return 'ERROR', "Collection no longer exists."
    c["active"] = False
    c["suppressed"] = []
    done, errors, kept = _release(c["addons"])
    note = _save_note()
    msg = "Collection '{}' disabled ({} add-on(s) switched off)".format(c["name"], len(done))
    extra = []
    shared = [m for m in c["addons"] if is_enabled(m) and owners(m)]
    manual = [m for m in c["addons"] if is_enabled(m) and is_manual(m) and m not in shared]
    if shared:
        extra.append("kept on for other active collections: " + _names(shared))
    if manual:
        extra.append("kept on (enabled manually): " + _names(manual))
    if kept:
        extra.append("kept on because other add-ons need them: " + "; ".join(kept))
    if errors:
        extra.append("failed to disable: " + _errtxt(errors))
    if extra:
        return ('WARNING' if (errors or kept) else 'INFO'), msg + ". " + "; ".join(extra) + note
    return 'INFO', msg + note


def toggle_collection(cid):
    c = config.get_collection(cid)
    if c is None:
        return 'ERROR', "Collection no longer exists."
    state = collection_status(c)[0]
    return deactivate_collection(cid) if state == 'ON' else activate_collection(cid)


def delete_collection(cid):
    c = config.get_collection(cid)
    if c is None:
        return 'ERROR', "Collection no longer exists."
    level, msg = 'INFO', ""
    if c["active"]:
        level, msg = deactivate_collection(cid)
    config.data()["collections"].remove(c)
    note = _save_note()
    text = "Deleted collection '{}'".format(c["name"])
    return level, text + (". " + msg if msg else "") + note


def add_to_collection(cid, module):
    c = config.get_collection(cid)
    if c is None:
        return 'ERROR', "Collection no longer exists."
    if module == SELF:
        return 'ERROR', "Plugins Manager cannot be added to a collection."
    if module in c["addons"]:
        return 'INFO', "{} is already in '{}'".format(display_name(module), c["name"])
    c["addons"].append(module)
    msg = "Added {} to '{}'".format(display_name(module), c["name"])
    if c["active"] and discovery.get(module):
        if not is_enabled(module):
            _enabled, errors = enable_modules([module])
            if errors:
                return 'WARNING', msg + ", but it failed to enable: " + _errtxt(errors) + _save_note()
            msg += " and enabled it (collection is active)"
    return 'INFO', msg + _save_note()


def remove_from_collection(cid, module):
    c = config.get_collection(cid)
    if c is None:
        return 'ERROR', "Collection no longer exists."
    if module not in c["addons"]:
        return 'INFO', "{} is not in '{}'".format(display_name(module), c["name"])
    was_owner = c["active"] and module not in c["suppressed"] and is_enabled(module)
    c["addons"].remove(module)
    if module in c["suppressed"]:
        c["suppressed"].remove(module)
    msg = "Removed {} from '{}'".format(display_name(module), c["name"])
    if was_owner and not is_manual(module) and not owners(module):
        # Nothing owns it now. Keep it running (never surprise-disable) and make that explicit.
        _set_manual(module, True)
        msg += "; it stays enabled and is now treated as manually enabled"
    return 'INFO', msg + _save_note()


def toggle_membership(cid, module):
    c = config.get_collection(cid)
    if c is None:
        return 'ERROR', "Collection no longer exists."
    if module in c["addons"]:
        return remove_from_collection(cid, module)
    return add_to_collection(cid, module)


# --------------------------------------------------------------------------- housekeeping
def purge(module):
    """Remove every reference to an add-on that no longer exists (after uninstall)."""
    data = config.data()
    for key in ("favorites", "manual"):
        if module in data[key]:
            data[key].remove(module)
    for c in data["collections"]:
        for key in ("addons", "suppressed"):
            if module in c[key]:
                c[key].remove(module)
    expanded_info.discard(module)
    return config.save()


def reconcile():
    """Run once after start-up: re-assert the state of active collections.

    Add-ons the user suppressed are left alone; failures are printed, never raised.
    """
    data = config.data()
    changed = False
    for key in ("favorites", "manual"):
        if SELF in data[key]:
            data[key].remove(SELF)
            changed = True
    for c in data["collections"]:
        for key in ("addons", "suppressed"):
            if SELF in c[key]:
                c[key].remove(SELF)
                changed = True
    needed = []
    for c in data["collections"]:
        if c["active"]:
            for m in c["addons"]:
                if m not in c["suppressed"] and discovery.get(m) and not is_enabled(m) and m not in needed:
                    needed.append(m)
    if needed:
        _enabled, errors = enable_modules(needed)
        for m, e in errors.items():
            print("Plugins Manager: restoring collection add-on {} failed: {}".format(m, e))
    if changed:
        config.save()
