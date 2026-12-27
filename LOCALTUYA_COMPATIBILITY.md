# LocalTuya compatibility profiles

These profiles preserve an existing LocalTuya entity layout when migrating to
Tuya Local. They intentionally keep separate switches, numbers and selects rather
than combining them into different domains. They are an opt-in compatibility
pack based on Tuya Local 2026.12.0, not a replacement for the stock device catalog.

The thirteen profiles cover the 26-device, 97-entity installation used for
validation. Individual device credentials, addresses, entity IDs and the exact
migration manifest are private and are not part of this repository.

## Preserved behavior

- Numeric timers remain number entities, including string-valued countdown DPs.
- Existing select labels, power-memory and indicator options remain available.
- Siren thresholds, alarm switches, and tank level controls remain separate.
  Tank settings may be omitted from status reports: six writable DPs are optional
  and explicitly unavailable until reported, without blocking profile matching.
- The diffuser retains separate power, mist, countdown, fault and light entities.
- Air-quality gas readings use the verified ppm scale and matching sensor class.
- Fan speed order and all 51 configured light effects remain available.
- Profiles that declare `legacy_mode` opt into white-channel and scene-exit
  behavior in the light platform. Other profiles retain their existing behavior.

## Safe provider handoff

Profile support does not itself transfer a Home Assistant entity registry.
Use the private migration manifest to map every old entity to its new profile
entity before enabling a replacement provider. Preserve the exact entity ID,
custom name, icon, area, labels, disabled and hidden settings. Keep the original
LocalTuya configuration available for rollback, but never operate both providers
against the same physical device simultaneously.

Before releasing old registry entities, unload dependent Switch as X helpers so
source-removal callbacks cannot delete those helpers. Restore them with their
original entity IDs and original source references after the provider handoff.
Use supported Home Assistant APIs throughout; do not edit storage files.

Existing automations, dashboards and Remote Home Assistant inclusion lists must
continue to reference the same entity IDs. Audit device-ID based automations
separately, because the new integration may create a new registry device.
Check availability, readback, helper operation and remote sharing per device,
and roll back that device if any required check fails. Avoid broad remote
integration reloads during the handoff.

Keep this fork's compatibility profiles and light changes together when
installing or upgrading. Installing a stock upstream release alone removes the
compatibility layer; the private manifest is not a standalone integration.

## Validation

The offline behavior harness instantiates the real Tuya Local entity classes
with recorded schemas and synthetic device state. It verifies 97 entity mappings,
197 commands, 158 readbacks and 51 light effects without operating hardware.
The unit tests cover scene/white brightness routing and zero-saturation white.
Offline checks cannot establish physical response or network availability.

The duplicate checker deliberately finds overlaps with stock profiles: DP match
quality measures wire compatibility, not preservation of entity domains and
separation. For example, a stock socket timer can be a time entity while its
compatibility counterpart is a number; two fan switch variants differ in numeric
versus select timers. Combining these profiles would break existing entity IDs
or service interfaces. The private manifest selects the exact intended profile.

## Restoring an offline device

Choose Restore an existing device configuration in the setup flow and select
its known compatibility profile. Supply the existing device ID, host, local key
and protocol. The restore flow validates these inputs without a connection test.
Runtime setup registers the profile's entities even if the first connection is
unavailable, then its normal device monitor continues to retry. Restore is not
evidence that the device has connected. Existing setup modes retain their live
connection checks. The private migration manifest still defines the exact entity
IDs to retain after registration.

For a migrated display name which already contains the complete device name,
the entity registry option `tuya_local.legacy_full_name: true` keeps the full
name without an extra device prefix. Other entities retain the normal prefix.
The compatibility siren supports duration through its existing alarm-period DP
while retaining the separate alarm-period number entity. Scene and workbench
timer DPs which are omitted from idle status reports are optional for matching.

New restore labels and descriptions currently use English fallback text in all
locale files; pre-existing field labels retain their available translations.
