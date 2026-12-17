"""Gọi LLM qua API chuẩn OpenAI (/v1/chat/completions) – dùng được với Ollama/LM Studio trên máy cá nhân,
và sau này với endpoint AI được công ty duyệt. Không cần thư viện ngoài.
Biến môi trường: AA_LLM_URL (vd http://localhost:11434/v1), AA_LLM_MODEL, AA_LLM_KEY (tùy chọn)."""
import json
import os
import urllib.parse
import urllib.request

from .verify import report, verify


def available() -> bool:
    return bool(os.environ.get("AA_LLM_URL"))


LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def check_url(url: str):
    """Chống lộ dữ liệu: chỉ cho gọi AI chạy trên chính máy này. Endpoint ngoài phải bật AA_LLM_ALLOW_REMOTE=1
    (chỉ khi endpoint đã được công ty duyệt)."""
    host = urllib.parse.urlparse(url).hostname or ""
    if host not in LOCAL_HOSTS and os.environ.get("AA_LLM_ALLOW_REMOTE") != "1":
        raise PermissionError(f"Chặn gọi AI ngoài máy ({host}). Chỉ cho phép localhost.")


def chat(messages, temperature=0.0) -> str:
    url = os.environ["AA_LLM_URL"].rstrip("/") + "/chat/completions"
    check_url(url)
    body = {"model": os.environ.get("AA_LLM_MODEL", "qwen2.5:14b"), "messages": messages, "temperature": temperature}
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    if os.environ.get("AA_LLM_KEY"):
        req.add_header("Authorization", "Bearer " + os.environ["AA_LLM_KEY"])
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def answer_with_verify(pack: str, fb, question="", max_retry=2):
    """Sinh -> kiểm chứng -> gửi lỗi lại cho AI sửa (tối đa max_retry lần). Trả (answer, result, so_lan)."""
    msgs = [{"role": "user", "content": pack}]
    for attempt in range(max_retry + 1):
        ans = chat(msgs)
        res = verify(ans, fb, question)
        if res["ok"]:
            return ans, res, attempt + 1
        msgs += [{"role": "assistant", "content": ans},
                 {"role": "user", "content": "Câu trả lời vi phạm quy tắc. Sửa lại TOÀN BỘ câu trả lời, chỉ dùng số "
                                             "trong FACTS và trích dẫn đúng FACT:\n" + report(res)}]
    return ans, res, max_retry + 1
