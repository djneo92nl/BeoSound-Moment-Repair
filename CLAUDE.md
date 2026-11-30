# MomentRestore

## What this project is

Repairing my own two Bang & Olufsen BeoSound Moment tablets (the "Jukebox" interface; a Tegra 3, Nexus 7 2012 class device running Android 4.1). B&O no longer supports the product, and the tablet was built by an outside company.

The fault: after battery or power loss, the tablet's small factory-data partition (/bno, which holds the unit's own serial, type and item numbers) gets corrupted. The B&O app then crash-loops at boot ("logo, then flickering"). This is a known failure on these units; several owners on the BeoWorld forum have the same problem.

The goal is to get my own hardware working again and to keep it working: back up the eMMC, restore the correct IDs (taken from the labels on my own units and confirmed against B&O's service manual), and replace the battery. If it helps other owners, I'll share a version without B&O's code or anyone's identifiers.

## How we work

- The tablets are my property. Everything is done over USB/adb and NVIDIA's own nvflash recovery mode on these devices only, following B&O's service manual v1.4 where it applies (`~/Downloads/750859037-BeoSound-Moment-UK-3538234-SM-ver-1-4.pdf`).
- Low-level steps (tegra30_debrick / nvflash, root through a patched boot image) are for backing up and repairing my own units. The secure boot key is not burned on these devices.
  - Back up first and read only.
  - Never use the Nexus 7 `flash.cfg` to write.
  - Write only single partitions that have been backed up.
- The patched Jukebox app (`nexus7/`) is built from the APK pulled from my own tablet. Do not publish B&O's code; a public version only shares the patch scripts.
- Keep per-device IDs (serials, IPs, MACs) out of git: `device/` is ignored (`device/moment-ids*.env`).
- `PROGRESS.md` is the running log: device state, findings, plan and open questions. Read it first.

## Related repos

- `~/Code/ReMomentOnMoment`: my replacement tablet app.
- `~/Code/MomentDoom`: a Doom demo using the touch wheel.
