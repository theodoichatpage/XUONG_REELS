"""Bản dịch VI đã kiểm cho mẫu Science in 8bit về con dế.

Chỉ áp dụng mốc khung đã đo cho đúng tệp gốc. Dùng bộ OCR cho clip khác.
"""
from functools import lru_cache
from hashlib import file_digest
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import dung as dung_chung, nen

FONT_DIR = Path(__file__).with_name("font")


@lru_cache(maxsize=32)
def bynex(size):
    return ImageFont.truetype(str(FONT_DIR / "XFVN-Bynex-Regular.ttf"), size)

yellow = (110, 219, 255)
cream = (226, 246, 255)
black = (22, 20, 27)
SHA256 = "03301921a9d0321b91df870f24d4ad41da3394b187f9364d4fd90779b1b95988"
SO_KHUNG = 896
# Mốc xuất hiện quét trực tiếp từ pixel chữ của nguồn 720x1280 / 30 fps.
MOC = (3, 115, 227, 241, 339, 423, 437, 549, 605, 661, 717, 815)
MOC_CHUA_LOI_BINH = 875
KET_LOI_MO_DAU = 2.05
KET_DOAN_NGHE_DE = 14.55

def khop(video):
    if (video.rong, video.cao, video.fps) != (720, 1280, 30) or abs(video.thoi_luong - 30) > 0.3:
        return False
    with video.path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest() == SHA256

@lru_cache(maxsize=256)
def glyph(s,size,color,edge,target_width,height_limit=None):
    font = bynex(max(56, size))
    xap_xi = s.startswith("≈ ")
    if xap_xi:
        s = s[2:]
    x, y, r, b = font.getbbox(s)
    prefix = round(font.size * .68) if xap_xi else 0
    im = Image.new("L", (r - x + 8 + prefix, b - y + 8))
    draw = ImageDraw.Draw(im)
    draw.text((4 - x + prefix, 4 - y), s, font=font, fill=255)
    if xap_xi:
        step = max(2, round(font.size / 10))
        for yy in (4 + (b - y) // 3, 4 + (b - y) // 3 + 2 * step):
            draw.line([(4, yy), (4 + step, yy - step), (4 + 3 * step, yy),
                       (4 + 4 * step, yy - step)], fill=255, width=step)
    mask = np.where(np.asarray(im) >= 100, 255, 0).astype(np.uint8)
    xx, yy, w, h = cv2.boundingRect(mask)
    if not w or not h:
        return np.zeros((1, 1, 4), np.uint8)
    mask = mask[yy:yy+h, xx:xx+w]
    height = {106: 84, 80: 28, 34: 33, 25: 25, 24: 10, 13: 8}.get(size, size)
    if height_limit is not None:
        height = min(height, height_limit)
    width_limit = round(target_width * 2) if target_width else 615
    scale = min(height / h, width_limit / w)
    mask = cv2.resize(mask, (max(1, round(w * scale)), max(1, round(h * scale))),
                      interpolation=cv2.INTER_AREA if height_limit else cv2.INTER_NEAREST)
    mask = np.where(mask >= 96, 255, 0).astype(np.uint8)
    p=edge+2
    mask=np.pad(mask,p)
    rim=cv2.dilate(mask,np.ones((2*edge+1,2*edge+1),np.uint8))
    tile=np.zeros((*mask.shape,4),dtype=np.uint8)
    tile[:,:,:3]=black
    tile[mask>0,:3]=color
    tile[:,:,3]=rim
    return tile
def put(fr,s,x,y,size,color=cream,edge=2,center=True,width=0,height_limit=None):
    a=glyph(s,size,color,edge,width,height_limit)
    h,w=a.shape[:2]; x=round(x*2-w/2) if center else round(x*2)
    y=round(y*2-h/2)
    if x<0 or y<0 or x+w>fr.shape[1] or y+h>fr.shape[0]: return
    dst=fr[y:y+h,x:x+w]; alpha=a[:,:,3:]/255
    dst[:]=dst*(1-alpha)+a[:,:,:3]*alpha

def sky_restore(fr,clean_frame,rect):
    x,y,r,b=[round(q*2) for q in rect]
    area=fr[y:b,x:r]
    reference=clean_frame[y:b,x:r]
    edges=fr[y:b,24:52]
    clean_edges=clean_frame[y:b,24:52]
    offset=np.median(edges,axis=1)-np.median(clean_edges,axis=1)
    plate=np.clip(reference.astype(float)+offset[:,None,:],0,255).astype(np.uint8)
    # The clean reference contains a thermometer at a different position.
    # Replace its warm-coloured pixels with the sky tone from the same row.
    rb,rg,rr=cv2.split(reference)
    warm=(rr.astype(np.int16)-rb>12)&(rr>=rg)
    sky=np.median(edges,axis=1).astype(np.uint8)
    plate[warm]=np.broadcast_to(sky[:,None,:],plate.shape)[warm]
    # Locate fill and dark rim. Positive outlines can be dark enough to blend into sky.
    brightest=area.max(axis=2)
    brightest_ref=plate.max(axis=2)
    delta=brightest.astype(np.int16)-brightest_ref
    fill=(brightest>142)&(delta>62)
    mask=cv2.dilate(fill.astype(np.uint8),np.ones((17,17),dtype=np.uint8))
    # Inpaint only the affected title pixels using the reference star field.
    area[mask>0]=plate[mask>0]

def erase(fr,rect,kind):
    x,y,r,b=[round(q*2) for q in rect]
    area=fr[y:b,x:r]
    if not area.size:
        return
    bx,g,rr=cv2.split(area); peak=np.max(area,axis=2)
    if kind=="light": m=((rr>140)&(g>125)&((rr.astype(int)-bx>16)|(bx>145)))|((bx>145)&(g>140)&(rr>105))
    else: m=(peak<143)|(rr<120)
    m=cv2.dilate(m.astype("uint8"),np.ones((13,13),"uint8"))
    if np.any(m):area[:]=cv2.inpaint(area,m,3,cv2.INPAINT_TELEA)
def _muc_nhiet_ke(fr, cold):
    """Trả tọa độ mặt nhiệt kế tại đúng khung hiện tại, hoặc None."""
    small = cv2.resize(fr, (360, 640), interpolation=cv2.INTER_AREA)
    b, g, r = cv2.split(small)
    tan = (r > 163) & (g > 134) & (b > 85) & (r.astype(int)-b > 18) & (r.astype(int)-b < 140)
    tan |= (b>168)&(g>150)&(r>112)&(b.astype(int)-r>15)
    area = tan[114:546, 222:359]
    cx = 222 + int(np.convolve(area.sum(axis=0), np.ones(7), "same").argmax())
    band = tan[114:546, cx-7:min(360,cx+8)].sum(axis=1) >= 6
    good = np.flatnonzero(band) + 114
    if not len(good):
        return None
    # A title or a star elsewhere in the column cannot extend the plate's length.
    runs = np.split(good, np.flatnonzero(np.diff(good)>15)+1)
    shaft = max(runs, key=len)
    top, bot = int(shaft[0]), int(shaft[-1])
    if not 139 <= bot-top <= 390 or len(shaft)/(bot-top+1) < .83:
        return None
    mid = (top+bot)//2
    strip = (tan[mid-12:mid+12].sum(axis=0) >= 14)
    left = next((x for x in range(cx-16,cx+7) if strip[x:x+7].sum()>=6),None)
    if left is None or not 224 <= left <= 344 or strip[max(0,left-14):min(360,left+34)].sum()>31:
        return None
    return left, top, bot


def _nhiet_ke(fr, plate, cold):
    left, top, bot = plate
    step = (bot-top)*.133
    for k, label in enumerate(("°C", "32", "27", "21", "16", "10", "4")):
        yy = max(top+8, round(top+(bot-top)*.177+(k-1)*step))
        y0, y1 = (yy-5)*2, (yy+5)*2
        x0, x1 = (left+(-1 if cold else 2))*2, (left+12)*2
        patch = fr[y0-8:y0-2,x1+2:x1+9]
        paper = np.median(patch.reshape(-1,3),axis=0) if patch.size else np.zeros(3)
        if paper.min() < 115 or paper.max() < 180:
            paper = (222,211,175) if cold else (178,216,235)
        fr[y0:y1,x0:x1] = paper
        put(fr, label, left+(5 if cold else 7), yy, 24, (32,37,55), 0, width=4 if label=="4" else 7.5)


def _muc_kenh(fr):
    b,g,r = cv2.split(fr.astype(np.int16))
    cream = (r>155)&(g>135)&(b>91)&(r-b<115)&(r-g<62)
    cool = (b>147)&(g>131)&(r>98)&(b-r<115)&(b-g<85)
    return np.ascontiguousarray((cream | cool).astype(np.uint8))


def _mau_kenh(fr):
    glyphs = _muc_kenh(fr[887:1067,552:570])
    ra = []
    for z in np.arange(.79,1.53,.017):
        w,h = round(glyphs.shape[1]*z),round(glyphs.shape[0]*z)
        mask = cv2.resize(glyphs,(w,h),interpolation=cv2.INTER_NEAREST)
        ra.append((mask[:round(83*z)],mask,z))
    return ra


def _do_kenh(raw, mau, roi):
    x0,y0,x1,y1 = roi
    a = _muc_kenh(raw[y0:y1,x0:x1])
    if not a.size:
        return None
    best = None
    for heading,mask,z in mau:
        hh,ww = heading.shape
        if a.shape[0] < hh or a.shape[1] < ww:
            continue
        _,score,_,(x,y) = cv2.minMaxLoc(cv2.matchTemplate(a,heading,cv2.TM_CCOEFF_NORMED))
        if best is None or score > best[0]:
            best = (score,x+x0,y+y0,mask,z)
    return best


def _tim_kenh(raw, plate, mau, truoc):
    h,w = raw.shape[:2]
    best = None
    if truoc is not None:
        _,px,py,pm,pz = truoc
        roi = (max(0,px-7),max(0,py-15),min(w,px+pm.shape[1]+7),min(h,py+round(83*pz)+15))
        best = _do_kenh(raw,[s for s in mau if abs(s[2]-pz)<.055],roi)
        if best is not None and best[0]>=.62:
            return best
    if plate is None:
        roi = (465,790,w,h)
    else:
        left,_,bot = plate
        roi = (max(0,left*2-32),max(0,bot*2-30),min(w,left*2+82),min(h,bot*2+234))
    best = _do_kenh(raw,mau,roi)
    return best if best is not None and best[0]>=.46 else None


def _thay_kenh(fr, raw, best, ten_kenh):
    _,x,y,mask,z = best
    h,w = fr.shape[:2]
    mh,mw = mask.shape
    ox,oy = max(0,x-4),max(0,y-4)
    ex,ey = min(w,x+mw+4),min(h,y+mh+4)
    area = fr[oy:ey,ox:ex]
    fitted = np.zeros(area.shape[:2],np.uint8)
    fitted[y-oy:y-oy+min(mh,h-y),x-ox:x-ox+min(mw,w-x)] = mask[:h-y,:w-x]
    core = _muc_kenh(raw[oy:ey,ox:ex])
    reach = cv2.dilate(fitted,np.ones((9,9),np.uint8))
    remove = cv2.dilate(fitted | (core & reach),np.ones((5,5),np.uint8))
    area[:] = cv2.inpaint(area,remove,3,cv2.INPAINT_TELEA)
    if ten_kenh:
        ten = ten_kenh.upper()
        if not ten.startswith("SCIENCE OF "):
            ten = "SCIENCE OF " + ten
        chars = list(ten[:26])
        step = min(12*z,(mh-10*z)/max(1,len(chars)-1))
        center = x + mw*.46
        for j,ch in enumerate(chars):
            if ch != " ":
                put(fr, ch, center/2, (y+5*z+j*step)/2, 13, (181,218,243), 0,
                    width=3.4*z, height_limit=max(1, int(step)-2))


# ---------------------------------------------------------------- chữ đo theo nguồn
# Màu lấy mẫu từ khung gốc (BGR): kem, vàng #FAD140, xanh lạnh, viền tối #120B14.
KEM = (232, 244, 250)
VANG = (64, 209, 250)
XANH = (243, 199, 112)
VIEN = (20, 11, 18)
MAU = {"k": KEM, "v": VANG, "x": XANH}
RONG_TOI_DA = 652          # vùng chữ an toàn ở khung 720 px
VIEN_PX = 2                # viền quanh nét, như gốc
BONG_PX = 2                # bóng lệch phải-dưới thêm 2 px (gốc: 2 px trái, 4 px phải)


# VI chỉ dùng Regular (người dùng chọn); EN/TH/KO/JA dùng Bold như nét đậm của nguồn.
KIEU_FONT = {"vi": "Regular", "en": "Bold", "th": "Bold", "ko": "Bold", "ja": "Bold"}
# Ký tự chuẩn để đo "thân chữ": chữ hoa Latin, phụ âm Thái, âm tiết Hàn, chữ Hán.
KY_TU_CHUAN = {"vi": "H", "en": "H", "th": "ก", "ko": "가", "ja": "日"}
# Phụ âm Thái có nhiều nét trên/dưới nên thân 0,82× chữ hoa Latin cho cùng độ nặng thị giác.
TI_LE_THAN = {"th": .82}


@lru_cache(maxsize=16)
def bynex_dung(size, kieu="Regular"):
    return ImageFont.truetype(str(FONT_DIR / f"XFVN-Bynex-{kieu}.ttf"), size)


@lru_cache(maxsize=128)
def co_chu(cap, ngon="vi"):
    """Cỡ font để thân chữ (ký tự chuẩn của thứ tiếng, chưa tính dấu) cao đúng `cap` px."""
    kieu, ref = KIEU_FONT[ngon], KY_TU_CHUAN[ngon]
    muc = cap * TI_LE_THAN.get(ngon, 1.0)
    for s in range(6, 260):
        b = bynex_dung(s, kieu).getbbox(ref)
        if b[3] - b[1] >= muc:
            return s
    return 259


def _xap_xi(d, x, y_than, cap, mau):
    """Ký hiệu ≈ vẽ bằng ô pixel (font Bynex không có glyph này)."""
    o = max(2, round(cap / 7))
    for yy in (y_than + round(cap * .30), y_than + round(cap * .62)):
        pts = [(x, yy + o), (x + o, yy), (x + 3 * o, yy + o), (x + 4 * o, yy)]
        for (a, b), (c, e) in zip(pts, pts[1:]):
            d.line([(a, b), (c, e)], fill=mau, width=o)
    return 5 * o + round(cap * .25)


def _cong(d, x, y_than, cap, mau):
    """Dấu + pixel như nguồn (đo ở khung 480, thân 42 px): rộng 32, cao 30, nét dọc 8, nét ngang 6,
    tâm trùng tâm thân chữ. Dấu + của XFVN Bynex nhỏ và cao hơn."""
    w, h = round(cap * 32 / 42), round(cap * 30 / 42)
    sv, sh = max(2, round(cap * 8 / 42)), max(2, round(cap * 6 / 42))
    y0 = y_than + round((cap - h) / 2)
    xv, yh = x + round((w - sv) / 2), y0 + round((h - sh) / 2)
    d.rectangle((xv, y0, xv + sv - 1, y0 + h - 1), fill=mau)
    d.rectangle((x, yh, x + w - 1, yh + sh - 1), fill=mau)
    return w + round(cap * 4 / 42)


def _rong_doan(f, t, cap):
    import re
    return sum(round(cap * 36 / 42) if p == "+" else f.getlength(p) for p in re.split(r"(\+)", t) if p)


def _ve_doan(d, f, x, pad, y_than, t, cap, mau):
    import re
    for p in re.split(r"(\+)", t):
        if p == "+":
            x += _cong(d, x, y_than, cap, mau)
        elif p:
            d.text((x, pad), p, font=f, fill=mau)
            x += f.getlength(p)
    return x


@lru_cache(maxsize=512)
def dong_chu(spans, cap, ngon="vi"):
    """Một dòng chữ: trả (ảnh BGRA, dịch đỉnh thân chữ trong ảnh, độ rộng mực, đo đạc).

    spans = ((chữ, mã màu), ...). Thân chữ hoa đúng `cap` px; dấu VI/TH nằm ngoài thân."""
    s = co_chu(cap, ngon)
    f = bynex_dung(s, KIEU_FONT[ngon])
    ref = KY_TU_CHUAN[ngon]
    h_top, h_bot = f.getbbox(ref)[1], f.getbbox(ref)[3]
    pad = s
    rong = pad * 2 + round(sum(_rong_doan(f, t.lstrip("≈ "), cap) + (cap * 2 if t.startswith("≈") else 0) for t, _ in spans))
    im = Image.new("RGBA", (rong, s * 3))
    d = ImageDraw.Draw(im)
    x = pad
    for t, m in spans:
        mau = (*MAU[m][::-1], 255)
        if t.startswith("≈"):
            x += _xap_xi(d, x, pad + h_top, cap, mau)
            t = t[1:].lstrip()
        x = _ve_doan(d, f, x, pad, pad + h_top, t, cap, mau)
    a = np.asarray(im)
    mask = (a[:, :, 3] >= 128).astype(np.uint8) * 255
    ys, xs = np.flatnonzero(mask.max(1)), np.flatnonzero(mask.max(0))
    y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
    e = VIEN_PX + BONG_PX + 1
    mask = np.pad(mask[y0:y1, x0:x1], e)
    mau_rgb = np.pad(a[y0:y1, x0:x1, :3], ((e, e), (e, e), (0, 0)))
    rim = cv2.dilate(mask, np.ones((2 * VIEN_PX + 1,) * 2, np.uint8))
    bong = np.zeros_like(rim)
    bong[BONG_PX:, BONG_PX:] = rim[:-BONG_PX, :-BONG_PX]
    rim = np.maximum(rim, bong)
    tile = np.zeros((*mask.shape, 4), np.uint8)
    tile[:, :, :3] = VIEN
    on = mask > 0
    tile[on, :3] = mau_rgb[on][:, ::-1]          # RGB → BGR
    tile[:, :, 3] = rim
    dinh_than = pad + h_top - y0 + e
    do = {"co_font": s, "than": int(h_bot - h_top), "rong_muc": int(x1 - x0),
          "tren_than": int(pad + h_top - y0), "duoi_than": int(y1 - (pad + h_bot))}
    return tile, dinh_than, do


def dan_chu(fr, tile, x_giua, y_than, dinh_than):
    h, w = tile.shape[:2]
    x, y = round(x_giua - w / 2), round(y_than - dinh_than)
    X0, Y0, X1, Y1 = max(0, x), max(0, y), min(fr.shape[1], x + w), min(fr.shape[0], y + h)
    if X1 <= X0 or Y1 <= Y0:
        return
    t = tile[Y0 - y:Y1 - y, X0 - x:X1 - x]
    al = t[:, :, 3:] / 255
    dst = fr[Y0:Y1, X0:X1]
    dst[:] = dst * (1 - al) + t[:, :, :3] * al


def _gian_toi_thieu(t0, h0, t1, h1, ho=3):
    """Khoảng tối thiểu giữa đỉnh thân hai dòng để mực + viền (kể cả dấu) cách nhau `ho` px.

    So mặt nạ thật của hai dòng đặt giữa khung, nên dấu chỉ đẩy dòng khi thật sự chạm nét."""
    a = cv2.dilate((t0[:, :, 3] > 0).astype(np.uint8), np.ones((2 * ho + 1,) * 2, np.uint8))
    b = (t1[:, :, 3] > 0).astype(np.uint8)
    W = max(a.shape[1], b.shape[1])
    A = np.zeros((a.shape[0], W), np.uint8); A[:, (W - a.shape[1]) // 2:][:, :a.shape[1]] = a
    B = np.zeros((b.shape[0], W), np.uint8); B[:, (W - b.shape[1]) // 2:][:, :b.shape[1]] = b
    for rel in range(0, 400):
        # đỉnh ảnh b nằm ở (rel + h0 - h1) so với đỉnh ảnh a
        off = rel + h0 - h1
        lo, hi = max(0, off), min(A.shape[0], off + B.shape[0])
        if hi <= lo or not np.any(A[lo:hi] & B[lo - off:hi - off]):
            return rel
    return 400


def _tach(spans, ngon):
    """Tách một dòng quá rộng thành hai ở chỗ ngắt gần giữa nhất (khoảng trắng, dấu câu CJK)."""
    ky = [(c, m) for t, m in spans for c in t]
    chu = "".join(c for c, _ in ky)
    cho = [i for i, c in enumerate(chu) if c == " "]
    if not cho:
        cho = [i + 1 for i, c in enumerate(chu[:-1]) if c in "、，。・！？："]
    if not cho and ngon in ("ja", "ko"):
        cho = list(range(1, len(chu)))
    if not cho:
        return None
    i = min(cho, key=lambda j: abs(j - len(chu) / 2))

    def gom(ds):
        ra = []
        for c, m in ds:
            if ra and ra[-1][1] == m:
                ra[-1][0] += c
            else:
                ra.append([c, m])
        return tuple((t, m) for t, m in ra if t.strip())

    return gom(ky[:i]), gom([(c, m) for c, m in ky[i:]][1 if chu[i:i+1] == " " else 0:])


def bo_cuc(dong, ngon="vi", ghi=None):
    """dong = [(đỉnh thân gốc, cao thân gốc, spans)] → [(tile, y thân, đỉnh thân, đo)].

    Giữ đúng cao thân từng dòng; câu dài thì ngắt dòng có chủ đích trước, chỉ khi vẫn quá
    rộng mới giảm cỡ (ghi vào `ghi`). Khoảng dòng chỉ giãn khi dấu cần chỗ, giãn đều quanh
    tâm khối để khối chữ vẫn nằm đúng chỗ của gốc."""
    mo_rong, day = [], 0.0
    for top, cap, spans in dong:
        top += day
        tile, dinh, do = dong_chu(tuple(spans), cap, ngon)
        if do["rong_muc"] <= RONG_TOI_DA:
            mo_rong.append((top, cap, tuple(spans)))
            continue
        hai = _tach(spans, ngon)
        if hai:
            mo_rong += [(top, cap, hai[0]), (top + cap + 10, cap, hai[1])]
            day += cap + 10
        else:
            mo_rong.append((top, cap, tuple(spans)))
    ra = []
    for top, cap, spans in mo_rong:
        tile, dinh, do = dong_chu(spans, cap, ngon)
        c = cap
        while do["rong_muc"] > RONG_TOI_DA and c > cap * .6:
            c -= 1
            tile, dinh, do = dong_chu(spans, c, ngon)
        if c != cap and ghi is not None:
            ghi.append({"ngon": ngon, "chu": "".join(t for t, _ in spans), "cap_goc": cap, "cap": c})
        ra.append([tile, float(top), dinh, do])
    for k in range(1, len(ra)):
        t0, y0, h0, _ = ra[k - 1]
        t1, y1, h1, _ = ra[k]
        thieu = _gian_toi_thieu(t0, h0, t1, h1) - (y1 - y0)
        if thieu > 0:
            for j in range(k):
                ra[j][1] -= thieu / 2
            for j in range(k, len(ra)):
                ra[j][1] += thieu / 2
    return [(t, round(y), dinh, do) for t, y, dinh, do in ra]


# (khung nguồn đầu, khung nguồn sau, [(đỉnh thân, cao thân, spans)]) — đo trên De-video-goc.mp4
CANH = (
    (3, 115, [(180, 42, (("NGHE TIẾNG DẾ", "k"),)),
              (232, 42, (("ĐOÁN ", "k"), ("NHIỆT ĐỘ", "v")))]),
    (115, 227, [(180, 42, (("DẾ GÁY BẰNG", "k"),)),
                (232, 42, (("ĐÔI CÁNH", "v"),))]),
    (241, 339, [(180, 42, (("BẮT ĐẦU TỪ ", "k"), ("40 °F", "v"))),
                (232, 42, (("+1 °F", "v"), (" MỖI TIẾNG GÁY", "k")))]),
    (339, 423, [(180, 42, (("ĐẾM TIẾP…", "k"),))]),
    (423, 437, [(176, 44, (("DỪNG!", "v"),))]),
    (437, 549, [(180, 42, (("30", "v"), (" TIẾNG GÁY + ", "k"), ("40", "v")))]),
    (549, 605, [(180, 42, (("ĐÊM LẠNH:", "k"),)),
                (232, 42, (("GIẢM NỬA", "v"), (" TIẾNG GÁY", "k")))]),
    (605, 661, [(180, 28, (("DẾ LÀ ĐỘNG VẬT BIẾN NHIỆT:", "k"),)),
                (218, 28, (("TRỜI LẠNH, CƠ CO ", "k"), ("CHẬM", "v")))]),
    (661, 717, [(180, 42, (("ĐÊM ẤM:", "k"),)),
                (232, 28, (("CƠ CO ", "k"), ("NHANH", "v"), (", DẾ GÁY DỒN", "k")))]),
    (717, 815, [(180, 28, (("ĐÊM HÈ TỚI,", "k"),)),
                (218, 28, (("HÃY ĐẾM ", "k"), ("TIẾNG DẾ!", "v")))]),
)
DONG_14_GIAY = (284, 28, (("ĐẾM TRONG ", "k"), ("14", "v"), (" GIÂY", "k")))   # khung 44–115
# Chữ phụ: (khung đầu, khung sau, tâm x, đỉnh thân, cao thân, spans)
CHU_PHU = (
    (3, 437, 360, 470, 28, (("TIẾNG GÁY", "k"),)),
    (149, 227, 360, 868, 28, (("GỜ RĂNG", "k"),)),
    (437, 549, 364, 336, 84, (("= 70 °F", "v"),)),
    (465, 549, 360, 444, 28, (("≈ 21 °C", "k"),)),
    (577, 661, 372, 336, 79, (("12,8 °C", "x"),)),
    (689, 717, 363, 336, 79, (("21,1 °C", "v"),)),
)


# Chữ tiếng Anh của nguồn, song song với từng dòng của CANH (để tra bản dịch Codex).
GOC_EN = (("YOU CAN HEAR", "THE TEMPERATURE"), ("IT CHIRPS WITH", "ITS WINGS"),
          ("START AT 40°F,", "+1 PER CHIRP"), ("KEEP COUNTING...",), ("STOP!",), ("30 CHIRPS + 40",),
          ("COLD NIGHT:", "HALF THE CHIRPS"), ("IT’S COLD-BLOODED:", "COLD MUSCLES RUN SLOW"),
          ("WARM NIGHT:", "FAST MUSCLES, FAST SONG"), ("NEXT SUMMER NIGHT,", "COUNT THE CRICKETS!"))
EN_14 = "COUNT 14 SECONDS"
EN_PHU = ("CHIRPS", "TEETH")            # hai nhãn đầu của CHU_PHU
# Bản dịch Codex (lượt V20261217-083831-79E7) làm mặc định khi lượt mới thiếu dòng.
DICH_MAC_DINH = {
    "YOU CAN HEAR": {"th": "ฟังเสียงก็รู้", "ko": "귀로 알 수 있는", "ja": "耳でわかる"},
    "THE TEMPERATURE": {"th": "อุณหภูมิ", "ko": "기온", "ja": "気温"},
    "CHIRPS": {"th": "ครั้ง", "ko": "번", "ja": "回"},
    "COUNT 14 SECONDS": {"th": "นับเสียง 14 วินาที", "ko": "14초 동안 세기", "ja": "14秒間数えて"},
    "IT CHIRPS WITH": {"th": "จิ้งหรีดส่งเสียงด้วย", "ko": "소리를 내는 건", "ja": "鳴くときに使うのは"},
    "ITS WINGS": {"th": "ปีก", "ko": "날개", "ja": "羽"},
    "TEETH": {"th": "ซี่ฟัน", "ko": "톱니", "ja": "ギザギザ"},
    "START AT 40°F,": {"th": "เริ่มที่ 40°F", "ko": "40°F에서 시작,", "ja": "40°Fからスタート、"},
    "+1 PER CHIRP": {"th": "+1 ต่อเสียงร้อง", "ko": "울 때마다 +1", "ja": "鳴くたびに +1"},
    "KEEP COUNTING...": {"th": "นับต่อไป…", "ko": "계속 세어 봐…", "ja": "そのまま数えて…"},
    "STOP!": {"th": "หยุด!", "ko": "그만!", "ja": "ストップ！"},
    "30 CHIRPS + 40": {"th": "30 ครั้ง + 40", "ko": "30번 + 40", "ja": "30回 + 40"},
    "COLD NIGHT:": {"th": "คืนหนาว:", "ko": "추운 밤:", "ja": "寒い夜："},
    "HALF THE CHIRPS": {"th": "ร้องน้อยลงครึ่งหนึ่ง", "ko": "울음 횟수는 절반", "ja": "鳴く回数は半分"},
    "IT’S COLD-BLOODED:": {"th": "เป็นสัตว์เลือดเย็น", "ko": "변온동물이라", "ja": "変温動物だから"},
    "COLD MUSCLES RUN SLOW": {"th": "พอหนาว กล้ามเนื้อทำงานช้า", "ko": "추우면 근육이 느려져", "ja": "冷えると筋肉の動きが鈍る"},
    "WARM NIGHT:": {"th": "คืนอุ่น:", "ko": "따뜻한 밤:", "ja": "暖かい夜："},
    "FAST MUSCLES, FAST SONG": {"th": "กล้ามเนื้อขยับไว ร้องถี่", "ko": "근육은 빨리, 울음은 잦게", "ja": "筋肉が速く動き、鳴く間隔も短く"},
    "NEXT SUMMER NIGHT,": {"th": "คืนไหนในหน้าร้อน", "ko": "다음에 여름밤엔", "ja": "今度、夏の夜に"},
    "COUNT THE CRICKETS!": {"th": "ลองนับเสียงจิ้งหรีดดู!", "ko": "귀뚜라미 소리를 세어 봐!", "ja": "コオロギの声を数えてみて！"},
}
# Màu nhấn của nguồn: "het" cả dòng vàng, "so" số vàng, hoặc từ khóa vàng theo thứ tiếng.
NHAN = {"THE TEMPERATURE": "het", "ITS WINGS": "het", "STOP!": "het",
        "START AT 40°F,": "so", "+1 PER CHIRP": "so", "30 CHIRPS + 40": "so", "COUNT 14 SECONDS": "so",
        "HALF THE CHIRPS": {"th": "ครึ่ง", "ko": "절반", "ja": "半分"},
        "COLD MUSCLES RUN SLOW": {"th": "ช้า", "ko": "느려", "ja": "鈍"},
        "FAST MUSCLES, FAST SONG": {"th": "ไว", "ko": "빨리", "ja": "速く"},
        "COUNT THE CRICKETS!": {"th": "จิ้งหรีด", "ko": "귀뚜라미", "ja": "コオロギ"}}


def chuan_en(t):
    import re
    return re.sub(r"[^A-Z0-9+]", "", (t or "").upper().replace("’", "'"))


def spans_dich(en, chu, ngon):
    """Chuỗi dịch → spans màu. [từ] do Codex đánh dấu = vàng; không có thì theo NHAN của nguồn."""
    import re
    if "[" in chu and "]" in chu:
        ra = [(t, "v" if k % 2 else "k") for k, t in enumerate(re.split(r"\[|\]", chu)) if t]
        return tuple(ra)
    luat = NHAN.get(en)
    if luat == "het":
        return ((chu, "v"),)
    if luat == "so":
        ra, i = [], 0
        for m in re.finditer(r"\+?\d+(?:[.,]\d+)?(?:\s*°\s*[FC])?", chu):
            if m.start() > i:
                ra.append((chu[i:m.start()], "k"))
            ra.append((m.group(), "v"))
            i = m.end()
        if i < len(chu):
            ra.append((chu[i:], "k"))
        return tuple(ra)
    if isinstance(luat, dict) and luat.get(ngon) and luat[ngon] in chu:
        a = chu.index(luat[ngon]); b = a + len(luat[ngon])
        return tuple(x for x in ((chu[:a], "k"), (chu[a:b], "v"), (chu[b:], "k")) if x[0])
    return ((chu, "k"),)


def bang_dich(dong, ban):
    """Từ dòng OCR + bản dịch Codex → {chữ EN chuẩn hóa: {thứ tiếng: chữ}}."""
    ra = {}
    for d in dong or []:
        b = (ban or {}).get(d.get("id"), {}) or {}
        en = b.get("en") or d.get("en")
        if en:
            ra[chuan_en(en)] = {n: b[n] for n in ("th", "ko", "ja") if b.get(n)}
    return ra


def _dich(en, ngon, bang):
    return ((bang or {}).get(chuan_en(en), {}) or {}).get(ngon) or DICH_MAC_DINH.get(en, {}).get(ngon) or en


@lru_cache(maxsize=8)
def _canh_ngon(ngon, bang_key):
    bang = dict(bang_key)
    bang = {k: dict(v) for k, v in bang.items()}
    canh = []
    for (a, b, dong), ens in zip(CANH, GOC_EN):
        canh.append((a, b, [(top, cap, spans_dich(en, _dich(en, ngon, bang), ngon))
                            for (top, cap, _), en in zip(dong, ens)]))
    d14 = (DONG_14_GIAY[0], DONG_14_GIAY[1], spans_dich(EN_14, _dich(EN_14, ngon, bang), ngon))
    phu = [(a, b, x, top, cap, ((_dich(en, ngon, bang), "k"),))
           for (a, b, x, top, cap, _), en in zip(CHU_PHU[:2], EN_PHU)]
    return canh, d14, phu


def du_lieu_chu(ngon, bang=None):
    """(canh, dòng 14 giây, chữ phụ) cho một thứ tiếng."""
    if ngon == "vi":
        return CANH, DONG_14_GIAY, CHU_PHU
    key = tuple(sorted((k, tuple(sorted(v.items()))) for k, v in (bang or {}).items()))
    return _canh_ngon(ngon, key)


FPS_RA = 24
SO_KHUNG_RA = round(SO_KHUNG * FPS_RA / 30)                 # 717 khung, giữ 29,87 s ở 1×
# CTA hiện sau dòng chữ cuối của nguồn (khung 817) và tắt trước 10 khung xuất cuối.
CTA = (-(-817 * FPS_RA // 30), dung_chung.khoang_follow(SO_KHUNG_RA, FPS_RA)[1])
KHUNG_BAM = dung_chung.khung_bam_follow(CTA)
# Câu nói cuối: sau khi nội dung khoa học đã rõ, xong trước tiếng ting của cú bấm.
LOI_CUOI_TU = 25.75
LOI_CUOI_DEN = round(KHUNG_BAM / FPS_RA - .12, 3)


LOI_MO_DAU = "Nghe tiếng dế, đoán nhiệt độ."


def ten_doc(ten_kenh):
    """Tên kênh để đọc: bỏ tiền tố SCIENCE OF, viết hoa chữ đầu (PIVOLTO → Pivolto)."""
    t = (ten_kenh or "Pivolto").strip()
    if t.upper().startswith("SCIENCE OF "):
        t = t[11:]
    return t[:1].upper() + t[1:].lower() if t.isupper() else t


def bo_sung_loi_binh(kq, ten_kenh):
    """Bắt buộc đủ hai câu: câu mở (0–2,05 s) và câu kêu gọi cuối (sau phần khoa học, trước ting).

    Codex viết câu theo tình huống; câu nào thiếu hoặc lệch khung thì Xưởng dùng câu mặc định."""
    ds = [m for m in (kq.get("loi_binh_vi") or []) if isinstance(m, dict) and str(m.get("vi", "")).strip()]
    mo = next((m for m in ds if float(m.get("tu", 99)) < KET_LOI_MO_DAU - .3), None)
    cuoi = next((m for m in ds if float(m.get("tu", 0)) >= LOI_CUOI_TU - .6), None)
    # Câu mở của mẫu này cố định (người dùng duyệt): đọc đủ "Nghe tiếng dế, đoán nhiệt độ."
    mo = {"tu": .08, "den": KET_LOI_MO_DAU - .42, "vi": LOI_MO_DAU}
    cau = (cuoi or {}).get("vi") or f"Ở chỗ bạn bao nhiêu độ? Theo dõi {ten_doc(ten_kenh)} nhé."
    cuoi = {"tu": LOI_CUOI_TU, "den": LOI_CUOI_DEN, "vi": cau}
    kq["loi_binh_vi"] = [mo, cuoi]
    # Đoạn giữ tiếng gốc do Xưởng đo (tiếng dế + bộ đếm); bỏ khoảng Codex tự khai vì có thể
    # phủ cả câu cuối. Điểm lặp cuối video được loi_binh.moc_doc tự giữ.
    kq["giu_tieng_goc"] = [{"tu": KET_LOI_MO_DAU, "den": KET_DOAN_NGHE_DE}]
    return kq


def khung_nguon(k):
    """Khung nguồn 30 fps cho khung xuất k (lấy theo mốc thời gian, làm tròn gần nhất)."""
    return min(SO_KHUNG - 1, int(k * 30 / FPS_RA + .5))


def ve_chu_canh(fr, i, ngon="vi", bang=None, do_dong=None, ghi=None):
    canh_ds, d14, phu = du_lieu_chu(ngon, bang)
    canh = next((c for c in canh_ds if c[0] <= i < c[1]), None)
    if canh:
        dong = list(canh[2])
        if 44 <= i < 115:
            dong.append(d14)
        for tile, y, dinh, do in bo_cuc(dong, ngon, ghi):
            dan_chu(fr, tile, 360, y, dinh)
            if do_dong is not None:
                do_dong.setdefault(i, []).append({**do, "y_than": y})
    for a, b, x, top, cap, spans in phu:
        if a <= i < b:
            tile, dinh, do = dong_chu(tuple(spans), cap, ngon)
            c = cap
            while do["rong_muc"] > 300 and c > cap * .6:      # nhãn bộ đếm: không lấn quá xa
                c -= 1
                tile, dinh, do = dong_chu(tuple(spans), c, ngon)
            dan_chu(fr, tile, x, top + (cap - c), dinh)
    return canh


def xoa_nen_troi(fr, rect, x_cat=None, y_cat=0):
    """Xóa chữ nguồn (nét sáng + viền tối) trên nền trời bằng màu trời của CHÍNH khung này.

    Mỗi hàng lấy trung vị các điểm trời cùng hàng, nên không dán nội dung của khung khác
    (bóng nhiệt kế cũ, vệt mây lệch). Từ hàng `y_cat` trở xuống không đụng cột ≥ `x_cat`
    (thân nhiệt kế)."""
    x, y, r, b = [round(q * 2) for q in rect]
    area = fr[y:b, x:r]
    if area.shape[0] < 2 or area.shape[1] < 8:
        return
    giu = np.zeros(area.shape[:2], bool)
    if x_cat is not None:
        giu[max(0, y_cat - y):, max(0, x_cat - x):] = True
    mx = area.max(axis=2).astype(np.int16)
    muc_troi = int(np.percentile(mx[~giu], 35)) if (~giu).any() else 100
    sang = (mx > max(150, muc_troi + 50)) & ~giu
    toi = mx < muc_troi - 45
    gan = cv2.dilate(sang.astype(np.uint8), np.ones((11, 11), np.uint8)) > 0
    # Nét chữ, viền tối và cả điểm mép khử răng cưa (lệch khỏi màu trời) quanh nét.
    lech = np.abs(mx - muc_troi) > 22
    chu = sang | (gan & (toi | lech))
    chu = (cv2.dilate(chu.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0) & ~giu
    troi = ~chu & ~toi & ~giu & (mx <= max(150, muc_troi + 50))
    mau = np.zeros((area.shape[0], 3), np.float32)
    co = np.zeros(area.shape[0], bool)
    for k in range(area.shape[0]):
        p = area[k][troi[k]]
        if len(p) >= 12:
            mau[k] = np.median(p, axis=0)
            co[k] = True
    if not co.any():
        return
    idx = np.flatnonzero(co)
    for c in range(3):
        mau[:, c] = np.interp(np.arange(area.shape[0]), idx, mau[idx, c])
    nen_moi = np.broadcast_to(mau[:, None, :], area.shape).astype(np.uint8)
    area[chu] = nen_moi[chu]


def xoa_vien_toi(fr, rect, x_cat=None):
    """Xóa phần bóng/viền tối của chữ nguồn tràn xuống dưới vùng xóa chính (không đụng điểm sáng)."""
    x, y, r, b = [round(q * 2) for q in rect]
    if x_cat is not None:
        r = min(r, x_cat)
    area = fr[y:b, x:r]
    if area.size == 0:
        return
    mx = area.max(axis=2).astype(np.int16)
    muc = np.percentile(mx, 50)
    toi = mx < muc - 45
    for k in range(area.shape[0]):
        p = area[k][~toi[k]]
        if len(p) >= 12 and toi[k].any():
            area[k][toi[k]] = np.median(p, axis=0)


def xoa_chu_tren_vat(fr, rect, x_cat, y_cat):
    """Phần chữ số lớn nằm đè lên nhiệt kế (khung chuyển cảnh): chỉ lấy đúng nét vàng/xanh
    của chữ + viền tối sát nét, vá bằng inpaint từ chính nhiệt kế quanh đó."""
    x, y, r, b = [round(q * 2) for q in rect]
    y0, x0 = max(y, y_cat), max(x, x_cat)
    if y0 >= b or x0 >= r:
        return
    area = fr[y0:b, x0:r]
    B, G, R = [c.astype(np.int16) for c in cv2.split(area)]
    vang = (R > 215) & (G > 160) & (B < 115)
    xanh = (B > 215) & (G > 160) & (R < 150) & (B - R > 85)
    net = (vang | xanh).astype(np.uint8)
    if net.sum() < 12:
        return
    gan = cv2.dilate(net, np.ones((9, 9), np.uint8)) > 0
    toi = (area.max(axis=2) < 60) & gan
    m = cv2.dilate((net > 0) | toi, np.ones((3, 3), np.uint8)).astype(np.uint8) * 255
    area[:] = cv2.inpaint(area, m, 4, cv2.INPAINT_TELEA)


def xu_ly_khung(fr, raw, i, plate, kenh, ten_kenh, ngon, thong_ke):
    """Một bản ngôn ngữ trên một khung BGR (sửa tại chỗ).

    EN giữ nguyên chữ gốc; TH/KO/JA xóa chữ cảnh + nhãn rồi vẽ bản dịch, giữ số °F của nguồn;
    VI thêm đổi nhãn nhiệt kế °C và các số nhiệt độ lớn. Mọi bản đều thay tên kênh trên cột."""
    cold = 549 <= i < 661
    if ngon == "vi" and plate is not None:
        _nhiet_ke(fr, plate, cold)
        thong_ke["khung_nhiet_ke"] += 1
    if ten_kenh and kenh is not None:
        _thay_kenh(fr, raw, kenh, ten_kenh)
        thong_ke["khung_bam_ten_kenh"] += 1
    if ngon == "en":
        return
    x_cat = None if plate is None else plate[0] * 2 - 6
    y_cat = 0 if plate is None else plate[1] * 2 - 44
    # Xóa chữ nguồn ở mọi khung, kể cả khung mờ vào/ra và khung chuyển cảnh.
    if 0 < i < 818:
        xoa_nen_troi(fr, (31, 82, 329, 160), x_cat, y_cat)
    if 1 <= i < 437:
        erase(fr, (136, 225, 224, 254), "light")
    if 149 <= i < 241:
        erase(fr, (150, 424, 213, 454), "light")
    if ngon == "vi" and 437 <= i < 720:
        xoa_nen_troi(fr, (65, 158, 299, 211), x_cat, y_cat)
        if x_cat is not None:
            xoa_chu_tren_vat(fr, (65, 158, 299, 213), x_cat, y_cat)
        xoa_vien_toi(fr, (65, 209, 299, 215), x_cat)
        if i < 552:
            xoa_nen_troi(fr, (125, 217, 235, 239), x_cat, y_cat)


def dung(video, hinh, ctx, ten_kenh, follow, bang=None):
    """hinh = {thứ tiếng: MP4 hình}. Dựng 717 khung 24 fps CFR ở 1× cho mọi bản trong một lượt đọc
    (khung nguồn chọn theo mốc thời gian). Trả số đo khi xuất."""
    if isinstance(hinh, (str, Path)):
        hinh = {"vi": Path(hinh)}
    ghi = {n: nen.GhiVideo(p, 720, 1280, FPS_RA) for n, p in hinh.items()}
    thong_ke = {"khung": 0, "khung_nhiet_ke": 0, "khung_follow": {n: 0 for n in hinh}, "khung_bam_ten_kenh": 0,
                "phong_to": [], "fps": FPS_RA, "rong": 720, "cao": 1280, "giam_co": []}
    tk_ngon = {n: {"khung_nhiet_ke": 0, "khung_bam_ten_kenh": 0} for n in hinh}
    mau_kenh = truoc_kenh = None
    do_dong = {n: {} for n in hinh}
    nho_follow = {}
    nguon = []
    k = 0
    try:
        for i, rgb in nen.DocKhung(video):
            ctx.kiem_huy()
            if mau_kenh is None:
                mau_kenh = _mau_kenh(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
            if k >= SO_KHUNG_RA or khung_nguon(k) != i:
                continue
            raw = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
            plate = _muc_nhiet_ke(raw, 549 <= i < 661)
            kenh = None
            if ten_kenh:
                truoc_kenh = kenh = _tim_kenh(raw, plate, mau_kenh, truoc_kenh)
            for n, g in ghi.items():
                fr = raw.copy()
                xu_ly_khung(fr, raw, i, plate, kenh, ten_kenh, n, tk_ngon[n])
                canh = None
                if n != "en":
                    canh = ve_chu_canh(fr, i, n, bang, do_dong[n] if k % 6 == 0 else None,
                                       thong_ke["giam_co"] if k % 6 == 0 else None)
                out = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
                if follow and dung_chung.ve_follow(out, k, CTA, n, ten_kenh or "", nho_follow):
                    thong_ke["khung_follow"][n] += 1
                elif k >= CTA[1] and canh:
                    raise nen.LoiNguoiDung("Đuôi nối vòng còn chữ cảnh.")
                g.ghi(out)
            nguon.append(i)
            k += 1
            thong_ke["khung"] = k
            if k % 24 == 0:
                ctx.tien_do(k / SO_KHUNG_RA, f"Dựng khung {k}/{SO_KHUNG_RA}")
        if k != SO_KHUNG_RA:
            raise nen.LoiNguoiDung(f"Dựng được {k}/{SO_KHUNG_RA} khung của mẫu con dế.")
        for g in ghi.values():
            g.xong()
    except BaseException:
        for g in ghi.values():
            g.huy()
        raise
    thong_ke["khung_nhiet_ke"] = tk_ngon.get("vi", {}).get("khung_nhiet_ke", 0)
    thong_ke["khung_bam_ten_kenh"] = next(iter(tk_ngon.values()))["khung_bam_ten_kenh"]
    thong_ke["khung_bam_follow"] = KHUNG_BAM if follow else None
    thong_ke["cta"] = list(CTA)
    thong_ke["thoi_luong_ra"] = SO_KHUNG_RA / FPS_RA
    thong_ke["do_chu"] = {n: {str(a): b for a, b in list(d.items())[::4]} for n, d in do_dong.items()}
    gc = {(x["ngon"], x["chu"]): x for x in thong_ke["giam_co"]}
    thong_ke["giam_co"] = list(gc.values())
    thong_ke["khung_nguon_dau_cuoi"] = [nguon[0], nguon[-1]] if nguon else []
    return thong_ke
