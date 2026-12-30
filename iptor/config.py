import json
import os

DEFAULTS = {
    "tor_socks_host": "127.0.0.1",
    "tor_socks_port": 9050,
    "tor_control_host": "127.0.0.1",
    "tor_control_port": 9051,
    "control_password": "",
    "rotation_interval": 60,
    "rotation_count": 10,
    "min_seconds_between_newnym": 12,
    "check_url": "https://check.torproject.org/api/ip",
    "onionoo_url": "https://onionoo.torproject.org/details",
    "request_timeout": 20,
}

INTEGER_KEYS = ["tor_socks_port", "tor_control_port", "rotation_interval", "rotation_count", "min_seconds_between_newnym", "request_timeout"]
STRING_KEYS = ["tor_socks_host", "tor_control_host", "control_password", "check_url", "onionoo_url"]


class ConfigError(ValueError):
    pass


def load(path=None):
    settings = dict(DEFAULTS)
    if path and os.path.exists(path):
        with open(path, "r", encoding="utf-8") as handle:
            try:
                payload = json.load(handle)
            except ValueError as exc:
                raise ConfigError("config file is not valid JSON: {}".format(exc)) from exc
        if not isinstance(payload, dict):
            raise ConfigError("config file must contain a JSON object")
        settings.update(payload)
    return validate(settings)


def validate(settings):
    for key in INTEGER_KEYS:
        value = settings.get(key)
        if not isinstance(value, int) or isinstance(value, bool):
            raise ConfigError("{} must be an integer".format(key))
        if value <= 0:
            raise ConfigError("{} must be greater than zero".format(key))
    for key in STRING_KEYS:
        if not isinstance(settings.get(key), str):
            raise ConfigError("{} must be a string".format(key))
    if settings["rotation_interval"] < settings["min_seconds_between_newnym"]:
        raise ConfigError("rotation_interval must be at least min_seconds_between_newnym, Tor rate limits NEWNYM")
    if not 1 <= settings["tor_socks_port"] <= 65535 or not 1 <= settings["tor_control_port"] <= 65535:
        raise ConfigError("ports must be between 1 and 65535")
    return settings


def proxy_url(settings):
    return "socks5h://{}:{}".format(settings["tor_socks_host"], settings["tor_socks_port"])


def write_example(path):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(DEFAULTS, handle, indent=2)
        handle.write("\n")
    return path
