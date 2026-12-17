import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import socket

import pytest

_orig_connect = socket.socket.connect


def _guard(self, addr):
    host = addr[0] if isinstance(addr, tuple) else addr
    if host not in ("127.0.0.1", "localhost", "::1") and not str(host).startswith("/"):
        raise RuntimeError(f"Kết nối ra ngoài bị chặn trong test: {addr}")
    return _orig_connect(self, addr)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """Mọi test chạy với mạng ngoài bị chặn: chứng minh công cụ không gửi dữ liệu ra ngoài."""
    monkeypatch.setattr(socket.socket, "connect", _guard)
