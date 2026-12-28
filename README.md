# Uniter — Developer Preview 1.1.1-r1

**Give an old Iomega iConnect a new life as a simple USB NAS.**

Uniter is an experimental NAS application running on OpenWrt on an Iomega
iConnect Wireless Data Station (Kirkwood 88F6281, 256 MB RAM, 512 MB NAND).
It is not a router replacement, a new OpenWrt firmware distribution, or a
one-click factory-firmware migration.

## What works on the prototype

- Four USB ports shown in a browser-based digital twin, with physical LEDs and
  the Connect button reflected in the interface.
- Automatic SMB2/3 sharing, stable volume names and preferences keyed by
  filesystem UUID, independent of the USB port.
- New volumes default to read-only; opt in to read/write per volume.
- Safe, per-port eject via the physical button or browser; other disks stay
  available. Wait for the safe-to-remove indication before unplugging.
- Health and activity view with actionable messages and internal NAND monitoring.
- Low-overhead status polling, paused in hidden browser tabs.
- LuCI remains available for advanced administration.

## Measured on one physical unit

| Test | Result |
| --- | --- |
| 1 TB Toshiba NTFS and 4 TB WD My Passport NTFS | Both mounted and shared read/write after filesystem checks |
| FAT16 256 MB USB stick | Read/write and safe eject tested |
| 4 TB disk, 1 GiB SMB write/read | 6.50 / 9.02 MiB/s, matching SHA-256 |
| 128 MiB SMB read, four browser tabs | 9.90 / 10.04 / 9.99 MiB/s |
| Safe eject during SMB write | Waited for writable handle to close; 128 MiB file SHA-256 matched after reconnect; other disk remained available |
| Network path in those tests | 100 Mbit/s Ethernet link to NAS, Windows client on Wi-Fi |

Measurements are illustrative, not performance or hardware compatibility
guarantees. Most measurements were made on 1.1.0-r1, the predecessor of the
health update 1.1.1-r1.

## Read before testing

**This is a source review snapshot, not an installable release.** It contains the
application code from the working prototype, including earlier components that
were not included in the incremental health upgrade. Personal disk identifiers
and LAN addresses have been removed; the code uses documentation-only
192.0.2.0/24 placeholders instead. Network policy has *not* been generalized.
There is intentionally no install script, firmware image or raw NAND dump.
Do not copy this tree onto a live NAS.

The existing prototype's installation required a serial console and a custom
second-stage U-Boot. A fresh installation on another unit, a case-closed
migration and reproducible bootloader build are not yet independently verified.
See [installation status](docs/installation-status.md).

The web dashboard on the prototype is intentionally password-free on its
trusted LAN: users on that LAN can change disk preferences and eject disks.
SMB requires credentials; LuCI requires independent administrator authentication.
Never expose these management endpoints to the Internet or untrusted clients.
The public release needs a configurable, reviewed LAN access policy.

This is not a backup solution. Keep independent backups. Do not test with the
only copy of important files. No forced NTFS mounts; repair dirty filesystems
on a suitable computer. NAND indicators are heuristics, not an SSD lifetime or
SMART estimate.

DLNA is out of scope for this preview.

## Source and feedback

- `Uniter_1.1.1/payload/`: Python daemon and status/health code, web frontend,
  CGI bridge and logo.
- `tests/`: local synthetic tests; run `sh tests/run.sh` from the repository root.
  They do not operate on a real NAS.
- Please open an issue for hardware availability, installation findings, bugs,
  or feature requests. See [Contributing](CONTRIBUTING.md).
- Uniter code and documentation are available under the [MIT License](LICENSE).
  OpenWrt, Samba and U-Boot remain separate upstream projects under their
  respective licenses. This snapshot contains no upstream firmware binaries.

Independent community project; not affiliated with Iomega or OpenWrt.
