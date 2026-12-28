# Installation status and next milestones

## Demonstrated development path (one unit)

1. Preserve original firmware and bootloader data before any modification.
2. Establish working serial-console recovery and inspect original U-Boot.
3. Build a compatible second-stage U-Boot for iConnect, based on the
   OpenWrt Kirkwood U-Boot 2020.04 recipe. The prototype required additional
   initial-stack and early NAND address-window adjustments.
4. Test second-stage U-Boot in RAM; load the matching OpenWrt initramfs
   through TFTP; verify board detection, NAND and networking.
5. Establish the final NAND/UBI layout and persistent OpenWrt installation.
   Cold-boot and verify persistence before adding NAS services.
6. Install USB storage/filesystem, Samba, Python and web dependencies;
   configure an appropriate trusted-LAN network and authenticated SMB.
7. Deploy Uniter daemon, service/button integration, web policy and assets;
   test default read-only, explicit read/write, safe eject and cold boot.

This is intentionally an overview rather than a flashing guide. Exact
bootloader source patches, a reproducible build recipe, device-specific
partition/ECC checks, recovery instructions, a fresh application installer
and cross-device testing are missing from this snapshot. No flash-write
instructions are published until those prerequisites are documented and
reviewed. Never reuse another unit's NAND dump, MAC address or U-Boot environment.

## Help wanted

- Identify other iConnect hardware/firmware revisions and report read-only
  observations first (board revision, RAM, NAND size, stock firmware).
- Review the second-stage bootloader approach and investigate safe,
  case-closed installation.
- Develop a reproducible, device-independent application installer.
- Review LAN authorization boundaries and USB power/load limits.
