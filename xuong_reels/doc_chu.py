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
DIEM_MOT_LAN = 0.78      # dòng chỉ đọc được một lần (cảnh lia nhanh) vẫn giữ nếu điểm ≥ mức này; Codex bỏ dòng rác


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
            tho = []
            for q, chu, diem in doc_ra or []:
                chu = str(chu).strip()
                if float(diem) < DIEM_TOI_THIEU or not any(ch.isalnum() for ch in chu):
                    continue
                q = np.asarray(q, np.float32)
                x0, y0, x1, y1 = q[:, 0].min(), q[:, 1].min(), q[:, 0].max(), q[:, 1].max()
                if x1 - x0 < 6 or y1 - y0 < 5:
                    continue
                tho.append((float(x0), float(y0), float(x1), float(y1), chu, float(diem)))
            for x0, y0, x1, y1, chu, diem in gop_cung_hang(tho):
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
            # ảnh cắt tốt nhất CHO TỪNG CÁCH ĐỌC: ảnh gửi Codex phải khớp đúng chữ được chọn (không phải mảnh "1"
            # điểm cao bị nối vào dòng "OF YOUR 5" — lỗi 1.2.4 lượt đầu: Codex dịch dòng thành "1")
            cu = L.setdefault("anh_theo_chu", {}).get(d["chu"])
            if cu is None or d["diem"] >= cu[0]:
                L["anh_theo_chu"][d["chu"]] = (d["diem"], d["anh"])
        for L in [L for L in dang if t - L["vet"][-1][0] > HO_GIAN]:
            dang.remove(L)
            xong.append(L)
        if i % 5 == 0:
            ctx.tien_do(i / n_uoc, f"Đọc chữ {t:.0f}/{v.thoi_luong:.0f} giây")
    xong += dang
    ra = []
    for L in sorted(xong, key=lambda L: (L["vet"][0][0], L["vet"][0][2])):
        diem_max = max(d for _, d in L["doc"])
        if len(L["vet"]) < 2 and diem_max < DIEM_MOT_LAN:
            continue                                   # đọc thoáng một lần, không chắc: bỏ
        dem = Counter()
        for chu, d in L["doc"]:
            dem[chu] += d
        # cách đọc đầy đủ nhất trong các cách đọc đủ mạnh (máy đọc lúc thiếu "1", lúc thiếu "5" của "1 OF YOUR 5")
        manh = max(dem.values())
        en = max((c for c in dem if dem[c] >= .25 * manh), key=lambda c: (len(c.replace(" ", "")), dem[c]))
        anh_en = L["anh_theo_chu"][en][1]
        hop_en = np.median(np.array([x[1:] for x, (c, _) in zip(L["vet"], L["doc"]) if c == en]), 0)
        en, hop_en, anh_en = ghep_doc_thieu(en, hop_en, anh_en, L, dem, manh)
        # lần đọc thiếu chữ có hộp nằm gọn trong hộp câu đầy đủ → dùng hộp câu đầy đủ (xóa hết chữ cũ, không coi là
        # chữ di chuyển)
        bien = .15 * (hop_en[2] - hop_en[0])
        for x, (c, _) in zip(L["vet"], L["doc"]):
            if c != en and x[1] >= hop_en[0] - bien and x[3] <= hop_en[2] + bien and \
                    abs((x[2] + x[4]) / 2 - (hop_en[1] + hop_en[3]) / 2) < .35 * (hop_en[3] - hop_en[1]):
                x[1:] = [round(float(z), 1) for z in hop_en]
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
                   "_anh": anh_en})
    ra = gop_trung(ra)
    ra = [d for d in ra if not giu_nguyen(d, v.rong)]
    ra = [d for d in ra if not la_manh(d, ra)]
    for j, d in enumerate(ra, 1):
        d["id"] = f"L{j:02d}"
    ctx.tien_do(1.0, f"Đọc được {len(ra)} dòng chữ")
    return ra


def gop_cung_hang(tho: list[tuple]) -> list[tuple]:
    """Gộp các mảnh cùng một hàng chữ trong MỘT khung (máy đọc lúc thấy cả câu, lúc tách "SEND" | "THIS TO SOMEONE"):
    chồng nhau theo chiều dọc ≥ 60 % chiều cao thấp hơn, cao gần bằng nhau (≥ 70 %), cách nhau ≤ 1 chiều cao chữ.
    → [(x0, y0, x1, y1, chữ nối theo thứ tự trái → phải, điểm nhỏ nhất)]."""
    con = sorted(tho, key=lambda m: m[0])
    gop = True
    while gop:
        gop = False
        for i in range(len(con)):
            for j in range(i + 1, len(con)):
                a, b = con[i], con[j]
                ha, hb = a[3] - a[1], b[3] - b[1]
                doc = min(a[3], b[3]) - max(a[1], b[1])
                cach = max(a[0], b[0]) - min(a[2], b[2])
                if doc >= .6 * min(ha, hb) and min(ha, hb) >= .7 * max(ha, hb) and cach <= max(ha, hb):
                    trai, phai = (a, b) if a[0] <= b[0] else (b, a)
                    con[i] = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]),
                              f"{trai[4]} {phai[4]}", min(a[5], b[5]))
                    del con[j]
                    gop = True
                    break
            if gop:
                break
    return con


def ghep_doc_thieu(en: str, hop_en, anh_en, L: dict, dem: Counter, manh: float):
    """Không lần đọc nào bắt đủ câu ("1 OF YOUR" | "OF YOUR 5"): phần chữ một cách đọc khác có thêm ở đầu/cuối —
    khi hộp của nó cũng nhô ra phía đó ≥ 0,3 chiều cao chữ — được nối vào câu; hộp = hợp hai hộp, ảnh = hai ảnh cạnh
    nhau (Codex thấy đủ chữ)."""
    h = hop_en[3] - hop_en[1]
    gon = lambda c: re.sub(r"[^0-9A-Za-zÀ-ỹ]", "", c)
    for c in sorted((c for c in dem if c != en and dem[c] >= .25 * manh), key=lambda c: -dem[c]):
        hops_c = [x[1:] for x, (cc, _) in zip(L["vet"], L["doc"]) if cc == c]
        if not hops_c:
            continue
        hc = np.median(np.array(hops_c), 0)
        if abs((hc[1] + hc[3]) / 2 - (hop_en[1] + hop_en[3]) / 2) > .35 * h:
            continue
        a, b = gon(en).upper(), gon(c).upper()
        khop = [m for m in SequenceMatcher(None, a, b).get_matching_blocks() if m.size]
        if not khop or sum(m.size for m in khop) < .5 * min(len(a), len(b)):
            continue
        dau, cuoi = b[:khop[0].b], b[khop[-1].b + khop[-1].size:]
        them = False
        if cuoi and khop[-1].a + khop[-1].size >= len(a) and hc[2] > hop_en[2] + .3 * h:
            tu = c.split()
            en, them = f"{en} {tu[-1] if gon(tu[-1]).upper() == cuoi else cuoi}", True
        if dau and khop[0].a == 0 and hc[0] < hop_en[0] - .3 * h:
            tu = c.split()
            en, them = f"{tu[0] if gon(tu[0]).upper() == dau else dau} {en}", True
        if them:
            hop_en = np.array([min(hop_en[0], hc[0]), min(hop_en[1], hc[1]), max(hop_en[2], hc[2]),
                               max(hop_en[3], hc[3])])
            ac = L["anh_theo_chu"][c][1]
            hh = max(anh_en.shape[0], ac.shape[0])
            pad = lambda im: np.pad(im, ((0, hh - im.shape[0]), (0, 0), (0, 0)))
            anh_en = np.hstack([pad(anh_en), np.zeros((hh, 12, 3), np.uint8), pad(ac)])
    return en, hop_en, anh_en


def gop_trung(ra: list[dict]) -> list[dict]:
    """Một dòng bị nối thành hai (chữ phóng to / trượt vào lúc xuất hiện làm hộp đổi nhanh): cùng chữ (≥ 80 %),
    thời gian chồng hoặc nối tiếp (≤ 0,4 s), hộp chồng nhau → gộp thành một dòng di chuyển (vết nối theo thời gian)."""
    ra = sorted(ra, key=lambda d: d["tu"])
    i = 0
    while i < len(ra):
        a = ra[i]
        j = i + 1
        while j < len(ra):
            b = ra[j]
            h, g = a["hop"], b["hop"]
            chong = min(h[2], g[2]) - max(h[0], g[0]) > .5 * min(h[2] - h[0], g[2] - g[0]) and \
                min(h[3], g[3]) - max(h[1], g[1]) > .4 * min(h[3] - h[1], g[3] - g[1])
            # cùng biển chữ lúc camera lia / thu phóng: hộp dời xa nhưng cỡ gần như giữ nguyên, nối tiếp ngay
            wa, wb = h[2] - h[0], g[2] - g[0]
            lia = a["den"] - .2 <= b["tu"] <= a["den"] + .4 and .75 <= wb / max(1, wa) <= 1.33 and \
                .7 <= (g[3] - g[1]) / max(1, h[3] - h[1]) <= 1.43
            if b["tu"] <= a["den"] + .4 and (chong or lia) and _giong(a["en"].replace(" ", ""), b["en"].replace(" ", "")) >= .8:
                vet = {x[0]: x for x in a["vet"]}
                for x in b["vet"]:
                    vet.setdefault(x[0], x)
                dai = max((a, b), key=lambda d: len(d["vet"]))
                a.update({"tu": min(a["tu"], b["tu"]), "den": max(a["den"], b["den"]), "vet": sorted(vet.values()),
                          "di_chuyen": True, "hop": dai["hop"], "cao_chu": dai["cao_chu"],
                          "en": dai["en"], "_anh": dai.get("_anh") if dai.get("_anh") is not None else a.get("_anh")})
                del ra[j]
            else:
                j += 1
        i += 1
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
    vet = d.get("vet") or []
    if not d.get("di_chuyen") or not vet:
        return d["hop"]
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
