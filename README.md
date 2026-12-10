# Plugins Manager 1.0.0 (Blender add-on)

Preferences > Add-ons, brought into the 3D Viewport sidebar (N-panel), plus Favorites and Addon Collections.

## Package contents

| File | Use |
|---|---|
| `plugins_manager-1.0.0.zip` | **Recommended.** Blender Extension package (Blender 4.2+). |
| `plugins_manager-1.0.0-legacy.zip` | Same code as a classic add-on zip (folder inside). |
| `source_plugins_manager/` | Project folder: `config.py`, `discovery.py`, `manager.py`, `installer.py`, `props.py`, `operators.py`, `ui.py`, `__init__.py`, `blender_manifest.toml`. |

## Install

1. Blender > Edit > Preferences > Get Extensions > top-right arrow menu > **Install from Disk...** > pick `plugins_manager-1.0.0.zip`.
2. Enable it. (Legacy zip: Preferences > Add-ons > Install from Disk, if your build offers it.)
3. In the 3D Viewport press **N** and open the **Plugins Manager** tab.

## Use

* **Search** (top): matches name, module id, description, author, category; updates while typing; X clears it.
* **Star** toggles Favorite. Favorites are listed first, whether enabled or not.
* **Checkbox + name** enables/disables the add-on for real. Disabling an add-on that other enabled add-ons import asks for confirmation.
* **Arrow** opens details (description, version, author, type, warnings, Docs / Report Bug, Uninstall).
* **Collection icon** on a row: tick the collections the add-on belongs to, or "New Collection...". An add-on can be in many collections. **X** (inside a collection) removes it from that collection only.
* **Collection header**: arrow expands, the checkbox is the master switch (dash = partially enabled; click to restore all), pencil renames, trash deletes (confirmation).
* **Sorting everywhere** (global lists and inside every collection): Favorites, then Enabled, then Disabled, alphabetical within each level. An add-on appears once per list.
* **Install Addon** opens the file browser (`.zip` extension, `.zip` legacy or `.py`); options: Overwrite, Enable after install. **Uninstall** (in the details box) asks for confirmation and deletes files; it is separate from disabling.
* **Refresh** rescans disk. "Hide add-ons already in Collections" keeps the Enabled/Disabled lists shorter.

## How collections decide what stays on

An add-on is on because of: **manual** (you enabled it, or it was already on when a collection claimed it) and/or **collections** (reference count of active collections that list it).
A collection only turns off add-ons that are neither manual nor needed by another active collection.
Example: A = {1,2}, B = {2,3}, both on; turning A off leaves 2 on. If you switch off an add-on that an active collection includes, it is switched off anyway, a warning names the collections, and they show as *partially enabled* (remembered across restarts, not silently re-enabled). Click the collection box to restore it.
Removing an add-on from an active collection never switches it off; it becomes "manual".

Data (favorites, collections, membership, active flags, manual set) is stored atomically in `plugins_manager.json` in Blender's user **config** folder; a damaged file is renamed `*.corrupt` and defaults are used.
After start-up the collections marked active are re-asserted (add-ons you suppressed are left alone).

## Supported Blender versions

* **Tested:** Blender 5.2.0 LTS (Windows, Python 3.13). That is the only version I ran it on.
* **Declared minimum:** 4.2 (needs Extensions API, `tomllib`, `addon_utils.enable(refresh_handled=...)`). Not run on 4.2-5.1.
* Blender 2.8-4.1 is not supported (no Extensions system; code uses newer APIs).

## API limitations and decisions

* Neither legacy `bl_info` nor extension manifests declare add-on dependencies. Dependencies are **detected heuristically**: top-level `import`s in an add-on's `__init__.py` that name another installed add-on. Required add-ons are enabled first; disabling a used add-on asks to confirm; a collection will not switch off an add-on another enabled add-on imports. Imports from sub-modules or dynamic imports are not seen.
* Built-in add-ons (shipped with Blender) and the read-only **System** extension repository can be enabled/disabled but not uninstalled.
* Uninstalling uses `bpy.ops.extensions.package_uninstall` (extensions) and `bpy.ops.preferences.addon_remove` (legacy). Files in use may be deleted only after a restart; the manager reports this.
* Extension zips are installed into the local **User Default** repository. Installing from remote repositories (extensions.blender.org) stays in Blender's own Get Extensions UI; once installed they appear here.
* Blender saves add-on enabled state in user preferences. If auto-save preferences is off, Blender itself may forget enabled states after a restart; collection state is re-applied at start-up by this add-on.
* The manager never enables, disables, or uninstalls itself and refuses to place itself in a collection.
* Enabled/disabled state is read live (always correct). The metadata cache is rebuilt on start-up, Refresh, install and uninstall.

## Testing report (what was really run)

Tests ran inside a live Blender 5.2.0 LTS session, driving the real operators (`bpy.ops.plugins_manager.*`) and manager functions against throwaway dummy add-ons (installed and removed again; none of your own add-ons were toggled). Dialog pop-ups and the file browser were **not clicked by a human**; operators were called with their execute path.

| # | Requested workflow | Result |
|---|---|---|
| 1 | Open from N-panel | Panel registers; screenshots show the "Plugins Manager" section drawing (empty and populated). Note: the sidebar tab was shown by temporarily merging the panel into the Item tab for the screenshot, then restored. |
| 2 | Search | Pass: by module id, name, description, no-match, finds add-ons inside collections, clear button. |
| 3 | Enable / disable | Pass: `register()`/`unregister()` of dummy add-ons really ran (legacy and extension); failing add-on gives an error and stays disabled. |
| 4-5 | Favorites + sorting | Pass: favorite independent of state; order fav > enabled > disabled inside collections; order updates after toggling; no duplicates between lists. |
| 6-8 | Create collection, add several, enable/disable whole collection | Pass (create, rename, duplicate/empty names rejected, add/remove, empty collection, master toggle, delete active collection). |
| 9 | Same add-on in two collections | Pass: A={a,b}, B={b,c}; disabling A keeps b on; pre-enabled manual add-on survives; conflict warning and PARTIAL state; restore from PARTIAL; reconcile does not fight a user suppression. |
| 10-11 | Install / uninstall | Pass: legacy zip x5, extension zip, overwrite, duplicate refused, corrupt/missing file errors, uninstall removes files and cleans favorites / manual / all collections; core add-on, self-uninstall refused. Also installed this package's own extension zip with Blender's installer, which passed `blender --command extension validate`; it is the copy currently enabled in your Blender. |
| 12 | Restart persistence | **Not a true restart.** Verified: JSON on disk equals memory; add-on disabled, module unloaded and re-registered; state identical after reload; corrupt-config recovery. A real quit/relaunch was not performed. |
| 13 | Sorting in collections | Pass (see 4-5). |

Counts: 77 checks, 75 passed outright. Two "failures" were wrong expectations in my test script, not add-on bugs: searching `pm_test_b` also (correctly) matched `pm_test_bad`, and one collection-delete test forgot another active collection also owned the add-on. The second was re-run with a corrected scenario and passed.

**Not tested:** Blender versions other than 5.2.0; macOS/Linux; remote extension repositories; add-ons with wheels; hundreds of add-ons (51 present; view build measured well under 5 ms per redraw); clicking confirmation dialogs and the file browser by hand; a true restart.
