import json
import os

from . import __version__


def summarize(events):
    total = len(events)
    succeeded = len([event for event in events if event.exit_ip and not event.error])
    changed = len([event for event in events if event.changed])
    tor_confirmed = len([event for event in events if event.is_tor])
    unique_ips = len({event.exit_ip for event in events if event.exit_ip})
    return {
        "total_rotations": total,
        "succeeded": succeeded,
        "failed": total - succeeded,
        "ip_changes": changed,
        "tor_confirmed": tor_confirmed,
        "unique_exit_ips": unique_ips,
    }


def build_report(events, settings):
    return {
        "tool": "ip-tor-variable",
        "version": __version__,
        "generated_at": events[-1].timestamp if events else "",
        "socks": "{}:{}".format(settings["tor_socks_host"], settings["tor_socks_port"]),
        "control": "{}:{}".format(settings["tor_control_host"], settings["tor_control_port"]),
        "summary": summarize(events),
        "events": [event.as_dict() for event in events],
    }


def write_json(report, path):
    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    return path


def print_event(event):
    relay = event.relay or {}
    relay_label = ""
    if relay:
        relay_label = "{} {} ({})".format(relay.get("nickname", "?"), relay.get("country", "?"), relay.get("as_name", "?"))
    if event.error:
        print("  #{:<3} ERROR  {}".format(event.index, event.error))
        return
    print("  #{:<3} {:<16} tor={:<5} changed={:<5} {}".format(
        event.index, event.exit_ip or "-", str(event.is_tor), str(event.changed), relay_label))


def print_summary(report):
    summary = report["summary"]
    print("")
    print("rotations {}  succeeded {}  failed {}  ip changes {}  unique exits {}  tor confirmed {}".format(
        summary["total_rotations"], summary["succeeded"], summary["failed"],
        summary["ip_changes"], summary["unique_exit_ips"], summary["tor_confirmed"]))
