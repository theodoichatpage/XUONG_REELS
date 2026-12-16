"""Mở Xưởng Reels (bấm đúp nếu đã cài Python + thư viện; cũng là điểm vào khi đóng gói EXE)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from xuong_reels.__main__ import main  # noqa: E402

if sys.stdout is None:                       # bản EXE không có cửa sổ dòng lệnh
    import os
    import tempfile
    sys.stdout = sys.stderr = open(os.path.join(tempfile.gettempdir(), "xuong_reels_stdout.txt"), "w",
                                   encoding="utf-8")
else:
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
sys.exit(main(sys.argv[1:]))
