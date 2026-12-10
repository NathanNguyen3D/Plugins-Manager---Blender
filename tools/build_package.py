#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build and validate the installable Blender Extension ZIP."""

from __future__ import annotations

import argparse
import ast
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_FILES = (
    "blender_manifest.toml",
    "LICENSE",
    "__init__.py",
    "config.py",
    "discovery.py",
    "installer.py",
    "manager.py",
    "operators.py",
    "props.py",
    "ui.py",
)


def validate_source(root: Path = ROOT) -> dict:
    """Validate the manifest and Python source before packaging."""
    manifest_path = root / "blender_manifest.toml"
    with manifest_path.open("rb") as stream:
        manifest = tomllib.load(stream)

    required_manifest = ("schema_version", "id", "version", "name",
                         "type", "blender_version_min", "license")
    missing = [key for key in required_manifest if key not in manifest]
    if missing:
        raise ValueError("Manifest is missing required fields: " + ", ".join(missing))
    if manifest["type"] != "add-on":
        raise ValueError("This package builder only supports Blender add-on extensions.")
    if "SPDX:GPL-3.0-or-later" not in manifest["license"]:
        raise ValueError("Manifest must declare GPL-3.0-or-later.")

    for relative in PACKAGE_FILES:
        path = root / relative
        if not path.is_file():
            raise FileNotFoundError("Required package file is missing: " + relative)
        if path.suffix == ".py":
            source = path.read_text(encoding="utf-8")
            if not any("SPDX-License-Identifier: GPL-3.0-or-later" in line for line in source.splitlines()[:5]):
                raise ValueError(relative + " is missing its GPL-3.0-or-later SPDX header.")
            ast.parse(source, filename=str(path))

    license_text = (root / "LICENSE").read_text(encoding="utf-8", errors="replace")
    if "GNU GENERAL PUBLIC LICENSE" not in license_text:
        raise ValueError("LICENSE does not appear to contain the GNU GPL text.")
    return manifest


def validate_archive(archive_path: Path) -> list[str]:
    """Check ZIP integrity and required extension package contents."""
    with zipfile.ZipFile(archive_path, "r") as archive:
        corrupt = archive.testzip()
        if corrupt:
            raise ValueError("Corrupt ZIP member: " + corrupt)
        names = set(archive.namelist())
        missing = sorted(set(PACKAGE_FILES) - names)
        if missing:
            raise ValueError("Package is missing files: " + ", ".join(missing))
        if any(name.startswith("/") or ".." in Path(name).parts for name in names):
            raise ValueError("Package contains an unsafe archive path.")
        manifest = tomllib.loads(archive.read("blender_manifest.toml").decode("utf-8"))
        if manifest.get("type") != "add-on":
            raise ValueError("Packaged manifest does not declare an add-on.")
        return sorted(names)


def build_package(output_path: Path, root: Path = ROOT) -> Path:
    validate_source(root)
    output_path = output_path.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for relative in PACKAGE_FILES:
            archive.write(root / relative, arcname=relative)
    validate_archive(output_path)
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "dist" / "plugins_manager.zip",
        help="Output ZIP path (default: dist/plugins_manager.zip)",
    )
    args = parser.parse_args()
    manifest = validate_source()
    output = build_package(args.output)
    print("Validated {} v{}".format(manifest["name"], manifest["version"]))
    print("Package created: {}".format(output))


if __name__ == "__main__":
    main()
