#!/usr/bin/env python3
"""salindctl - read and reconfigure a Salind 11 4G / PAJ Finder 4G GPS tracker
over its USB serial interface, so it can run on your own SIM and server.

Linux only. Python 3.8+. No external dependencies.

See docs/ for hardware and protocol details. Use responsibly and only on
hardware you own.
"""
import argparse
import glob
import os
import select
import sys
import termios
import time

# --- device constants --------------------------------------------------------
USB_VENDOR = "1e0e"          # SIMCom A7670E composite device
BAUD = termios.B115200
IFACE_DEBUG = 2              # log output
IFACE_TEST = 4              # tracker application commands (AT%TEST=...)
IFACE_AT = 5              # standard modem AT port
DEFAULT_PASSWORD = "515118"  # firmware command password (some units: 123456)

# Factory values observed on a Salind 11 4G, used by `restore`.
STOCK_APN = "wsim"
STOCK_SERVER = ("prod-service2.paj-gps.com", "9080")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# --- low-level serial --------------------------------------------------------
def find_ports():
    """Map {interface_number: /dev/ttyUSBx} for the connected tracker."""
    result = {}
    for path in glob.glob("/sys/class/tty/ttyUSB*"):
        try:
            iface_dir = os.path.dirname(os.path.realpath(path + "/device"))
            dev_dir = os.path.dirname(iface_dir)
            if open(dev_dir + "/idVendor").read().strip() != USB_VENDOR:
                continue
            iface = int(open(iface_dir + "/bInterfaceNumber").read(), 16)
            result[iface] = "/dev/" + os.path.basename(path)
        except OSError:
            pass
    return result


def open_raw(dev):
    fd = os.open(dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    attr = termios.tcgetattr(fd)
    attr[0] = attr[1] = attr[3] = 0          # iflag, oflag, lflag
    attr[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
    attr[4] = attr[5] = BAUD                   # ispeed, ospeed
    termios.tcsetattr(fd, termios.TCSANOW, attr)
    return fd


def wait_for_ports(need, timeout):
    """Wait until the given interfaces are present. Returns the port map."""
    deadline = time.time() + timeout
    announced = False
    while time.time() < deadline:
        ports = find_ports()
        if all(i in ports for i in need):
            return ports
        if not announced:
            log("waiting for tracker USB ports (plug in a USB-C data cable, "
                "switch ON)...")
            announced = True
        time.sleep(0.2)
    return None


class Tracker:
    """A short-lived connection. Because the USB link is flaky, operations open
    the ports, do their work in one window, and close again; callers retry."""

    DEFAULT_TIMEOUT = 90.0

    def __init__(self, timeout=None):
        self.timeout = timeout if timeout is not None else Tracker.DEFAULT_TIMEOUT

    def _exchange(self, iface, command, read_time=2.5, expect=None):
        """Send `command` on `iface` and return text gathered from all ports.

        The USB link is flaky, so this retries across reconnects until the reply
        contains `expect` (or, if not given, any non-echo output) or the overall
        timeout elapses.
        """
        deadline = time.time() + self.timeout
        last = ""
        while time.time() < deadline:
            ports = wait_for_ports([iface], max(1.0, deadline - time.time()))
            if not ports:
                break
            fds = {}
            try:
                for i, dev in sorted(ports.items()):
                    try:
                        fds[open_raw(dev)] = i
                    except (OSError, termios.error):
                        pass
                writer = next((f for f, i in fds.items() if i == iface), None)
                if writer is None:
                    raise OSError("interface not open")
                os.write(writer, (command + "\r\n").encode())
                buf = {i: b"" for i in fds.values()}
                end = time.time() + read_time
                while time.time() < end:
                    for f in select.select(list(fds), [], [], 0.2)[0]:
                        try:
                            data = os.read(f, 16384)
                        except (OSError, BlockingIOError):
                            data = b""
                        if data:
                            buf[fds[f]] += data
                last = "".join(b.decode("utf8", "replace")
                               for b in buf.values())
                if expect:
                    if expect in last:
                        return last
                else:
                    # anything beyond the echoed command counts as a reply
                    stripped = last.replace(command, "").strip()
                    if stripped:
                        return last
            except (OSError, termios.error):
                pass
            finally:
                for f in fds:
                    try:
                        os.close(f)
                    except OSError:
                        pass
            time.sleep(0.3)
        if not last:
            raise TimeoutError("tracker not reachable on USB")
        return last

    def read_status(self):
        """Return parsed AT%TEST=START fields (and raw text under '_raw')."""
        txt = self._exchange(IFACE_TEST, "AT%TEST=START", read_time=3.0,
                             expect="ID:")
        return parse_status(txt)

    def test_command(self, command, reply_to=""):
        """Send a tracker command via AT%TEST=SMS[reply_to][command]."""
        wrapped = "AT%%TEST=SMS[%s][%s]" % (reply_to, command)
        return self._exchange(IFACE_TEST, wrapped)

    def at(self, command):
        return self._exchange(IFACE_AT, command)


def parse_status(txt):
    """Parse the AT%TEST=START status block into a dict."""
    import re
    flat = " ".join(txt.replace("\r", " ").replace("\n", " ").split())
    out = {"_raw": txt}

    def after(key, stop=None):
        i = flat.find(key)
        if i < 0:
            return None
        rest = flat[i + len(key):].strip()
        if stop:
            for s in stop:
                j = rest.find(s)
                if j >= 0:
                    rest = rest[:j]
        return rest.strip().strip(",").strip()

    out["id"] = after("ID:", ["2.", "VER:"])
    out["version"] = after("VER:", ["3.", "IP:"])
    ipapn = after("IP:", ["4.", "PWR:"])
    out["apn"] = after("APN:", ["4.", "PWR:"])
    if ipapn:
        host_port = ipapn.split(" APN:")[0].strip()
        if "-" in host_port:
            host, _, port = host_port.rpartition("-")
            out["server_host"], out["server_port"] = host, port
        else:
            out["server_host"], out["server_port"] = host_port, ""
    out["sim"] = after("SIM:", ["6.", "GSM:"])
    out["gsm"] = after("GSM:", ["7.", "GPRS:"])
    out["gprs"] = after("GPRS:", ["8.", "GPS:"])
    out["gps"] = after("GPS:", ["IMEI:"])
    out["imei"] = after("IMEI:", ["PN:"])
    # "PN:" also occurs inside "APN:"; match only a standalone PN: field.
    m = re.search(r"(?<![A-Z])PN:\s*([^\s*]+)", flat)
    out["pn"] = m.group(1) if m else None
    return out


def print_status(st):
    rows = [
        ("Device ID", st.get("id")),
        ("Firmware", st.get("version")),
        ("Server", "%s : %s" % (st.get("server_host"), st.get("server_port"))),
        ("APN", st.get("apn")),
        ("SIM", st.get("sim")),
        ("GSM signal", st.get("gsm")),
        ("GPRS (data)", st.get("gprs")),
        ("GPS", st.get("gps")),
        ("IMEI", st.get("imei")),
        ("Module P/N", st.get("pn")),
    ]
    width = max(len(k) for k, _ in rows)
    for k, v in rows:
        print("  %-*s : %s" % (width, k, v if v else "?"))


# --- command handlers --------------------------------------------------------
def cmd_info(args):
    st = Tracker().read_status()
    if args.raw:
        print(st["_raw"])
    else:
        print_status(st)
    return 0


def _verify(check, label):
    st = Tracker().read_status()
    if check(st):
        log("OK: %s" % label)
        print_status(st)
        return 0
    log("WARNING: could not confirm %s. Current state:" % label)
    print_status(st)
    return 1


def cmd_set_apn(args):
    log("setting APN to '%s' (password %s)" % (args.apn, args.password))
    Tracker().test_command("apn,%s,%s" % (args.password, args.apn))
    time.sleep(0.5)
    return _verify(lambda st: (st.get("apn") or "") == args.apn,
                   "APN = %s" % args.apn)


def cmd_set_server(args):
    log("setting server to %s:%s" % (args.host, args.port))
    Tracker().test_command("IP %s %s" % (args.host, args.port))
    time.sleep(0.5)

    def ok(st):
        return (st.get("server_host") == args.host
                and str(st.get("server_port")) == str(args.port))
    return _verify(ok, "server = %s:%s" % (args.host, args.port))


def cmd_restore(args):
    if not args.yes and not _confirm(
            "Restore stock APN (%s) and server (%s:%s)?"
            % (STOCK_APN, *STOCK_SERVER)):
        return 1
    Tracker().test_command("apn,%s,%s" % (args.password, STOCK_APN))
    time.sleep(0.5)
    Tracker().test_command("IP %s %s" % STOCK_SERVER)
    time.sleep(0.5)
    st = Tracker().read_status()
    print_status(st)
    return 0


def cmd_reset(args):
    if not args.yes and not _confirm("Soft-reboot the tracker (CQ)?"):
        return 1
    Tracker().test_command("CQ")
    log("reboot command sent")
    return 0


def cmd_factory_reset(args):
    print("!! This WIPES the tracker configuration back to factory defaults.")
    if not args.yes and not _confirm("Type the device back to factory?",
                                     word="FACTORY"):
        return 1
    Tracker().test_command("format")
    log("factory reset command sent")
    return 0


def cmd_raw(args):
    txt = Tracker().test_command(args.command, reply_to=args.to or "")
    print(txt.strip())
    if args.to:
        log("sent as SMS to %s (reply arrives on that phone)" % args.to)
    return 0


def cmd_at(args):
    print(Tracker().at(args.command).strip())
    return 0


def cmd_monitor(args):
    """Stream the debug port until interrupted."""
    log("monitoring debug port (Ctrl-C to stop)")
    try:
        while True:
            ports = wait_for_ports([IFACE_DEBUG], 30)
            if not ports:
                continue
            try:
                fd = open_raw(ports[IFACE_DEBUG])
            except (OSError, termios.error):
                continue
            try:
                while True:
                    if select.select([fd], [], [], 1.0)[0]:
                        data = os.read(fd, 16384)
                        if not data:
                            break
                        sys.stdout.write(data.decode("utf8", "replace"))
                        sys.stdout.flush()
            except OSError:
                pass
            finally:
                os.close(fd)
    except KeyboardInterrupt:
        print()
        return 0


def _confirm(question, word="yes"):
    try:
        ans = input("%s [%s to proceed]: " % (question, word)).strip()
    except EOFError:
        return False
    return ans == word


# --- CLI ---------------------------------------------------------------------
def build_parser():
    p = argparse.ArgumentParser(
        description="Read and reconfigure a Salind 11 4G / PAJ Finder 4G "
                    "GPS tracker over USB.")
    p.add_argument("--password", default=DEFAULT_PASSWORD,
                   help="firmware command password (default: %(default)s)")
    p.add_argument("--timeout", type=float, default=90.0,
                   help="seconds to wait for the flaky USB link (default: 90)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("info", help="read current configuration")
    s.add_argument("--raw", action="store_true", help="print raw status block")
    s.set_defaults(func=cmd_info)

    s = sub.add_parser("set-apn", help="set the data APN")
    s.add_argument("apn")
    s.set_defaults(func=cmd_set_apn)

    s = sub.add_parser("set-server", help="point the tracker at a server")
    s.add_argument("host")
    s.add_argument("port")
    s.set_defaults(func=cmd_set_server)

    s = sub.add_parser("restore", help="restore observed stock APN/server")
    s.add_argument("--yes", action="store_true", help="skip confirmation")
    s.set_defaults(func=cmd_restore)

    s = sub.add_parser("reset", help="soft reboot the tracker (CQ)")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(func=cmd_reset)

    s = sub.add_parser("factory-reset", help="wipe to factory (destructive)")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(func=cmd_factory_reset)

    s = sub.add_parser("raw", help="send a raw tracker command (AT%%TEST=SMS)")
    s.add_argument("command", help="e.g. 'status' or 'FREQ,515118,30'")
    s.add_argument("--to", help="phone number to receive the reply by SMS")
    s.set_defaults(func=cmd_raw)

    s = sub.add_parser("at", help="send a raw modem AT command")
    s.add_argument("command", help="e.g. 'AT+CSQ'")
    s.set_defaults(func=cmd_at)

    s = sub.add_parser("monitor", help="stream the debug port")
    s.set_defaults(func=cmd_monitor)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    # make global-ish options available to handlers via the Tracker default
    Tracker.DEFAULT_TIMEOUT = args.timeout
    try:
        return args.func(args)
    except TimeoutError as e:
        log("error: %s" % e)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
