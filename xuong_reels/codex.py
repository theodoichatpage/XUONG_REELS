"""Gọi thẳng Codex (ChatGPT) trên máy: `codex exec` đăng nhập bằng tài khoản ChatGPT của bạn — không API trả phí,
không cần mở tab chatgpt.com hay extension. Câu lệnh gửi qua stdin, ảnh đính bằng -i, trả lời lấy từ -o."""
from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

from .nen import KHONG_CUA_SO, LoiNguoiDung, NguCanh

TOI_DA_GIAY = 20 * 60


def tim_codex() -> str | None:
    w = shutil.which("codex.cmd") or shutil.which("codex")
    if w:
        return w
    for p in (Path(os.environ.get("APPDATA", "")) / "npm" / "codex.cmd",
              Path.home() / "AppData" / "Roaming" / "npm" / "codex.cmd"):
        if p.is_file():
            return str(p)
    return None


def da_dang_nhap() -> bool:
    exe = tim_codex()
    if not exe:
        return False
    try:
        r = subprocess.run([exe, "login", "status"], capture_output=True, timeout=30, stdin=subprocess.DEVNULL,
                           creationflags=KHONG_CUA_SO)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0 and b"Logged in" in (r.stdout + r.stderr)


def hoi(cau_lenh: str, anh: list[Path], thu_muc: Path, ctx: NguCanh, ten: str = "codex") -> str:
    """Gửi câu lệnh + ảnh cho Codex, chờ trả lời (hủy được). Lưu nhật ký vào thu_muc/<ten>_nhat_ky.txt."""
    exe = tim_codex()
    if not exe:
        raise LoiNguoiDung("Không thấy Codex trên máy (cài: npm install -g @openai/codex, rồi codex login).")
    ra = thu_muc / f"{ten}_tra_loi.txt"
    ra.unlink(missing_ok=True)
    lenh = [exe, "exec", "--skip-git-repo-check", "--ephemeral", "-s", "read-only", "-C", str(thu_muc),
            "-o", str(ra)]
    for p in anh:
        lenh += ["-i", str(p)]
    lenh.append("-")
    with open(thu_muc / f"{ten}_nhat_ky.txt", "wb") as nk:
        p = subprocess.Popen(lenh, stdin=subprocess.PIPE, stdout=nk, stderr=subprocess.STDOUT,
                             creationflags=KHONG_CUA_SO)
        p.stdin.write(cau_lenh.encode("utf-8"))
        p.stdin.close()
        t0 = time.time()
        while p.poll() is None:
            if ctx.huy.is_set():
                p.kill()
                ctx.kiem_huy()
            if time.time() - t0 > TOI_DA_GIAY:
                p.kill()
                raise LoiNguoiDung("Codex không trả lời sau 20 phút.")
            ctx.tien_do(min(0.95, (time.time() - t0) / 120), f"Codex đang xem video… {time.time() - t0:.0f} giây")
            time.sleep(1)
    chu = ra.read_text(encoding="utf-8", errors="replace") if ra.is_file() else ""
    if p.returncode or not chu.strip():
        duoi = (thu_muc / f"{ten}_nhat_ky.txt").read_text(encoding="utf-8", errors="replace")[-500:]
        raise LoiNguoiDung(f"Codex lỗi (mã {p.returncode}):\n{duoi}")
    return chu
