# Setup guide

Two ways to use the tracker without the vendor subscription:

- **A. Server mode** — live map + history. Needs a **data SIM** and a server.
- **B. SMS mode** — location on demand, no server, no account, no data plan.
  Just SMS credit.

## Prerequisites

1. A SIM you control. Note its **phone number** and **disable the PIN**.
2. For server mode: an **active mobile-data option** on that SIM.
3. The correct **APN** for your carrier (user/password are usually blank).

Example APNs (Germany):

| Carrier / network | APN | User | Pass |
|-------------------|-----|------|------|
| Telekom network (incl. congstar, Penny Mobil) | `internet.telekom` | *(blank)* | *(blank)* |
| Vodafone network | `web.vodafone.de` | *(blank)* | *(blank)* |
| O2 / Telefónica network | `internet` | *(blank)* | *(blank)* |

## Insert your SIM

1. Switch the tracker **OFF**.
2. Insert the (PIN-disabled) Micro-SIM.
3. Switch **ON**, wait ~1 minute for it to register.
4. Check with `python3 salindctl.py info` — you want `SIM:PASS` and a non-zero
   `GSM` level.

## A. Server mode

### 1. Set the APN

```bash
python3 salindctl.py set-apn internet.telekom
python3 salindctl.py info        # confirm line 3 shows your APN
```

`GPRS` will stay `FAIL` until a **data option** is active on the SIM.

### 2. Pick a server

| Option | Cost | Account | Notes |
|--------|------|---------|-------|
| **Traccar demo** (`demo.traccar.org`) | free | yes (on the demo server) | Fastest test. No uptime/history guarantee. |
| **Ruhavik** (gps-trace / Gurtam) | free for 1 device | yes (3rd-party) | Phone app. May need flespi as a free proxy for H02. |
| **flespi Free** | free (2 devices) | yes | Middleware/proxy, not an end-user app. |
| **Self-hosted Traccar on Oracle Cloud "Always Free"** | free, permanent | yes (your own) | Full control, data stays with you. One-time setup. |
| **Self-hosted Traccar on a Raspberry Pi** | free (own hw) | yes (your own) | Needs port-forward / DynDNS. |

Any server-based option requires an account because the server must know which
device is yours. With **self-hosted** Traccar that account lives on *your* server
— no third party sees your location.

### 3. Point the tracker at the server

```bash
python3 salindctl.py set-server demo.traccar.org 5013   # H02 port
python3 salindctl.py info                                # confirm line 3 IP
```

### 4. Register the device

In Traccar: **Add device**, set the identifier to the `ID` from `salindctl.py
info`. Once the SIM has data and the tracker gets a GPS fix (needs sky view), it
appears on the map. H02 uses Traccar port **5013**.

## B. SMS mode (no server, no account)

No data option needed — only SMS credit. The tracker replies to commands with
its position as a text / map link.

- Send config/queries from another phone **to the tracker's SIM number**, or
- trigger them locally over USB with a reply-to number so the tracker texts you:

  ```bash
  # Make the tracker send its status to your phone (costs one SMS):
  python3 salindctl.py raw --to +49XXXXXXXXXX status
  ```

For a position, the device needs a **GPS fix** — place it by a window or
outdoors first (`GPS` in `info` should not be `FAIL`).

## Reverting to stock

```bash
python3 salindctl.py set-apn wsim
python3 salindctl.py set-server prod-service2.paj-gps.com 9080
```

(Those are the observed factory values; restoring them plus the original SIM and
an active PAJ subscription returns it to vendor operation.)
