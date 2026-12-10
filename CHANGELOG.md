# Changelog

All notable changes to Plugins Manager are documented here.

## [1.0.1]

### Fixed
- Fixed the Collection Master Switch behavior.
- Add-ons already enabled when a collection is activated are now correctly managed by that collection.
- Disabling a collection now turns off its owned add-ons unless another active collection still requires them.
- Add-ons manually enabled outside active collection ownership are not automatically disabled by an unrelated collection switch.

### Configuration Migration
- Cleared outdated manual-enable records during settings migration.
- Preserved existing collections and Favorites.
- Preserved the active state of existing collections.

### Testing
- Passed 13 checks using dummy add-ons in Blender.
- Tests covered collection activation and deactivation, repeated switching, manually enabled add-ons, and shared collection membership.
- Real user collections were not toggled during the test run.

### Compatibility
- Minimum Blender version: 4.2.0.
- Developer-tested environment: Blender 5.2.0 LTS on Windows.
