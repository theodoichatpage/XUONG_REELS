"""Bản dịch VI đã kiểm cho mẫu Science in 8bit về con dế.

Chỉ áp dụng mốc khung đã đo cho đúng tệp gốc. Dùng bộ OCR cho clip khác.
"""
from functools import lru_cache
from hashlib import file_digest
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import nen

font = Path(__file__).with_name("font") / "Tiny5.ttf"
yellow = (110, 219, 255)
cream = (226, 246, 255)
black = (22, 20, 27)
SHA256 = "03301921a9d0321b91df870f24d4ad41da3394b187f9364d4fd90779b1b95988"
SO_KHUNG = 896
# Mốc xuất hiện quét trực tiếp từ pixel chữ của nguồn 720x1280 / 30 fps.
MOC = (3, 115, 227, 241, 339, 423, 437, 549, 605, 661, 717, 815)
CAPTION_GOC = ((428, 42), (536, 42), (382, 28))
CTA = (818, 875)

def khop(video):
    if (video.rong, video.cao, video.fps) != (720, 1280, 30) or abs(video.thoi_luong - 30) > 0.3:
        return False
    with video.path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest() == SHA256

@lru_cache(maxsize=256)
def glyph(s,size,color,edge,target_width):
    if size >= 70:
        f = ImageFont.truetype("C:/Windows/Fonts/seguisb.ttf", size)
    else:
        f = ImageFont.truetype(str(font), size)
        f.set_variation_by_axes([400, 100, 0, 0, 0])
    x,y,r,b=f.getbbox(s)
    im=Image.new("L",(r-x+8,b-y+8))
    ImageDraw.Draw(im).text((4-x,4-y),s,font=f,fill=255)
    mask=np.asarray(im)
    mask=np.where(mask>=100,255,0).astype(np.uint8)
    # Thicken the fill separately from the original-style dark outline.
    weight=1
    mask=cv2.dilate(mask,np.ones((weight,weight),np.uint8))
    xx,yy,w,h=cv2.boundingRect(mask)
    mask=mask[yy:yy+h,xx:xx+w]
    height = 84 if size >= 100 else (28 if size >= 70 else (10 if size == 24 else h))
    if size >= 70:
        width = min(round(w * height / h), round(target_width*2) if target_width else 615)
    else:
        width = round(target_width*2) if target_width else w
    mask=cv2.resize(mask,(width,height),interpolation=cv2.INTER_AREA if size>=70 else cv2.INTER_NEAREST)
    p=edge+2
    mask=np.pad(mask,p)
    rim=cv2.dilate(mask,np.ones((2*edge+1,2*edge+1),np.uint8))
    tile=np.zeros((*mask.shape,4),dtype=np.uint8)
    tile[:,:,:3]=black
    tile[mask>0,:3]=color
    tile[:,:,3]=rim
    return tile
def put(fr,s,x,y,size,color=cream,edge=2,center=True,width=0):
    a=glyph(s,size,color,edge,width)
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
        for part,color,weight in spans:
            name = "seguisb.ttf" if weight >= 500 else "segoeui.ttf"
            f = ImageFont.truetype(f"C:/Windows/Fonts/{name}", 56)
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
        src = cv2.resize(src, (w,height), interpolation=cv2.INTER_AREA)
        src=np.pad(src,((3,3),(3,3),(0,0)))
        rim=cv2.dilate(src[:,:,3],np.ones((3,3),np.uint8))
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
    edges=np.concatenate((fr[y:b,24:62],fr[y:b,657:710]),axis=1)
    clean_edges=np.concatenate((clean_frame[y:b,24:62],clean_frame[y:b,657:710]),axis=1)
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
def badge(fr,t):
    # Render a pixel-grid sprite at 1/3 resolution, then expand with nearest neighbor.
    stage=min(1,(t-27.1)/.43)
    clicked=t>=28.32
    sprite=np.zeros((85,242,4),dtype=np.uint8)
    off=round((1-stage)*14)
    c=(83,231,173,255) if clicked else (120,229,255,255)
    cv2.rectangle(sprite,(7,11+off),(223,66+off),(23,26,35,255),-1)
    cv2.rectangle(sprite,(8,12+off),(222,65+off),c,2)
    img=sprite[:,:,:3].copy()
    put(img,"ĐÃ THEO DÕI" if clicked else "+ THEO DÕI",55,20+off/2,21,tuple(c[:3]),1,width=82)
    sprite[:,:,:3]=img
    px=round(232-29*np.clip((t-27.65)/.67,0,1)); py=round(77-47*np.clip((t-27.65)/.67,0,1))
    arrow=np.array([[0,0],[0,22],[6,16],[11,25],[16,22],[11,14],[21,14]])+(px,py)
    cv2.fillPoly(sprite,[arrow],(251,252,255,255));cv2.polylines(sprite,[arrow],True,(16,20,28,255),2)
    if 28.32<=t<28.52:
        for dx,dy in [(-7,-4),(6,-8),(-8,5)]:
            cv2.line(sprite,(px+dx,py+dy),(px+2*dx,py+2*dy),c,2)
    a=cv2.resize(sprite,None,fx=2,fy=2,interpolation=cv2.INTER_NEAREST)
    x=(720-a.shape[1])//2;y=860
    region=fr[y:y+a.shape[0],x:x+a.shape[1]]
    opacity=a[:,:,3:]/255 * min(1.0, (CTA[1] / 30 - t) / 0.18)
    region[:]=region*(1-opacity)+a[:,:,:3]*opacity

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


def _nhiet_ke(fr, plate, cold, ten_kenh):
    left, top, bot = plate
    xc = left + (14 if cold else 18)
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
    y0 = bot+4
    erase(fr,(xc-5,y0-3,xc+5,y0+111),"light")
    if ten_kenh:
        ten = ten_kenh.upper()
        if not ten.startswith("SCIENCE OF "):
            ten = "SCIENCE OF " + ten
        for k, ch in enumerate(ten[:26]):
            if ch != " ":
                put(fr,ch,xc,y0+4+k*min(5.7,101/max(1,len(ten)-1)),13,(181,218,243),0,width=3.4)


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
    try:
        for i, rgb in nen.DocKhung(video):
            ctx.kiem_huy()
            fr = cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR)
            if clean is None:
                clean = fr.copy()
            cold = 549 <= i < 661
            plate = _muc_nhiet_ke(fr, cold)
            if plate is not None:
                _nhiet_ke(fr,plate,cold,ten_kenh)
                thong_ke["khung_nhiet_ke"] += 1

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
                    spans = ((text,cream,400),)
                    if 437 <= i < 549 and j == 0:
                        spans = (("30",yellow,570),(" TIẾNG GÁY ",cream,400),("+ 40",yellow,570))
                    elif i<115 and j==1:
                        spans = (("ĐOÁN ",cream,400),("NHIỆT ĐỘ",yellow,570))
                    height = 42 if i < 661 or j==0 else 28
                    lines.append((spans,height,width))
                if 44 <= i < 115:
                    lines.append(((("ĐẾM TRONG ",cream,370),("14",yellow,550),(" GIÂY",cream,370)),28,382))
                place_caption(fr,lines)
            if follow and CTA[0] <= i < CTA[1]:
                badge(fr,i/30)
                thong_ke["khung_follow"] += 1
            else:
                # The end is reserved for the uninterrupted original loop.
                if i >= CTA[1]:
                    assert not canh
            tep.ghi(cv2.cvtColor(fr,cv2.COLOR_BGR2RGB))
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
    thong_ke["thoi_luong_ra"] = SO_KHUNG/30
    return thong_ke
