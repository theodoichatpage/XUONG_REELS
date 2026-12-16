"""Extension tự cập nhật: Xưởng mang theo extension trong thư mục `extension/`. Mỗi lần mở, Xưởng chép nó vào MỘT
thư mục cố định (bạn chỉ "Load unpacked" thư mục này một lần). Xưởng báo số phiên bản extension đi kèm qua cầu nối;
extension thấy khác số của mình → tự nạp lại từ thư mục (chrome.runtime.reload) và tải lại tab ChatGPT.
Vì vậy mỗi bản Xưởng sau chỉ cần tăng "version" trong extension/manifest.json."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from .nen import thu_muc_ung_dung


def thu_muc_nguon() -> Path:
    return thu_muc_ung_dung() / "extension"


def thu_muc_cai() -> Path:
    """Ngoài AppData (không bị ảo hóa) và không đổi giữa các bản Xưởng."""
    return Path.home() / "Xuong Reels - extension"


def phien_ban(thu: Path) -> str:
    try:
        return str(json.loads((thu / "manifest.json").read_text(encoding="utf-8"))["version"])
    except (OSError, ValueError, KeyError):
        return ""


def ban_di_kem() -> str:
    return phien_ban(thu_muc_nguon())


def cap_nhat() -> tuple[Path, str, bool]:
    """Chép extension đi kèm vào thư mục cố định nếu khác phiên bản. → (thư mục, phiên bản, có chép không)."""
    nguon, dich = thu_muc_nguon(), thu_muc_cai()
    ban = phien_ban(nguon)
    if not ban:
        return dich, phien_ban(dich), False
    if phien_ban(dich) == ban and all((dich / p.name).is_file() for p in nguon.iterdir()):
        return dich, ban, False
    dich.mkdir(parents=True, exist_ok=True)
    for p in nguon.iterdir():
        if p.is_file():
            shutil.copy2(p, dich / p.name)
    return dich, ban, True
