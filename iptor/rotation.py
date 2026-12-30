import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from . import checks, onionoo


@dataclass
class RotationEvent:
    index: int
    timestamp: str
    exit_ip: str = ""
    is_tor: bool = False
    changed: bool = False
    relay: dict = field(default_factory=dict)
    error: str = ""

    def as_dict(self):
        return asdict(self)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def wait_for_new_exit(settings, previous_ip, attempts=6, sleep=time.sleep, ip_source=None):
    source = ip_source or (lambda: checks.check_via_tor(settings))
    last = ""
    for attempt in range(attempts):
        result = source()
        last = result["ip"]
        if last and last != previous_ip:
            return result
        sleep(min(2 ** attempt, 10))
    return {"ip": last, "is_tor": False, "raw": {}}


def rotate(settings, controller, count=None, interval=None, sleep=time.sleep, ip_source=None, relay_source=None, on_event=None):
    total = count or settings["rotation_count"]
    pause = interval or settings["rotation_interval"]
    relay_lookup = relay_source or (lambda ip: onionoo.lookup(ip, base_url=settings["onionoo_url"], timeout=settings["request_timeout"]))
    events = []
    previous_ip = ""
    for index in range(1, total + 1):
        event = RotationEvent(index=index, timestamp=now())
        try:
            if index > 1 or previous_ip:
                controller.new_identity()
                result = wait_for_new_exit(settings, previous_ip, sleep=sleep, ip_source=ip_source)
            else:
                result = (ip_source or (lambda: checks.check_via_tor(settings)))()
            event.exit_ip = result.get("ip", "")
            event.is_tor = bool(result.get("is_tor"))
            event.changed = bool(previous_ip) and event.exit_ip != previous_ip
            if event.exit_ip:
                relay = relay_lookup(event.exit_ip)
                event.relay = relay or {}
        except Exception as exc:
            event.error = str(exc)
        events.append(event)
        if on_event:
            on_event(event)
        previous_ip = event.exit_ip or previous_ip
        if index < total:
            sleep(pause)
    return events
