import requests


class OnionooError(RuntimeError):
    pass


def lookup(ip, base_url="https://onionoo.torproject.org/details", timeout=20, session=None):
    client = session or requests.Session()
    params = {"search": ip, "type": "relay", "fields": "nickname,fingerprint,or_addresses,exit_addresses,country,as_name,as_number,running,flags,observed_bandwidth"}
    try:
        response = client.get(base_url, params=params, timeout=timeout, headers={"User-Agent": "ip-tor-variable/1.0"})
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        raise OnionooError("Onionoo lookup failed: {}".format(exc)) from exc
    except ValueError as exc:
        raise OnionooError("Onionoo returned a non JSON body: {}".format(exc)) from exc
    relays = payload.get("relays") or []
    if not relays:
        return None
    relay = relays[0]
    addresses = relay.get("exit_addresses") or relay.get("or_addresses") or []
    return {
        "nickname": relay.get("nickname", ""),
        "fingerprint": relay.get("fingerprint", ""),
        "country": relay.get("country", ""),
        "as_name": relay.get("as_name", ""),
        "as_number": relay.get("as_number", ""),
        "running": relay.get("running", False),
        "is_exit": "Exit" in (relay.get("flags") or []),
        "bandwidth": relay.get("observed_bandwidth", 0),
        "addresses": addresses,
        "matches": any(address.split(":")[0] == ip for address in addresses),
    }
