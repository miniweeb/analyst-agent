import socket

import pytest

from analyst import llm


def test_guard_chan_ket_noi_ngoai():
    with pytest.raises(RuntimeError):
        socket.create_connection(("8.8.8.8", 53), timeout=1)


def test_llm_chan_endpoint_ngoai(monkeypatch):
    monkeypatch.delenv("AA_LLM_ALLOW_REMOTE", raising=False)
    with pytest.raises(PermissionError):
        llm.check_url("https://api.example.com/v1/chat/completions")
    llm.check_url("http://localhost:11434/v1/chat/completions")
