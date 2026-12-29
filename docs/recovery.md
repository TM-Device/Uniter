# Backup and recovery

## Before changing a bootloader

Save your own original firmware and configuration on another computer.
Record the actual partition offsets/sizes, NAND geometry, bad blocks,
boot environment and the dump tool and options used. Preserve normal
ECC-corrected data and raw page/OOB copies where appropriate. These
are different representations; do not interchange them.

Verify lengths and SHA-256 after transfer. Do not publish private dumps.
Do not write another device's firmware backup, environment, MAC or
private keys to your unit.

A complete original-firmware restoration and recovery from a destroyed
first-stage bootloader were not demonstrated on our prototype. Do not
assume a backup makes arbitrary NAND writes safe.

## Start with the least destructive checks

If OpenWrt is still running:

```sh
uptime
/etc/init.d/samba4 status
/etc/init.d/uhttpd status
block info
mount
ubinfo -a
df -h /overlay
logread | tail -50
```

On an installed Uniter prototype, also inspect
`/etc/init.d/iconnect-nas status`. A web/SMB failure is not a reason
to reflash NAND. Check network connectivity, service configuration and
disk mounts first. Keep external data drives independent of system
recovery; eject them safely before any firmware maintenance.

If a confirmed dirty NTFS filesystem will not mount RW, back up
important files and check it on a suitable computer. Do not force
mounting or bypass a pending eject.

## If normal boot fails

Disconnect the unpowered serial adapter if its TX signal holds the
board in an invalid state. Check power and the serial startup banner.

If the reviewed working second-stage bootloader is accessible, use the
matching [RAM initramfs boot](02-openwrt.md#4-boot-the-matching-openwrt-initramfs)
for diagnosis. Read the actual NAND map before considering a repair.
No generic raw NAND restoration or flash-write recipe is provided here.

## Internal NAND health

The prototype had three existing bad blocks and a reserve of 77
bad-block-handling PEBs. Those are observations, not expected values
for all units. Corrected ECC events by themselves do not establish
flash failure. Monitor trends within each boot and across valid samples.

If confirmed uncorrectable internal flash errors or read-only filesystem
failures occur, back up the configuration promptly, and avoid unnecessary
firmware updates or restarts while investigating.

Uniter's health indicators do not measure SMART data or remaining NAND
lifetime. Keep independent backups of USB data as well as configuration.
