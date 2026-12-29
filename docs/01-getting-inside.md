# 01 — Getting inside the Iomega iConnect

[Next: Modern OpenWrt on Kirkwood](02-openwrt.md)

**Start here even if you are not ready to install anything.** A hardware
report from an untouched iConnect is valuable. These steps do not require
a flash write.

## 1. Identify your unit

The prototype was an Iomega iConnect Wireless Data Station, with a
Marvell 88F6281 A0 processor, 256 MiB RAM, 512 MiB NAND, one Ethernet
port and four USB 2.0 ports.

Check the label and current firmware version. In the stock administration
interface, record the firmware version and whether SSH is already available.
Legacy support pages may no longer work; enabling SSH without opening the
case is an open research task, not a prerequisite for reporting hardware.

If you already have authorized shell access, inspect the system:

```sh
uname -a
cat /proc/cpuinfo
cat /proc/meminfo
cat /proc/mtd
mount
```

Record your own MAC address and environment **privately**. Please redact
serial numbers, MAC addresses, credentials and identifying filenames
before sharing logs.

## 2. Prepare a serial console (optional for identification)

You need a 3.3 V TTL USB-UART adapter (a CP2102 worked on the prototype),
a computer with a serial terminal, and access to the board. Disconnect
power and all USB drives before opening the case.

Refer to the [OpenWrt iConnect hardware page](https://openwrt.org/toh/iomega/iconnect)
for the board photo and header orientation. Verify the header and signal
levels on your specific revision before connecting anything.

The documented header has four pins: VCC, board TX, GND, board RX.
Leave VCC disconnected. Connect ground to ground, adapter RX to board
TX and adapter TX to board RX. Do not use RS-232 voltage levels or a
5 V TTL output.

Set your terminal (PuTTY, for example) to **115200 baud, 8N1, no flow control**.
Power the adapter from the computer; power the iConnect from its own supply.

## 3. Inspect the original bootloader

Capture the complete startup banner. Press a key at the autoboot prompt
to stop the automatic boot and obtain the Marvell prompt.

The prototype reported:

```text
U-Boot 1.1.4 (Feb  2 2010)
Marvell version: 3.4.25
SoC: 88F6281 A0
DRAM Total size 256MB
NAND:512 MB
Marvell>>
```

Useful inspection commands (availability depends on your bootloader):

```text
help
version
printenv
nand info
nand bad
```

Keep environment values private. Do not use erase/write commands or
saveenv during identification. Reboot normally when finished.

**Boot troubleshooting:** on our prototype an attached but unpowered
USB-UART adapter prevented normal startup. Disconnecting its TX lead
restored boot. Do not assume a silent boot means corrupted flash.

## 4. Make and verify your own backups

Before any firmware conversion, save the original NAND partition map,
bootloader, boot environment and firmware partitions to another computer.
For NAND, raw page/OOB dumps and normal ECC-corrected data dumps are not
interchangeable. See [Backup and recovery](recovery.md).

A checksum proves that a copied file has not changed, not that its
contents can be restored. Record the NAND geometry, tools and options
used. Do not distribute raw dumps: they may contain device-specific
keys, network settings and credentials.

## 5. Report your findings

Even if you stay on the original firmware, tell us the hardware revision
(if known), reported RAM/NAND sizes, stock firmware, bootloader version,
available recovery methods, and whether the case is still closed.

[Contribute a hardware report](https://github.com/TM-Device/Uniter/issues/new).
