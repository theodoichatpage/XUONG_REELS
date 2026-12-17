"""Nền tảng chung: thư mục, ngôn ngữ, FFmpeg (đọc / ghi khung, tiếng, thông tin video), lỗi cho người dùng."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import numpy as np

KHONG_CUA_SO = 0x08000000 if sys.platform == "win32" else 0
SR = 44100

NGON_NGU = {"en": "English", "ja": "日本語", "ko": "한국어", "th": "ไทย", "vi": "Tiếng Việt"}
TEN_NGON_NGU_VI = {"en": "tiếng Anh", "ja": "tiếng Nhật", "ko": "tiếng Hàn", "th": "tiếng Thái", "vi": "tiếng Việt"}
PHONG_CACH = {"goc": "Giữ nguyên hình", "pixel": "Pixel", "2d": "2D"}
TOC_DO = {"1.25": "1,25× (tua nhanh)", "1.0": "1× (giữ tốc độ)"}


class LoiNguoiDung(Exception):
    """Lỗi có lời giải thích cho người dùng (hiện nguyên văn)."""


class DaHuy(Exception):
    pass


class NguCanh:
    """Báo tiến độ / nhật ký / kiểm hủy cho một việc chạy nền."""

    def __init__(self, log=None, tien_do=None, huy: threading.Event | None = None):
        self._log = log or (lambda s: print(s, flush=True))
        self._td = tien_do or (lambda f, s: None)
        self.huy = huy or threading.Event()

    def log(self, s: str):
        self._log(s)

    def tien_do(self, f: float, s: str = ""):
        self._td(max(0.0, min(1.0, f)), s)

    def kiem_huy(self):
        if self.huy.is_set():
            raise DaHuy()

    def con(self, a: float, b: float, tien_to: str = "") -> "NguCanh":
        """Ngữ cảnh con: tiến độ 0..1 của việc con → a..a+b của việc cha."""
        return NguCanh(self._log, lambda f, s: self._td(a + b * f, tien_to + s), self.huy)


# ------------------------------------------------------------------ thư mục
def thu_muc_ung_dung() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def thu_muc_du_lieu() -> Path:
    p = Path(os.environ["XUONG_DU_LIEU"]) if os.environ.get("XUONG_DU_LIEU") else \
        Path(os.environ.get("APPDATA") or Path.home()) / "XuongReels"
    p.mkdir(parents=True, exist_ok=True)
    return p


@contextmanager
def thu_muc_tam():
    """Thư mục riêng theo lần chạy, kế thừa quyền từ thư mục dữ liệu."""
    p = thu_muc_du_lieu() / "tam" / uuid4().hex
    try:
        p.mkdir(parents=True)
    except PermissionError as exc:
        raise LoiNguoiDung(f"Không có quyền ghi thư mục tạm: {p.parent}") from exc
    try:
        yield p
    finally:
        shutil.rmtree(p)


def thu_muc_xuat_mac_dinh() -> Path:
    return Path.home() / "Videos" / "Xưởng Reels"


def ten_an_toan(s: str, toi_da: int = 70) -> str:
    bo = '<>:"/\\|?*\n\r\t'
    s = "".join("_" if c in bo or ord(c) < 32 else c for c in str(s)).strip(" .")
    return (s[:toi_da].rstrip(" ._") or "video")


def thu_muc_moi(goc: Path, ten: str) -> Path:
    """<goc>/<ten>_01, _02… — thư mục chưa có (không bao giờ ghi đè lần xuất trước)."""
    goc.mkdir(parents=True, exist_ok=True)
    for i in range(1, 1000):
        p = goc / f"{ten}_{i:02d}"
        if not p.exists():
            p.mkdir()
            return p
    raise LoiNguoiDung("Quá nhiều lần xuất cùng tên.")


def doc_json(p: Path, mac_dinh=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return mac_dinh


def ghi_json(p: Path, d) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tam = p.with_suffix(p.suffix + ".tam")
    tam.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tam.replace(p)


# ------------------------------------------------------------------ FFmpeg
def tim_ffmpeg(ten: str = "ffmpeg") -> str:
    for p in (thu_muc_ung_dung() / "ffmpeg" / f"{ten}.exe", thu_muc_ung_dung() / f"{ten}.exe"):
        if p.is_file():
            return str(p)
    w = shutil.which(ten)
    if w:
        return w
    goc = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    for p in sorted(goc.glob(f"Gyan.FFmpeg*/*/bin/{ten}.exe")) if goc.is_dir() else []:
        return str(p)
    raise LoiNguoiDung(f"Không tìm thấy {ten}. Cài FFmpeg (winget install Gyan.FFmpeg) rồi mở lại Xưởng.")


def chay(lenh: list[str], timeout: float | None = None, dau_vao: bytes | None = None) -> tuple[int, bytes, str]:
    r = subprocess.run([str(x) for x in lenh], input=dau_vao, capture_output=True, timeout=timeout,
                       creationflags=KHONG_CUA_SO)
    return r.returncode, r.stdout, r.stderr.decode("utf-8", "replace")


@dataclass
class Video:
    path: Path
    rong: int
    cao: int
    fps: float
    thoi_luong: float
    co_tieng: bool


def mo_video(p: Path) -> Video:
    code, out, err = chay([tim_ffmpeg("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json",
                           str(p)], timeout=60)
    if code:
        raise LoiNguoiDung(f"Không đọc được video {Path(p).name}:\n{err[-300:]}")
    d = json.loads(out.decode("utf-8", "replace"))
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    if v is None:
        raise LoiNguoiDung(f"{Path(p).name} không có hình.")
    a, b = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "30/1").split("/")
    fps = float(a) / float(b or 1) if float(b or 1) else 30.0
    if not 5 <= fps <= 120:
        fps = 30.0
    rong, cao = int(v["width"]), int(v["height"])
    xoay = int(((v.get("tags") or {}).get("rotate")) or 0)
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            xoay = int(sd["rotation"])
    if abs(xoay) % 180 == 90:
        rong, cao = cao, rong
    dai = float((d.get("format") or {}).get("duration") or v.get("duration") or 0)
    return Video(Path(p), rong, cao, round(fps, 3), dai,
                 any(s.get("codec_type") == "audio" for s in d.get("streams", [])))


class DocKhung:
    """Đọc lần lượt mọi khung (RGB, cỡ gốc hoặc cỡ thu) qua một ống FFmpeg."""

    def __init__(self, v: Video, rong: int | None = None, fps: float | None = None):
        self.v = v
        self.rong = rong or v.rong
        self.cao = int(round(v.cao * self.rong / v.rong)) // 2 * 2 if rong else v.cao
        self.fps = fps

    def __iter__(self):
        vf = []
        if self.fps:
            vf.append(f"fps={self.fps}")
        if self.rong != self.v.rong or self.cao != self.v.cao:
            vf.append(f"scale={self.rong}:{self.cao}:flags=area")
        lenh = [tim_ffmpeg(), "-v", "error", "-i", str(self.v.path)] + (["-vf", ",".join(vf)] if vf else []) + \
            ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        p = subprocess.Popen(lenh, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=KHONG_CUA_SO)
        n = self.rong * self.cao * 3
        i = 0
        try:
            while True:
                b = p.stdout.read(n)
                if len(b) < n:
                    break
                yield i, np.frombuffer(b, np.uint8).reshape(self.cao, self.rong, 3)
                i += 1
        finally:
            p.stdout.close()
            p.kill()
            p.wait()


class GhiVideo:
    """Ghi khung RGB vào MP4 (H.264) qua ống FFmpeg; luồng phụ đọc stderr để ống không nghẽn."""

    def __init__(self, ra: Path, rong: int, cao: int, fps: float, crf: int = 18):
        self.ra = Path(ra)
        self.p = subprocess.Popen(
            [tim_ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{rong}x{cao}",
             "-r", f"{fps:g}", "-i", "-", "-fps_mode", "cfr", "-r", f"{fps:g}", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
             "-pix_fmt", "yuv444p" if rong % 2 or cao % 2 else "yuv420p", "-movflags", "+faststart", str(self.ra)],
            stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=KHONG_CUA_SO)
        self.loi = b""
        self._t = threading.Thread(target=self._doc_loi, daemon=True)
        self._t.start()

    def _doc_loi(self):
        self.loi = self.p.stderr.read()

    def ghi(self, khung: np.ndarray):
        self.p.stdin.write(np.ascontiguousarray(khung).tobytes())

    def xong(self):
        self.p.stdin.close()
        self.p.wait()
        self._t.join(5)
        if self.p.returncode:
            raise LoiNguoiDung("FFmpeg ghi video lỗi:\n" + self.loi.decode("utf-8", "replace")[-400:])

    def huy(self):
        try:
            self.p.stdin.close()
        except OSError:
            pass
        self.p.kill()
        self.p.wait()
        self.ra.unlink(missing_ok=True)


def doc_tieng(p: Path, dai: float) -> np.ndarray:
    """Tiếng của video: float32 stereo 44,1 kHz (không có tiếng → im lặng đúng độ dài)."""
    code, out, _ = chay([tim_ffmpeg(), "-v", "error", "-i", str(p), "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le",
                         "-"], timeout=600)
    a = np.frombuffer(out, np.float32).reshape(-1, 2).copy() if not code and len(out) > 8 else np.zeros((0, 2))
    if len(a) < SR // 10:
        return np.zeros((int(dai * SR), 2), np.float32)
    return a.astype(np.float32)


def ghi_wav(a: np.ndarray, p: Path) -> None:
    code, _, err = chay([tim_ffmpeg(), "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                         "-c:a", "pcm_s16le", str(p)], timeout=600, dau_vao=a.astype(np.float32).tobytes())
    if code:
        raise LoiNguoiDung("Không ghi được tệp tiếng:\n" + err[-300:])


def ghep_tieng(hinh: Path, tieng: Path, ra: Path) -> None:
    code, _, err = chay([tim_ffmpeg(), "-v", "error", "-y", "-i", str(hinh), "-i", str(tieng), "-map", "0:v:0",
                         "-map", "1:a:0", "-c:v", "copy", "-af", "apad", "-c:a", "aac", "-b:a", "192k", "-shortest",
                         "-movflags", "+faststart", str(ra)], timeout=1800)
    if code:
        raise LoiNguoiDung("Ghép tiếng vào video lỗi:\n" + err[-300:])
