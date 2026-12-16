"""Đọc chữ trên video: OCR 5 lần/giây (bỏ qua khung đứng yên), nối các lần đọc thành DÒNG chữ có thời gian hiện,
hộp (theo từng lần đọc nếu chữ di chuyển), màu chữ và màu nền đo trên chính khung."""
from __future__ import annotations

import re
from collections import Counter
from difflib import SequenceMatcher
from functools import lru_cache

import numpy as np
from PIL import Image

from .nen import DocKhung, NguCanh, Video

TAN_SO = 3.0             # lần đọc mỗi giây
RONG_DOC = 600           # khung thu về khổ 600 ngang trước khi đọc
DIEM_TOI_THIEU = 0.6
HO_GIAN = 0.65           # giây: dòng vắng mặt lâu hơn thế coi như đã tắt


@lru_cache(maxsize=1)
def ocr():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR()


def _iou(a, b) -> float:
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    giao = max(0, x1 - x0) * max(0, y1 - y0)
    hop = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - giao
    return giao / hop if hop > 0 else 0.0


def _giong(a: str, b: str) -> float:
    a, b = a.upper().replace(" ", ""), b.upper().replace(" ", "")
    if not a or not b:
        return 0.0
    if a in b or b in a:                 # chữ gõ dần: lần đọc sau dài thêm một chút → cùng dòng
        if a.startswith(b) or b.startswith(a) or min(len(a), len(b)) >= 0.6 * max(len(a), len(b)):
            return 0.9
        return 0.4                       # một chữ ngắn nằm trong câu dài (CHIRPS ⊂ IT CHIRPS WITH): khác dòng
    return SequenceMatcher(None, a, b).ratio()


def mau_chu_nen(cat: np.ndarray) -> tuple[list[int], list[int], float]:
    """(màu chữ, màu nền, độ tương phản) của một ô chữ: nền = màu viền ô; chữ = cụm điểm khác nền nhiều nhất."""
    c = cat.reshape(-1, 3).astype(np.float32)
    vien = np.concatenate([cat[0], cat[-1], cat[:, 0], cat[:, -1]]).astype(np.float32)
    nen = np.median(vien, 0)
    kc = np.abs(c - nen).sum(1)
    if kc.max() < 30:
        return nen.astype(int).tolist(), nen.astype(int).tolist(), 0.0
    xa = c[kc > np.percentile(kc, 85)]
    chu = np.median(xa, 0)
    return chu.astype(int).tolist(), nen.astype(int).tolist(), float(np.abs(chu - nen).sum())


def doc(v: Video, ctx: NguCanh) -> list[dict]:
    """→ danh sách dòng: {id, en, tu, den, hop, vet[[t, x0, y0, x1, y1]], di_chuyen, mau_chu, mau_nen, cao_chu}
    (tọa độ theo điểm ảnh video gốc). Ảnh cắt của từng dòng (lúc đọc rõ nhất) trả kèm trong khóa "_anh"."""
    k = v.rong / RONG_DOC
    dang: list[dict] = []
    xong: list[dict] = []
    truoc = None
    kq_truoc = []
    n_uoc = max(1, int(v.thoi_luong * TAN_SO))
    for i, fr in DocKhung(v, rong=RONG_DOC, fps=TAN_SO):
        ctx.kiem_huy()
        t = i / TAN_SO
        nho = fr[::8, ::8].astype(np.int16)
        if truoc is not None and np.abs(nho - truoc).mean() < 1.2:
            kq = kq_truoc                              # khung gần như y hệt lần trước: dùng lại kết quả đọc
        else:
            kq = []
            doc_ra, _ = ocr()(np.ascontiguousarray(fr[:, :, ::-1]))
            for q, chu, diem in doc_ra or []:
                chu = str(chu).strip()
                if float(diem) < DIEM_TOI_THIEU or not any(ch.isalnum() for ch in chu):
                    continue
                q = np.asarray(q, np.float32)
                x0, y0, x1, y1 = q[:, 0].min(), q[:, 1].min(), q[:, 0].max(), q[:, 1].max()
                if x1 - x0 < 6 or y1 - y0 < 5:
                    continue
                cat = fr[int(y0):int(y1) + 1, int(x0):int(x1) + 1]
                mc, mn, tp = mau_chu_nen(cat)
                # Đo chiều cao phần mực trước khi quy đổi về pixel nguồn.
                rgb = cat.astype(np.int16)
                dist_chu = np.abs(rgb - np.array(mc)).sum(axis=2)
                dist_nen = np.abs(rgb - np.array(mn)).sum(axis=2)
                co_net = ((dist_chu < dist_nen).sum(axis=1) >= max(2, round(cat.shape[1] * .035)))
                hang = np.flatnonzero(co_net)
                cao_net = (hang[-1] - hang[0] + 1) * k if len(hang) else (y1-y0) * k
                kq.append({"chu": chu, "diem": float(diem), "hop": [x0 * k, y0 * k, x1 * k, y1 * k],
                           "mau_chu": mc, "mau_nen": mn, "tp": tp,
                           "anh": cat.copy(), "cao_net": cao_net})
            truoc, kq_truoc = nho, kq
        for d in kq:
            tot = None
            for L in dang:
                if t - L["vet"][-1][0] > HO_GIAN:
                    continue
                # cùng dòng = chữ giống nhau (chỗ cũ đổi chữ mới là DÒNG MỚI); chữ gõ dần → "chứa nhau" = 0,9
                io, gi = _iou(d["hop"], L["vet"][-1][1:]), _giong(d["chu"], L["doc"][-1][0])
                g = io + gi
                h0 = L["vet"][-1][1:]
                xa = max(abs((d["hop"][0] + d["hop"][2]) - (h0[0] + h0[2])),
                         abs((d["hop"][1] + d["hop"][3]) - (h0[1] + h0[3]))) / 2
                gan = xa < 0.12 * fr.shape[1] * k * max(1.0, (t - L["vet"][-1][0]) * TAN_SO)
                if ((gi >= 0.6 and io > 0.05) or (gi >= 0.85 and gan)) and (tot is None or g > tot[0]):
                    tot = (g, L)
            if tot is None:
                L = {"vet": [], "doc": [], "mau": [], "cao_net": []}
                dang.append(L)
            else:
                L = tot[1]
            if L["vet"] and L["vet"][-1][0] == t:
                continue
            L["vet"].append([round(float(t), 2)] + [round(float(x), 1) for x in d["hop"]])
            L["doc"].append((d["chu"], d["diem"]))
            L["cao_net"].append(d["cao_net"])
            L["mau"].append((d["mau_chu"], d["mau_nen"], d["tp"]))
            if d["diem"] >= max((x[1] for x in L["doc"][:-1]), default=0):
                L["anh"] = d["anh"]
        for L in [L for L in dang if t - L["vet"][-1][0] > HO_GIAN]:
            dang.remove(L)
            xong.append(L)
        if i % 5 == 0:
            ctx.tien_do(i / n_uoc, f"Đọc chữ {t:.0f}/{v.thoi_luong:.0f} giây")
    xong += dang
    ra = []
    for L in sorted(xong, key=lambda L: (L["vet"][0][0], L["vet"][0][2])):
        diem_max = max(d for _, d in L["doc"])
        if len(L["vet"]) < 2 and diem_max < 0.9:
            continue                                   # đọc thoáng một lần, không chắc: bỏ
        dem = Counter()
        for chu, d in L["doc"]:
            dem[chu] += d
        en = max(dem, key=lambda c: (dem[c], len(c)))
        hops = np.array([x[1:] for x in L["vet"]])
        hop = np.median(hops, 0)
        tam = (hops[:, 0:2] + hops[:, 2:4]) / 2
        di = float(np.abs(tam - np.median(tam, 0)).max()) > 8 * v.rong / 720
        mc = np.median(np.array([m[0] for m in L["mau"]]), 0)
        mn = np.median(np.array([m[1] for m in L["mau"]]), 0)
        ra.append({"en": en, "tu": round(max(0.0, L["vet"][0][0] - 0.5 / TAN_SO), 2),
                   "den": round(min(v.thoi_luong, L["vet"][-1][0] + 0.5 / TAN_SO), 2),
                   "hop": [int(round(x)) for x in hop], "vet": L["vet"], "di_chuyen": di,
                   "mau_chu": [int(x) for x in mc], "mau_nen": [int(x) for x in mn],
                   "cao_chu": int(round(float(np.median(L["cao_net"])))),
                   "_anh": L.get("anh")})
    ra = [d for d in ra if not giu_nguyen(d, v.rong)]
    ra = [d for d in ra if not la_manh(d, ra)]
    for j, d in enumerate(ra, 1):
        d["id"] = f"L{j:02d}"
    ctx.tien_do(1.0, f"Đọc được {len(ra)} dòng chữ")
    return ra


def la_manh(d: dict, ds: list[dict]) -> bool:
    """Mảnh của một dòng khác (máy đọc lúc thấy cả câu, lúc chỉ thấy một chữ): chữ nằm trong câu kia, hộp nằm trong
    hộp câu kia, thời gian nằm trong thời gian câu kia → bỏ (câu đầy đủ đã xóa + vẽ chỗ đó)."""
    a = d["en"].upper().replace(" ", "")
    for e in ds:
        if e is d or len(e["en"]) <= len(d["en"]):
            continue
        b = e["en"].upper().replace(" ", "")
        h, g = d["hop"], e["hop"]
        trong = h[0] >= g[0] - 8 and h[2] <= g[2] + 8 and h[1] >= g[1] - 8 and h[3] <= g[3] + 8
        if a and a in b and trong and d["tu"] >= e["tu"] - 0.4 and d["den"] <= e["den"] + 0.4:
            return True
    return False


def giu_nguyen(d: dict, rong: int) -> bool:
    """Dòng giữ nguyên hình gốc (không xóa, không dịch): số / đơn vị (đồng hồ, bộ đếm, nhiệt độ — số thì mọi nước đọc
    được, và bộ đếm đổi từng khung nên không vẽ lại được) và chữ quá nhỏ (vạch chia, nhãn li ti)."""
    if re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?\s*°\s*F", d["en"].strip(), re.IGNORECASE):
        return d["cao_chu"] < 0.014 * rong
    chu = re.sub(r"[\d\s.,:;%°*+\-/xX#=!?()]", "", d["en"])
    chu = re.sub(r"(?i)^(F|C|K|CM|MM|KG|G|S|MIN|AM|PM)$", "", chu)
    if sum(c.isalpha() for c in chu) < 2:
        return True
    return d["cao_chu"] < 0.014 * rong


def hop_luc(d: dict, t: float) -> list[float] | None:
    """Hộp của dòng lúc t (nội suy giữa hai lần đọc nếu chữ di chuyển); None nếu ngoài thời gian hiện."""
    if not d["tu"] <= t <= d["den"]:
        return None
    if not d.get("di_chuyen"):
        return d["hop"]
    vet = d["vet"]
    if t <= vet[0][0]:
        return vet[0][1:]
    for a, b in zip(vet, vet[1:]):
        if a[0] <= t <= b[0]:
            w = (t - a[0]) / max(1e-6, b[0] - a[0])
            return [a[i] + (b[i] - a[i]) * w for i in range(1, 5)]
    return vet[-1][1:]


def anh_cac_dong(ds: list[dict], ra) -> list:
    """Ảnh cắt từng dòng xếp dọc, ghi mã dòng bên trái — tối đa 14 dòng một ảnh (ChatGPT đọc rõ chữ nhỏ)."""
    from PIL import ImageDraw, ImageFont
    try:
        F = ImageFont.truetype("arialbd.ttf", 22)
    except OSError:
        F = ImageFont.load_default()
    trang = []
    for s in range(0, len(ds), 14):
        hang = []
        for d in ds[s:s + 14]:
            a = d.get("_anh")
            if a is None:
                continue
            im = Image.fromarray(a)
            if im.width > 640:
                im = im.resize((640, max(1, int(im.height * 640 / im.width))))
            if im.height < 28:
                im = im.resize((int(im.width * 28 / im.height), 28), Image.NEAREST)
            o = Image.new("RGB", (90 + im.width, im.height + 10), (28, 28, 34))
            o.paste(im, (85, 5))
            ImageDraw.Draw(o).text((6, max(0, im.height // 2 - 8)), d["id"], fill=(255, 220, 80), font=F)
            hang.append(o)
        if not hang:
            continue
        W = max(h.width for h in hang)
        tong = Image.new("RGB", (W, sum(h.height + 4 for h in hang)), (12, 12, 16))
        y = 0
        for h in hang:
            tong.paste(h, (0, y))
            y += h.height + 4
        p = ra.with_name(f"{ra.stem}_{len(trang) + 1}{ra.suffix}")
        tong.save(p, quality=92)
        trang.append(p)
    return trang
