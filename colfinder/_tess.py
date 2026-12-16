"""Tìm tesseract.exe trên Windows (cài bản UB Mannheim) hoặc qua biến môi trường TESSERACT_CMD."""
import os
import shutil


def setup():
    import pytesseract
    cmd = os.environ.get("TESSERACT_CMD") or shutil.which("tesseract")
    if not cmd:
        for p in (r"C:\Program Files\Tesseract-OCR\tesseract.exe", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
                  os.path.expanduser(r"~\AppData\Local\Programs\Tesseract-OCR\tesseract.exe"),
                  os.path.join(os.path.dirname(__file__), "..", "tools", "Tesseract-OCR", "tesseract.exe")):
            if os.path.exists(p):
                cmd = p
                break
    if not cmd:
        raise SystemExit("Chưa cài Tesseract. Xem HUONG_DAN_CAI_DAT.md (mục OCR).")
    pytesseract.pytesseract.tesseract_cmd = cmd
    return pytesseract
