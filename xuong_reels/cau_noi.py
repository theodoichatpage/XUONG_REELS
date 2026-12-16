"""Cầu nối với extension "Xưởng Reels – ChatGPT" trong Chrome: Xưởng mở một cổng trên máy (127.0.0.1), extension
trên tab chatgpt.com hỏi việc, dán câu lệnh + ảnh, gửi, chờ ChatGPT trả lời rồi gửi trả lời về Xưởng.
Không dùng API trả phí: ChatGPT chạy trên web bằng tài khoản của bạn."""
from __future__ import annotations

import base64
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import PHIEN_BAN
from .extension import ban_di_kem

CONG = 47321


class CauNoi:
    def __init__(self, nhan_tra_loi, log):
        """nhan_tra_loi(ma, chu) gọi ở luồng của cầu nối; log(s)."""
        self.viec: dict[str, dict] = {}            # ma → {cau_lenh, anh[Path], giao_luc}
        self.nhan_tra_loi = nhan_tra_loi
        self.log = log
        self.lan_cuoi_ext = 0.0
        self.ban_ext = ""
        self.srv = None

    # --------------------------------------------------------- phía Xưởng
    def giao(self, ma: str, cau_lenh: str, anh: list[Path]):
        self.viec[ma] = {"cau_lenh": cau_lenh, "anh": [Path(p) for p in anh], "giao_luc": 0.0}

    def rut(self, ma: str):
        self.viec.pop(ma, None)

    def ext_dang_ket_noi(self) -> bool:
        return time.time() - self.lan_cuoi_ext < 15

    def bat_dau(self) -> bool:
        cau = self

        class XuLy(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _tra(self, code: int, d: dict):
                b = json.dumps(d, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Private-Network", "true")
                self.send_header("X-Xuong-Ext", ban_di_kem())
                self.send_header("Access-Control-Expose-Headers", "X-Xuong-Ext")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_OPTIONS(self):
                self.send_response(204)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Private-Network", "true")
                self.end_headers()

            def do_GET(self):
                u = urlparse(self.path)
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                cau.lan_cuoi_ext = time.time()
                cau.ban_ext = q.get("ext", cau.ban_ext)
                if u.path == "/ping":
                    return self._tra(200, {"xuong": PHIEN_BAN})
                if u.path == "/viec":
                    ma = q.get("ma")
                    for m, x in list(cau.viec.items()):
                        if (ma and m == ma) or (not ma and time.time() - x["giao_luc"] > 900):
                            x["giao_luc"] = time.time()
                            anh = [{"ten": p.name, "b64": base64.b64encode(p.read_bytes()).decode("ascii")}
                                   for p in x["anh"] if p.is_file()]
                            cau.log(f"Extension nhận việc {m} (gửi ChatGPT).")
                            return self._tra(200, {"ma": m, "cau_lenh": x["cau_lenh"], "anh": anh})
                    return self._tra(200, {})
                return self._tra(404, {})

            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                try:
                    d = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
                except ValueError:
                    return self._tra(400, {"loi": "JSON hỏng"})
                cau.lan_cuoi_ext = time.time()
                u = urlparse(self.path)
                if u.path == "/tra_loi" and d.get("ma") in cau.viec:
                    cau.viec.pop(d["ma"], None)
                    threading.Thread(target=cau.nhan_tra_loi, args=(d["ma"], str(d.get("chu") or "")),
                                     daemon=True).start()
                    return self._tra(200, {"ok": True})
                if u.path == "/bao":
                    cau.log(f"Extension: {d.get('ma', '')} {d.get('chu', '')}")
                    if d.get("loi") and d.get("ma") in cau.viec:
                        cau.viec[d["ma"]]["giao_luc"] = 0.0      # cho phép giao lại
                    return self._tra(200, {"ok": True})
                return self._tra(404, {})

        try:
            self.srv = ThreadingHTTPServer(("127.0.0.1", CONG), XuLy)
        except OSError:
            self.log(f"Cổng {CONG} đang bận (đã mở một Xưởng khác?) — không tự gửi ChatGPT được; dùng Chép câu lệnh.")
            return False
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return True

    def dung(self):
        if self.srv:
            self.srv.shutdown()
