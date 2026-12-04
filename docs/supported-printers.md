# Supported Printers

Which printers have a first-party INDX integration, which community integrations Bondtech points to, and which community builds are unverified.

## Contents

- [First-Party Integrations](#first-party-integrations)
- [Officially Recognized Integrations](#officially-recognized-integrations)
- [Unverified Community Builds](#unverified-community-builds)

## First-Party Integrations

Prusa Research has built an official first-party integration for their CoreXY printers. These are sold and supported directly by Prusa, not through the INDX Development Kit.

| Printer | Status | Notes |
| ------- | ------ | ----- |
| Prusa CORE One | Available | Sold by Prusa Research. Plug-and-play. Comes with 4 or 8 tools. See [prusa3d.com](https://www.prusa3d.com/applications/prusa-3d-printers-with-bondtech-indx_243519/) for details. |
| Prusa CORE One L | Coming later | First-party Prusa integration, availability timeline TBD. Comes with 4 or 8 tools. |

## Officially Recognized Integrations

Beyond the first-party Prusa integration, a few community-built integrations are solid enough that Bondtech points people at them by name. Each comes with ready-to-print parts and the installation files needed to mount INDX on that machine.

They are not Bondtech products. They are hosted externally and maintained by their designers, so questions about the parts themselves belong with them rather than in this repository. Recognized here means we rate the work, not that we support it.

| Printer | Designer | Files |
| ------- | -------- | ----- |
| Sovol SV08 OG & SV08 Max | 3DPrintDemon | [Printables](https://www.printables.com/model/1771164-official-indx-sovol-sv08-og-sv08-max-integrations) |
| Voron Trident R2 | Steve (Voron team, designer of the Trident) | [Printables](https://www.printables.com/model/1761163-trident-r2-bondtech-indx-mods) |

## Unverified Community Builds

INDX runs on a wide range of CoreXY printers, far more than Bondtech could ever test and support directly. What makes that possible is community members who've done the integration work on their own printer and shared what they learned. The printers below are known to work; what varies is whether anyone has published parts for them yet.

> **Warning: nothing in this table has been checked by Bondtech.** We have not printed these parts, measured them, or run them on a machine here. Listing a build is not an endorsement and says nothing about whether the geometry is right. Read them the way you would read any stranger's remix: check a dock against [Dock Design](designing.md#dock-design) before printing it, since dock geometry that misses those constraints gives unreliable tool changes rather than an obvious failure. Questions about these parts belong with whoever made them, not with Bondtech.

| Printer | Build | Source |
| ------- | ----- | ------ |
| Voron 2.4 | Full conversion parts set: X-carriage, tool holder, XY joint, front idlers, Z bearing block with Y endstop, Z chain mount | [karasgit/INDX-for-Voron-2.4](https://github.com/karasgit/INDX-for-Voron-2.4), with a [walkthrough video](https://www.youtube.com/watch?v=topIOL-b3Gw) by Emplikac 000 |
| RatRig V-Core | None published yet | none |
| Custom CoreXY | None, and none expected: mounting is specific to your machine | Any CoreXY with open firmware works; see [Requirements](requirements.md) |

The [Bondtech Discord](https://discord.gg/XDX9jDXN6e) has channels for specific printers, which is the best place to find someone running the same platform and ask how far along they got.

**Your printer isn't listed?** If you've got INDX running on it, that integration belongs here. Submit a pull request on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) and you'll save the next person hours of work. See [Contributing a Printer Integration](community.md#contributing-a-printer-integration) for what to include.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
