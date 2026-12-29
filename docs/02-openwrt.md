# 02 — From the 2010 bootloader to modern OpenWrt

[Previous: Getting inside](01-getting-inside.md) · [Next: SMB NAS](03-smb-nas.md)

**What we demonstrated:** OpenWrt 25.12.6, Linux 6.12.112, booting
persistently from internal NAND on one original iConnect. No USB system
disk was required.

This is a development walkthrough with working RAM-boot landmarks.
The bootloader patch set and build configuration are now published, and a
fresh source build was successful. The sanitized build still needs a
RAM-only hardware test; the NAND-write procedure requires peer review.

## 1. Obtain the matching upstream images

The prototype used the official [OpenWrt 25.12.6 image selector for
iom_iconnect-1.1](https://firmware-selector.openwrt.org/?version=25.12.6&target=kirkwood%2Fgeneric&id=iom_iconnect-1.1).

Target: kirkwood/generic, package architecture arm_xscale.

| Image | SHA-256 verified on prototype |
| --- | --- |
| initramfs-uImage (kernel with RAM filesystem) | `a50bc9ca7980bf1d6b4daa74e0696651bb8b3dcef376c866ae3ff13932a53e5d` |
| factory.bin (UBI image) | `39d0430148d8f14b71ec8d0bacb99f9174dccceb3662800204cd2b7789afbd4f` |

Verify against the official published checksums. On Linux use
`sha256sum FILE`; on Windows use `Get-FileHash FILE -Algorithm SHA256`.

Do not treat the factory image as a stock-web-interface firmware update
for this device. The tested route uses a second-stage bootloader.

## 2. Reproduce the second-stage U-Boot

The old Marvell bootloader was retained as the first stage. We built a
U-Boot 2020.04 second stage using the OpenWrt Kirkwood recipe and its
board-specific patches. The development compiler was ARM GNU EABI GCC
13.3.0.

The [bootloader build guide](../bootloader/README.md) contains the captured
configuration, custom patch, upstream checksums and build wrapper. The key
settings and adjustments are:

- `CONFIG_SECOND_STAGE=y`
- `CONFIG_SYS_TEXT_BASE=0x02000000`
- Initial stack moved to DDR: `CONFIG_SYS_INIT_SP_ADDR 0x01F00000`.
- Configure the NAND MBUS address window before NAND initialization.
  The original Marvell configuration placed NAND at 0xf9000000; the
  second-stage driver expects 0xd8000000 on the tested unit.

The stack change allowed the new U-Boot to reach its prompt. The earlier
NAND window configuration allowed it to identify 512 MiB NAND instead
of 0 MiB.

In the build tree these read-only checks help inspect the configuration:

```sh
grep -E 'SECOND_STAGE|TEXT_BASE|ARCH_CPU_INIT|NAND' .config
grep -n 'CONFIG_SYS_INIT_SP_ADDR' include/configs/iconnect.h
arm-linux-gnueabi-objdump -d --disassemble=_main u-boot
grep -nE 'arch_misc_init|initr_nand|board_init,' common/board_r.c
```

A clean source build without the prototype's hard-coded MAC address was
completed on 29 December 2026. Hardware validation of that build and an
independent repeat of the published build wrapper are still outstanding.
The repository intentionally contains no ready-to-flash binary. Do not
substitute upstream u-boot.kwb for the custom raw executable.

## 3. Test the second stage in RAM

Only proceed after reviewing and building a suitable raw executable.
Use a trusted isolated LAN, a TFTP server, the serial console established
in guide 01, and your own network addresses. For illustration, the
examples below use the documentation-only address range 192.0.2.0/24;
replace it with your actual test-network values.

At the original Marvell prompt, the RAM test follows this pattern:

```text
setenv ipaddr 192.0.2.97
setenv serverip 192.0.2.125
tftpboot 0x02000000 REVIEWED-RAW-UBOOT.BIN
go 0x02000000
```

The filename is a placeholder for an independently reviewed build, not
a downloadable project artifact. Do not run these commands if the
binary format/address has not been verified. No flash write or saveenv
is required here.

Expected output from our successful prototype:

```text
U-Boot 2020.04 Iomega iConnect
SoC:   Kirkwood 88F6281_A0
DRAM:  256 MiB
NAND:  512 MiB
Net:   egiga0
iconnect =>
```

Check NAND and DDR before proceeding:

```text
bdinfo
nand info
nand bad
```

Expected NAND geometry: 2048-byte pages, 64-byte OOB, 128 KiB erase
blocks. The three bad blocks on our unit are device-specific.

If NAND reports 0 MiB, investigate initialization order and the address
window, not an erase or write operation.

## 4. Boot the matching OpenWrt initramfs

On the second-stage bootloader, set your unit's **own** MAC address
temporarily if it is missing, and configure the TFTP network. Do not
reuse someone else's MAC. The following was the successful RAM boot
pattern with the official initramfs file copied to the TFTP directory
under the short name OWRTB.IMG:

```text
setenv ipaddr 192.0.2.97
setenv serverip 192.0.2.125
ping 192.0.2.125
setenv bootargs console=ttyS0,115200
tftpboot 0x02000000 OWRTB.IMG
bootm 0x02000000
```

The image is 5,821,500 bytes. Its legacy image checksum was verified by
U-Boot and the kernel load/entry address was 0x00008000.

At the OpenWrt shell:

```sh
uname -a
cat /proc/cmdline
cat /proc/mtd
dmesg | grep -iE 'nand|bad block|ecc'
ip link
```

We observed Linux 6.12.112, Feroceon ARMv5TE and the Iomega Iconnect
device tree. If there is no console after bootm, first check bootargs
and the serial configuration.

## 5. Understand the persistent NAND layout

This was the final **verified** layout on the installed prototype:

| Region | Offset | Size |
| --- | --- | --- |
| Original U-Boot | 0x000000 | 0x0e0000 |
| Environment | 0x0e0000 | 0x020000 |
| Second-stage U-Boot | 0x100000 | 0x100000 |
| UBI | 0x200000 | 0x1fe00000 |

The stock U-Boot is preserved. The custom second stage is stored in
its own NAND region; the factory UBI image belongs to the final region.
The factory file begins with the UBI# signature.

**STOP before permanent writes.** Earlier RAM-stage partition reports
were not consistent with this layout. Verify the actual offsets, sizes,
ECC handling, bad blocks, the environment CRC and recovery route.
An exact, reviewed flash-write/boot-environment procedure is still
missing. We are deliberately not publishing guessed erase, write or
format commands. See [recovery](recovery.md).

## 6. Verify persistent OpenWrt

Once a reviewed procedure is available and persistent installation is
complete, boot without external USB storage. Check:

```sh
cat /proc/mtd
ubinfo -a
df -h
mount
```

The prototype reported the UBI volumes kernel, rootfs and rootfs_data,
with an approximately 454 MiB writable overlay.

Use a harmless marker to verify persistence:

```sh
echo 'Uniter persistence check' > /etc/uniter-test.txt
sync
reboot
```

After a successful reboot, read the marker, then remove it:

```sh
cat /etc/uniter-test.txt
rm /etc/uniter-test.txt
```

Also verify a clean shutdown and cold power cycle. This worked on the
prototype. Do not power-cycle while flash or USB disks are being written.

## 7. Next step

If you already have a persistent OpenWrt install, skip the unfinished
migration steps and proceed directly to [SMB setup](03-smb-nas.md).

Please contribute reviewed build instructions or a RAM-only test log
before attempting flash writes on another unit.
