import json

import pytest

from iptor import checks, config, onionoo, report, rotation


def test_defaults_are_valid():
    settings = config.load(None)
    assert settings["tor_socks_port"] == 9050
    assert settings["rotation_interval"] >= settings["min_seconds_between_newnym"]


def test_config_file_overrides_defaults(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"rotation_count": 3, "tor_socks_port": 9150}), encoding="utf-8")
    settings = config.load(str(path))
    assert settings["rotation_count"] == 3
    assert settings["tor_socks_port"] == 9150
    assert settings["check_url"].startswith("https://")


def test_invalid_config_is_rejected(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"tor_socks_port": "9050"}), encoding="utf-8")
    with pytest.raises(config.ConfigError):
        config.load(str(path))
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(config.ConfigError):
        config.load(str(path))


def test_interval_below_newnym_limit_is_rejected():
    with pytest.raises(config.ConfigError):
        config.validate(dict(config.DEFAULTS, rotation_interval=5, min_seconds_between_newnym=12))


def test_proxy_url_shape():
    settings = config.load(None)
    assert config.proxy_url(settings) == "socks5h://127.0.0.1:9050"


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise checks.requests.HTTPError("status {}".format(self.status_code))

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def get(self, url, proxies=None, timeout=None, headers=None, params=None):
        self.calls.append({"url": url, "proxies": proxies, "params": params})
        return FakeResponse(self.payload)


def test_fetch_ip_reads_payload():
    session = FakeSession({"IP": "185.220.101.1", "IsTor": True})
    result = checks.fetch_ip("https://check.torproject.org/api/ip", session=session)
    assert result["ip"] == "185.220.101.1"
    assert result["is_tor"] is True


def test_fetch_ip_rejects_missing_field():
    session = FakeSession({"IsTor": False})
    with pytest.raises(checks.CheckError):
        checks.fetch_ip("https://check.torproject.org/api/ip", session=session)


def test_leak_report_detects_same_ip():
    leaked = checks.leak_report("1.1.1.1", "1.1.1.1")
    assert leaked["leaked"] is True
    assert leaked["changed"] is False
    clean = checks.leak_report("185.220.101.1", "149.51.53.203")
    assert clean["leaked"] is False
    assert clean["changed"] is True


def test_onionoo_lookup_parses_relay():
    payload = {"relays": [{
        "nickname": "Quintex152", "fingerprint": "0008D9640FE4947F73E355F67E20C2D290BBC72C",
        "or_addresses": ["204.8.96.141:444"], "exit_addresses": ["204.8.96.141"],
        "country": "us", "as_name": "Quintex Alliance Consulting", "as_number": "AS42",
        "running": True, "flags": ["Exit", "Fast"], "observed_bandwidth": 8962649,
    }]}
    relay = onionoo.lookup("204.8.96.141", session=FakeSession(payload))
    assert relay["nickname"] == "Quintex152"
    assert relay["is_exit"] is True
    assert relay["matches"] is True


def test_onionoo_lookup_returns_none_for_unknown_ip():
    assert onionoo.lookup("203.0.113.9", session=FakeSession({"relays": []})) is None


class FakeController:
    def __init__(self):
        self.calls = 0

    def new_identity(self):
        self.calls += 1
        return True


def test_rotation_verifies_each_new_exit():
    settings = config.load(None)
    ips = iter([{"ip": "10.0.0.1", "is_tor": True}, {"ip": "10.0.0.2", "is_tor": True}, {"ip": "10.0.0.3", "is_tor": True}])
    events = rotation.rotate(
        settings, FakeController(), count=3, interval=1,
        sleep=lambda seconds: None,
        ip_source=lambda: next(ips),
        relay_source=lambda ip: {"nickname": "relay-" + ip, "country": "nl"},
    )
    assert [event.exit_ip for event in events] == ["10.0.0.1", "10.0.0.2", "10.0.0.3"]
    assert events[1].changed is True
    assert events[0].changed is False
    assert events[2].relay["country"] == "nl"


def test_rotation_waits_when_ip_does_not_change():
    settings = config.load(None)
    sequence = [{"ip": "10.0.0.1", "is_tor": True}, {"ip": "10.0.0.1", "is_tor": True}, {"ip": "10.0.0.9", "is_tor": True}]
    state = {"index": 0}

    def source():
        value = sequence[min(state["index"], len(sequence) - 1)]
        state["index"] += 1
        return value

    events = rotation.rotate(settings, FakeController(), count=2, interval=1, sleep=lambda seconds: None,
                             ip_source=source, relay_source=lambda ip: {})
    assert events[1].exit_ip == "10.0.0.9"
    assert events[1].changed is True


def test_rotation_records_errors_instead_of_raising():
    settings = config.load(None)

    def failing():
        raise RuntimeError("control port gone")

    events = rotation.rotate(settings, FakeController(), count=1, sleep=lambda seconds: None,
                             ip_source=failing, relay_source=lambda ip: {})
    assert events[0].error == "control port gone"


def test_report_summary_counts():
    settings = config.load(None)
    events = [
        rotation.RotationEvent(index=1, timestamp="t1", exit_ip="1.1.1.1", is_tor=True, changed=False),
        rotation.RotationEvent(index=2, timestamp="t2", exit_ip="2.2.2.2", is_tor=True, changed=True),
        rotation.RotationEvent(index=3, timestamp="t3", error="boom"),
    ]
    payload = report.build_report(events, settings)
    assert payload["summary"]["total_rotations"] == 3
    assert payload["summary"]["failed"] == 1
    assert payload["summary"]["ip_changes"] == 1
    assert payload["summary"]["unique_exit_ips"] == 2
    assert payload["tool"] == "ip-tor-variable"


def test_report_writes_json(tmp_path):
    settings = config.load(None)
    events = [rotation.RotationEvent(index=1, timestamp="t1", exit_ip="1.1.1.1", is_tor=True)]
    target = tmp_path / "out" / "rotation.json"
    report.write_json(report.build_report(events, settings), str(target))
    loaded = json.loads(target.read_text(encoding="utf-8"))
    assert loaded["events"][0]["exit_ip"] == "1.1.1.1"
