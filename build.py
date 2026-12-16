"""Đóng gói Xưởng Reels thành thư mục chạy được (PyInstaller, một thư mục):
    python build.py [--dist ban_cai_<số>] [--ffmpeg <đường dẫn ffmpeg.exe>]
Kết quả: <dist>/Xưởng Reels/Xưởng Reels.exe + extension/ + ffmpeg/ (nếu chỉ đường dẫn)."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

GOC = Path(__file__).resolve().parent
TEN = "Xưởng Reels"


def main() -> int:
    sys.path.insert(0, str(GOC))
    from xuong_reels import PHIEN_BAN
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=f"ban_cai_{PHIEN_BAN}")
    ap.add_argument("--ffmpeg", default="")
    a = ap.parse_args()
    dist = GOC / a.dist
    tam = GOC / "build_tam"
    shutil.rmtree(tam, ignore_errors=True)
    lenh = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", TEN,
            "--icon", str(GOC / "xuong_reels" / "xuong_reels.ico"),
            "--add-data", f"{GOC / 'xuong_reels' / 'logo.png'};xuong_reels",
            "--add-data", f"{GOC / 'xuong_reels' / 'xuong_reels.ico'};xuong_reels",
            "--add-data", f"{GOC / 'xuong_reels' / 'font'};xuong_reels/font",
            "--add-data", f"{GOC / 'xuong_reels' / 'web'};xuong_reels/web",
            "--add-data", f"{GOC / 'xuong_reels' / 'skills'};xuong_reels/skills",
            "--collect-all", "rapidocr_onnxruntime", "--collect-submodules", "yt_dlp",
            "--distpath", str(dist), "--workpath", str(tam / "work"), "--specpath", str(tam),
            str(GOC / "Xuong Reels.pyw")]
    r = subprocess.run(lenh)
    if r.returncode:
        return r.returncode
    ra = dist / TEN
    shutil.copytree(GOC / "extension", ra / "extension", dirs_exist_ok=True)
    from xuong_reels.loi_binh import PYTHON_FILE
    if (GOC / PYTHON_FILE).is_file():
        shutil.copy2(GOC / PYTHON_FILE, ra / PYTHON_FILE)
    if a.ffmpeg:
        f = Path(a.ffmpeg)
        (ra / "ffmpeg").mkdir(exist_ok=True)
        for ten in ("ffmpeg.exe", "ffprobe.exe"):
            if (f.parent / ten).is_file():
                shutil.copy2(f.parent / ten, ra / "ffmpeg" / ten)
    shutil.rmtree(tam, ignore_errors=True)
    print("XONG:", ra)
    return 0


if __name__ == "__main__":
    sys.exit(main())
