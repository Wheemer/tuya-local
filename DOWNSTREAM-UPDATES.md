# Maintaining this installation

The maintained branch is `codex/localtuya-compatibility`. It contains the tested
configuration recovery and the compatibility profiles that retain existing entity
interfaces. The generic recovery proposal is on `codex/level-sensor-settings-recovery`.

Merge upstream changes on a staging branch and open a PR into the protected
maintained branch. Its compatibility check must pass before merging. Do not replace it with upstream
files or reset it to upstream/main. Resolve conflicts while preserving the recovery
hook, native Home Assistant storage and the existing profile contracts. Run the full
suite and downstream workflow before updating the installation. Contract tests use a
synthetic device ID and contain no installation entity IDs or credentials.

Marketplace must use Wheemer/tuya-local and this maintained branch. Until the
upstream changes are merged and verified, use fork builds for updates. Keep the
Home Assistant configuration backup, including the native settings recovery store.

Live verification passed two sensor power resets and a Netbook Home Assistant
restart, with fresh device readback and no manual setting restoration after the
verification restart. Main was not restarted and no sprayer activation was performed.
