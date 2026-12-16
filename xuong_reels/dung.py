"""Dựng các bản ngôn ngữ trên HÌNH GỐC trong một lượt đọc video:
  xóa chữ gốc (lấp nền) → lọc phong cách (Giữ nguyên / Pixel / 2D) → chữ dịch + tên kênh dự án → phóng to vùng chi
  tiết (cả khung, như phần mềm dựng) → thẻ bình luận / follow → tua nhanh (bỏ bớt khung; nhạc dựng riêng, không tua)."""
from __future__ import annotations

import re

import cv2
import numpy as np

from . import ve_chu as VC
from .doc_chu import hop_luc
from .nen import DocKhung, GhiVideo, NguCanh, Video

ZOOM_VAO = 0.35
ZOOM_MIN, ZOOM_MAX = 1.12, 1.8
BL_HIEN = 0.25
FOLLOW_GIAY = 2.6
FOLLOW_DUOI_SACH = 0.65


def _em(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


# ============================================================ xóa chữ gốc
def xoa_dong(fr: np.ndarray, d: dict, hop) -> bool:
    """Xóa chữ của dòng d trong hộp (tọa độ khung fr) bằng lấp nền. Trả False nếu lúc này không thấy chữ (chữ đang
    hiện dần / đã tắt) — khi đó không xóa và cũng không vẽ chữ dịch."""
    H, W = fr.shape[:2]
    h = hop[3] - hop[1]
    p = max(3, int(0.22 * h))
    x0, y0 = max(0, int(hop[0]) - p), max(0, int(hop[1]) - p)
    x1, y1 = min(W, int(hop[2]) + p), min(H, int(hop[3]) + p)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return False
    vung = fr[y0:y1, x0:x1]
    c = vung.astype(np.int16)
    mc, mn = np.array(d["mau_chu"], np.int16), np.array(d["mau_nen"], np.int16)
    tp = max(40, int(np.abs(mc - mn).sum()))
    gan_chu = np.abs(c - mc).sum(2) < np.abs(c - mn).sum(2)
    khac_nen = np.abs(c - mn).sum(2) > 0.35 * tp
    m = gan_chu & khac_nen
    # chỉ trong hộp dòng (phần lề chỉ để lấp); chữ thật phải chiếm ≥ 3 % hộp
    trong = np.zeros(m.shape, bool)
    trong[int(hop[1]) - y0:int(hop[3]) - y0, int(hop[0]) - x0:int(hop[2]) - x0] = True
    if (m & trong).sum() < 0.03 * max(1, trong.sum()):
        return False
    vien = max(2, int(round(0.12 * h)))
    m = cv2.dilate((m & trong).astype(np.uint8), np.ones((2 * vien + 1, 2 * vien + 1), np.uint8))
    fr[y0:y1, x0:x1] = cv2.inpaint(np.ascontiguousarray(vung), m, max(3, vien + 1), cv2.INPAINT_TELEA)
    return True


# ============================================================ phong cách
def o_pixel(rong: int) -> int:
    return max(3, int(round(rong / 180)))


def loc(img: np.ndarray, kieu: str) -> np.ndarray:
    """Pixel: gom ô vuông (~180 ô ngang) + giảm nhẹ số mức màu. 2D: mảng màu phẳng + nét viền tối. Giữ nguyên: y hệt."""
    if kieu == "pixel":
        h, w = img.shape[:2]
        o = o_pixel(w)
        nho = cv2.resize(img, (max(1, w // o), max(1, h // o)), interpolation=cv2.INTER_AREA)
        nho = ((nho.astype(np.uint16) // 12) * 12 + 6).clip(0, 255).astype(np.uint8)
        return cv2.resize(nho, (w, h), interpolation=cv2.INTER_NEAREST)
    if kieu == "2d":
        h, w = img.shape[:2]
        nua = cv2.resize(img, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
        mem = cv2.bilateralFilter(cv2.bilateralFilter(nua, 7, 40, 7), 7, 40, 7)
        mem = ((mem.astype(np.uint16) // 24) * 24 + 12).clip(0, 255).astype(np.uint8)
        xam = cv2.medianBlur(cv2.cvtColor(nua, cv2.COLOR_RGB2GRAY), 5)
        canh = cv2.adaptiveThreshold(xam, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 9, 6)
        mem[canh == 0] = (mem[canh == 0] * 0.35).astype(np.uint8)
        return cv2.resize(mem, (w, h), interpolation=cv2.INTER_LINEAR)
    return img


# ============================================================ phóng to
def ke_phong_to(ds_zoom: list[dict], dong: list[dict], v: Video) -> list[dict]:
    """Vùng ChatGPT chọn → kế hoạch hợp lệ (tọa độ gốc). Khung cắt chứa trọn vùng chi tiết; mức mặc định 1,35×; dòng
    chữ MỚI hiện giữa đoạn mà nằm ngoài khung cắt → đoạn kết thúc trước lúc đó; quá ngắn / không đủ chỗ thì bỏ."""
    W, H = v.rong, v.cao
    ra = []
    for z in ds_zoom or []:
        try:
            tu, den = max(0.0, float(z["tu"])), min(v.thoi_luong, float(z["den"]))
            x0, y0, x1, y1 = [float(t) for t in z["vung"]][:4]
        except (KeyError, TypeError, ValueError):
            continue
        x0, x1 = sorted((max(0.0, x0), min(float(W), x1)))
        y0, y1 = sorted((max(0.0, y0), min(float(H), y1)))
        if x1 - x0 < 20 or y1 - y0 < 20:
            continue
        muc = min(float(z.get("muc") or 1.35), ZOOM_MAX, W / (x1 - x0), H / (y1 - y0))
        if muc < ZOOM_MIN:
            continue
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        cw, ch = W / muc, H / muc
        cx0, cy0 = min(max(cx - cw / 2, 0), W - cw), min(max(cy - ch / 2, 0), H - ch)
        for d in dong:
            a0, b0, a1, b1 = d["hop"]
            ngoai = a1 < cx0 + 4 or a0 > cx0 + cw - 4 or b1 < cy0 + 4 or b0 > cy0 + ch - 4 or (a1 - a0) > cw * 1.02
            if ngoai and tu + 0.3 < d["tu"] < den:
                den = d["tu"] - 0.05
        if den - tu < 1.2:
            continue
        ra.append({"tu": round(tu, 2), "den": round(den, 2), "muc": round(muc, 3), "tam": [cx, cy],
                   "ly_do": str(z.get("ly_do") or "")[:80]})
    ra.sort(key=lambda z: z["tu"])
    gon = []
    for z in ra:
        if not gon or z["tu"] >= gon[-1]["den"]:
            gon.append(z)
    return gon[:6]


def zoom_luc(t: float, ke: list[dict]):
    for z in ke:
        if z["tu"] <= t <= z["den"]:
            a = min(_em((t - z["tu"]) / ZOOM_VAO), _em((z["den"] - t) / ZOOM_VAO))
            return 1 + (z["muc"] - 1) * a, z["tam"][0], z["tam"][1]
    return None


def ap_zoom(img: np.ndarray, z, k: float) -> np.ndarray:
    if z is None or z[0] <= 1.001:
        return img
    m, cx, cy = z
    h, w = img.shape[:2]
    cw, ch = w / m, h / m
    x0 = min(max(cx * k - cw / 2, 0), w - cw)
    y0 = min(max(cy * k - ch / 2, 0), h - ch)
    M = np.float32([[m, 0, -x0 * m], [0, m, -y0 * m]])
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


# ============================================================ bình luận
def ke_binh_luan(ds_bl: list[dict], dong: list[dict], k: float, cao_ra: int) -> list[dict]:
    """Chỗ đặt từng bình luận: dò độ cao (bước 1 %), lấy chỗ ít đè chữ gốc nhất; hòa thì gần dải trên / dưới."""
    cao_the = 0.105 * cao_ra
    ra = []
    for b in ds_bl or []:
        hop = [(d["hop"][1] * k - 6, d["hop"][3] * k + 6, (d["hop"][2] - d["hop"][0]) * k) for d in dong
               if d["tu"] < b["den"] and d["den"] > b["tu"]]
        tot = None
        for i in range(3, 88):
            y0 = i / 100 * cao_ra
            de = sum(max(0.0, min(y1, y0 + cao_the) - max(a0, y0)) * w for a0, y1, w in hop)
            diem = (de, min(abs(i - 8), abs(i - 76)))
            if tot is None or diem < tot[0]:
                tot = (diem, i / 100)
        ra.append({**b, "y": tot[1]})
    return ra


def ve_binh_luan(out, t, ke, ngon, ten_kenh, nho) -> bool:
    H, W = out.shape[:2]
    for i, b in enumerate(ke):
        if not b["tu"] <= t <= b["den"]:
            continue
        if (i, ngon) not in nho:
            nho[(i, ngon)] = VC.the_binh_luan(b.get(ngon) or b["en"], ngon, int(W * 0.9), ten_kenh)
        the = nho[(i, ngon)]
        a = min(_em((t - b["tu"]) / BL_HIEN), _em((b["den"] - t) / BL_HIEN))
        y = min(max(0, int(b.get("y", 0.76) * H + (1 - a) * 0.015 * H)), H - the.shape[0])
        VC.dan(out, the, W / 2, y + the.shape[0] / 2, a)
        return True
    return False


def ve_follow(out, con_lai: float, ngon, ten_kenh, nho) -> bool:
    if not FOLLOW_DUOI_SACH < con_lai <= FOLLOW_DUOI_SACH + FOLLOW_GIAY:
        return False
    H, W = out.shape[:2]
    if ("follow", ngon) not in nho:
        nho[("follow", ngon)] = VC.the_follow(ngon, int(W * 0.86), ten_kenh)
    the = nho[("follow", ngon)]
    t = FOLLOW_DUOI_SACH + FOLLOW_GIAY - con_lai
    a = min(_em(t / 0.3), _em((con_lai - FOLLOW_DUOI_SACH) / 0.2))
    s = 0.85 + 0.15 * a + 0.04 * np.sin(min(1.0, t / 0.5) * np.pi)
    the = cv2.resize(the, (max(2, int(the.shape[1] * s)), max(2, int(the.shape[0] * s))))
    VC.dan(out, the, W / 2, 0.62 * H, a)
    return True


# ============================================================ dựng
def chu_dich(d: dict, ngon: str, ban: dict, ten_kenh: str) -> str:
    if d.get("ten_kenh") and ten_kenh:
        return ("@" if d["en"].strip().startswith("@") else "") + ten_kenh.upper().replace(" ", "")
    chu = str((ban.get(d["id"]) or {}).get(ngon) or d["en"])
    if "\n" in chu and (d["hop"][3] - d["hop"][1]) < 1.8 * max(1, d.get("cao_chu") or 1) / 0.72:
        chu = chu.split("\n")[0].strip()      # hộp gốc chỉ một dòng: dòng thêm (vd "≈ 21°C") là chữ khác, không vẽ ở đây
    # Độ F trong công thức vẫn là đơn vị của phép tính. Chỉ đổi nhãn nhiệt độ độc lập.
    if ngon == "vi" and re.fullmatch(r"\s*[+-]?\d+(?:[.,]\d+)?\s*°\s*F\s*", chu, re.IGNORECASE):
        def doi_nhiet_do(m):
            c = (float(m[1].replace(",", ".")) - 32) * 5 / 9
            return f"{c:.1f}".removesuffix(".0").replace(".", ",") + "°C"
        chu = re.sub(r"([+-]?\d+(?:[.,]\d+)?)\s*°\s*F\b", doi_nhiet_do, chu, flags=re.IGNORECASE)
    return chu


def dung(v: Video, dong: list[dict], ban: dict, ra: dict, ctx: NguCanh, phong_cach: str = "goc",
         toc_do: float = 1.25, phong_to: list | None = None, binh_luan: list | None = None, ten_kenh: str = "",
         follow: bool = True, t_den: float | None = None) -> dict:
    """ra = {ngôn ngữ: đường dẫn MP4 hình (chưa tiếng)}. Trả thống kê."""
    VC.dat_font_pixel(phong_cach == "pixel")
    ngan = min(v.rong, v.cao)
    giu_khung = phong_cach == "goc" and toc_do == 1
    k = 1 if phong_cach == "goc" else 1080 / ngan
    W, H = (v.rong, v.cao) if k == 1 else (int(round(v.rong*k))//2*2, int(round(v.cao*k))//2*2)
    fps = v.fps if giu_khung else min(30.0, v.fps)
    ke_z = ke_phong_to(phong_to or [], dong, v)
    ke_bl = ke_binh_luan(binh_luan or [], dong, k, H)
    dai = min(t_den, v.thoi_luong) if t_den else v.thoi_luong
    n_ra = max(1, int(dai / toc_do * fps))
    tk = {"khung": 0, "dong_xoa": 0, "khung_zoom": 0, "khung_binh_luan": 0, "khung_follow": 0, "rong": W, "cao": H,
          "fps": fps, "phong_to": ke_z, "binh_luan": ke_bl}
    anh = {}            # (id dòng, ngôn ngữ, kích thước) → ảnh chữ
    tk["kich_thuoc_chu_goc"] = {}
    khung_dau = None
    ve_lai = False
    da_roi_canh_dau = False
    nho = {}
    ghi = {ng: GhiVideo(p, W, H, fps) for ng, p in ra.items()}
    try:
        j = 0
        for f, fr0 in DocKhung(v):
            if j >= n_ra and (not giu_khung or t_den is not None):
                break
            t = f / v.fps
            if f < int(round(j * toc_do * v.fps / fps)):
                continue
            ctx.kiem_huy()
            mau_khung = cv2.resize(fr0, (64, 64), interpolation=cv2.INTER_AREA).astype(np.int16)
            if khung_dau is None:
                khung_dau = mau_khung
            sai_khung_dau = float(np.abs(mau_khung - khung_dau).mean())
            da_roi_canh_dau |= sai_khung_dau > 5.0
            if da_roi_canh_dau and j > n_ra / 2 and (n_ra - j) / fps <= FOLLOW_GIAY + FOLLOW_DUOI_SACH:
                if not ve_lai and sai_khung_dau < 2.5:
                    ve_lai = True
                    tk["bat_dau_lap"] = j / fps
            fr = fr0.copy()
            hien = []
            for d in dong:
                hop = hop_luc(d, t)
                if hop is not None and xoa_dong(fr, d, hop):
                    hien.append((d, hop))
                    tk["dong_xoa"] += 1
            nen = fr if k == 1 else cv2.resize(fr, (W, H), interpolation=cv2.INTER_CUBIC if k > 1 else cv2.INTER_AREA)
            nen = loc(nen, phong_cach)
            z = zoom_luc(t, ke_z)
            tk["khung_zoom"] += int(z is not None and z[0] > 1.001)
            con_lai = (n_ra - 1 - j) / fps
            for ng, g in ghi.items():
                out = nen.copy()
                for d, hop in hien:
                    bw = (hop[2] - hop[0]) * k
                    bh = (hop[3] - hop[1]) * k
                    bh_goc = max(1, d["hop"][3] - d["hop"][1])
                    cao_net = max(8, round(d["cao_chu"] * bh / bh_goc))
                    key = (d["id"], ng, round(bw / 4), cao_net)
                    if key not in anh:
                        rong_max = max(8, round(bw)) if giu_khung else int(min(W * 0.94, max(bw * 1.35, bw + 0.18 * W)))
                        mau_v = d["mau_nen"]
                        anh[key] = VC.anh_chu(chu_dich(d, ng, ban, ten_kenh), ng, cao_net,
                                              d["mau_chu"], mau_v, rong_max, vien=max(1, int(2 * k)))
                    im = anh[key]
                    if giu_khung:
                        scale = min(1, (bw+4)/im.shape[1], (bh+4)/im.shape[0])
                        if scale < 1:
                            im = cv2.resize(im, (max(1,round(im.shape[1]*scale)),
                                                max(1,round(im.shape[0]*scale))), interpolation=cv2.INTER_AREA)
                            anh[key] = im
                    tk["kich_thuoc_chu_goc"].setdefault(d["id"], [round(bw), round(bh)])
                    cx = (hop[0] + hop[2]) / 2 * k
                    VC.dan(out, im, cx, (hop[1] + hop[3]) / 2 * k)
                out = ap_zoom(out, z, k)
                if follow and not ve_lai and ve_follow(out, con_lai, ng, ten_kenh, nho):
                    tk["khung_follow"] += ng == next(iter(ghi))
                elif ve_binh_luan(out, t, ke_bl, ng, ten_kenh, nho):
                    tk["khung_binh_luan"] += ng == next(iter(ghi))
                g.ghi(out)
            tk["khung"] += 1
            j += 1
            if j % 10 == 0:
                ctx.tien_do(j / n_ra, f"Dựng khung {j}/{n_ra}")
        for g in ghi.values():
            g.xong()
    except BaseException:
        for g in ghi.values():
            g.huy()
        raise
    tk["thoi_luong_ra"] = round(tk["khung"] / fps, 2)
    return tk
