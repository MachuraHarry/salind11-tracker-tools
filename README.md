# salind11-tracker-tools

Open-source tooling and documentation for taking control of a **Salind 11 4G**
GPS tracker (sold by PAJ / Salind GPS) so it works with **your own SIM** and
**your own server** instead of the vendor's paid FINDER subscription.

The same tracker hardware is sold under several PAJ/Salind names and shares a
firmware family (`SDK_1.011.*`) with other "PAJ Finder 4G" devices, so most of
this applies to them too.

> **Status:** work in progress. APN reconfiguration over USB is working and
> verified on real hardware. Server redirection and the SMS workflow are
> documented from device testing and community reports and are being validated.

## Why

The Salind 11 4G ships with a non-user-serviceable M2M SIM and only works with
PAJ's FINDER portal for a monthly fee. The SIM is, however, a **standard
removable Micro-SIM**, and the cellular module accepts configuration commands.
That means you can:

- swap in your own SIM (any 2G/LTE data SIM),
- point it at a free/self-hosted tracking server (e.g. [Traccar](https://www.traccar.org)), and
- or run it fully server-less via **SMS location on demand**.

## What's here

| Path | Contents |
|------|----------|
| [`docs/hardware.md`](docs/hardware.md) | Teardown: module, GPS, PCB, SIM, USB access, serial port map |
| [`docs/protocol.md`](docs/protocol.md) | The `AT%TEST` command set, password, config/read/reset commands |
| [`docs/setup.md`](docs/setup.md) | Step-by-step: own SIM, APN, server, free hosting options |
| [`salindctl.py`](salindctl.py) | Command-line tool to read & reconfigure the tracker over USB |

## Quick start

```bash
# Connect the tracker to the PC with a USB-C DATA cable (not the charge cable),
# switch it ON, then:

python3 salindctl.py info                 # read current configuration
python3 salindctl.py set-apn internet     # set your carrier's APN
python3 salindctl.py set-server demo.traccar.org 5013
python3 salindctl.py info                 # verify
```

Linux only, Python 3.8+, no external dependencies (uses `termios`).

## Safety & legal

- Only track **property you own** or where you have the explicit consent of the
  owner/user. Covert tracking of people or vehicles you don't own is illegal in
  most jurisdictions.
- Opening the case voids the warranty and the weather sealing. Don't tug the
  soldered battery leads, and never short `BAT+`/`BAT-`.
- `BOOT`/`BOOT0` pads are for firmware flashing — **do not bridge them** for
  normal configuration; the config here is done over the normal USB interface.

## License

[MIT](LICENSE) © Harry Machura

## Credits

Protocol details cross-referenced with the Traccar community thread
"Configure PAJ PET Finder 4G for Traccar".
