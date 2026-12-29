# 03 — Building a USB NAS on OpenWrt

[Previous: OpenWrt](02-openwrt.md) · [Next: Uniter](04-uniter.md)

Already running OpenWrt? Start here. You do not need to touch U-Boot
or NAND partitions to experiment with ordinary SMB sharing.

This manual bring-up is based on the prototype's successful Samba4,
NTFS3 and FAT tests. The command sequence below is a simplified
reference for a clean OpenWrt system; it is not an independently
tested installer for every OpenWrt version.

## 1. Check the system and network

Use a trusted LAN. Reserve a DHCP address on your router, preserve
the device's unique MAC and enable authenticated SSH. Do not change
a working network configuration blindly over SSH.

```sh
ubus call system board
df -h /overlay
free
ip -4 addr show
```

Set a strong administrator password. Do not expose SSH, SMB or
administration to untrusted networks or the Internet (IPv4 or IPv6).

## 2. Install storage and Samba components

OpenWrt 25.12 uses apk. On a clean matching release, check the package
feeds and free overlay space first. Older releases use opkg instead.
Only install kernel modules from feeds matching the running kernel.

```sh
apk update
apk add block-mount kmod-usb-storage kmod-fs-ntfs3 kmod-fs-vfat
apk add samba4-server samba4-utils
```

If packages are not available, stop and check release/target compatibility
rather than forcing packages from a different kernel version. On other
hardware make sure the USB host controller driver is present.

Reference: [OpenWrt package manager migration](https://openwrt.org/docs/guide-user/additional-software/opkg-to-apk-cheatsheet).

## 3. Connect one spare disk, read-only first

Use a test disk with no irreplaceable data. Connect it, then inspect:

```sh
block info
cat /proc/partitions
dmesg | tail -35
```

Identify the **actual** device and filesystem. The prototype supported
a 1 TB Toshiba NTFS disk, a 4 TB WD NTFS disk and a FAT16 flash drive.

Choose the correct partition from block info. The example uses /dev/sda1;
do not assume that is your device.

For NTFS:

```sh
mkdir -p /mnt/nas-test
mount -t ntfs3 -o ro,nosuid,nodev,noexec /dev/sda1 /mnt/nas-test
mount | grep '/mnt/nas-test'
df -h /mnt/nas-test
ls /mnt/nas-test
```

For FAT, use the same command with `-t vfat` instead. Confirm the
disk really mounted and is read-only before creating a share.

If NTFS reports a dirty volume, do not use force. Use a suitable
computer to check the filesystem after ensuring important data is backed up.

## 4. Create an authenticated Samba user

A dedicated non-root user is required. On the prototype it was nasuser.
Check first whether the account exists:

```sh
id nasuser
```

If absent, create a local unprivileged user with your OpenWrt build's
account-management tools. One option on a build offering shadow-useradd
is:

```sh
apk add shadow-useradd
useradd -M -s /bin/false nasuser
```

Set a separate Samba password interactively (not as a command argument):

```sh
smbpasswd -a nasuser
pdbedit -L
```

Do not allow anonymous write access; do not share files as root.
Ensure that the account has the intended read permissions on the test
volume.

## 5. Create one Samba share

These commands are for a clean standard OpenWrt Samba4 UCI configuration,
**not** an existing Uniter daemon-managed Samba setup.

First inspect the configuration:

```sh
uci show samba4
```

If it is already configured, back it up and adapt instead of replacing it.
In the standard configuration, restrict Samba to the trusted LAN
interface and add a single read-only test share:

```sh
uci set samba4.@samba[0].interface='lan'
uci set samba4.nas_test='sambashare'
uci set samba4.nas_test.name='NAS_TEST'
uci set samba4.nas_test.path='/mnt/nas-test'
uci set samba4.nas_test.users='nasuser'
uci set samba4.nas_test.read_only='yes'
uci set samba4.nas_test.guest_ok='no'
uci set samba4.nas_test.browseable='yes'
uci commit samba4
/etc/init.d/samba4 enable
/etc/init.d/samba4 restart
testparm -s
netstat -lntp | grep ':445'
```

Check that testparm shows the correct path, valid user and read-only
access; review bound interfaces and firewall restrictions. Do not
proceed if it is misconfigured or on an untrusted interface.

## 6. Verify access from Windows

In PowerShell, substitute your actual NAS address:

```powershell
$nas = '192.0.2.103' # documentation placeholder
Test-NetConnection $nas -Port 445
net use "\\$nas\NAS_TEST" /user:nasuser *
Get-ChildItem "\\$nas\NAS_TEST"
```

The password prompt is Samba's password, not the root password. Direct
UNC paths work even when Windows Network discovery has not caught up.
The prototype later added WSD discovery; that is optional for SMB access.

Keep SMB2/3; do not enable SMB1 just to make discovery work.

## 7. Write/read validation

Only after a successful read test, choose a spare, healthy disk and
explicitly enable writable mounting and Samba write permission. Use
matching UID/GID and suitable filesystem permissions; do not grant root
or guest access. Never force a dirty NTFS mount.

Create a new test file on the client and compare SHA-256 before and
after copying it through the writable SMB share. For example, with
a dedicated RW share and a small expendable file already on your PC:

```powershell
$source = 'C:\path\to\test-file.bin'
$dest = "\\$nas\NAS_TEST\uniter-test-$([guid]::NewGuid()).bin"
Copy-Item -LiteralPath $source -Destination $dest
(Get-FileHash -LiteralPath $source).Hash -eq (Get-FileHash -LiteralPath $dest).Hash
```

Expect True. Remove only the uniquely named test copy after verification.
Close all SMB clients, withdraw the share, flush writes and unmount
normally before removing the test disk. Do not use lazy/forced unmount.

For permanent mounts use filesystem UUIDs, not /dev/sda1 or drive labels.
For automatic per-drive sharing and button-driven removal, proceed
to [Uniter](04-uniter.md). Do not combine independent automounters
with the Uniter storage manager.

## Prototype results

Samba 4.22.7, SMB 3.1.1, 100 Mbit/s NAS Ethernet link and a Windows
Wi-Fi client: 1 GiB write 6.50 MiB/s, read 9.02 MiB/s, identical
SHA-256. A separate direct-disk read reached about 17.6 MiB/s.
Measurements are not hardware guarantees.
