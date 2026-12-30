import stem
from stem import Signal
from stem.control import Controller


class TorError(RuntimeError):
    pass


class TorControl:
    def __init__(self, host="127.0.0.1", port=9051, password=""):
        self.host = host
        self.port = port
        self.password = password

    def connect(self):
        try:
            controller = Controller.from_port(address=self.host, port=self.port)
        except stem.SocketError as exc:
            raise TorError("cannot reach the Tor control port on {}:{} ({})".format(self.host, self.port, exc)) from exc
        try:
            if self.password:
                controller.authenticate(password=self.password)
            else:
                controller.authenticate()
        except stem.connection.AuthenticationFailure as exc:
            controller.close()
            raise TorError("Tor control authentication failed: {}".format(exc)) from exc
        return controller

    def version(self):
        controller = self.connect()
        try:
            return controller.get_version()
        finally:
            controller.close()

    def bootstrap(self):
        controller = self.connect()
        try:
            return controller.get_info("status/bootstrap-phase", default="unknown")
        finally:
            controller.close()

    def new_identity(self):
        controller = self.connect()
        try:
            controller.signal(Signal.NEWNYM)
            return True
        except stem.ControllerError as exc:
            raise TorError("NEWNYM failed: {}".format(exc)) from exc
        finally:
            controller.close()

    def circuits(self):
        controller = self.connect()
        try:
            raw = controller.get_info("circuit-status", default="")
        finally:
            controller.close()
        return [line.split()[0] for line in raw.splitlines() if line.strip()]

    def circuit_status(self):
        controller = self.connect()
        try:
            return [line for line in controller.get_info("circuit-status", default="").splitlines() if line.strip()]
        finally:
            controller.close()

    def exit_relays(self):
        exits = []
        for line in self.circuit_status():
            fields = line.split()
            for field in fields:
                if field.startswith("$") and "~" in field or field.startswith("$"):
                    fingerprint = field[1:].split("~")[0].split("=")[0]
                    if len(fingerprint) == 40 and fingerprint not in exits:
                        exits.append(fingerprint)
        return exits
