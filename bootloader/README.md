# Build the iConnect second-stage U-Boot

The original 2010 Marvell U-Boot remains the first stage on our prototype.
A custom raw U-Boot 2020.04 second stage runs from DDR and can detect all
512 MiB of NAND on the tested iConnect. This directory captures the
source changes and configuration, not a firmware installer.

## What changed

- Use DDR for the initial stack at `0x01F00000`.
- Link the second stage at `0x02000000`.
- Set up Kirkwood MBUS windows in board initialization, before NAND
  initialization; skip the duplicate setup in arch_misc_init.
- Retain the prototype's NAND partition layout and volatile environment
  (CONFIG_ENV_IS_NOWHERE). No hard-coded prototype MAC address.

The original prototype booted OpenWrt 25.12.6 from NAND. On 29 December
2026 the board-independent source changes (with the device-specific MAC
removed) were applied to a fresh upstream U-Boot tree and compiled
successfully with ARM GNU EABI GCC 13.3.0 on Ubuntu 24.04. A RAM boot of
this newly compiled, sanitized variant has **not yet been verified on
hardware**. The build wrapper below captures the steps; independent
execution of the wrapper and bit-for-bit reproducibility remain unverified.

## Build on a Linux development computer

Typical Ubuntu dependencies:

```sh
sudo apt install build-essential gcc-arm-linux-gnueabi bison flex bc \
  libssl-dev python3 python3-pyelftools git patch device-tree-compiler curl
```

Obtain the U-Boot 2020.04 source tarball and the OpenWrt Kirkwood patch set.
For reference, the OpenWrt recipe is from the 25.12.6 generation; the
manifest verifies the exact 19 locally used patches, rather than assuming
that all checkouts contain identical files.

```sh
git clone https://github.com/TM-Device/Uniter.git
git clone --depth 1 --branch v25.12.6 https://github.com/openwrt/openwrt.git
curl -fLO https://ftp.denx.de/pub/u-boot/u-boot-2020.04.tar.bz2
sh Uniter/bootloader/build.sh u-boot-2020.04.tar.bz2 \
  openwrt/package/boot/uboot-kirkwood
```

The script verifies the tarball SHA-256
`fe732aaf037d9cc3c0909bad8362af366ae964bbdac6913a34081ff4ad565372`
and all upstream patches, stops on mismatch, applies our patch, copies the
captured configuration, runs olddefconfig, and builds u-boot.bin in a new
directory. Set JOBS or CROSS_COMPILE if necessary. The resulting SHA-256
is printed. A different toolchain or build timestamp may produce a
different binary. Do not ignore a checksum failure.

## Next: RAM-only validation

Read [guide 02](../docs/02-openwrt.md) and review the raw executable and
load address before attempting a serial-console RAM test. Use your own
device's MAC address when setting up networking; there is no shared MAC
in the source. Never save the example settings to flash. A raw u-boot.bin
is not a KWB boot image or the padded, device-specific NAND artifact.
Do not flash it using this guide.

Contributions: independently repeat the build, report toolchain and
artifact SHA-256, review the MBUS/stack changes, and validate on a second
unit. Track progress in [issue #1](https://github.com/TM-Device/Uniter/issues/1).

## Licensing

The U-Boot source modifications in patches/ are GPL-2.0-or-later, in
accordance with the SPDX headers of the modified upstream files. The
U-Boot configuration is distributed as part of this GPL-licensed
bootloader build material. See [U-Boot licensing and COPYING](https://github.com/u-boot/u-boot/blob/v2020.04/Licenses/README).
The Uniter application, build wrapper and documentation are MIT-licensed.
No upstream firmware binaries are distributed here.
