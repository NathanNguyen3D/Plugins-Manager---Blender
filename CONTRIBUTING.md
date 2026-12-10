# Contributing

Thank you for your interest in Plugins Manager.

Plugins Manager is a free community project. Feedback and issue reports are welcome, but the maintainer does not promise to respond, review every submission, merge contributions, or provide fixes.

## Reporting Bugs

When reporting a bug, please include:

- Plugins Manager version.
- Blender version and operating system.
- Steps to reproduce the issue.
- Expected behavior and actual behavior.
- Relevant error messages from Blender's System Console.
- Screenshots or screen recordings when useful.

Please avoid posting private files, personal information, or unrelated third-party source code.

## Feature Requests

Describe the problem the feature would solve and how you expect it to work.

Feature requests are suggestions, not commitments to implement.

## Pull Requests

If you submit a pull request:

- Explain the problem and proposed change.
- Keep changes focused.
- Avoid unrelated formatting or refactoring.
- Describe how you tested the change.
- Ensure you have the right to submit the contribution under GPL-3.0-or-later.

A pull request may be declined or left unreviewed. Submission does not create a maintenance or support obligation.

## Running Automated Checks

The project uses Python's standard-library `unittest`; no third-party test dependencies are required for the unit tests. Use Python 3.11 or newer:

```bash
python -m unittest discover -s tests -v
python tools/build_package.py --output dist/plugins_manager.zip
```

These unit tests use lightweight Blender API stubs and do not launch Blender. The integration smoke test requires a real Blender 4.2+ executable:

```bash
blender --background --factory-startup --python tests/blender_integration.py
```

The integration test registers the add-on, checks its Blender properties/classes and Refresh operator, then unregisters it. It does not test interactive GUI behavior, file dialogs, or every add-on management operation. CI runs this test against Blender 4.2 and 5.2 on Linux. Please include the Blender version and operating system when reporting results from manual tests.
