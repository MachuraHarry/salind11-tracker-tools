# Hardware

Findings from a teardown of a **Salind 11 4G** (PCB `GT25H-4G-V5.1`, 2026).
Identifiers below (IMEI, device ID, serial) are **redacted** — your unit has its
own values.

## Main components

| Function | Part | Notes |
|----------|------|-------|
| Cellular module | **SIMCom A7670E** | LTE Cat 1 + 2G fallback. No NB-IoT/LTE-M needed, so ordinary data SIMs work. P/N `S2-10D6H-Z31TW`. |
| GNSS receiver | **Quectel L78** | GPS/GNSS. |
| Firmware | `Salind 11 4G (70ELASCD_V4.0)` | `SDK_1.011.042` — same SDK family as other PAJ Finder 4G units. |
| PCB | `GT25H-4G-V5.1` | |
| Battery | Li-ion cell | Soldered leads to `BAT+`/`BAT-`. |
| Light sensor | LDR | Tamper/dark detection. |

There is **no separate microcontroller** — the tracker application runs directly
on the A7670E module. That is why the whole device enumerates as a SIMCom modem
over USB.

## SIM

- **Removable Micro-SIM in a push-latch holder** on the back of the PCB. Not
  soldered, despite the vendor manual calling it "not interchangeable".
- Use a Micro-SIM, or a Nano-SIM in a Micro adapter.
- **Disable the SIM PIN** (in a phone) before inserting, or the module hangs at
  `+CPIN: SIM PIN`.

## USB access

The device has a USB-C port. Use a **USB-C data cable** — the bundled charge
cable does not carry data.

On Linux the module enumerates as:

```
idVendor=1e0e idProduct=9011  (Qualcomm/Option "Mobile Composite Device Bus")
driver: option  ->  three /dev/ttyUSB* ports
```

Port mapping is by **USB interface number** (the `ttyUSBn` numbers are not
stable across reconnects):

| Interface | Role |
|-----------|------|
| **2** | Debug / log output |
| **4** | Tracker application commands (`AT%TEST=…`) |
| **5** | Standard modem AT port (`AT`, `AT+C…`) |

`salindctl.py` resolves these by interface number automatically.

### USB stability note

On the test rig the USB link was unreliable: it enumerates, then drops after a
few seconds with `error -71` / `-110`, repeatedly. This appears to be a
cable/contact/signal-integrity issue at the device's USB-C jack rather than a
power problem (the modem was already network-registered on reconnect).

Mitigations that helped:

- a short, good-quality USB-C **data** cable, fully seated;
- a different host port (and/or a USB 2.0 hub in between);
- tools that **retry and re-acquire the ports** on each reconnect — which
  `salindctl.py` does.

## Test points (top side)

Silk-screen labels observed near the module: `BOOT`, `TX`, `RX`, `RST`, `LTX`,
`LRX`, `UTX`, `URX`, `+5V`, `GND`, `VBUS`, `DP`, `BOOT0`, `M3V3`, `SPK`, `MIC`,
`SOS`, `BAT+`, `BAT-`.

- UART to the module is at **1.8 V** logic — do **not** drive `TX`/`RX` with a
  3.3 V/5 V adapter without level shifting.
- `BOOT`/`BOOT0` select the module's download (flash) mode. Leave them alone for
  configuration; everything here works over the normal USB interface.
