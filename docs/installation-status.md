# Installation status and next milestones

## A working prototype, an open development path

| Stage | Status | Guide |
| --- | --- | --- |
| Stock hardware inspection and serial console | Demonstrated on one unit | [01](01-getting-inside.md) |
| Custom second-stage U-Boot, RAM boot and NAND detection | Demonstrated; build still needs reproduction | [02](02-openwrt.md) |
| Persistent OpenWrt on internal NAND | Demonstrated; exact write procedure still needs review | [02](02-openwrt.md) |
| OpenWrt USB storage and authenticated SMB | Demonstrated; manual reference guide available | [03](03-smb-nas.md) |
| Uniter application, physical controls and dashboard | Working prototype; source and tests published, fresh installer missing | [04](04-uniter.md) |
| Installation without opening the case | Open research | [Issue #2](https://github.com/TM-Device/Uniter/issues/2) |
| Installation on a second physical unit | Not tested | [Issue #3](https://github.com/TM-Device/Uniter/issues/3) |

You can contribute immediately at any completed or incomplete stage.
No need to flash your device just to report hardware or work on tests.
See the [README](../README.md) for all help-wanted tasks.

The exact final bootloader patches, reproducible build, permanent-write
commands, device-specific ECC checks and full recovery procedure are
not yet ready. Do not invent missing flashing steps. Preserve your own
backups and recovery path before any modification.

See [Backup and recovery](recovery.md) and [contribution guidelines](../CONTRIBUTING.md).
