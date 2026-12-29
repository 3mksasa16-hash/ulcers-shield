"""Direct local LAN HTTP; standard MicroPython socket/network modules only."""
try:
    import ujson as json
except ImportError:
    import json
import socket
import time


class WiFiLink:
    def __init__(self, ssid, password, timeout_ms=10000):
        import network
        self.wlan = network.WLAN(network.STA_IF)
        self.ssid = ssid
        self.password = password
        self.timeout_ms = timeout_ms
        self.connecting = False
        self.connect_started_ms = None

    def connect(self):
        if self.wlan.isconnected():
            self.connecting = False
            return True
        if not self.wlan.active():
            self.wlan.active(True)
        now = time.ticks_ms()
        if not self.connecting:
            self.wlan.connect(self.ssid, self.password)
            self.connect_started_ms = now
            self.connecting = True
        elif time.ticks_diff(now, self.connect_started_ms) >= self.timeout_ms:
            self.wlan.disconnect()
            self.wlan.active(False)
            self.connecting = False
        return False

    def rssi(self):
        try:
            return self.wlan.status("rssi")
        except (OSError, ValueError):
            return None


class HTTPTransport:
    def __init__(self, host, port, device_id, session_id, timeout_seconds=10):
        if not host or host in ("localhost", "127.0.0.1"):
            raise ValueError("Set the backend computer LAN address, not localhost")
        self.host = host
        self.port = port
        self.path = "/api/v1/devices/" + device_id + "/telemetry?session_id=" + session_id
        self.timeout_seconds = timeout_seconds

    def post(self, packet):
        body = json.dumps(packet).encode("utf-8")
        header = ("POST " + self.path + " HTTP/1.1\r\nHost: " + self.host + ":" + str(self.port)
                  + "\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: " + str(len(body)) + "\r\n\r\n").encode("ascii")
        address = socket.getaddrinfo(self.host, self.port, 0, socket.SOCK_STREAM)[0][-1]
        sock = socket.socket()
        try:
            sock.settimeout(self.timeout_seconds)
            sock.connect(address)
            data = header + body
            # MicroPython write() handles short writes; send() is checked explicitly
            # here to make the same implementation host-testable.
            sent = 0
            while sent < len(data):
                count = sock.send(data[sent:])
                if count <= 0:
                    raise OSError("Connection closed during packet send")
                sent += count
            response = b""
            while True:
                chunk = sock.recv(1024)
                if not chunk:
                    break
                response += chunk
                if len(response) > 65536:
                    raise OSError("Oversized backend response")
            parts = response.split(b"\r\n\r\n", 1)
            status_line = parts[0].split(b"\r\n", 1)[0].split()
            if len(status_line) < 2 or not status_line[0].startswith(b"HTTP/"):
                raise OSError("Invalid HTTP response")
            return int(status_line[1]), parts[1].decode("utf-8") if len(parts) == 2 else ""
        finally:
            sock.close()


def parse_server_url(server_url):
    """Parse the configured local HTTP origin for the small socket-only client."""
    if not isinstance(server_url, str) or not server_url.startswith("http://"):
        raise ValueError("SERVER_URL must be a local-LAN http://IPv4:port origin")
    remainder = server_url[7:]
    authority = remainder.split("/", 1)[0]
    if "/" in remainder:
        raise ValueError("SERVER_URL must be an origin without a path")
    if not authority or "@" in authority:
        raise ValueError("SERVER_URL must not contain credentials or a path")
    if ":" in authority:
        host, port_text = authority.rsplit(":", 1)
        try:
            port = int(port_text)
        except ValueError as exc:
            raise ValueError("SERVER_URL port must be an integer") from exc
    else:
        host, port = authority, 80
    if not host or host in ("localhost", "127.0.0.1") or not 1 <= port <= 65535:
        raise ValueError("Set a reachable backend LAN IPv4 address and valid port")
    return host, port
