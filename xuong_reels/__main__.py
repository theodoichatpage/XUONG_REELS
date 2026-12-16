"""Chạy:  python -m xuong_reels                       → giao diện
          python -m xuong_reels --tu-kiem [mp4]           → tự kiểm
          python -m xuong_reels --chuan-bi <link|mp4>      → đọc chữ + viết câu lệnh, in mã việc
          python -m xuong_reels --xuat <mã việc> <trả lời.txt>  → nhận trả lời ChatGPT rồi xuất"""
from __future__ import annotations

import sys


def main(argv: list[str]) -> int:
    if argv and argv[0] == "--tu-kiem":
        from .tu_kiem import chay
        return chay(argv[1] if len(argv) > 1 else None)
    if argv and argv[0] == "--chuan-bi":
        from .cong_viec import Viec
        from .nen import NguCanh
        v = Viec.tao(argv[1], {})
        v.chuan_bi(NguCanh())
        print("MA_VIEC", v.ma, v.thu)
        return 0
    if argv and argv[0] == "--xuat":
        from pathlib import Path

        from .cong_viec import Viec
        from .nen import NguCanh
        v = Viec(argv[1])
        print("canh_bao:", v.nhan_tra_loi(Path(argv[2]).read_text(encoding="utf-8")))
        print("XONG", v.xuat(NguCanh()))
        return 0
    if argv and argv[0] == "--tk":
        from .app import main as gui
        gui()
        return 0
    from .web import main as web
    web(mo_cua_so="--khong-mo" not in argv)
    return 0


if __name__ == "__main__":
    if sys.stdout:
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    sys.exit(main(sys.argv[1:]))
