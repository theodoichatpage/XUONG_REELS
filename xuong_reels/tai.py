"""Lấy video gốc: link (Facebook Reels, YouTube Shorts, TikTok, Instagram… qua yt-dlp) hoặc tệp trên máy."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from .nen import LoiNguoiDung, NguCanh, ten_an_toan, thu_muc_du_lieu, tim_ffmpeg


def la_link(s: str) -> bool:
    return bool(re.match(r"^\s*https?://", str(s or ""), re.I))


def lay_video(nguon: str, ctx: NguCanh) -> tuple[Path, str]:
    """→ (đường dẫn MP4, tiêu đề). Link tải một lần (lần sau dùng lại tệp đã tải)."""
    nguon = str(nguon).strip().strip('"')
    if not la_link(nguon):
        p = Path(nguon)
        if not p.is_file():
            raise LoiNguoiDung(f"Không tìm thấy tệp: {nguon}")
        return p, p.stem
    import yt_dlp
    ma = hashlib.sha1(nguon.encode()).hexdigest()[:12]
    thu = thu_muc_du_lieu() / "tai_ve" / ma
    thu.mkdir(parents=True, exist_ok=True)
    co = sorted(thu.glob("*.mp4"))
    if co:
        return co[0], co[0].stem.rsplit("__", 1)[0]

    def moc(d):
        ctx.kiem_huy()
        if d.get("status") == "downloading" and d.get("total_bytes"):
            ctx.tien_do(d.get("downloaded_bytes", 0) / d["total_bytes"], "Đang tải video")

    tuy_chon = {"outtmpl": str(thu / "%(title).60s__%(id)s.%(ext)s"), "format": "bv*+ba/b",
                "merge_output_format": "mp4", "quiet": True, "no_warnings": True, "noprogress": True,
                "ffmpeg_location": str(Path(tim_ffmpeg()).parent), "progress_hooks": [moc], "noplaylist": True}
    try:
        with yt_dlp.YoutubeDL(tuy_chon) as ydl:
            tt = ydl.extract_info(nguon, download=True)
    except Exception as exc:   # noqa: BLE001 — yt-dlp ném nhiều kiểu lỗi
        raise LoiNguoiDung(f"Không tải được video từ link (trang yêu cầu đăng nhập hoặc link sai?):\n{exc}") from exc
    co = sorted(thu.glob("*.mp4"))
    if not co:
        raise LoiNguoiDung("Tải xong nhưng không có tệp MP4.")
    return co[0], ten_an_toan((tt or {}).get("title") or co[0].stem)
