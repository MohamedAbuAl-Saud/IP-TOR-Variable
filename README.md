# IP-TOR-Variable

Rotate the Tor exit IP on demand and prove that every rotation actually happened: the tool asks Tor for a new identity, waits until the exit IP changes, confirms with the Tor Project's own check service that the traffic is going through Tor, and looks the exit node up in Onionoo so you know which relay you came out of and where it sits.

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![Tor](https://img.shields.io/badge/tor-0.4.8%2B-7d4698)
![License](https://img.shields.io/badge/license-MIT-green)

## What it does

| Command | What it proves |
| --- | --- |
| `iptor check` | The SOCKS port and control port answer, the bootstrap phase, the exit IP you are seen as, your direct IP, whether those two are the same (a leak), and whether the exit IP belongs to a real Tor exit relay |
| `iptor rotate` | Requests NEWNYM, polls until the exit IP really changes, records the new IP, the Tor flag and the exit relay for every rotation, and writes a JSON report |
| `iptor verify-exit IP` | Queries Onionoo for an IP and reports the relay nickname, fingerprint, country, autonomous system, bandwidth and whether it carries the Exit flag |
| `iptor config` | Shows the effective configuration with the control password masked, or writes an example config file |

## Why the extra verification matters

A script that sends `SIGNAL NEWNYM` and sleeps looks like it works. It often does not: Tor rate limits NEWNYM, circuits get reused, and a rotation that silently returns the same exit IP is a false sense of anonymity. This tool never assumes a rotation happened, it checks the address it is seen as before and after, and it fails loudly when the exit IP equals your direct IP.

## Requirements

- Python 3.9 or newer
- A running Tor daemon with the SOCKS port (default 9050) and the control port (default 9051) enabled
- A control port authentication method: cookie authentication (default on Debian and Kali) or a hashed password in `torrc`

A minimal `torrc` for the control port:

```
ControlPort 9051
CookieAuthentication 1
```

If you prefer a password instead:

```bash
tor --hash-password "your-control-password"
```

then put `HashedControlPassword 16:...` in `torrc` and the plain password in `control_password` in the config file.

## Installation

```bash
git clone https://github.com/MohamedAbuAl-Saud/IP-TOR-Variable.git
cd IP-TOR-Variable
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

Verify the setup before rotating anything:

```bash
python3 -m iptor check
```

```
tor socks    127.0.0.1:9050  reachable
tor control  127.0.0.1:9051  0.4.8.10
bootstrap    PROGRESS=100 TAG=done SUMMARY="Done"
exit ip      185.220.101.42  tor=True
direct ip    149.51.53.203
leak         no, the exit IP differs
exit relay   QuintexAirVPN3 de AS24961 myLoc managed IT AG exit=True matches=True
```

Rotate ten times, one minute apart, and keep the report:

```bash
python3 -m iptor rotate --count 10 --interval 60 --json-out reports/rotation.json
```

```
  #1   185.220.101.42   tor=True  changed=False QuintexAirVPN3 de (AS24961 myLoc managed IT AG)
  #2   171.25.193.78    tor=True  changed=True  DFRI2 se (AS198093 Foreningen for digitala fri- och rattigheter)
  #3   51.15.43.205     tor=True  changed=True  Quetzalcoatl nl (AS12876 ONLINE S.A.S.)

rotations 3  succeeded 3  failed 0  ip changes 2  unique exits 3  tor confirmed 3
```

Check a single address against the Tor directory:

```bash
python3 -m iptor verify-exit 204.8.96.141
```

```
ip           204.8.96.141
nickname     Quintex152
fingerprint  0008D9640FE4947F73E355F67E20C2D290BBC72C
country      us
autonomous   AS42 Quintex Alliance Consulting
exit flag    True
running      True
bandwidth    8962649 bytes/s observed
addresses    204.8.96.141
```

## Configuration

Copy `config.example.json` and edit what you need:

```json
{
  "tor_socks_port": 9050,
  "tor_control_port": 9051,
  "control_password": "",
  "rotation_interval": 60,
  "rotation_count": 10,
  "min_seconds_between_newnym": 12
}
```

`rotation_interval` cannot be lower than `min_seconds_between_newnym`, because Tor ignores NEWNYM requests that arrive too close together and the tool refuses a configuration that would produce fake rotations.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Everything checked out |
| 1 | Bad configuration, or one or more rotations failed |
| 2 | Tor is not reachable on the SOCKS or control port |
| 3 | Leak detected: the exit IP equals your direct IP |
| 4 | The exit IP is not a known Tor relay |
| 5 | The relay exists but does not carry the Exit flag |

## Screenshots

Real output of `verify-exit` against a live exit relay:

![Verify exit](docs/screenshots/verify-exit.png)

`check` on a machine where Tor is not running, showing the failure path instead of a fake success:

![Check without Tor](docs/screenshots/check.png)

Test suite:

![Tests](docs/screenshots/tests.png)

## Project layout

```
iptor/
  cli.py           command line, exit codes
  config.py        defaults, validation, proxy URL
  tor_control.py   stem controller: authenticate, NEWNYM, circuits
  checks.py        IP checks through Tor, direct IP, leak report
  onionoo.py       exit relay lookup in the Tor directory
  rotation.py      rotation loop with real change verification
  report.py        console table and JSON report
tests/             unit tests with fake controllers and sessions
legacy/            the original single file script this project started from
```

## Tests

```bash
python3 -m pytest tests -v
```

The tests never touch a real Tor daemon: they inject a fake controller, a fake HTTP session and a fake IP source, then assert that rotations are verified, that a repeated IP is retried, that errors are recorded instead of raised, and that a leak is detected.

## Legal and safety

Tor is legal in most countries and this tool only talks to your own local Tor daemon. Use it for privacy, research and testing on systems you own. It does not make you anonymous by itself: browser fingerprinting, logins, cookies and DNS leaks outside the proxy still identify you. Do not use it to attack systems or to evade the law.

## License

MIT, see [LICENSE](LICENSE).

## Author

Mohamed Abu Al-Saud Izzat
Telegram: @A_Y_TR

## Copyright

© 2026 Mohamed Abu Al-Saud Izzat. All rights reserved.
