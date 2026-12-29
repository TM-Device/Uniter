# Contributing

Thank you for helping give old hardware a new life.

## Where to start

- [Browse concrete help-wanted tasks](https://github.com/TM-Device/Uniter/issues).
- Have original hardware? Follow the read-only [identification guide](docs/01-getting-inside.md).
- Already on OpenWrt? Review the [SMB bring-up](docs/03-smb-nas.md).
- No hardware? Read the [application development guide](docs/04-uniter.md),
  run `sh tests/run.sh` (Python 3 and Node.js), and improve tests or documentation.

Claim a task by commenting on its issue, or propose something else.
Report negative results as well as successes. Mark proposed commands as
untested until there is actual evidence; a hardware report alone is valuable.

Use GitHub Issues as the single tracker. Report a hardware observation, a bug,
a feature idea, or an offer to test. No need to flash your device just to report
its existence.

For bugs, include the version, device revision if known, OpenWrt release, what
you expected, what happened, and whether storage was attached. For performance
tests identify the file size, read/write method, Ethernet link speed and client
connection. Remove personal data, file paths, disk IDs, serials, MAC addresses,
credentials and public IPs from logs. Never upload full NAND dumps or backups.

For contributions, discuss risky bootloader/storage changes in an issue before
submitting a pull request. Never force-mount NTFS or bypass eject safeguards.
Security and data integrity take precedence over performance. Do not send
unsolicited access credentials or offer remote root access.

Suggested triage: bug, hardware, installation, security, enhancement,
documentation, needs-info, confirmed. Security reports with sensitive
reproduction details should be handled privately after maintainers establish
a private reporting channel. Do not post exploit details publicly.
