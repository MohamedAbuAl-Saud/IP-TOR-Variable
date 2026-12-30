import argparse
import sys

from . import __version__, checks, config, onionoo, report, tor_control, rotation


def cmd_check(args):
    settings = config.load(args.config)
    exit_code = 0
    print("tor socks    {}:{}  {}".format(settings["tor_socks_host"], settings["tor_socks_port"],
                                          "reachable" if checks.socks_probe(settings) else "not reachable"))
    try:
        control = tor_control.TorControl(settings["tor_control_host"], settings["tor_control_port"], settings["control_password"])
        print("tor control  {}:{}  {}".format(settings["tor_control_host"], settings["tor_control_port"], control.version()))
        print("bootstrap    {}".format(control.bootstrap()))
    except tor_control.TorError as exc:
        print("tor control  {}".format(exc))
        exit_code = 2
    try:
        via_tor = checks.check_via_tor(settings)
        direct = checks.direct_ip(settings)
    except checks.CheckError as exc:
        print("ip check     {}".format(exc))
        return exit_code or 2
    leak = checks.leak_report(via_tor["ip"], direct["ip"])
    print("exit ip      {}  tor={}".format(via_tor["ip"], via_tor["is_tor"]))
    print("direct ip    {}".format(direct["ip"]))
    print("leak         {}".format("YES, the exit IP equals your direct IP" if leak["leaked"] else "no, the exit IP differs"))
    if leak["leaked"]:
        exit_code = 3
    try:
        relay = onionoo.lookup(via_tor["ip"], base_url=settings["onionoo_url"], timeout=settings["request_timeout"])
    except onionoo.OnionooError as exc:
        print("exit relay   {}".format(exc))
        relay = None
    if relay:
        print("exit relay   {} {} {} exit={} matches={}".format(
            relay["nickname"], relay["country"], relay["as_name"], relay["is_exit"], relay["matches"]))
    else:
        print("exit relay   not found in Onionoo, this IP is not a known Tor exit")
        if via_tor["is_tor"]:
            exit_code = exit_code or 4
    return exit_code


def cmd_rotate(args):
    settings = config.load(args.config)
    control = tor_control.TorControl(settings["tor_control_host"], settings["tor_control_port"], settings["control_password"])
    try:
        control.version()
    except tor_control.TorError as exc:
        print("error: {}".format(exc), file=sys.stderr)
        return 2
    count = 1 if args.once else args.count
    events = rotation.rotate(settings, control, count=count, interval=args.interval, on_event=report.print_event)
    payload = report.build_report(events, settings)
    if args.json_out:
        report.write_json(payload, args.json_out)
    report.print_summary(payload)
    failures = payload["summary"]["failed"]
    return 1 if failures else 0


def cmd_verify_exit(args):
    settings = config.load(args.config)
    try:
        relay = onionoo.lookup(args.ip, base_url=settings["onionoo_url"], timeout=settings["request_timeout"])
    except onionoo.OnionooError as exc:
        print("error: {}".format(exc), file=sys.stderr)
        return 2
    if not relay:
        print("{} is not a known Tor relay".format(args.ip))
        return 4
    print("ip           {}".format(args.ip))
    print("nickname     {}".format(relay["nickname"]))
    print("fingerprint  {}".format(relay["fingerprint"]))
    print("country      {}".format(relay["country"]))
    print("autonomous   {} {}".format(relay["as_number"], relay["as_name"]))
    print("exit flag    {}".format(relay["is_exit"]))
    print("running      {}".format(relay["running"]))
    print("bandwidth    {} bytes/s observed".format(relay["bandwidth"]))
    print("addresses    {}".format(", ".join(relay["addresses"][:6])))
    return 0 if relay["is_exit"] else 5


def cmd_config(args):
    if args.write_example:
        path = config.write_example(args.write_example)
        print("example written to {}".format(path))
        return 0
    settings = config.load(args.config)
    for key in sorted(settings):
        value = settings[key]
        if key == "control_password" and value:
            value = "***"
        print("{:<26} {}".format(key, value))
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="iptor",
        description="Rotate and verify Tor exit IPs with a real connection check and exit node verification.",
        epilog='Mohamed Abu Al-Saud Izzat - Telegram @A_Y_TR - © 2026 Mohamed Abu Al-Saud Izzat. All rights reserved.',
    )
    parser.add_argument("--version", action="version", version="ip-tor-variable " + __version__)
    parser.add_argument("--config", help="path to a JSON config file")
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="verify Tor connectivity, the exit IP and whether it leaks")
    check.add_argument("--config", help="path to a JSON config file")

    rotate = commands.add_parser("rotate", help="rotate the exit IP and verify every new exit node")
    rotate.add_argument("--config", help="path to a JSON config file")
    rotate.add_argument("--once", action="store_true", help="single rotation")
    rotate.add_argument("--count", type=int, help="number of rotations")
    rotate.add_argument("--interval", type=int, help="seconds between rotations")
    rotate.add_argument("--json-out", help="write the rotation report as JSON")

    verify = commands.add_parser("verify-exit", help="check whether an IP is a Tor exit relay")
    verify.add_argument("ip")
    verify.add_argument("--config", help="path to a JSON config file")

    cfg = commands.add_parser("config", help="show the effective config or write an example")
    cfg.add_argument("--config", help="path to a JSON config file")
    cfg.add_argument("--write-example", help="write the default config to this path")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            return cmd_check(args)
        if args.command == "rotate":
            return cmd_rotate(args)
        if args.command == "verify-exit":
            return cmd_verify_exit(args)
        if args.command == "config":
            return cmd_config(args)
    except config.ConfigError as exc:
        print("config error: {}".format(exc), file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
