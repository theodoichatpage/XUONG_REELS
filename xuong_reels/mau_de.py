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
CAPTION_GOC = ((428, 42), (536, 42), (382, 28))
CTA = (817, dung_chung.khoang_follow(SO_KHUNG, 30)[1])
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

@lru_cache(maxsize=64)
def caption_lines(lines):
    layers=[]
    for spans,height,target_width in lines:
        faces=[]
        for part,color in spans:
            f = bynex(56)
            faces.append((part,color,f))
        top=min(f.getbbox(part)[1] for part,_,f in faces)
        bot=max(f.getbbox(part)[3] for part,_,f in faces)
        width=round(sum(f.getlength(part) for part,_,f in faces))+6
        im=Image.new("RGBA",(width,bot-top+6))
        d=ImageDraw.Draw(im)
        x=3
        for part,c,f in faces:
            d.text((round(x),3-top),part,font=f,fill=(*c,255))
            x+=f.getlength(part)
        src=np.asarray(im)
        mask=(src[:,:,3]>=105).astype(np.uint8)*255
        x,y,w,h=cv2.boundingRect(mask)
        src=src[y:y+h,x:x+w].copy()
        src[:,:,3]=mask[y:y+h,x:x+w]
        scale = min(height / h, (target_width or 615) / w)
        w, height = round(w * scale), round(h * scale)
        src = cv2.resize(src, (w,height), interpolation=cv2.INTER_NEAREST)
        src=np.pad(src,((4,4),(4,4),(0,0)))
        rim=cv2.dilate(src[:,:,3],np.ones((7,7),np.uint8))
        src[:,:,:3][src[:,:,3]==0]=black
        src[:,:,3]=rim
        layers.append(src)
    return layers

def place_caption(fr,lines,top=180):
    yy=top-3
    for layer in caption_lines(tuple(lines)):
        h,w=layer.shape[:2]
        x=(720-w)//2
        dst=fr[yy:yy+h,x:x+w]
        opacity=layer[:,:,3:]/255
        dst[:]=dst*(1-opacity)+layer[:,:,:3]*opacity
        yy+=h+4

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


# (mốc đầu, mốc sau, chữ VI, chiều rộng nét tại 720 px)
CANH = (
    (3,115,("NGHE TIẾNG DẾ","ĐOÁN NHIỆT ĐỘ"),(428,536)),
    (115,227,("DẾ GÁY BẰNG","ĐÔI CÁNH"),(494,341)),
    (241,339,("BẮT ĐẦU TỪ 40 °F","MỖI TIẾNG GÁY +1 °F"),(482,427)),
    (339,423,("ĐẾM TIẾP…",),(500,)),
    (423,437,("DỪNG!",),(208,)),
    (437,549,("30 TIẾNG GÁY + 40",),(500,)),
    (549,605,("ĐÊM LẠNH","SỐ TIẾNG GÁY GIẢM MỘT NỬA"),(386,534)),
    (605,661,("DẾ LÀ ĐỘNG VẬT BIẾN NHIỆT","TRỜI LẠNH, CƠ CO CHẬM"),(422,501)),
    (661,717,("ĐÊM ẤM","CƠ CO NHANH, DẾ GÁY DỒN"),(386,550)),
    (717,815,("ĐÊM HÈ TỚI","THỬ ĐẾM TIẾNG DẾ!"),(418,446)),
)


def dung(video, hinh, ctx, ten_kenh, follow):
    """Dựng đúng 896 khung ở 1×. Trả các số kiểm được đo khi xuất."""
    tep = nen.GhiVideo(hinh, 720, 1280, 30)
    thong_ke = {"khung": 0, "khung_nhiet_ke": 0, "khung_follow": 0, "khung_qc": 0,
                "kich_thuoc_chu_goc": CAPTION_GOC, "phong_to": [], "fps": 30, "rong": 720, "cao": 1280}
    clean = None
    mau_kenh = None
    truoc_kenh = None
    thong_ke['khung_bam_ten_kenh'] = 0
    try:
        nho_follow = {}
        for i, rgb in nen.DocKhung(video):
            ctx.kiem_huy()
            fr = cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR)
            if clean is None:
                clean = fr.copy()
                mau_kenh = _mau_kenh(clean)
            raw = fr.copy()
            cold = 549 <= i < 661
            plate = _muc_nhiet_ke(fr, cold)
            if plate is not None:
                _nhiet_ke(fr,plate,cold)
                thong_ke["khung_nhiet_ke"] += 1
            if ten_kenh:
                truoc_kenh = _tim_kenh(raw, plate, mau_kenh, truoc_kenh)
                if truoc_kenh is not None:
                    _thay_kenh(fr, raw, truoc_kenh, ten_kenh)
                    thong_ke["khung_bam_ten_kenh"] += 1

            # Mask preparation runs on every frame, including fades and cuts.
            if 0 < i < 818:
                sky_restore(fr,clean,(31,82,329,160))
            if 1 <= i < 437:
                erase(fr,(136,225,224,254),"light")
                if 3 <= i < 423:
                    put(fr,"TIẾNG GÁY",180,240,34,cream,2,width=75)
            if 149 <= i < 241:
                erase(fr,(150,424,213,454),"light")
                if i < 227:
                    put(fr,"GỜ RĂNG",180,441,25)
            if 433 <= i < 720:
                sky_restore(fr,clean,(65,158,299,211))
                sky_restore(fr,clean,(125,207,235,239))
                if 437 <= i < 441:
                    # The flash wipe weakens the old lettering and hides its outline.
                    # Estimate the background in each column on the cleared sky just above it.
                    patch = fr[326:425,135:595]
                    color = np.median(fr[312:324,135:595],axis=0).astype(np.uint8)
                    patch[:] = color[None,:,:]
                if 437 <= i < 717:
                    if i < 549:
                        put(fr,"= 70 °F",180,188,106,yellow,2,width=215)
                        put(fr,"≈ 21 °C",180,224,80,cream,1,width=106)
                    else:
                        s = "12,8 °C" if cold else "21,1 °C"
                        put(fr,s,180,189,106,(252,214,145) if cold else yellow,2,width=158)

            canh = next((c for c in CANH if c[0] <= i < c[1]),None)
            if canh:
                _,_,texts,widths = canh
                lines = []
                for j,(text,width) in enumerate(zip(texts,widths)):
                    spans = ((text,cream),)
                    if 437 <= i < 549 and j == 0:
                        spans = (("30",yellow),(" TIẾNG GÁY ",cream),("+ 40",yellow))
                    elif 115 <= i < 227 and j == 1:
                        spans = ((text,yellow),)
                    elif i<115 and j==1:
                        spans = (("ĐOÁN ",cream),("NHIỆT ĐỘ",yellow))
                    height = 42 if i < 661 or j==0 else 28
                    lines.append((spans,height,width))
                if 44 <= i < 115:
                    lines.append(((("ĐẾM TRONG ",cream),("14",yellow),(" GIÂY",cream)),28,382))
                place_caption(fr,lines)
            rgb = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
            if follow and dung_chung.ve_follow(rgb, i, CTA, "vi", ten_kenh or "", nho_follow):
                thong_ke["khung_follow"] += 1
            else:
                # The end is reserved for the uninterrupted original loop.
                if i >= CTA[1]:
                    assert not canh
            tep.ghi(rgb)
            thong_ke["khung"] += 1
            thong_ke["khung_qc"] += 1
            if i % 30 == 0:
                ctx.tien_do(i/SO_KHUNG,f"Soát khung {i}/{SO_KHUNG}")
        if thong_ke["khung"] != SO_KHUNG:
            raise nen.LoiNguoiDung("Số khung khác bản gốc của mẫu con dế.")
        tep.xong()
    except BaseException:
        tep.huy()
        raise
    thong_ke["khung_bam_follow"] = dung_chung.khung_bam_follow(CTA) if follow else None
    thong_ke["fps"] = 30
    thong_ke["thoi_luong_ra"] = SO_KHUNG/30
    return thong_ke
