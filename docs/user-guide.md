# Using Uniter

For an already installed working prototype. The public preview is not
yet a fresh-install release; see [development guide](04-uniter.md).

## Connect and browse

Open Uniter's HTTPS dashboard using its reserved LAN address. The
prototype dashboard is password-free on a trusted LAN; connected
clients may change preferences or eject disks. LuCI administration and
SMB have separate authentication. Do not expose these services to the
Internet or untrusted clients.

Connect a USB disk to any of the four ports. Known filesystem UUIDs
retain names and access preferences; new volumes start read-only.

From Windows File Explorer use \\iConnect (if name discovery works),
or the device's actual LAN IP in a UNC path. Authenticate using your
SMB account, not the root password.

## Disk preferences

Double-click the drive card or use its information button. Choose the
SMB share name, preferred RO/RW mode or appearance. Appearance is
user-configurable, not a guaranteed hardware measurement.

A saved access preference is applied after safe eject and reconnection.
Preferred RW / actual RO means the volume is still mounted read-only.
Check health advice if it cannot be mounted writable; never force NTFS.

## Safe removal

Short-press Connect to cycle through drives. Selection times out after
about ten seconds. Long-press to request eject, or use the disk's eject
icon on the dashboard.

Wait until writable files are closed, data is flushed and the drive is
unmounted. Do not unplug while its LED is still flashing for eject.
Wait for the confirmed safe-to-remove state and the port LED to go out.
Other drives remain available.

Even when no visible copy is in progress, an RW filesystem may have
unwritten metadata. Always eject before unplugging.

## Health and settings

**How are you feeling?** shows actionable health advice, service state,
recent connection/eject activity and internal flash diagnostic details.
Follow the action text; it is not a SMART or lifetime prediction.

The gear opens LuCI for advanced system and network administration.
Do not change routing, DHCP or firewall settings without understanding
the effect on the NAS.

For shutdown, finish transfers, safely eject USB disks, and shut down
OpenWrt cleanly before removing power.

## Tested media

1 TB Toshiba NTFS, 4 TB WD My Passport NTFS and a 256 MB FAT16 stick
were tested in read/write mode on one unit. USB power limits and other
storage types still need testing. For films, a compatible player like
VLC may access files via SMB; no DLNA, Plex or transcoding is included.
