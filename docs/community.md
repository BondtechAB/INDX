# Community and Contributing

Where to ask for help, how to get support for hardware or an order, and what a printer integration needs to be merged into the public INDX repository.

What INDX is built on and who helped with INDX Suite is in [credits.md](credits.md).

## Contents

- [Community and Support](#community-and-support)
- [Contributing a Printer Integration](#contributing-a-printer-integration)

## Community and Support

The INDX ecosystem is built by the people running it. Bondtech maintains the core hardware and firmware, but the printer integrations, dock designs, part cooling solutions, and real-world usage guides come from community members who've done the work and shared it. If you've got INDX running, you're in a position to save the next person significant time.

- **Chat & community help:** [Bondtech Discord](https://discord.gg/XDX9jDXN6e), the best place for quick questions, sharing builds, and getting community support
- **Official support:** For issues with your hardware or order, submit a ticket at [bondtech.se/contact](https://www.bondtech.se/contact/)
- **CAD files & community configs:** [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX)

## Contributing a Printer Integration

If you've integrated INDX with a printer that isn't in the repo yet, or significantly improved an existing integration, we want to hear from you. Merged PRs carry Bondtech's name alongside yours, so the bar is real: complete documentation, a clear setup guide, and files that others can actually use.

**What a good PR includes:**

- **Setup guide**: a written walkthrough of the full integration: mounting the Smart Head, routing cables, configuring the dock, and getting through initial calibration. It should be complete enough that someone starting from scratch can follow it without needing to ask for help.
- **Printer config**: a clean, working `printer.cfg` (or RRF equivalent) with INDX-specific sections clearly identified.
- **Dock design**: if you designed a custom dock, include the source files (STEP or similar) and any printable STLs. Printable files must be **designed to print without supports**, with overhangs addressed in the geometry, not worked around in the slicer.
- **X-carriage adapter**: if you designed or adapted one, include it with the same requirements.
- **Photos or video**: not required, but high-quality build photos or a video walkthrough of the installation process make the integration significantly more approachable. A good build guide video that shows the tricky parts is worth more than any amount of written description.

**What we look at before merging:**

Bondtech cannot test every integration that is submitted. The points below are the bare minimum an integration must meet before we consider testing it:

- **Print volume**: the loss depends on printer geometry. Printers with sufficient Y overtravel may lose nothing; with a well-designed integration the worst case is 28.5mm of Y travel ([Printer Requirements](requirements.md)). The integration must not lose more than that compared to a reference INDX build. Dock placement, cable routing, and any printed parts should be designed so that 28.5mm is the most it loses, not a starting point. Exceeding it requires a compelling justification.
- **Tool count**: the design should support as many tools as the printer's build space allows. Leaving capacity on the table without a clear reason is a red flag.
- **Closeness to stock**: the fewer deviations from a standard build of that printer, the better. An integration that requires minimal modifications to the printer itself is easier to install, easier to maintain, and easier to recommend. Elegance here is rewarded.
- **User experience**: installation should be straightforward and the day-to-day experience of running the integration should be solid. Rough edges that could have been designed out should be designed out.

**How to submit:**

1. Fork [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX)
2. Add your files under the appropriate printer folder (create one if it doesn't exist), following the structure of existing integrations
3. Open a pull request with a short summary of what you're contributing and what printer it covers

Not sure if your integration is ready? Share it on Discord first; the community can help you fill gaps before you submit.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
