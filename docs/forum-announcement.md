# Iomega iConnect reborn as Uniter — a small OpenWrt USB NAS

Does anyone still have an Iomega iConnect gathering dust?

I've been working on a little project called Uniter: turning the old iConnect
into a simple plug-and-play USB NAS running OpenWrt. The goal is not to compete
with modern NAS appliances. It is to make the hardware we already own useful again.

On my prototype, four USB ports are represented in a web dashboard that mirrors
the device LEDs and Connect button. Drives are shared over SMB2/3, and a short
press selects a drive while a long press safely ejects it without interrupting
the other drives. A health view reports storage and system problems with
practical advice.

A 1 TB Toshiba and a 4 TB WD My Passport NTFS disk work in read/write mode.
The WD passed a 1 GiB read/write SHA-256 integrity test, and we also tested safe
ejection during an active SMB write. On a 100 Mbit/s Ethernet link, sequential
SMB reads reached around 9–10 MiB/s, writes around 6.5 MiB/s.

I'm sharing the developer preview to find other iConnect owners, OpenWrt
developers and people interested in helping. There is deliberately no universal
installer yet: the prototype migration required serial access and a modified
second-stage U-Boot. It has only been tested on one iConnect.

Do you have one of these units? Can you identify its hardware/firmware revision,
help review the bootloader path or help test on a spare device?

Source and issue tracker: https://github.com/TM-Device/Uniter

Please use the repository issues for reproducible reports and hardware
observations so that we can keep track of them. No need to flash anything just
to contribute. I'd particularly appreciate feedback about a reliable
case-closed installation route.

Let's give these little boxes a second life.
