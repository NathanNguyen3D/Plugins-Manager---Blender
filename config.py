# SPDX-License-Identifier: GPL-3.0-or-later
"""Persistent configuration for Plugins Manager.

Stored as JSON in Blender's user CONFIG directory so it survives restarts and is
shared between a legacy install and an Extension install of this add-on.
Writes are atomic (temp file + replace) so a crash can never leave a half-written
file; an unreadable file is renamed to *.corrupt and replaced by defaults.
"""

import json
import os
import uuid

import bpy

FILENAME = "plugins_manager.json"
_data = None


def path():
    return os.path.join(bpy.utils.user_resource('CONFIG', create=True), FILENAME)


def _new():
    return {"version": 2, "favorites": [], "manual": [], "collections": []}


def _str_list(value):
    out = []
    if isinstance(value, list):
        for item in value:
            if isinstance(item, str) and item and item not in out:
                out.append(item)
    return out


def _sanitize(raw):
    data = _new()
    if not isinstance(raw, dict):
        return data
    data["favorites"] = _str_list(raw.get("favorites"))
    data["manual"] = _str_list(raw.get("manual"))
    if not isinstance(raw.get("version"), int) or raw["version"] < 2:
        # v1 also stored add-ons that were merely already on when a collection was enabled;
        # those cannot be told apart from explicit choices, and they made the collection
        # master switch ineffective, so start the manual set afresh.
        data["manual"] = []
    seen = set()
    collections = raw.get("collections")
    for c in collections if isinstance(collections, list) else []:
        if not isinstance(c, dict):
            continue
        name = c.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        cid = c.get("id")
        if not isinstance(cid, str) or not cid or cid in seen:
            cid = uuid.uuid4().hex[:12]
        seen.add(cid)
        data["collections"].append({
            "id": cid,
            "name": name.strip(),
            "addons": _str_list(c.get("addons")),
            "active": bool(c.get("active", False)),
            "expanded": bool(c.get("expanded", True)),
            # add-ons the user explicitly switched off while this collection was active
            "suppressed": _str_list(c.get("suppressed")),
        })
    return data


def load(force=False):
    global _data
    if _data is not None and not force:
        return _data
    p = path()
    raw = None
    if os.path.isfile(p):
        try:
            with open(p, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except Exception as ex:
            print("Plugins Manager: unreadable config ({}), starting fresh".format(ex))
            try:
                os.replace(p, p + ".corrupt")
            except OSError:
                pass
    _data = _sanitize(raw)
    return _data


def data():
    return load()


def save():
    """Write the config atomically. Returns True on success."""
    p = path()
    tmp = p + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data(), fh, indent=2, ensure_ascii=False)
        os.replace(tmp, p)
        return True
    except Exception as ex:
        print("Plugins Manager: could not save config: {}".format(ex))
        return False


def get_collection(cid):
    for c in data()["collections"]:
        if c["id"] == cid:
            return c
    return None


def new_id():
    return uuid.uuid4().hex[:12]
