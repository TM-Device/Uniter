# 04 — Turning it into Uniter

[Previous: SMB NAS](03-smb-nas.md) · [User guide](user-guide.md)

Uniter is more than a Samba configuration. It links the physical USB
ports, LEDs and Connect button to automatic storage management and a
browser-based digital twin of the enclosure.

The public 1.1.1-r1 preview is a **source review snapshot**, not an
installation package. You can already develop and test its components
on your workstation, without access to NAND or a physical iConnect.

## 1. Get the code and run the tests

On a Linux development computer (or WSL) with Git, Python 3 and Node.js:

```sh
git clone https://github.com/TM-Device/Uniter.git
cd Uniter
sh tests/run.sh
```

The tests use synthetic device data and temporary files. They cover
mount policy, health heuristics, snapshot identity, Samba write safety,
CGI freshness and access policy, browser polling and syntax. They do
not operate on a live NAS.

## 2. Understand the components

Paths below are relative to the repository:

| Component | Purpose |
| --- | --- |
| Uniter_1.1.1/payload/usr/sbin/iconnect-nasd.py | Device discovery, mounts, UUID preferences, Samba shares, LED and eject state |
| Uniter_1.1.1/payload/usr/libexec/uniter_status.py | Cached status export |
| Uniter_1.1.1/payload/usr/libexec/uniter_health.py | Health interpretation and actionable diagnostics |
| Uniter_1.1.1/payload/usr/libexec/rpcd/uniter | Scoped command validation and dispatch |
| Uniter_1.1.1/payload/www/cgi-bin/uniter-api | Command bridge |
| Uniter_1.1.1/payload/www/cgi-bin/uniter-status | Lightweight read-only status endpoint |
| Uniter_1.1.1/payload/www/uniter/ | HTML, CSS, JavaScript and TM Device logo |

On the prototype the daemon keeps temporary state in
/tmp/iconnect-nas and persistent disk preferences in
/etc/iconnect-nas/disks.json. The health history is saved separately.
The dashboard consumes a cached public JSON snapshot, avoiding Python
startup and hardware probing on every poll. Hidden tabs pause polling.

## 3. Plan the integration, without deploying yet

The working prototype also has an OpenWrt procd service, physical
button integration for BUTTON=copy, a Samba configuration including
the daemon-generated shares.conf, and a web entry point.

The preview does not contain the complete, tested bootstrap service,
button handler, package setup or rollback installer. The HTTP endpoints
and browser source use a deliberately non-routable documentation network,
192.0.2.0/24; these are not usable deployment defaults.

A contributor can build an isolated staging fixture and identify the
missing integration pieces:

1. Inventory package dependencies and service lifecycle.
2. Map the real USB topology to the four enclosure ports and verify LEDs
   under /sys/class/leds. Check whether the board exposes the copy button.
3. Establish secure, configurable LAN authorization for status and
   state-changing actions. Do not replace placeholder addresses globally
   just to make a demonstration work.
4. Create a dedicated SMB user and UUID preference store; do not copy
   private disk IDs, passwords or device configuration from another unit.
5. Define startup/shutdown, share regeneration and rollback contracts.
6. Review the installer against an isolated fresh OpenWrt test system
   using only expendable disks.

Do not directly copy the preview payload over a running NAS.

## 4. Validate the storage manager

Once a reviewed installer exists, the acceptance test should include:

- First connection defaults to RO; explicit per-volume RW.
- Stable identity and share names across USB ports.
- Duplicate labels and duplicate UUIDs handled safely.
- Dirty NTFS fails RW without force and is reported clearly.
- Each physical and browser control selects the same device.
- A long press initiates eject; a short press selects; selection times out.
- Eject waits for an active writable handle, then flushes and unmounts
  the chosen filesystem; other disks stay available.
- Read/write integrity remains intact across removal and reconnect.
- Browser status agrees with the physical LEDs and does not advertise
  stale states as safe removal.
- A cold boot restores operation and preferences.
- Multiple open browser tabs do not overload the NAS.

## 5. Contribute now

You can work on the mock tests, status schema, frontend, packaging,
authorization or hardware compatibility without flashing an iConnect.
Check [open issues](https://github.com/TM-Device/Uniter/issues) and
[contribution guidelines](../CONTRIBUTING.md).

Do not send unsolicited root credentials or public copies of NAND
dumps. DLNA and transcoding are outside this preview's scope.
