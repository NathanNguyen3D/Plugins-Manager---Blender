<div align="center">

<img src="assets/banner.webp" alt="Plugins Manager — Organize, Manage, Create" width="100%">

# Plugins Manager

**Organize · Manage · Create**

[![Automated Checks](https://github.com/NathanNguyen3D/Plugins-Manager---Blender/actions/workflows/checks.yml/badge.svg)](https://github.com/NathanNguyen3D/Plugins-Manager---Blender/actions/workflows/checks.yml)

A Blender add-on manager inside the 3D Viewport Sidebar (N-panel). Search, favorite, organize, enable, disable, install, and uninstall add-ons without repeatedly opening Preferences.

[Features](#features) · [Screenshots](#screenshots) · [Installation](#installation) · [Usage](#usage) · [Compatibility](#compatibility) · [Limitations](#known-limitations)

</div>

---

## Screenshots

| Favorites and Collections | Enabled and Disabled Add-ons |
|---|---|
| ![Favorites and Collections](assets/interface-favorites-collections.webp) | ![Enabled and Disabled Add-ons](assets/interface-addon-lists.webp) |

## Features

- **N-panel interface** — manage add-ons directly in `3D Viewport > Sidebar (N) > Plugins Manager`.
- **Live search** — search by add-on name, module identifier, description, author, or category.
- **Favorites** — pin frequently used add-ons to a dedicated section.
- **Addon Collections** — create named groups, add one add-on to multiple collections, and use each collection's master switch.
- **Collection Ownership Management** — add-ons already enabled when a collection is activated become managed by that collection. Manually enabled add-ons outside active collection ownership remain enabled, while shared add-ons stay enabled as long as at least one active collection requires them.
- **Enabled / Disabled lists** — view add-ons grouped by their current state, with alphabetical sorting.
- **Install from disk** — install extension ZIPs, legacy add-on ZIPs, or individual `.py` files.
- **Uninstall** — remove eligible add-ons from disk after a confirmation step.
- **Persistent settings** — Favorites and collection data are saved in Blender's user configuration folder.

## Installation

### Blender 4.2 and newer

1. Download the latest version from the
   [GitHub Releases page](https://github.com/NathanNguyen3D/Plugins-Manager---Blender/releases/latest).
2. In Blender, open **Edit → Preferences → Get Extensions**.
3. Open the menu in the top-right corner and choose **Install from Disk…**.
4. Select the downloaded ZIP and install it.
5. Enable **Plugins Manager** if Blender does not enable it automatically.
6. In the 3D Viewport, press **N** and open the **Plugins Manager** tab.

> The package is an Extension ZIP. Do not extract it before installing.

## Usage

### Search and Favorites

- Type in the search field to filter the add-on list as you type.
- Click the star beside an add-on to add or remove it from Favorites.
- Favorites are displayed in their own section.

### Enable and disable

- Use the checkbox/name control to enable or disable an add-on.
- A disabled add-on is shown dimmed.
- Expand the arrow beside an add-on to inspect its available metadata and actions.

### Addon Collections

- Select the collection icon on an add-on row to add it to one or more collections, or create a new collection.
- Use **Create Collection** to make an empty collection.
- The collection header's checkbox is its master switch.
- A partially enabled collection is marked with a dash. Toggle it again to request that all its installed members be enabled.
- Removing an add-on from a collection does not uninstall it. Deleting a collection also leaves its add-ons installed.

### Install and uninstall

- **Install Addon** accepts `.zip` extension packages, legacy add-on ZIPs, and `.py` files.
- The installer provides overwrite and enable-after-install options.
- **Uninstall** is available in an add-on's expanded details when Blender identifies it as removable. Uninstalling deletes files; disabling does not.

## Compatibility

- **Declared minimum:** Blender 4.2.0.
- **Automated background integration checks:** Blender 4.2 LTS and 5.2.
- **Developer manual test:** Blender 5.2.0 LTS on Windows.
- CI runs on Linux in background mode. It verifies registration, a Refresh operator call, and clean unregistration; it does not verify the interactive N-panel, file dialogs, or platform-specific behavior.
- Blender 2.8–4.1 are not supported.

## Automated checks

GitHub Actions runs the automated checks on pushes to `main`, pull requests, and manual workflow dispatches.

To run the Python unit tests and package validation locally, use Python 3.11 or newer:

```bash
python -m unittest discover -s tests -v
python tools/build_package.py --output dist/plugins_manager.zip
```

The unit tests cover configuration sanitization, add-on dependency discovery, package inspection, collection ownership logic, source validation, and extension ZIP integrity. They use lightweight Blender API stubs. The separate Blender integration job downloads real Blender 4.2 and 5.2 builds and runs a background smoke test against the add-on source, including registration, the Refresh operator, and unregistration. This does not replace manual GUI testing. The workflow also uploads the validated installable ZIP as a downloadable build artifact.

## Development & AI Assistance

Plugins Manager was developed with significant assistance from **Claude AI (Anthropic)**, which helped generate, modify, and debug much of the source code.

The project requirements, feature direction, design decisions, testing decisions, and release management were guided by the project maintainer.

AI assistance is openly acknowledged as part of the development process. This acknowledgment does not make a legal claim about copyright ownership.

## Known limitations

- Add-on dependencies are detected heuristically from top-level imports in an add-on's `__init__.py`. Imports in submodules and dynamic imports may not be detected.
- Built-in add-ons shipped with Blender and add-ons in the read-only System extension repository cannot be uninstalled through this tool.
- Extension ZIPs are installed into the local writable repository. Installing directly from remote extension repositories remains part of Blender's own **Get Extensions** workflow.
- Blender's own preference-saving behavior affects whether enabled states persist across restarts. Active collection states are re-applied by Plugins Manager during startup.
- The integration test runs Blender in background mode. A true quit-and-relaunch test, manual interaction with file-browser/dialog windows, GUI behavior, and macOS/Linux desktop behavior have not been verified by the developer.

## Data and privacy

Favorites and collection configuration are stored locally in `plugins_manager.json` in Blender's user configuration folder. The add-on does not require an online account or a network connection for its core management features.

## Free distribution and support policy

Plugins Manager is distributed free of charge. There are no paid features or subscription requirements.

The software is provided **AS IS**, without warranties or guarantees. The developer does not promise ongoing maintenance, compatibility with future Blender versions, technical support, or bug fixes. Users are responsible for evaluating the software before relying on it in their projects.

You may submit feedback or report an issue through GitHub, but a response or fix is not guaranteed.

## License

The Extension manifest declares **GNU General Public License v3.0 or later (GPL-3.0-or-later)**. See the [GNU GPL v3 text](https://www.gnu.org/licenses/gpl-3.0.html).

---

<div align="center">

**Plugins Manager** · Free Blender community tool

</div>
