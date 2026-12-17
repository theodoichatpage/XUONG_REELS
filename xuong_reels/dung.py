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
FPS_XUAT = 24.0
FOLLOW_DUOI_SACH = 10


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


def hop_xoa_muc(d, hop):
    """OCR có thể chỉ đọc nửa dòng. Nới vùng xóa theo vết cùng hàng và cùng lề."""
    x0,y0,x1,y1 = hop
    h = max(1, y1-y0)
    for _,l,t,r,b in d.get("vet") or ():
        if abs(t-y0) <= .28*h and abs(b-y1) <= .28*h:
            if abs(l-hop[0]) <= .5*h:
                x1=max(x1,r)
            if abs(r-hop[2]) <= .5*h:
                x0=min(x0,l)
    return x0,y0,x1,y1


def mau_chu_di_dong(video, dong, cb):
    """Lấy mẫu mực của dòng di động từ chính khung OCR, tránh học họa tiết nền."""
    ds = [d for d in dong if d.get("vet")]
    if not ds:
        return {}
    cap = cv2.VideoCapture(str(video.path))
    mau = {}
    try:
        for d in ds:
            vet = d["vet"]
            t, *hop = vet[len(vet)//2]
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, frame = cap.read()
            if not ok:
                continue
            x, y, r, b = map(round, hop)
            crop = frame[max(0,y):max(0,b),max(0,x):max(0,r)]
            if crop.size == 0:
                continue
            ref = cb.mat_na_chu(cv2.cvtColor(crop,cv2.COLOR_BGR2RGB),d["mau_chu"],d["mau_nen"]).astype(np.uint8)
            if .04 <= ref.mean() <= .65:
                mau[d["id"]] = ref
    finally:
        cap.release()
    theo_ten = {d["en"].casefold(): mau[d["id"]] for d in ds if d["id"] in mau and d.get("ten_kenh")}
    for d in ds:
        if d.get("ten_kenh") and d["id"] not in mau and d["en"].casefold() in theo_ten:
            mau[d["id"]] = theo_ten[d["en"].casefold()]
    return mau


def buoc_vet(d, t):
    """Quãng dời (px) giữa hai lần đọc kề t — camera lia nhanh thì nội suy lệch xa, phải tìm rộng hơn."""
    vet = d.get("vet") or ()
    for a, b in zip(vet, vet[1:]):
        if a[0] - .4 <= t <= b[0] + .4:
            return max(abs(b[1] - a[1]), abs(b[2] - a[2]))
    return 0.0


def bam_dong_chu(frame, d, hop, mau, cb, rong_tim=0.0, nguong=0.60):
    """Tinh chỉnh tọa độ cục bộ từng khung. Chỉ thay khi dấu mực cũ thực sự còn thấy."""
    if mau is None:
        return None
    H,W = frame.shape[:2]
    x,y,r,b = map(round, hop)
    px = max(18, (r-x)//5, int(.6*rong_tim))
    py = max(22, 2*(b-y), int(.6*rong_tim))
    x0,y0,x1,y1 = max(0,x-px),max(0,y-py),min(W,r+px),min(H,b+py)
    if x1 <= x0 or y1 <= y0:
        return None
    a = cb.mat_na_chu(frame[y0:y1,x0:x1],d["mau_chu"],d["mau_nen"]).astype(np.uint8)
    best = (nguong, None)
    sizes = {(mau.shape[1], mau.shape[0]), (max(3,r-x), max(3,b-y))}
    for scale in (.94,1.00,1.06):
        for cao in (-2,0,2):
            sizes.add((max(3,round(mau.shape[1]*scale)),max(3,mau.shape[0]+cao)))
    for w1,h1 in sorted(sizes):
        if w1>a.shape[1] or h1>a.shape[0]:
            continue
        ref=cv2.resize(mau,(w1,h1),interpolation=cv2.INTER_NEAREST)
        if not 0 < ref.mean() < 1:
            continue
        _,score,_,(tx,ty)=cv2.minMaxLoc(cv2.matchTemplate(a,ref,cv2.TM_CCOEFF_NORMED))
        if score>best[0]:
            best=(score,(x0+tx,y0+ty,x0+tx+w1,y0+ty+h1))
    return best[1]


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


def khoang_follow(so_khung, fps):
    ket = max(0, so_khung - FOLLOW_DUOI_SACH)
    return max(0, ket - round(FOLLOW_GIAY * fps)), ket


def khung_bam_follow(khoang):
    dau, ket = khoang
    if ket <= dau:
        return None
    return min(ket - 1, dau + (56 * (ket - dau) + 99) // 100)


def ve_follow(out, i, khoang, ngon, ten_kenh, nho) -> bool:
    dau, ket = khoang
    if not dau <= i < ket:
        return False
    H, W = out.shape[:2]
    pha = (i - dau) / (ket - dau)
    da_bam = i >= khung_bam_follow(khoang)
    key = (ngon, ten_kenh, da_bam)
    if key not in nho:
        nho[key] = VC.the_follow(ngon, ten_kenh, da_bam)
    nut = nho[key]
    h, w = nut.shape[:2]
    sprite = np.zeros((h + 13, w + 15, 4), np.uint8)
    sprite[:h, :w] = nut
    chuyen = np.clip((pha - 0.19) / 0.37, 0, 1)
    x, y = round(w - 1 - 15 * chuyen), round(h - 1 - 12 * chuyen)
    mui_ten = np.array([(0, 0), (0, 10), (3, 7), (6, 12), (8, 11), (5, 6), (10, 6)]) + (x, y)
    cv2.fillPoly(sprite, [mui_ten], (255, 250, 228, 255))
    cv2.polylines(sprite, [mui_ten], True, (21, 19, 31, 255))
    if da_bam and (pha < 0.65 or i == khung_bam_follow(khoang)):
        for dx, dy in ((-3, -3), (0, -4), (4, -2)):
            cv2.line(sprite, (x + dx, y + dy), (x + 2*dx, y + 2*dy), (151, 232, 173, 255))
    scale = max(1, round(W * 0.46 / w))
    if W < sprite.shape[1]:
        scale = W / sprite.shape[1]
    sprite = cv2.resize(sprite, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
    VC.dan(out, sprite, W * 0.45, H * 0.77)
    return True


# ============================================================ dựng
def chu_dich(d: dict, ngon: str, ban: dict, ten_kenh: str) -> str:
    if d.get("ten_kenh") and ten_kenh:
        return ("@" if d["en"].strip().startswith("@") else "") + ten_kenh.upper().replace(" ", "")
    chu = str((ban.get(d["id"]) or {}).get(ngon) or (d["en"] if ngon == "en" or not re.search(r"[A-Za-z]{2,}", d["en"]) else ""))
    if "\n" in chu and (d["hop"][3] - d["hop"][1]) < 1.8 * max(1, d.get("cao_chu") or 1) / 0.72:
        chu = chu.split("\n")[0].strip()      # hộp gốc chỉ một dòng: dòng thêm (vd "≈ 21°C") là chữ khác, không vẽ ở đây
    # Độ F trong công thức vẫn là đơn vị của phép tính. Chỉ đổi nhãn nhiệt độ độc lập.
    if ngon == "vi" and re.fullmatch(r"\s*[+-]?\d+(?:[.,]\d+)?\s*°\s*F\s*", chu, re.IGNORECASE):
        def doi_nhiet_do(m):
            c = (float(m[1].replace(",", ".")) - 32) * 5 / 9
            return f"{c:.1f}".removesuffix(".0").replace(".", ",") + "°C"
        chu = re.sub(r"([+-]?\d+(?:[.,]\d+)?)\s*°\s*F\b", doi_nhiet_do, chu, flags=re.IGNORECASE)
    return chu


def do_truoc(v: Video, dong: list[dict], CB) -> dict[str, dict]:
    """Đo thân chữ từng dòng TRƯỚC khi dựng, ở 25 / 50 / 75 % thời gian hiện (khung đầu thường là lúc chữ đang nảy vào
    hoặc cảnh đang lia → đo sai), lấy lần đo gần trung vị. Dòng tên kênh để vòng dựng tự đo theo chỗ bám."""
    ra: dict[str, dict] = {}
    cap = cv2.VideoCapture(str(v.path))
    try:
        for d in dong:
            if d.get("ten_kenh"):
                continue
            lan = []
            for w in (.25, .5, .75):
                t = d["tu"] + w * (d["den"] - d["tu"])
                hop = hop_luc(d, t)
                if hop is None:
                    continue
                cap.set(cv2.CAP_PROP_POS_FRAMES, min(int(t * v.fps), max(0, int(v.thoi_luong * v.fps) - 1)))
                ok, f = cap.read()
                if not ok:
                    continue
                m = CB.do_dong(f[:, :, ::-1], d, hop)
                if m and m["than"] >= 4:
                    lan.append({**m, "hop_do": [float(x) for x in hop]})
            if lan:
                giua = float(np.median([m["than"] for m in lan]))
                ra[d["id"]] = min(lan, key=lambda m: abs(m["than"] - giua))
    finally:
        cap.release()
    return ra


def khung_nguon(j: int, toc: float, fps_nguon: float, fps_ra: float = FPS_XUAT) -> int:
    """Khung ra j (24 fps CFR) lấy khung nguồn theo mốc thời gian j·tốc/24 — nguồn 20 fps lặp khung, 30 fps bỏ khung."""
    return int(j * toc * fps_nguon / fps_ra + .5)


def so_khung_ra(dai: float, toc: float, fps_ra: float = FPS_XUAT) -> int:
    return max(1, int(round(dai / toc * fps_ra)))


def _chong(a, b) -> bool:
    """Hai hộp chồng nhau đáng kể (≥ 30 % hộp nhỏ)."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return False
    nho = min((a[2]-a[0])*(a[3]-a[1]), (b[2]-b[0])*(b[3]-b[1]))
    return w * h >= .3 * max(1, nho)


def _giong_en(d: dict) -> bool:
    """Chữ Codex sửa cho EN vẫn là chữ đang có trên hình → bản EN giữ nguyên điểm ảnh gốc."""
    from .doc_chu import _giong
    return _giong(re.sub(r"\W", "", str(d.get("en", ""))).upper(), re.sub(r"\W", "", str(d.get("en_ocr", d.get("en", "")))).upper()) >= .8


def dung(v: Video, dong: list[dict], ban: dict, ra: dict, ctx: NguCanh, phong_cach: str = "goc",
         toc_do: float = 1.25, phong_to: list | None = None, binh_luan: list | None = None, ten_kenh: str = "",
         follow: bool = True, t_den: float | None = None) -> dict:
    """ra = {ngôn ngữ: đường dẫn MP4 hình (chưa tiếng)}. Luôn xuất 24 fps CFR theo mốc thời gian, kể cả nguồn dưới
    24 fps; ở 1× thời lượng giữ nguyên. Chữ dịch vẽ bằng XFVN Bynex, thân chữ đo từ khung nguồn. Trả thống kê."""
    from . import chu_bynex as CB
    from .doc_chu import gop_trung
    dong = gop_trung([dict(d, vet=list(d.get("vet") or [])) for d in dong])
    VC.dat_font_pixel(phong_cach == "pixel")
    ngan = min(v.rong, v.cao)
    k = 1 if phong_cach == "goc" else 1080 / ngan
    W, H = (v.rong, v.cao) if k == 1 else (int(round(v.rong*k))//2*2, int(round(v.cao*k))//2*2)
    fps = FPS_XUAT
    ke_z = ke_phong_to(phong_to or [], dong, v)
    ke_bl = ke_binh_luan(binh_luan or [], dong, k, H)
    dai = min(t_den, v.thoi_luong) if t_den else v.thoi_luong
    n_ra = so_khung_ra(dai, toc_do, fps)
    khoang = khoang_follow(n_ra, fps) if follow else (0, 0)
    tk = {"khung": 0, "dong_xoa": 0, "khung_zoom": 0, "khung_binh_luan": 0, "khung_follow": 0, "rong": W, "cao": H,
          "fps": fps, "fps_nguon": v.fps, "khung_bam_follow": khung_bam_follow(khoang), "phong_to": ke_z,
          "binh_luan": ke_bl, "chu": {}, "khung_lap_nguon": 0}
    do_cache = do_truoc(v, dong, CB)
    mau_kenh = mau_chu_di_dong(v, dong, CB)
    tk["khung_bam_ten_kenh"] = 0
    anh = {}
    khung_dau = None
    ve_lai = False
    da_roi_canh_dau = False
    nho = {}
    giu_en = {d["id"]: (not d.get("ten_kenh")) and _giong_en(d) for d in dong}
    ghi = {ng: GhiVideo(p, W, H, fps) for ng, p in ra.items()}

    def khong_gian(d, hop, hien):
        """Chừa không gian ngang cho các cụm cùng dòng, dọc cho các dòng trên và dưới."""
        x0, y0, x1, y1 = hop
        cx = (x0 + x1) / 2
        cy = (y0 + y1) / 2
        h = y1 - y0
        left, right = 0.0, float(v.rong)
        cho_xuong_dong = True
        for dong_khac, hop_khac in hien:
            if dong_khac is d:
                continue
            a, b, c, e = hop_khac
            chong_ngang = min(x1, c) - max(x0, a) > .3 * min(x1 - x0, c - a)
            if not chong_ngang and abs((b + e) / 2 - cy) < .55 * max(h, e - b):
                # hàng xóm hai bên (hộp chồng nhau theo chiều ngang thì không tính)
                if (a + c) / 2 < cx:
                    left = max(left, (c + x0) / 2)
                else:
                    right = min(right, (x1 + a) / 2)
            if a < x1 + .08 * v.rong and x0 - .08 * v.rong < c and b - y1 < 1.8 * h and y0 - e < 1.8 * h:
                cho_xuong_dong = False
        return left, right, cho_xuong_dong

    def ve_ban(ng, base, hien, t, j):
        out = base.copy()
        for d, hop in hien:
            if ng == "en" and giu_en[d["id"]]:
                continue
            do = do_cache.get(d["id"])
            bw = (hop[2] - hop[0]) * k
            hop_do = do["hop_do"] if do else d["hop"]
            bh_goc = max(1, hop_do[3] - hop_do[1])
            he = (hop[3] - hop[1]) / bh_goc
            than = (do["than"] if do else d["cao_chu"]) * he * k
            if d.get("ten_kenh") and mau_kenh.get(d["id"]) is not None:
                than = max(5, .72 * (hop[3] - hop[1]) * k)
            kieu = CB.chon_kieu(ng, do)
            hoa = do["hoa"] if do else True
            cx = (hop[0] + hop[2]) / 2 * k
            left, right, cho_xuong_dong = khong_gian(d, hop, hien)
            rong_max = max(8, int(min(W * .94, max(bw * 1.25, bw + .16 * W), 2 * min(cx - left*k, right*k - cx) - 8)))
            so_dong = 2 if cho_xuong_dong and not d.get("ten_kenh") else 1
            key = (d["id"], ng, round(than), rong_max, so_dong)
            if key not in anh:
                mau_v = (do or {}).get("mau_vien") or d["mau_nen"]
                vien = (do or {}).get("vien") or (1 if do and do.get("mau_vien") else 0)
                anh[key] = CB.anh_chu(chu_dich(d, ng, ban, ten_kenh), ng, than, kieu, hoa, d["mau_chu"], mau_v,
                                      max(0, round(vien * k)), rong_max, so_dong)
                tk["chu"].setdefault(d["id"], {"en_nguon": d["en"], "than_nguon": do["than"] if do else None,
                                               "nguon_hoa": hoa, "ti_le_net_nguon": (do or {}).get("ti_le_net"),
                                               "vien_nguon": (do or {}).get("vien")})[ng] = anh[key][1]
            im, mo = anh[key]
            if not mo:
                continue
            cy = ((do["tam_y"] - hop_do[1]) * he + hop[1]) * k if do and not d.get("ten_kenh") else (hop[1] + hop[3]) / 2 * k
            # nhiều dòng: dòng đầu đứng đúng chỗ chữ gốc, các dòng sau nở xuống (chỉ khi bên dưới trống)
            neo = mo.get("tam_dong_dau", mo["tam_than"]) if mo.get("so_dong", 1) > 1 else mo["tam_than"]
            VC.dan(out, im, cx, cy + (im.shape[0] / 2 - neo))
        out = ap_zoom(out, zoom_luc(t, ke_z), k)
        if follow and ve_follow(out, j, khoang, ng, ten_kenh, nho):
            tk["khung_follow"] += ng == next(iter(ghi))
        elif ve_binh_luan(out, t, ke_bl, ng, ten_kenh, nho):
            tk["khung_binh_luan"] += ng == next(iter(ghi))
        return out

    try:
        j = 0
        nen_cuoi = None
        for f, fr0 in DocKhung(v):
            if j >= n_ra:
                break
            if f < khung_nguon(j, toc_do, v.fps, fps):
                continue
            ctx.kiem_huy()
            t = f / v.fps
            mau_khung = cv2.resize(fr0, (64, 64), interpolation=cv2.INTER_AREA).astype(np.int16)
            if khung_dau is None:
                khung_dau = mau_khung
            sai_khung_dau = float(np.abs(mau_khung - khung_dau).mean())
            da_roi_canh_dau |= sai_khung_dau > 5.0
            if da_roi_canh_dau and j > n_ra / 2 and (n_ra - j) / fps <= FOLLOW_GIAY + FOLLOW_DUOI_SACH / fps:
                if not ve_lai and sai_khung_dau < 2.5:
                    ve_lai = True
                    tk["bat_dau_lap"] = j / fps
            fr, fr_en = fr0.copy(), fr0.copy()
            hien = []
            for d in dong:
                hop = hop_luc(d, t)
                ngoai_moc = hop is None
                if ngoai_moc:
                    if t < d["tu"] - .65 or t > d["den"] + .5:
                        continue
                    hop = hop_luc(d, min(d["den"], max(d["tu"], t)))
                    if hop is None:
                        continue
                hop_ocr = hop
                if any(e is not d and d["tu"] < e["tu"] <= t <= e["den"] and _chong(hop, e["hop"]) for e in dong):
                    continue           # chữ khác đã thay chỗ này (đổi câu): không bám chữ cũ sang chữ mới
                if ngoai_moc or d.get("ten_kenh") or d.get("di_chuyen"):
                    bam = bam_dong_chu(fr0, d, hop, mau_kenh.get(d["id"]), CB, buoc_vet(d, t),
                                       .72 if ngoai_moc else .60)
                    if bam is not None:
                        hop = bam
                    elif ngoai_moc or d.get("ten_kenh"):
                        continue
                if d["id"] not in do_cache:
                    m = CB.do_dong(fr0, d, hop)
                    if m and m["than"] >= 4:
                        do_cache[d["id"]] = {**m, "hop_do": list(hop)}
                vung_xoa = hop if d.get("ten_kenh") else hop_xoa_muc(d, hop_ocr)
                if not d.get("ten_kenh") and abs(hop[1] - hop_ocr[1]) > .4 * (hop_ocr[3] - hop_ocr[1]):
                    vung_xoa = hop
                if xoa_dong(fr, d, vung_xoa):
                    hien.append((d, hop))
                    tk["dong_xoa"] += 1
                    tk["khung_bam_ten_kenh"] += bool(d.get("ten_kenh"))
                    if not giu_en[d["id"]]:
                        xoa_dong(fr_en, d, vung_xoa)
            bases = {}
            for ng in ghi:
                src = fr_en if ng == "en" else fr
                nen = src if k == 1 else cv2.resize(src, (W, H), interpolation=cv2.INTER_CUBIC if k > 1 else cv2.INTER_AREA)
                bases[ng] = loc(nen, phong_cach)
            nen_cuoi = (bases, hien, t)
            lan = 0
            while j < n_ra and khung_nguon(j, toc_do, v.fps, fps) <= f:
                tj = j * toc_do / fps
                z = zoom_luc(tj, ke_z)
                tk["khung_zoom"] += int(z is not None and z[0] > 1.001)
                for ng, g in ghi.items():
                    g.ghi(ve_ban(ng, bases[ng], hien, tj, j))
                tk["khung"] += 1
                tk["khung_lap_nguon"] += lan > 0
                lan += 1
                j += 1
                if j % 10 == 0:
                    ctx.tien_do(j / n_ra, f"Dựng khung {j}/{n_ra}")
        while j < n_ra and nen_cuoi:              # nguồn hết khung sớm hơn thời lượng ghi trong tệp
            bases, hien, _ = nen_cuoi
            for ng, g in ghi.items():
                g.ghi(ve_ban(ng, bases[ng], hien, j * toc_do / fps, j))
            tk["khung"] += 1
            tk["khung_lap_nguon"] += 1
            j += 1
        for g in ghi.values():
            g.xong()
    except BaseException:
        for g in ghi.values():
            g.huy()
        raise
    tk["thoi_luong_ra"] = round(tk["khung"] / fps, 3)
    tk["do_dong_nguon"] = do_cache
    return tk
