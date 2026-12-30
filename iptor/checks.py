import requests


class CheckError(RuntimeError):
    pass


def fetch_ip(url, proxy=None, timeout=20, session=None):
    client = session or requests.Session()
    proxies = {"http": proxy, "https": proxy} if proxy else None
    try:
        response = client.get(url, proxies=proxies, timeout=timeout, headers={"User-Agent": "ip-tor-variable/1.0"})
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        raise CheckError("IP check failed: {}".format(exc)) from exc
    except ValueError as exc:
        raise CheckError("IP check returned a non JSON body: {}".format(exc)) from exc
    if "IP" not in payload:
        raise CheckError("IP check response has no IP field")
    return {"ip": payload["IP"], "is_tor": bool(payload.get("IsTor")), "raw": payload}


def check_via_tor(settings, session=None):
    from .config import proxy_url

    return fetch_ip(settings["check_url"], proxy=proxy_url(settings), timeout=settings["request_timeout"], session=session)


def direct_ip(settings, session=None):
    return fetch_ip(settings["check_url"], proxy=None, timeout=settings["request_timeout"], session=session)


def socks_probe(settings):
    import socket

    try:
        with socket.create_connection((settings["tor_socks_host"], settings["tor_socks_port"]), timeout=5):
            return True
    except OSError:
        return False


def leak_report(exit_ip, direct_ip_value):
    return {
        "exit_ip": exit_ip,
        "direct_ip": direct_ip_value,
        "leaked": bool(exit_ip) and exit_ip == direct_ip_value,
        "changed": bool(exit_ip) and exit_ip != direct_ip_value,
    }
