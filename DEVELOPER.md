# Developer guide

How the tool is built, file by file, and how to add a check.

## Flow

The tool talks to Tor in two places: the SOCKS port (9050) that carries the traffic, and the control port (9051) that accepts a request for a new identity. It never assumes a rotation happened: it asks which address it appears as before and after, retries until the address really changes, and looks the exit relay up in the Tor directory.

## Files

### `iptor/config.py`

Defaults and validation. It reads a JSON file when one is passed, checks that the ports are numbers, and refuses any `rotation_interval` shorter than `min_seconds_between_newnym`, because Tor rate limits NEWNYM and a shorter interval would produce a report full of rotations that never happened.

### `iptor/tor_control.py`

A thin wrapper around `stem`: connect to the control port, authenticate with a cookie or a password, read the Tor version and bootstrap phase, send `Signal.NEWNYM`, and read the circuit list. Every failure becomes a `TorError` with a readable message.

### `iptor/checks.py`

Asks `check.torproject.org/api/ip` through the SOCKS proxy and returns the address and the Tor flag. `direct_ip` asks the same service without the proxy, and `leak_report` compares the two: if they match, the traffic is not going through Tor.

### `iptor/onionoo.py`

Queries the Tor directory for an address and returns the relay nickname, fingerprint, country, autonomous system, whether it is running and whether it carries the Exit flag. This is what lets the tool say which relay it came out of instead of only that the address changed.

### `iptor/rotation.py`

The rotation loop. For each round it requests a new identity, waits for the address to change (`wait_for_new_exit` retries with growing delays), records the event, and looks the relay up. Errors are recorded on the event instead of stopping the loop.

### `iptor/report.py`

Prints one line per rotation, summarises the run (succeeded, failed, address changes, unique addresses, Tor confirmed) and writes the full JSON report.

### `iptor/cli.py`

Four commands with explicit exit codes: 0 for a clean run, 1 for a bad configuration or a failed rotation, 2 when Tor is unreachable, 3 for a leak, 4 when the address is not a known relay, 5 when the relay has no Exit flag.

### `tests/`

The tests never touch a real Tor daemon: a fake controller, a fake HTTP session and a controlled address source are injected. They assert that rotations are verified, that a repeated address triggers a retry, that errors are recorded, that a leak is detected, and that the Onionoo parsing works.

### `legacy/`

The original single file script and its install script, kept for reference.

## Adding a check

1. If it needs the network, add it to `checks.py` as a function returning a dict or raising `CheckError`.
2. If it needs Tor itself, add a method to `tor_control.py`.
3. Wire it into `cmd_check` in `cli.py` and pick the exit code that fits.
4. Add a test using a fake session or a fake controller.
