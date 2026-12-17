# Protocol / command set

The tracker application (running on the A7670E) is configured with the vendor's
`AT%TEST` command wrapper, cross-referenced with the Traccar community thread
"Configure PAJ PET Finder 4G for Traccar". Verified against firmware
`SDK_1.011.042` on a Salind 11 4G.

## How commands are delivered

The same configuration commands can arrive two ways:

1. **As an SMS** sent to the tracker's SIM number (the normal field method), or
2. **Locally over USB** on interface 4, wrapped as:

   ```
   AT%TEST=SMS[<reply-to>][<command>]
   ```

   - `<reply-to>` empty (`[]`) → the command executes **locally, no SMS is sent,
     no cost**. This is what `salindctl.py` uses.
   - `<reply-to>` = a phone number (`[+49170…]`) → the tracker sends its reply as
     a real **SMS** to that number (costs one SMS). Use this for the SMS-only
     workflow and for location-on-demand.

> **Important quirk:** with an empty `[]` reply-to, the serial side only echoes
> `OK` (command accepted) — the command's own result text (`SET OK`,
> `Password Error`, status fields) would normally be delivered *in the SMS
> reply*. So to **verify** a change over USB, re-read the full status with
> `AT%TEST=START` and check the field, rather than trusting the `OK`.

## Reading the configuration

`AT%TEST=START` (interface 4) returns the full status block, e.g.:

```
1. ID:<device-id>
2. VER:Salind 11 4G(70ELASCD_V4.0) 26/03/13  SDK_1.011.042
3. IP:prod-service2.paj-gps.com-9080 APN:internet.telekom
4. PWR:OFF V:0
5. SIM:PASS, 1
6. GSM: 18
7. GPRS:FAIL ON
8. GPS:FAIL-ON 00-00-00--V
IMEI:<imei>
PN:S2-10D6H
```

| Field | Meaning |
|-------|---------|
| `ID` | **Device identifier** — register this in Traccar/your server. |
| `VER` | Firmware / SDK version. |
| `IP` | Current server `host-port` and the configured `APN`. |
| `PWR` / `V` | External power state / voltage. |
| `SIM` | `PASS` = SIM detected & readable. |
| `GSM` | Signal level (higher is better). |
| `GPRS` | Data session state (`FAIL` if APN wrong or no data plan). |
| `GPS` | Fix state + last fix; `FAIL`/`V` = no valid fix yet (needs sky view). |

## Password

The firmware command password (not the SIM PIN). Observed default: **`515118`**
(some units/models use `123456`). `salindctl.py` defaults to `515118` and lets
you override with `--password`.

## Commands

Send these as the `<command>` inside `AT%TEST=SMS[][…]`.

| Action | Command | Verified |
|--------|---------|----------|
| Read full status | `AT%TEST=START` (sent directly, not wrapped) | ✅ |
| Set APN | `apn,<password>,<apn>` | ✅ (`apn,515118,internet.telekom`) |
| Set server | `IP <host> <port>` | community-reported (space-separated, no password) |
| Change password | `password,<old>,<new>` | community-reported |
| Reporting interval | `FREQ,<password>,<seconds>` / `interval,<password>,<seconds>` | community-reported (behaviour varies) |
| Soft reboot | `CQ` | community-reported |
| Factory reset | `format` or `NVFORMAT` | community-reported ⚠️ destructive |

Notes:
- After `set-apn`/`set-server`, re-read `AT%TEST=START` to confirm (see quirk
  above).
- The reporting-interval commands behaved inconsistently in community reports
  (`SET OK` returned but value unchanged on some firmware). Verify by re-reading.
- `format`/`NVFORMAT` wipe configuration back to factory — only use deliberately.

## Server protocol

Stock firmware reports in the **H02** protocol. In Traccar, H02 listens on port
**5013** by default. Register the device in Traccar using the `ID` field above.
