from __future__ import annotations

import hashlib
import hmac
import http.server
import json
import secrets
import socket
import threading
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable

from .unified_backup import MAX_BUNDLE_BYTES, validate_bundle

PORT_MIN = 45820
PORT_MAX = 45890
MAX_FAILED_PINS = 5


def local_lan_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("10.255.255.255", 1))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def generate_pin() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def pin_token(pin: str, nonce: str) -> str:
    return hmac.new(pin.encode("utf-8"), f"pestinha-plus:{nonce}".encode("utf-8"), hashlib.sha256).hexdigest()


def pairing_uri(host: str, port: int, pin: str, mode: str = "teleport", role: str = "receive") -> str:
    q = urllib.parse.urlencode({"host": host, "port": str(port), "pin": pin, "mode": mode, "role": role})
    return f"pestinha://sync?{q}"


def parse_pairing_input(text: str) -> dict:
    raw = str(text or "").strip()
    if raw.startswith("pestinha://"):
        parsed = urllib.parse.urlparse(raw)
        qs = urllib.parse.parse_qs(parsed.query)
        host = (qs.get("host") or [""])[0].strip()
        port = int((qs.get("port") or ["0"])[0])
        pin = (qs.get("pin") or [""])[0].strip()
        mode = (qs.get("mode") or ["teleport"])[0].strip()
        role = (qs.get("role") or ["receive"])[0].strip()
        return {"host": host, "port": port, "pin": pin, "mode": mode, "role": role}
    parts = raw.split()
    host_port = parts[0] if parts else ""
    pin = parts[1] if len(parts) > 1 else ""
    if ":" in host_port:
        host, port_s = host_port.rsplit(":", 1)
        return {"host": host.strip(), "port": int(port_s), "pin": pin.strip(), "mode": "teleport", "role": "receive"}
    raise ValueError("Informe `IP:PORTA` ou a URI `pestinha://sync?...`.")


class LanSyncServer:

    def __init__(
        self,
        device_name: str = "Pestinha+",
        mode: str = "teleport",
        role: str = "receive",
        on_receive: Callable[[dict, str], None] | None = None,
        bundle_provider: Callable[[], dict] | None = None,
        bind_host: str = "0.0.0.0",
        timeout_seconds: int = 300,
        pin: str | None = None,
    ):
        self.device_name = device_name
        self.mode = "sync" if mode == "sync" else "teleport"
        self.role = "send" if role == "send" else "receive"
        self.on_receive = on_receive
        self.bundle_provider = bundle_provider
        self.bind_host = bind_host
        self.timeout_seconds = max(30, int(timeout_seconds))
        self.pin = pin or generate_pin()
        self.nonce = secrets.token_hex(8)
        self.host = "127.0.0.1" if bind_host == "127.0.0.1" else local_lan_ip()
        self.port: int = 0
        self.failed_attempts = 0
        self.completed = False
        self.last_error = ""
        self._httpd: http.server.ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()

    def start(self) -> dict:
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                return

            def _send_json(self, code: int, obj: dict):
                payload = json.dumps(obj).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def _check_auth(self) -> bool:
                with outer._lock:
                    if outer.failed_attempts >= MAX_FAILED_PINS:
                        self._send_json(429, {"error": "PIN bloqueado por excesso de tentativas."})
                        return False
                supplied_pin = (self.headers.get("X-Pestinha-Pin") or "").strip()
                supplied_tok = (self.headers.get("X-Pestinha-Token") or "").strip()
                expected_tok = pin_token(outer.pin, outer.nonce)
                ok = hmac.compare_digest(supplied_pin, outer.pin) or (
                    bool(supplied_tok) and hmac.compare_digest(supplied_tok, expected_tok)
                )
                if not ok:
                    with outer._lock:
                        outer.failed_attempts += 1
                    self._send_json(403, {"error": "PIN inválido."})
                    return False
                return True

            def do_GET(self):
                if self.path == "/ping":
                    self._send_json(200, {
                        "app": "pestinha-plus",
                        "device": outer.device_name,
                        "mode": outer.mode,
                        "role": outer.role,
                        "nonce": outer.nonce,
                    })
                    return
                if self.path == "/bundle":
                    if outer.role != "send" or outer.bundle_provider is None:
                        self._send_json(405, {"error": "Servidor está aguardando recebimento, não envio."})
                        return
                    if not self._check_auth():
                        return
                    try:
                        bundle = outer.bundle_provider()
                        outer.completed = True
                        self._send_json(200, {"ok": True, "mode": outer.mode, "bundle": bundle})
                    except Exception as exc:
                        outer.last_error = str(exc)
                        self._send_json(500, {"error": str(exc)})
                    return
                self._send_json(404, {"error": "Endpoint não encontrado."})

            def do_POST(self):
                if self.path != "/transfer":
                    self._send_json(404, {"error": "Endpoint não encontrado."})
                    return
                if outer.role != "receive":
                    self._send_json(405, {"error": "Servidor configurado para envio."})
                    return
                if not self._check_auth():
                    return
                length = int(self.headers.get("Content-Length") or "0")
                if length <= 0 or length > MAX_BUNDLE_BYTES:
                    self._send_json(413, {"error": "Pacote inválido ou maior que 12 MB."})
                    return
                try:
                    raw = self.rfile.read(length).decode("utf-8")
                    envelope = json.loads(raw)
                    mode = "sync" if envelope.get("mode") == "sync" else "teleport"
                    bundle = validate_bundle(envelope.get("bundle", envelope))
                    if outer.on_receive is not None:
                        outer.on_receive(bundle, mode)
                    outer.completed = True
                    self._send_json(200, {"ok": True, "mode": mode, "pet_id": bundle["pet_id"]})
                except Exception as exc:
                    outer.last_error = str(exc)
                    self._send_json(400, {"error": str(exc)})

        for candidate_port in range(PORT_MIN, PORT_MAX + 1):
            try:
                self._httpd = http.server.ThreadingHTTPServer((self.bind_host, candidate_port), Handler)
                self.port = candidate_port
                break
            except OSError:
                continue
        if self._httpd is None:
            self._httpd = http.server.ThreadingHTTPServer((self.bind_host, 0), Handler)
            self.port = int(self._httpd.server_address[1])

        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        self._timer = threading.Timer(self.timeout_seconds, self.stop)
        self._timer.daemon = True
        self._timer.start()
        return self.info()

    def info(self) -> dict:
        return {
            "host": self.host,
            "port": self.port,
            "pin": self.pin,
            "mode": self.mode,
            "role": self.role,
            "uri": pairing_uri(self.host, self.port, self.pin, self.mode, self.role),
            "completed": self.completed,
        }

    def stop(self):
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:
                pass
            self._httpd = None


def send_bundle_to_peer(host: str, port: int, pin: str, bundle: dict, mode: str = "teleport", timeout: float = 15.0) -> dict:
    base = f"http://{host}:{int(port)}"
    ping_req = urllib.request.Request(f"{base}/ping", method="GET")
    with urllib.request.urlopen(ping_req, timeout=timeout) as resp:
        meta = json.loads(resp.read().decode("utf-8"))
    if meta.get("app") != "pestinha-plus":
        raise ValueError("Dispositivo de destino não é um Pestinha+.")
    nonce = str(meta.get("nonce", ""))
    payload = json.dumps({"mode": mode, "bundle": bundle}).encode("utf-8")
    req = urllib.request.Request(
        f"{base}/transfer",
        data=payload,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "X-Pestinha-Pin": str(pin).strip(),
            "X-Pestinha-Token": pin_token(str(pin).strip(), nonce),
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def pull_bundle_from_peer(host: str, port: int, pin: str, timeout: float = 15.0) -> dict:
    base = f"http://{host}:{int(port)}"
    with urllib.request.urlopen(f"{base}/ping", timeout=timeout) as resp:
        meta = json.loads(resp.read().decode("utf-8"))
    if meta.get("app") != "pestinha-plus":
        raise ValueError("Dispositivo de origem não é um Pestinha+.")
    nonce = str(meta.get("nonce", ""))
    req = urllib.request.Request(
        f"{base}/bundle",
        headers={
            "X-Pestinha-Pin": str(pin).strip(),
            "X-Pestinha-Token": pin_token(str(pin).strip(), nonce),
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    data["bundle"] = validate_bundle(data["bundle"])
    return data


_QR_VERSIONS_L = [
    (1, 21, 19, 7, ()),
    (2, 25, 34, 10, (6, 18)),
    (3, 29, 55, 15, (6, 22)),
    (4, 33, 80, 20, (6, 26)),
    (5, 37, 108, 26, (6, 30)),
    (6, 41, 136, 18, (6, 34)),
]

_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    return 0 if a == 0 or b == 0 else _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_encode(data: list[int], ec_len: int) -> list[int]:
    gen = [1]
    for i in range(ec_len):
        nxt = [0] * (len(gen) + 1)
        for j, c in enumerate(gen):
            nxt[j] ^= c
            nxt[j + 1] ^= _gf_mul(c, _GF_EXP[i])
        gen = nxt
    rem = list(data) + [0] * ec_len
    for i in range(len(data)):
        coef = rem[i]
        if coef:
            for j in range(1, len(gen)):
                rem[i + j] ^= _gf_mul(gen[j], coef)
    return rem[len(data):]


def _format_bits_l(mask: int) -> int:
    data = (0b01 << 3) | (mask & 0b111)
    rem = data << 10
    for i in range(4, -1, -1):
        if rem & (1 << (i + 10)):
            rem ^= 0b10100110111 << i
    return ((data << 10) | rem) ^ 0b101010000010010


def encode_qr_matrix(text: str) -> list[list[bool]]:
    raw = text.encode("utf-8")
    chosen = None
    for spec in _QR_VERSIONS_L:
        cap = spec[2] - 2
        if len(raw) <= cap:
            chosen = spec
            break
    if chosen is None:
        raise ValueError("Texto excede a capacidade máxima do QR Code compacto (134 bytes).")

    version, size, total_data, ec_len, aligns = chosen
    bits: list[int] = []

    def push(val: int, width: int):
        for shift in range(width - 1, -1, -1):
            bits.append((val >> shift) & 1)

    push(0b0100, 4)
    push(len(raw), 8)
    for b in raw:
        push(b, 8)
    push(0, min(4, total_data * 8 - len(bits)))
    while len(bits) % 8:
        bits.append(0)
    codewords = [
        sum(bits[i + k] << (7 - k) for k in range(8))
        for i in range(0, len(bits), 8)
    ]
    pad_bytes = (0xEC, 0x11)
    idx = 0
    while len(codewords) < total_data:
        codewords.append(pad_bytes[idx % 2])
        idx += 1

    if version == 6:
        b1, b2 = codewords[:68], codewords[68:]
        e1, e2 = _rs_encode(b1, ec_len), _rs_encode(b2, ec_len)
        stream = [x for pair in zip(b1, b2) for x in pair] + [x for pair in zip(e1, e2) for x in pair]
    else:
        stream = codewords + _rs_encode(codewords, ec_len)

    mat = [[False] * size for _ in range(size)]
    reserved = [[False] * size for _ in range(size)]

    def set_mod(r: int, c: int, val: bool, is_func: bool = True):
        if 0 <= r < size and 0 <= c < size:
            mat[r][c] = val
            if is_func:
                reserved[r][c] = True

    def place_finder(r0: int, c0: int):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if 0 <= r < size and 0 <= c < size:
                    in_outer = 0 <= dr <= 6 and 0 <= dc <= 6
                    on_border = dr in (0, 6) or dc in (0, 6)
                    in_core = 2 <= dr <= 4 and 2 <= dc <= 4
                    set_mod(r, c, in_outer and (on_border or in_core), True)

    place_finder(0, 0)
    place_finder(0, size - 7)
    place_finder(size - 7, 0)

    for i in range(8, size - 8):
        set_mod(6, i, i % 2 == 0, True)
        set_mod(i, 6, i % 2 == 0, True)

    for ar in aligns:
        for ac in aligns:
            if reserved[ar][ac]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    set_mod(ar + dr, ac + dc, max(abs(dr), abs(dc)) != 1, True)

    for i in range(9):
        if i != 6:
            reserved[8][i] = True
            reserved[i][8] = True
    for i in range(8):
        reserved[8][size - 1 - i] = True
        reserved[size - 1 - i][8] = True
    set_mod(size - 8, 8, True, True)

    data_bits = [(byte >> shift) & 1 for byte in stream for shift in range(7, -1, -1)]
    bit_i = 0
    upward = True
    mask = 0
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not reserved[r][c]:
                    b = data_bits[bit_i] if bit_i < len(data_bits) else 0
                    bit_i += 1
                    if (r + c) % 2 == 0:
                        b ^= 1
                    mat[r][c] = bool(b)
        upward = not upward
        col -= 2

    fmt = _format_bits_l(mask)
    fmt_coords_1 = [(8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8), (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)]
    fmt_coords_2 = [(size - 1, 8), (size - 2, 8), (size - 3, 8), (size - 4, 8), (size - 5, 8), (size - 6, 8), (size - 7, 8),
                    (8, size - 8), (8, size - 7), (8, size - 6), (8, size - 5), (8, size - 4), (8, size - 3), (8, size - 2), (8, size - 1)]
    for i in range(15):
        v = bool((fmt >> (14 - i)) & 1)
        r1, c1 = fmt_coords_1[i]
        r2, c2 = fmt_coords_2[i]
        mat[r1][c1] = v
        mat[r2][c2] = v

    return mat
