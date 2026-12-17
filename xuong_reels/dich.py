"""Câu lệnh gửi ChatGPT (web, tài khoản của bạn) và đọc trả lời: sửa chữ tiếng Anh máy đọc, dịch 4 thứ tiếng, đánh
dấu dòng tên kênh / dòng đọc nhầm, chọn vùng phóng to, viết bình luận góc nhìn cá nhân, nội dung đăng bài."""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .nen import NGON_NGU, DocKhung, Video

DINH_DANG = "xuong-reels/ban-dich-1"
SO_KHUNG_CANH = 10

CAU_LENH = """Bạn giúp mình làm các bản ngôn ngữ cho một video ngắn (Reels). Mã việc: {ma}.
Video giữ nguyên hình, chỉ thay chữ. Ảnh đính kèm:
- {anh_dong}: ảnh cắt từng dòng chữ trên video, mã dòng (L01, L02…) ghi bên trái.
- {anh_canh}: {so_khung} khung của video, mỗi khung ghi "giây" (thời gian video gốc) và có lưới tọa độ theo điểm ảnh
  video gốc {rong}×{cao}.
Bảng dòng chữ (máy đọc, có thể sai chính tả) nằm cuối tin nhắn: id, en, tu/den (giây hiện), hop [x0, y0, x1, y1].

Việc cần làm:
1. "dong": với TỪNG dòng trong bảng:
   - "en": sửa chữ tiếng Anh cho đúng như trong ảnh (giữ chữ HOA/thường như gốc).
   - "ja", "ko", "th", "vi": dịch tự nhiên, văn phong Reels ngắn gọn, cùng giọng điệu; độ dài ≤ ~1,3 lần bản tiếng Anh;
     giữ mọi con số bằng chữ số 0–9. Đọc các dòng hiện cùng lúc như một câu rồi chia lại cho đúng từng dòng.
     Với nhiệt độ độc lập, VI dùng °C, EN/JA/KO/TH dùng °F. Nếu hình đang minh họa cách tính bằng °F, giữ phép tính,
     các số và °F ở các bước gốc. Ở bản VI, thêm kết quả gần đúng bằng °C sau kết quả gốc khi chỗ trên hình cho phép.
     Không biến đổi công thức thành biểu thức khác. Giữ các mốc thời lượng thật
     của thao tác đếm và đo. Cân độ dài theo bề rộng hộp chữ đã đo, ưu tiên làm nổi đúng cụm nhấn trong ảnh gốc.
   - "ten_kenh": true nếu dòng là tên kênh / @tài khoản / logo chữ của video gốc (sẽ thay bằng tên kênh của mình).
   - "bo": true nếu máy đọc nhầm thứ KHÔNG phải chữ (hoa văn, hình vẽ) hoặc chữ là một phần hình không nên đổi
     (biển số trong ảnh chụp, chữ trên bao bì thật…) — dòng đó giữ nguyên hình gốc.
   - "dong_bo_sung": mỗi nhãn hoặc ký hiệu nguồn bị OCR bỏ sót có một mục riêng, kể cả khi cùng nội dung.
     Mỗi mục có "en", "vi", "ko", "th", "ja", "tu", "den", "hop" theo khung nguồn, "cao_chu" theo pixel,
     "mau_chu" và "mau_nen" theo RGB. Nhãn lặp ở ba vị trí phải có ba dấu vết riêng với mốc hiện/tắt riêng.
     Tọa độ phải ôm sát mực, tránh các chi tiết hình nằm cạnh chữ.
2. "phong_to": 0–4 đoạn cần người xem NHÌN KỸ CHI TIẾT (vết thương, dụng cụ, con số, bộ phận đang được giải thích…):
   "tu"/"den" = giây (đoạn 1,5–5 giây), "vung" = [x0, y0, x1, y1] vùng chi tiết theo số trên lưới, "ly_do" ngắn.
   Không chọn đoạn có nhiều chữ rải khắp màn hình.
3. "binh_luan": 3–5 câu BÌNH LUẬN theo GÓC NHÌN CÁ NHÂN của chủ kênh {ten_kenh} (ngôi "mình"/"I": nhận xét, kinh nghiệm,
   mẹo thêm, cảm nghĩ, câu hỏi gợi người xem trả lời) — KHÔNG lặp lại chữ đã có trên video. "tu"/"den" = giây hiện
   (mỗi câu 2,5–5 giây, không chồng nhau, rải đều cả video, không đặt trong 3 giây cuối), mỗi câu ≤ 70 ký tự tiếng Anh,
   đủ "en", "ja", "ko", "th", "vi".
4. Viết lời bình đọc bằng đủ VI, EN, KO, TH, JA và đánh dấu khoảng bảo vệ âm thanh nguồn. Áp dụng skill bên dưới.
   - Chọn mốc theo clip hiện tại; mốc trong JSON mẫu chỉ minh họa cấu trúc.
   - "giu_tieng_goc": danh sách các đoạn cần tránh lời đọc, mỗi mục có "tu", "den".
   - "loi_binh_vi": ĐÚNG HAI đoạn có "tu", "den", "vi", "en", "ko", "th", "ja", viết theo nội dung clip này:
     (1) câu MỞ ngay đầu clip (bắt đầu 0–1 giây, ~6–10 âm tiết): câu hỏi / lời mời thử gắn tình huống của clip;
     (2) câu KẾT ở cuối, kết thúc trước nút Theo dõi (khoảng 3 giây trước khi hết video), ~8–11 âm tiết:
     hỏi người xem trả lời và mời theo dõi kênh {ten_kenh}. Không đọc lại phụ đề, không nói đáp án trước.
     Dùng lời nói rõ nghĩa ngay khi nghe, gọi đúng thao tác đang diễn ra. Ưu tiên “Bạn làm được động tác này không?”
     khi video mời thử một động tác. Tránh từ ví von khó nghe như “qua ải”. Các bản đọc phải tự nhiên theo tiếng đích.
5. "dang_bai": cho mỗi thứ tiếng en, ja, ko, th, vi: "tieu_de" (≤ 80 ký tự), "mo_ta" (2–3 câu, có góc nhìn cá nhân
   và câu kêu gọi theo dõi kênh {ten_kenh}), "hashtag" (5–8 thẻ).

{skill_loi_binh}

Trả lời bằng ĐÚNG MỘT khối ```json``` (không giải thích thêm), theo mẫu:
```json
{{"dinh_dang": "{dinh_dang}", "ma": "{ma}",
 "dong": [{{"id": "L01", "en": "DON'T SWALLOW", "ja": "飲み込まないで", "ko": "삼키지 마", "th": "อย่ากลืน",
           "vi": "ĐỪNG NUỐT", "ten_kenh": false, "bo": false}}],
 "phong_to": [{{"tu": 9.0, "den": 12.5, "vung": [150, 600, 600, 1000], "ly_do": "vết thương"}}],
 "binh_luan": [{{"tu": 3.0, "den": 6.5, "en": "I used to do this too — big mistake.", "ja": "…", "ko": "…",
                "th": "…", "vi": "Mình từng làm vậy — sai to luôn."}}],
 "giu_tieng_goc": [],
 "loi_binh_vi": [{{"tu": 0.1, "den": 2.0, "vi": "…"}}, {{"tu": 9.0, "den": 11.4, "vi": "… Theo dõi {ten_kenh} nhé."}}],
 "dang_bai": {{"en": {{"tieu_de": "…", "mo_ta": "…", "hashtag": ["#…"]}}, "ja": {{}}, "ko": {{}}, "th": {{}}, "vi": {{}}}}}}
```
Phải đủ {so_dong} dòng: {ds_id}.

===== BẢNG DÒNG CHỮ =====
{bang}
===== HẾT =====
"""


def anh_canh(v: Video, ra: Path) -> list[float]:
    """10 khung rải đều (5 × 2), ghi giây + lưới tọa độ video gốc."""
    giay = [round(v.thoi_luong * (i + 0.5) / SO_KHUNG_CANH, 2) for i in range(SO_KHUNG_CANH)]
    can = {int(t * v.fps): i for i, t in enumerate(giay)}
    anh = {}
    for i, fr in DocKhung(v):
        if i in can:
            anh[can[i]] = fr.copy()
        if i > max(can):
            break
    try:
        F, F2 = ImageFont.truetype("arial.ttf", 15), ImageFont.truetype("arialbd.ttf", 26)
    except OSError:
        F = F2 = ImageFont.load_default()
    w = 300 if v.cao >= v.rong else 420
    s = w / v.rong
    h = int(v.cao * s)
    buoc = 100 if v.rong >= 700 else 50
    tong = Image.new("RGB", (5 * (w + 12), 2 * (h + 44)), "#101014")
    for j, t in enumerate(giay):
        fr = anh.get(j)
        if fr is None:
            continue
        im = Image.fromarray(fr).resize((w, h))
        d = ImageDraw.Draw(im)
        for x in range(0, v.rong, buoc):
            d.line([(x * s, 0), (x * s, h)], fill=(0, 200, 100), width=1)
            if x % (2 * buoc) == 0:
                d.text((x * s + 1, 1), str(x), fill=(255, 255, 0), font=F, stroke_width=2, stroke_fill=(0, 0, 0))
        for y in range(0, v.cao, buoc):
            d.line([(0, y * s), (w, y * s)], fill=(0, 200, 100), width=1)
            if y % (2 * buoc) == 0:
                d.text((1, y * s + 1), str(y), fill=(255, 255, 0), font=F, stroke_width=2, stroke_fill=(0, 0, 0))
        x0, y0 = (j % 5) * (w + 12), (j // 5) * (h + 44)
        tong.paste(im, (x0, y0 + 40))
        ImageDraw.Draw(tong).text((x0 + 6, y0 + 6), f"{t:.1f} giây", fill=(255, 220, 80), font=F2)
    tong.save(ra, quality=90)
    return giay


def skill_loi_binh() -> str:
    path = Path(__file__).with_name("skills") / "loi-binh-tinh-huong" / "SKILL.md"
    return path.read_text(encoding="utf-8").split("---", 2)[-1].strip()


def cau_lenh(ma: str, dong: list[dict], v: Video, anh_dong: list[Path], anh_c: Path, ten_kenh: str) -> str:
    bang = "\n".join(json.dumps({"id": d["id"], "en": d["en"], "tu": d["tu"], "den": d["den"], "hop": d["hop"]},
                                ensure_ascii=False) for d in dong)
    return CAU_LENH.format(ma=ma, skill_loi_binh=skill_loi_binh(), anh_dong=", ".join(p.name for p in anh_dong) or "(không có)", anh_canh=anh_c.name,
                           so_khung=SO_KHUNG_CANH, rong=v.rong, cao=v.cao, ten_kenh=ten_kenh or "của mình",
                           dinh_dang=DINH_DANG, so_dong=len(dong), ds_id=", ".join(d["id"] for d in dong) or "(không)",
                           bang=bang or "(video không có chữ)")


def tim_json(chu: str) -> dict | None:
    """JSON trong trả lời ChatGPT (khối ```json``` hoặc đoạn {...} lớn nhất)."""
    for m in re.finditer(r"```(?:json)?\s*(\{.*?\})\s*```", chu, re.S):
        try:
            return json.loads(m.group(1))
        except ValueError:
            pass
    a, b = chu.find("{"), chu.rfind("}")
    if 0 <= a < b:
        try:
            return json.loads(chu[a:b + 1])
        except ValueError:
            return None
    return None


def thieu_ban_dich(dong, kq, ngon_ngu):
    """Nhận cả dữ liệu cũ từng được tự điền EN và báo thiếu bản dịch trước khi xuất."""
    import re
    ky_tu = {"ko": r"[가-힣ᄀ-ᇿㄱ-ㆎ]", "ja": r"[ぁ-ヿ㐀-鿿]", "th": r"[ก-๛]"}
    ban = kq.get("ban", {})
    bo = set(kq.get("bo", ())) | set(kq.get("ten_kenh", ()))
    loi = []
    for d in dong:
        if d["id"] in bo:
            continue
        ca = ban.get(d["id"], {})
        en = str(ca.get("en") or d["en"]).strip()
        # Số, công thức và đơn vị ngắn có thể dùng chung.
        can_dich = bool(re.search(r"[A-Za-z]{2,}", en)) and not re.fullmatch(
            r"(?i)[\d\W]*(?:CM|MM|KG|MIN|AM|PM)[\d\W]*", en)
        if not can_dich:
            continue
        for ng in ngon_ngu:
            if ng == "en":
                continue
            s = str(ca.get(ng) or "").strip()
            if not s or (ng in ky_tu and any(c.isalpha() for c in s) and not re.search(ky_tu[ng], s)):
                loi.append(f"{d['id']} / {ng.upper()}")
    return loi


def dong_bo_sung(raw, thoi_luong):
    """Nhận vùng chữ đã đối chiếu với hình nhưng không có trong bảng OCR."""
    ket_qua = []
    if not isinstance(raw, list):
        return ket_qua
    for item in raw[:100]:
        try:
            chu = {ng: str(item[ng]).strip() for ng in NGON_NGU}
            a, b = float(item["tu"]), float(item["den"])
            x, y, r, d = (int(v) for v in item["hop"])
            cao = int(item["cao_chu"])
            mc, mn = (list(map(int, item[k])) for k in ("mau_chu", "mau_nen"))
        except (TypeError, ValueError, KeyError, OverflowError):
            continue
        if (not all(chu.values()) or not 0 <= a < b <= thoi_luong or not 0 <= x < r or not 0 <= y < d
                or not 2 <= cao <= d-y or not all(len(c) == 3 and all(0 <= z <= 255 for z in c) for c in (mc, mn))):
            continue
        ket_qua.append({"id": f"BS{len(ket_qua) + 1}", **chu, "tu": a, "den": b, "hop": [x,y,r,d],
                        "cao_chu": cao, "mau_chu": mc, "mau_nen": mn, "vet": [],
                        "di_chuyen": False})
    return ket_qua


def doc_tra_loi(chu_hay_dict, dong: list[dict], thoi_luong: float) -> tuple[dict, list[str]]:
    """→ (kết quả đã chuẩn hóa, lỗi). Kết quả: {ban{id:{ng:chu}}, ten_kenh[ids], bo[ids], phong_to, binh_luan,
    dang_bai}. Thiếu dòng / thứ tiếng thì dùng tiếng Anh và báo trong lỗi (vẫn dùng được)."""
    d = chu_hay_dict if isinstance(chu_hay_dict, dict) else tim_json(str(chu_hay_dict or ""))
    if not isinstance(d, dict) or not isinstance(d.get("dong", []), list):
        return {}, ["Không thấy khối JSON đúng mẫu trong trả lời."]
    loi = []
    theo_id = {str(e.get("id")): e for e in d.get("dong") or [] if isinstance(e, dict)}
    ban, kenh, bo = {}, [], []
    for x in dong:
        e = theo_id.get(x["id"])
        if e is None:
            loi.append(f"thiếu dòng {x['id']}")
            e = {}
        en = str(e.get("en") or x["en"]).strip()
        r = {"en": en}
        for ng in NGON_NGU:
            if ng != "en":
                s = str(e.get(ng) or "").strip()
                if not s and e:
                    loi.append(f"{x['id']} thiếu {ng}")
                r[ng] = s
        ban[x["id"]] = r
        if e.get("ten_kenh"):
            kenh.append(x["id"])
        if e.get("bo"):
            bo.append(x["id"])
    pt = []
    for z in d.get("phong_to") or []:
        try:
            pt.append({"tu": float(z["tu"]), "den": float(z["den"]), "vung": [float(t) for t in z["vung"]][:4],
                       "ly_do": str(z.get("ly_do") or "")[:80]})
        except (KeyError, TypeError, ValueError):
            continue
    bl = []
    for b in d.get("binh_luan") or []:
        try:
            tu, den = float(b["tu"]), float(b["den"])
        except (KeyError, TypeError, ValueError):
            continue
        en = str(b.get("en") or "").strip()
        if not en or den - tu < 1.0 or tu >= thoi_luong:
            continue
        r = {"tu": max(0.0, tu), "den": min(thoi_luong, den), "en": en[:120]}
        for ng in NGON_NGU:
            r[ng] = (str(b.get(ng) or "").strip() or en)[:120]
        if bl and r["tu"] < bl[-1]["den"]:
            r["tu"] = bl[-1]["den"] + 0.2
        if r["den"] - r["tu"] >= 1.5:
            bl.append(r)
    def khoang(muc, co_chu=False):
        ra = []
        if not isinstance(muc, list):
            return ra
        for item in muc:
            try:
                a, b = float(item["tu"]), float(item["den"])
            except (KeyError, TypeError, ValueError):
                continue
            if not np.isfinite([a, b]).all() or not 0 <= a < b <= thoi_luong:
                continue
            e = {"tu": a, "den": b}
            if co_chu:
                chu = str(item.get("vi") or "").strip()
                if not chu or a > thoi_luong - 1.5:
                    continue
                b = min(b, thoi_luong - .7)          # câu kết sát cuối: kẹp lại, Xưởng xếp lại khi phối
                if b - a < .8:
                    a = max(0.0, b - 1.2)
                e["vi"] = chu
                for ngon in ("en", "ko", "th", "ja"):
                    if text := str(item.get(ngon) or "").strip():
                        e[ngon] = text
            ra.append(e)
        return sorted(ra, key=lambda item: item["tu"])

    giu_tieng_goc = khoang(d.get("giu_tieng_goc"))
    loi_binh_vi = []
    for item in khoang(d.get("loi_binh_vi"), co_chu=True):
        # Không bỏ câu chồng đoạn giữ tiếng: Xưởng xếp lại khi phối (loi_binh.moc_doc), câu mở + kết là bắt buộc.
        loi_binh_vi.append(item)
    if len(loi_binh_vi) < 2:
        loi.append(f"loi_binh_vi có {len(loi_binh_vi)} câu; cần đúng 2 (mở + kết).")
    db = d.get("dang_bai") if isinstance(d.get("dang_bai"), dict) else {}
    return {"ban": ban, "ten_kenh": kenh, "bo": bo, "phong_to": pt[:4], "binh_luan": bl[:6], "dang_bai": db, "loi_binh_vi": loi_binh_vi[:3], "giu_tieng_goc": giu_tieng_goc, "dong_bo_sung": dong_bo_sung(d.get("dong_bo_sung"), thoi_luong)}, loi


def van_ban_dang_bai(db: dict, ngon_ngu: list[str]) -> str:
    phan = []
    for ng in ngon_ngu:
        e = db.get(ng) or {}
        tag = e.get("hashtag") or []
        tag = " ".join(tag) if isinstance(tag, list) else str(tag)
        phan.append(f"===== {ng.upper()} =====\n{e.get('tieu_de', '')}\n\n{e.get('mo_ta', '')}\n\n{tag}\n")
    return "\n".join(phan)


def _np(x):
    return np.asarray(x)
