"""Vẽ chữ từng ngôn ngữ thành ảnh RGBA (chữ Thái định hình bằng FFmpeg/HarfBuzz vì Pillow trên Windows thiếu raqm),
thẻ bình luận góc nhìn cá nhân và thẻ kêu gọi follow kênh."""
from __future__ import annotations

import subprocess
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .nen import KHONG_CUA_SO, LoiNguoiDung, thu_muc_tam, tim_ffmpeg

FONT = {"en": "segoeuib.ttf", "vi": "segoeuib.ttf", "ja": "YuGothB.ttc", "ko": "malgunbd.ttf", "th": "LEELAWDB.TTF"}
MAU_DO_CAO = {"en": "H", "vi": "H", "ja": "口", "ko": "한", "th": "ปี"}   # Thái: tính cả dấu trên để không to quá
VANG = (255, 196, 60)


FONT_PIXEL = str(Path(__file__).with_name("font") / "VT323-Regular.ttf")
FONT_THUONG = dict(FONT)


def dat_font_pixel(bat: bool) -> None:
    """Phong cách Pixel: chữ Latinh (EN/VI) dùng font pixel VT323 (đủ dấu tiếng Việt); JA/KO/TH giữ font hệ thống."""
    for ng in ("en", "vi"):
        FONT[ng] = FONT_PIXEL if bat else FONT_THUONG[ng]
    font.cache_clear()
    he_so_cao.cache_clear()


def du_glyph(s: str) -> bool:
    """Font pixel có đủ mọi ký tự của s không (ký tự thiếu vẽ ra ô trống giống ký tự riêng U+10FFFD)."""
    f = ImageFont.truetype(FONT_PIXEL, 40)
    trong = f.getmask("\U0010FFFD")
    mt = bytes(trong)
    for ch in set(s) - set(" \n"):
        m = f.getmask(ch)
        if m.size == trong.size and bytes(m) == mt:
            return False
    return True


def duong_font(ten: str) -> str:
    if Path(ten).is_file():
        return str(Path(ten))
    for p in (Path(r"C:\Windows\Fonts") / ten, Path.home() / "AppData/Local/Microsoft/Windows/Fonts" / ten):
        if p.is_file():
            return str(p)
    raise LoiNguoiDung(f"Máy thiếu phông chữ {ten} (có sẵn trên Windows 10/11 — bật gói ngôn ngữ trong Cài đặt).")


@lru_cache(maxsize=128)
def font(ngon: str, co: int) -> ImageFont.FreeTypeFont:
    ten = FONT_THUONG["en"] if ngon == "_thuong" else FONT.get(ngon, FONT["en"])
    return ImageFont.truetype(duong_font(ten), max(6, co))


@lru_cache(maxsize=64)
def he_so_cao(ngon: str) -> float:
    """Chiều cao nét chữ mẫu (H / 口 / 한 / ก) chia cỡ chữ."""
    f = font(ngon, 100)
    b = f.getbbox(MAU_DO_CAO.get(ngon, "H"))
    return max(0.3, (b[3] - b[1]) / 100)


def _alpha_ffmpeg(s: str, ngon: str, co: int) -> np.ndarray:
    f = font(ngon, co)
    w, h = int(f.getlength(s)) + co, int(co * 1.7)
    with thu_muc_tam() as td:
        Path(td, "t.txt").write_text(s, encoding="utf-8")
        duong = duong_font(FONT[ngon]).replace("\\", "/").replace(":", r"\:")
        vf = (f"drawtext=fontfile='{duong}':textfile=t.txt:fontsize={co}:fontcolor=white:x={co // 3}:"
              f"y={co // 3}:expansion=none")
        r = subprocess.run([tim_ffmpeg(), "-v", "error", "-f", "lavfi", "-i", f"color=black:s={w}x{h}", "-vf", vf,
                            "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                           capture_output=True, cwd=td, creationflags=KHONG_CUA_SO)
    if r.returncode:
        raise LoiNguoiDung("FFmpeg không vẽ được chữ Thái:\n" + r.stderr.decode("utf-8", "replace")[-300:])
    return np.frombuffer(r.stdout, np.uint8).reshape(h, w).copy()


def alpha_dong(s: str, ngon: str, co: int) -> np.ndarray:
    """Ảnh alpha (uint8) một dòng chữ, cắt sát nét (chừa 2 điểm ảnh)."""
    if ngon == "th":
        a = _alpha_ffmpeg(s, ngon, co)
    else:
        f = font(ngon, co)
        w, h = int(f.getlength(s)) + co, int(co * 1.7)
        im = Image.new("L", (w, h), 0)
        ImageDraw.Draw(im).text((co // 3, co // 3), s, font=f, fill=255)
        a = np.array(im)
    ys, xs = np.nonzero(a > 8)
    if not len(ys):
        return np.zeros((2, 2), np.uint8)
    return a[max(0, ys.min() - 2):ys.max() + 3, max(0, xs.min() - 2):xs.max() + 3]


def ngat_dong(s: str, ngon: str, co: int, rong: int) -> list[str]:
    """Ngắt dòng theo bề rộng đo bằng font thật (Nhật ngắt giữa ký tự, còn lại ở khoảng trắng)."""
    f = font(ngon, co)
    tu = list(s) if ngon == "ja" else s.split(" ")
    noi = "" if ngon == "ja" else " "
    dong, cur = [], ""
    for t in tu:
        thu = cur + noi + t if cur else t
        if f.getlength(thu) <= rong or not cur:
            cur = thu
        else:
            dong.append(cur)
            cur = t
    return dong + ([cur] if cur else [])


def anh_chu(s: str, ngon: str, cao_net: float, mau, mau_vien, rong_toi_da: int, vien: int = 2) -> np.ndarray:
    """Chữ RGBA: nét cao ~cao_net điểm ảnh, vừa rong_toi_da (tối đa 2 dòng, nhỏ dần nếu vẫn không vừa)."""
    s = " ".join(str(s).split()) if "\n" not in str(s) else "\n".join(" ".join(x.split()) for x in str(s).split("\n"))
    if ngon in ("en", "vi") and FONT[ngon] == FONT_PIXEL and not du_glyph(s):
        ngon_ve = "_thuong"                         # font pixel thiếu ký tự (≈, →…): dùng font thường cho dòng này
    else:
        ngon_ve = ngon
    co = int(round(cao_net / he_so_cao(ngon)))
    for _ in range(12):
        dong = [x for para in s.split("\n") for x in ngat_dong(para, ngon_ve, co, rong_toi_da)]
        if len(dong) <= 2 and all(font(ngon_ve, co).getlength(d) <= rong_toi_da for d in dong):
            break
        co = int(co * 0.9)
    anh = [alpha_dong(d, ngon_ve, co) for d in dong[:2]]
    gian = int(co * 0.18)
    W = max(a.shape[1] for a in anh) + 2 * vien
    H = sum(a.shape[0] for a in anh) + gian * (len(anh) - 1) + 2 * vien
    al = np.zeros((H, W), np.uint8)
    y = vien
    for a in anh:
        x = (W - a.shape[1]) // 2
        al[y:y + a.shape[0], x:x + a.shape[1]] = np.maximum(al[y:y + a.shape[0], x:x + a.shape[1]], a)
        y += a.shape[0] + gian
    ra = np.zeros((H, W, 4), np.uint8)
    if vien > 0:
        nv = cv2.dilate(al, np.ones((2 * vien + 1, 2 * vien + 1), np.uint8))
        ra[..., :3] = mau_vien
        ra[..., 3] = nv
    f = al.astype(np.float32)[..., None] / 255
    ra[..., :3] = (np.array(mau, np.float32) * f + ra[..., :3] * (1 - f)).astype(np.uint8)
    ra[..., 3] = np.maximum(ra[..., 3], al)
    return ra


def dan(khung: np.ndarray, anh: np.ndarray, cx: float, cy: float, do_mo: float = 1.0) -> None:
    """Dán ảnh RGBA, tâm (cx, cy), lên khung RGB (tại chỗ)."""
    h, w = anh.shape[:2]
    H, W = khung.shape[:2]
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    a0, b0 = max(0, x0), max(0, y0)
    a1, b1 = min(W, x0 + w), min(H, y0 + h)
    if a1 <= a0 or b1 <= b0:
        return
    sub = anh[b0 - y0:b1 - y0, a0 - x0:a1 - x0].astype(np.float32)
    al = sub[..., 3:4] / 255 * do_mo
    vung = khung[b0:b1, a0:a1].astype(np.float32)
    khung[b0:b1, a0:a1] = (sub[..., :3] * al + vung * (1 - al)).astype(np.uint8)


# ------------------------------------------------------------------ thẻ bình luận + follow
def _the_nen(w: int, h: int, k: float) -> Image.Image:
    the = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(the).rounded_rectangle([0, 0, w - 1, h - 1], radius=int(26 * k), fill=(14, 16, 26, 210),
                                          outline=VANG + (255,), width=max(2, int(3 * k)))
    return the


def _dan_alpha(the: Image.Image, a: np.ndarray, x: int, y: int, mau=(255, 255, 255)) -> None:
    lop = Image.new("RGBA", (a.shape[1], a.shape[0]), mau + (0,))
    lop.putalpha(Image.fromarray(a))
    the.alpha_composite(lop, (int(x), int(y)))


def the_binh_luan(s: str, ngon: str, rong: int, ten_kenh: str) -> np.ndarray:
    """Thẻ bình luận: chấm tròn chữ cái đầu tên kênh + tên kênh + câu bình luận (≤ 3 dòng)."""
    k = rong / 970
    pad, av = int(28 * k), int(76 * k)
    trong = rong - 2 * pad - av - int(16 * k)
    co = int(54 * k)
    for co in (int(54 * k), int(48 * k), int(42 * k), int(36 * k)):
        if len(ngat_dong(s, ngon, co, trong)) <= 3:
            break
    dong = ngat_dong(s, ngon, co, trong)[:3]
    anh = [alpha_dong(d, ngon, co) for d in dong]
    co_ten = int(34 * k)
    ten = alpha_dong(ten_kenh or "Kênh", "en", co_ten)
    cao = pad * 2 + ten.shape[0] + int(8 * k) + sum(a.shape[0] + int(6 * k) for a in anh)
    the = _the_nen(rong, max(cao, av + 2 * pad), k)
    d = ImageDraw.Draw(the)
    d.ellipse([pad, pad, pad + av, pad + av], fill=VANG + (255,))
    d.text((pad + av / 2, pad + av / 2), (ten_kenh or "?").strip()[:1].upper() or "?", anchor="mm",
           font=ImageFont.truetype(duong_font(FONT_THUONG["en"]), int(44 * k)), fill=(20, 20, 30, 255))
    x = pad + av + int(16 * k)
    _dan_alpha(the, ten, x, pad - int(2 * k), VANG)
    y = pad + ten.shape[0] + int(8 * k)
    for a in anh:
        _dan_alpha(the, a, x, y)
        y += a.shape[0] + int(6 * k)
    return np.array(the)


KEU_GOI = {"en": "Follow {k} for more!", "vi": "Theo dõi {k} để xem thêm nhé!", "ja": "{k}をフォローしてね！",
           "ko": "{k} 팔로우하고 더 보기!", "th": "กดติดตาม {k} เพื่อดูคลิปใหม่!"}
NUT_FOLLOW = {"en": "+ Follow", "vi": "+ Theo dõi", "ja": "+ フォロー", "ko": "+ 팔로우", "th": "+ ติดตาม"}


def the_follow(ngon: str, rong: int, ten_kenh: str) -> np.ndarray:
    k = rong / 930
    a = alpha_dong(KEU_GOI.get(ngon, KEU_GOI["en"]).format(k=ten_kenh or "kênh"), ngon, int(64 * k))
    if a.shape[1] > rong - int(60 * k):
        a = cv2.resize(a, (rong - int(60 * k), max(1, int(a.shape[0] * (rong - 60 * k) / a.shape[1]))))
    nut = alpha_dong(NUT_FOLLOW.get(ngon, NUT_FOLLOW["en"]), ngon, int(54 * k))
    pad = int(28 * k)
    w = min(rong, max(a.shape[1], nut.shape[1] + int(90 * k)) + 2 * pad)
    nh = nut.shape[0] + int(22 * k)
    h = 2 * pad + a.shape[0] + int(16 * k) + nh
    the = _the_nen(w, h, k)
    _dan_alpha(the, a, (w - a.shape[1]) // 2, pad)
    nw = nut.shape[1] + int(70 * k)
    nx, ny = (w - nw) // 2, pad + a.shape[0] + int(16 * k)
    ImageDraw.Draw(the).rounded_rectangle([nx, ny, nx + nw, ny + nh], radius=nh // 2, fill=(255, 64, 96, 255))
    _dan_alpha(the, nut, nx + (nw - nut.shape[1]) // 2, ny + (nh - nut.shape[0]) // 2)
    return np.array(the)
