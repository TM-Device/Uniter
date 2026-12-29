# Uniter — give your old iConnect a new life

**Got an old Iomega iConnect collecting dust? Let's turn it into a USB NAS.**

A 2010-era device, four USB ports, 256 MiB RAM and 512 MiB NAND.
Now running OpenWrt 25.12.6 and sharing modern 4 TB NTFS drives over
SMB3. No external system disk needed.

That's Uniter: a small, independent, open-source project by TM Device.
We've built and tested one working prototype. **Help us make it
reproducible, and bring more of these little boxes back to life.**

![Uniter dashboard showing a connected 4 TB hard drive, a 1 TB hard drive and a USB flash drive](docs/images/uniter-dashboard.webp)

*The working prototype serving 5 TB. Local IP address hidden.*

## What it can do

- Plug in multiple USB drives and share them automatically over SMB2/3.
- Remember each volume's name and read-only/read/write preference by
  filesystem UUID, regardless of USB port.
- Use the physical Connect button to select and safely eject a disk
  without interrupting the other drives.
- See the enclosure, USB connections and LEDs in a browser-based digital
  twin; use the same controls from the dashboard.
- Get actionable health advice, connection history and internal NAND
  monitoring through the lightweight UI. LuCI stays available for
  advanced OpenWrt administration.

## Choose where to start

You don't need to install Uniter to help. Start at the guide that suits
your hardware and interests.

| Guide | What you can do |
| --- | --- |
| [01 — Getting inside the iConnect](docs/01-getting-inside.md) | Identify your unit, inspect stock firmware, establish serial access and plan backups. |
| [02 — From 2010 firmware to modern OpenWrt](docs/02-openwrt.md) | Review our Kirkwood second-stage bootloader, RAM boot commands and demonstrated NAND layout. The permanent-write procedure still needs review. |
| [03 — Building a USB NAS on OpenWrt](docs/03-smb-nas.md) | Already running OpenWrt? Bring up a basic authenticated Samba server and test USB storage without touching the bootloader. |
| [04 — Turning it into Uniter](docs/04-uniter.md) | Explore the source, run local tests and help integrate the storage daemon, physical controls and web dashboard. |
| [Using Uniter](docs/user-guide.md) | Learn how to share, configure and safely remove disks on an installed system. |
| [Backup and recovery](docs/recovery.md) | Understand recovery options and their limits before changing anything. |

## Help wanted

Pick a task, open a discussion on the issue and contribute what you find.
A hardware report or review is just as welcome as a pull request.

- [#1 Reproduce the Kirkwood second-stage U-Boot build](https://github.com/TM-Device/Uniter/issues/1)
- [#2 Investigate installation without opening the case](https://github.com/TM-Device/Uniter/issues/2)
- [#3 Find/test a second original iConnect](https://github.com/TM-Device/Uniter/issues/3)
- [#4 Build a standalone Uniter installer for OpenWrt](https://github.com/TM-Device/Uniter/issues/4)
- [#5 Explore other USB-capable OpenWrt devices](https://github.com/TM-Device/Uniter/issues/5)

**No iConnect required:** help with source review, tests, packaging,
authorization or frontend development. See [Contributing](CONTRIBUTING.md).

## Real results from the prototype

| Test | Result |
| --- | --- |
| 1 TB Toshiba and 4 TB WD My Passport | NTFS read/write, after filesystem checks |
| 256 MB FAT16 USB stick | Read/write and safe eject |
| 4 TB disk, 1 GiB SMB test | 6.50 MiB/s write, 9.02 MiB/s read; matching SHA-256 |
| 128 MiB SMB read, four browser tabs | 9.90 / 10.04 / 9.99 MiB/s |
| Safe eject during SMB write | Waited for writable handle to close; matching SHA-256 after reconnect; other disk remained available |
| Network path | 100 Mbit/s Ethernet to NAS; Windows client over Wi-Fi |

Most measurements were made on 1.1.0-r1, before the 1.1.1-r1 health
update. Results are illustrative, not performance or compatibility guarantees.

## Developer Preview 1.1.1-r1

This repository publishes application source and synthetic tests.
It is **not yet a fresh-install release**. The first prototype uses
a custom second-stage U-Boot and a persistent internal NAND installation.
The [second-stage U-Boot build guide and source changes](bootloader/README.md)
are now published; a fresh source build succeeded. Independent reproduction,
RAM validation of the sanitized build, safe case-closed migration and
installation on another iConnect remain open work. See the [installation status](docs/installation-status.md).

Get started on a development computer with Git, Python 3 and Node.js:

```sh
git clone https://github.com/TM-Device/Uniter.git
cd Uniter
sh tests/run.sh
```

The tests use synthetic data, not a physical NAS. Application code is
in `Uniter_1.1.1/payload/`, and tests in `tests/`.

The source review snapshot uses documentation-only network placeholders
(192.0.2.0/24). Do not deploy it unmodified. The prototype's password-free
dashboard gives trusted LAN clients permission to change disk settings
and eject drives; SMB and LuCI require their own credentials. A reviewed,
configurable LAN policy is needed for general deployment.

Keep independent backups, test with expendable disks, never force-mount
dirty NTFS or expose management services to untrusted networks. NAND
health indicators are heuristics, not a remaining-lifetime estimate.

DLNA and transcoding are outside this preview.

Uniter application code and documentation are available under the [MIT License](LICENSE).
The [U-Boot modifications and configuration](bootloader/README.md) are
GPL-licensed, not MIT.
OpenWrt, Samba and U-Boot are separate upstream projects under their
respective licenses. This repository contains no upstream firmware binaries.

Independent community project; not affiliated with Iomega or OpenWrt.
