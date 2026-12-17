"""Chữ XFVN Bynex cho luồng chung: đo từng dòng chữ nguồn trên khung gốc (thân chữ, độ dày nét, viền) rồi vẽ bản
dịch đúng thân chữ đó. Thân chữ đo theo dải hàng dày đặc (bỏ dấu, phần nhô), nên dấu tiếng Việt không làm chữ nhỏ đi.

Quy tắc (skill chu-bynex-video):
- VI chỉ dùng Regular; EN/TH/KO/JA chọn Regular hoặc Bold theo tỉ lệ nét/thân của nguồn.
- Câu dài: ngắt dòng (tối đa theo chỗ trống), không tách cụm số + đơn vị; chỉ giảm cỡ khi vẫn không vừa và ghi lại.
- Dấu + và ≈ vẽ bằng ô pixel (Bynex thiếu ≈, dấu + nhỏ hơn nguồn)."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_DIR = Path(__file__).with_name("font")
KY_TU_CHUAN = {"vi": "H", "en": "H", "th": "ก", "ko": "가", "ja": "日"}
TI_LE_THAN = {"th": .82}           # phụ âm Thái nhiều nét trên/dưới: thân 0,82× chữ hoa Latin cho cùng độ nặng
CUM_SO = re.compile(r"[+\-±]?\d+(?:[.,]\d+)*(?:\s*(?:°\s*[FC]|%|cm|mm|km|kg|ml|m|g|s|h|x|×|giây|phút|độ))?",
                    re.IGNORECASE)


@lru_cache(maxsize=32)
def font(kieu: str, co: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / f"XFVN-Bynex-{kieu}.ttf"), max(6, int(co)))


def _cao(f, s) -> int:
    b = f.getbbox(s)
    return b[3] - b[1]


@lru_cache(maxsize=64)
def ti_le_x(kieu: str) -> float:
    """Chiều cao chữ x / chữ H của Bynex (để quy đổi khi nguồn là chữ thường)."""
    f = font(kieu, 200)
    return _cao(f, "x") / _cao(f, "H")


@lru_cache(maxsize=512)
def co_theo_than(than: float, ngon: str, kieu: str, hoa: bool = True) -> int:
    """Cỡ font để thân chữ vẽ ra cao `than` px. Nguồn chữ thường: `than` là chiều cao chữ x."""
    if not hoa and ngon in ("en", "vi"):
        ref, muc = "x", than
    else:
        ref = KY_TU_CHUAN.get(ngon, "H")
        muc = (than if hoa else than / ti_le_x(kieu)) * TI_LE_THAN.get(ngon, 1.0)
    for s in range(6, 400):
        if _cao(font(kieu, s), ref) >= muc:
            return s
    return 399


@lru_cache(maxsize=8)
def ti_le_net(kieu: str) -> float:
    """Độ dày nét / chiều cao chữ H của Bynex (đo bằng biến đổi khoảng cách)."""
    f = font(kieu, 120)
    im = Image.new("L", (900, 220))
    ImageDraw.Draw(im).text((10, 10), "HNEMWB", font=f, fill=255)
    m = (np.asarray(im) >= 128).astype(np.uint8)
    return float(net_cua(m)) / _cao(f, "H")


def net_cua(mask: np.ndarray) -> float:
    if mask.sum() < 4:
        return 0.0
    dt = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 3)
    return 2 * float(np.percentile(dt[mask > 0], 90))


def mat_na_chu(vung: np.ndarray, mau_chu, mau_nen) -> np.ndarray:
    c = vung.astype(np.int16)
    mc, mn = np.array(mau_chu, np.int16), np.array(mau_nen, np.int16)
    tp = max(40, int(np.abs(mc - mn).sum()))
    return (np.abs(c - mc).sum(2) < np.abs(c - mn).sum(2)) & (np.abs(c - mn).sum(2) > 0.35 * tp)


def do_dong(fr: np.ndarray, d: dict, hop) -> dict | None:
    """Đo một dòng trên khung nguồn: thân chữ (dải hàng dày đặc dài nhất), tâm dải, nét, viền."""
    H, W = fr.shape[:2]
    x0, y0, x1, y1 = (int(round(v)) for v in hop)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return None
    vung = fr[y0:y1, x0:x1]
    m = mat_na_chu(vung, d["mau_chu"], d["mau_nen"])
    dem = m.sum(1)
    if dem.max() < 2:
        return None
    day = dem >= max(2, .35 * dem.max())
    tot, cur, bat = (0, 0), 0, 0
    for i, v in enumerate(day):
        if v:
            if cur == 0:
                bat = i
            cur += 1
            if cur > tot[1] - tot[0]:
                tot = (bat, i + 1)
        else:
            cur = 0
    than = tot[1] - tot[0]
    chu = d.get("en", "")
    chu_cai = [c for c in chu if c.isalpha()]
    hoa = not chu_cai or sum(c.isupper() for c in chu_cai) >= .8 * len(chu_cai)
    mu = m.astype(np.uint8)
    if hoa:
        _, _, stats, _ = cv2.connectedComponentsWithStats(mu)
        glyphs = [r for r in stats[1:] if r[2] >= 2 and r[4] >= max(12, m.size * .003)
                  and r[3] >= .55 * vung.shape[0] and r[3] <= .96 * vung.shape[0]]
        if len(glyphs) >= 2:
            cao_thuc = round(float(np.median([r[3] for r in glyphs])))
            if cao_thuc > than * 1.12:
                top = round(float(np.median([r[1] for r in glyphs])))
                tot = (top, top + cao_thuc)
                than = cao_thuc
    net = net_cua(mu)
    # Viền: màu vòng sát nét; dày tới khi vòng ngoài không còn màu viền.
    mu = m.astype(np.uint8)
    vong1 = (cv2.dilate(mu, np.ones((3, 3), np.uint8)) > 0) & ~m
    mau_vien, vien = None, 0
    if vong1.sum() > 4:
        mv = np.median(vung[vong1], 0)
        mn = np.array(d["mau_nen"], float)
        if np.abs(mv - mn).sum() > 70 and mv.sum() < np.array(d["mau_chu"], float).sum():
            mau_vien = [int(x) for x in mv]
            for r in range(1, 9):
                ngoai = (cv2.dilate(mu, np.ones((2 * r + 1,) * 2, np.uint8)) > 0) & \
                        ~(cv2.dilate(mu, np.ones((2 * r - 1,) * 2, np.uint8)) > 0)
                if ngoai.sum() < 4 or np.abs(np.median(vung[ngoai], 0) - mv).sum() > 60:
                    break
                vien = r
    return {"than": int(than), "tam_y": float(y0 + (tot[0] + tot[1]) / 2), "hoa": bool(hoa),
            "net": round(net, 2), "ti_le_net": round(net / max(1, than), 3), "mau_vien": mau_vien, "vien": int(vien)}


def chon_kieu(ngon: str, do: dict | None) -> str:
    if ngon == "vi" or not do or not do.get("than"):
        return "Regular"
    r = do["ti_le_net"] * (1 if do["hoa"] else ti_le_x("Regular"))
    return "Bold" if abs(r - ti_le_net("Bold")) < abs(r - ti_le_net("Regular")) else "Regular"


# ----------------------------------------------------------------- vẽ
def _cong(d, x, y_than, cap, mau):
    w, h = round(cap * 32 / 42), round(cap * 30 / 42)
    sv, sh = max(2, round(cap * 8 / 42)), max(2, round(cap * 6 / 42))
    y0 = y_than + round((cap - h) / 2)
    xv, yh = x + round((w - sv) / 2), y0 + round((h - sh) / 2)
    d.rectangle((xv, y0, xv + sv - 1, y0 + h - 1), fill=mau)
    d.rectangle((x, yh, x + w - 1, yh + sh - 1), fill=mau)
    return w + round(cap * 4 / 42)


def _xap_xi(d, x, y_than, cap, mau):
    o = max(2, round(cap / 7))
    for yy in (y_than + round(cap * .30), y_than + round(cap * .62)):
        pts = [(x, yy + o), (x + o, yy), (x + 3 * o, yy + o), (x + 4 * o, yy)]
        for (a, b), (c, e) in zip(pts, pts[1:]):
            d.line([(a, b), (c, e)], fill=mau, width=o)
    return 5 * o + round(cap * .25)


def _rong(f, s, cap) -> float:
    w = 0.0
    for p in re.split(r"([+≈])", s.replace(" ", " ")):
        if p == "+":
            w += round(cap * 36 / 42)
        elif p == "≈":
            w += 5 * max(2, round(cap / 7)) + round(cap * .25)
        elif p:
            w += f.getlength(p)
    return w


def _ve(d, f, x, y_font, y_than, s, cap, mau):
    for p in re.split(r"([+≈])", s.replace(" ", " ")):
        if p == "+":
            x += _cong(d, x, y_than, cap, mau)
        elif p == "≈":
            x += _xap_xi(d, x, y_than, cap, mau)
        elif p:
            d.text((x, y_font), p, font=f, fill=mau)
            x += f.getlength(p)


def bao_ve_cum(s: str) -> str:
    """Không ngắt trong cụm số + đơn vị ("70 °F", "+1", "500 ml")."""
    return CUM_SO.sub(lambda m: m.group().replace(" ", " "), s)


def _cho_ngat(s: str, ngon: str) -> list[int]:
    cho = [i for i, c in enumerate(s) if c == " "]
    if cho or ngon not in ("ja", "ko", "th"):
        return cho
    cum = [(m.start(), m.end()) for m in re.finditer(r"[A-Za-z0-9 °%.,+\-]+", s)]
    ok = [i for i in range(1, len(s)) if not any(a < i < b for a, b in cum)]
    if ngon == "ja":
        sau = [i for i in ok if s[i - 1] in "、。，！？："]
        return sau or ok
    return ok if ngon == "ko" else []


def ngat(s: str, ngon: str, f, cap, rong_max: int, so_dong: int) -> list[str]:
    s = bao_ve_cum(" ".join(s.split()))
    if _rong(f, s, cap) <= rong_max or so_dong < 2:
        return [s]
    cho = _cho_ngat(s, ngon)
    if not cho:
        return [s]
    best = None
    for i in cho:
        a, b = s[:i].rstrip(), s[i:].lstrip()
        w = max(_rong(f, a, cap), _rong(f, b, cap))
        if best is None or w < best[0]:
            best = (w, [a, b])
    return best[1]


def anh_chu(s: str, ngon: str, than: float, kieu: str, hoa: bool, mau, mau_vien, vien: int, rong_max: int,
            so_dong: int = 2) -> tuple[np.ndarray, dict]:
    """Ảnh RGBA của chữ dịch + số đo. Thân chữ = `than` (chỉ giảm khi vẫn không vừa sau khi ngắt dòng)."""
    s = " ".join(str(s).split())
    hoa_ve = hoa or ngon not in ("en", "vi")
    if hoa and ngon in ("en", "vi"):
        s = s.upper()
    than_muc = float(than)
    t = than_muc
    while True:
        co = co_theo_than(round(t), ngon, kieu, hoa)
        f = font(kieu, co)
        cap = _cao(f, "H")
        dong = ngat(s, ngon, f, cap, rong_max, so_dong)
        if all(_rong(f, x, cap) <= rong_max for x in dong) or t <= than_muc * .55:
            break
        t *= .96
    asc = -f.getbbox("ÁẮÝ")[1] if ngon in ("en", "vi") else -f.getbbox("ปี่ก็")[1]
    h_top = f.getbbox("H")[1]
    pad = max(4, co // 2) + vien + 2
    lh = round(co * 1.08 + cap * .30)
    W = int(max(_rong(f, x, cap) for x in dong)) + 2 * pad
    Hh = lh * (len(dong) - 1) + co * 2 + 2 * pad
    im = Image.new("L", (W, Hh))
    dr = ImageDraw.Draw(im)
    for k, x in enumerate(dong):
        w = _rong(f, x, cap)
        y_font = pad + k * lh + max(0, asc - h_top) // 2
        _ve(dr, f, (W - w) / 2, y_font, y_font + h_top, x, cap, 255)
    a = np.asarray(im)
    m = (a >= 128).astype(np.uint8) * 255
    ys, xs = np.flatnonzero(m.max(1)), np.flatnonzero(m.max(0))
    if not len(ys):
        return np.zeros((2, 2, 4), np.uint8), {}
    y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
    e = vien + 1
    m = np.pad(m[y0:y1, x0:x1], e)
    ra = np.zeros((*m.shape, 4), np.uint8)
    if vien > 0 and mau_vien is not None:
        ra[..., :3] = mau_vien
        ra[..., 3] = cv2.dilate(m, np.ones((2 * vien + 1,) * 2, np.uint8))
    on = m > 0
    ra[on, :3] = mau
    ra[..., 3] = np.maximum(ra[..., 3], m)
    # tâm khối thân chữ (giữa đỉnh thân dòng đầu và đáy thân dòng cuối) trong ảnh
    tren = pad + max(0, asc - h_top) // 2 + h_top - y0 + e
    duoi = tren + lh * (len(dong) - 1) + cap
    do = {"font": f"XFVN-Bynex-{kieu}", "co": co, "than_muc": round(than_muc, 1), "than_ve": cap if hoa_ve else _cao(f, "x"), "so_dong": len(dong), "giam_co": round(t / than_muc, 3) if t < than_muc else 1.0,
          "rong": int(x1 - x0), "tam_than": (tren + duoi) / 2, "tam_dong_dau": tren + cap / 2}
    if ngon == "th":
        do["than_ve"] = _cao(f, "ก")
    elif ngon in ("ko", "ja"):
        do["than_ve"] = _cao(f, KY_TU_CHUAN[ngon])
    return ra, do
