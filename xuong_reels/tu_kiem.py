"""Tự kiểm: các phần không cần mạng / ChatGPT. Có video mẫu thì kiểm thêm đọc chữ + xuất thử 4 giây."""
from __future__ import annotations

import json
import traceback
from pathlib import Path

import numpy as np

from .nen import thu_muc_tam

KQ: list[tuple[str, bool, str]] = []


def muc(ten):
    def boc(f):
        def chay(*a):
            try:
                ghi = f(*a)
                KQ.append((ten, True, ghi or ""))
            except Exception as exc:   # noqa: BLE001
                KQ.append((ten, False, f"{exc}\n{traceback.format_exc(limit=3)}"))
        return chay
    return boc


@muc("FFmpeg + phông chữ 5 thứ tiếng")
def k_moi_truong():
    from . import ve_chu
    from .nen import tim_ffmpeg
    tim_ffmpeg(), tim_ffmpeg("ffprobe")
    for ng in ("en", "vi", "ja", "ko", "th"):
        a = ve_chu.alpha_dong({"en": "Hello", "vi": "Xin chào Việt", "ja": "こんにちは", "ko": "안녕하세요",
                               "th": "สวัสดีครับ"}[ng], ng, 48)
        assert a.shape[0] > 20 and a.max() > 200, ng
    return "đủ"


@muc("Chữ Thái có dấu % và dấu thanh")
def k_thai():
    from . import ve_chu
    a = ve_chu.alpha_dong("ลดลง 40% ที่นี่", "th", 48)
    assert a.shape[1] > 150
    return f"{a.shape[1]} điểm ảnh"


@muc("Lọc phong cách Pixel / 2D giữ màu đỏ nhỏ")
def k_loc():
    from .dung import loc
    img = np.full((1920, 1080, 3), 230, np.uint8)
    img[900:960, 500:560] = (220, 30, 30)
    for k in ("pixel", "2d"):
        r = loc(img, k)
        p = r[930, 530].astype(int)
        assert p[0] > 150 and p[1] < 90, (k, p)
    r = loc(img, "goc")
    assert r is img
    return "đỏ còn đỏ"


@muc("Phóng to: kế hoạch + dừng khi có chữ mới ngoài khung")
def k_zoom():
    from .dung import ke_phong_to, zoom_luc
    from .nen import Video
    v = Video(Path("x"), 1080, 1920, 30, 20, False)
    dong = [{"hop": [100, 100, 980, 180], "tu": 6.0, "den": 9}]
    ke = ke_phong_to([{"tu": 2, "den": 8, "vung": [300, 800, 700, 1200]}], dong, v)
    assert len(ke) == 1 and abs(ke[0]["den"] - 5.95) < 0.01, ke
    z = zoom_luc(4.0, ke)
    assert z and z[0] > 1.3
    assert zoom_luc(1.0, ke) is None
    return f"{ke[0]['muc']}× {ke[0]['tu']}–{ke[0]['den']} s"


@muc("Đọc trả lời ChatGPT và phát hiện dòng chưa dịch")
def k_doc_tra_loi():
    from .dich import doc_tra_loi, thieu_ban_dich
    dong = [{"id": "L01", "en": "HELO"}, {"id": "L02", "en": "@OLDNAME"}]
    tl = "```json\n" + json.dumps({"dong": [{"id": "L01", "en": "HELLO", "vi": "XIN CHÀO", "ja": "こんにちは"},
                                            {"id": "L02", "en": "@OLDNAME", "ten_kenh": True}],
                                   "phong_to": [{"tu": 1, "den": 3, "vung": [0, 0, 100, 100]}],
                                   "binh_luan": [{"tu": 2, "den": 5, "en": "I love this.", "vi": "Mình thích."}],
                                   "dang_bai": {"en": {"tieu_de": "T"}}}, ensure_ascii=False) + "\n```"
    kq, loi = doc_tra_loi(tl, dong, 20)
    assert kq["ban"]["L01"]["vi"] == "XIN CHÀO" and kq["ban"]["L01"]["ko"] == ""
    assert thieu_ban_dich(dong, kq, ["ko", "ja"]) == ["L01 / KO"]
    assert kq["ten_kenh"] == ["L02"] and len(kq["binh_luan"]) == 1 and kq["binh_luan"][0]["th"] == "I love this."
    assert any("ko" in x for x in loi)
    return f"{len(loi)} lưu ý"


@muc("Thẻ bình luận + thẻ follow 5 thứ tiếng")
def k_the():
    from . import ve_chu
    for ng in ("en", "vi", "ja", "ko", "th"):
        a = ve_chu.the_binh_luan("I tried this once and it really works, try it yourself!", ng, 970, "Pivolto")
        b = ve_chu.the_follow(ng, "Pivolto", False)
        assert a.shape[2] == 4 and 100 < a.shape[0] < 400 and b.shape[0] > 33 and b.shape[2] == 4, ng
    return "đủ"


@muc("Nhạc mới: đúng độ dài, không chói, mỗi nước khác nhau")
def k_nhac():
    from . import nhac
    from .nen import SR
    t = np.arange(SR * 12) / SR
    goc = (0.2 * np.sin(2 * np.pi * 220 * t) * (np.sin(2 * np.pi * 2 * t) > 0))[:, None].repeat(2, 1)
    m = nhac.do_nhac(goc.astype(np.float32))
    ra = {}
    for ng in ("en", "ja", "ko", "th", "vi"):
        x = nhac.tao(ng, m, 9.6, 1.25)
        assert abs(len(x) / SR - 9.6) < 0.05, ng
        assert nhac.do_choi(x) < 3.0, (ng, nhac.do_choi(x))
        assert np.abs(x).max() <= 0.9
        ra[ng] = x
    assert np.abs(ra["en"] - ra["ja"]).mean() > 0.005
    return f"{m['bpm']:.0f} BPM"


@muc("Đồng bộ nhạc chép với hình 1× và 1,25×")
def k_nhac_khop_hinh():
    from unittest.mock import patch

    from . import nhac

    chep = {"not": [(1.25, 69, 1.0)] * 8, "trong_tram": [(2.5, 1.0)],
            "trong_gion": [(3.75, 1.0)], "hop_am": [(25.0, 0, False)]}
    with patch.object(nhac, "tao_chep") as tao:
        nhac.tao("vi", {}, 30.0, 1.0, chep)
        assert tao.call_args.args[2] == chep
        nhac.tao("vi", {}, 24.0, 1.25, chep)
        da_doi = tao.call_args.args[2]
    assert [da_doi[k][0][0] for k in chep] == [1.0, 2.0, 3.0, 20.0]
    assert chep["hop_am"][0][0] == 25.0

    from .nen import SR

    mau = np.zeros(6 * SR)
    t = np.arange(int(0.14 * SR)) / SR
    xung = 0.4 * np.exp(-t / 0.04) * np.sin(2 * np.pi * 85 * t)
    moc = [1, 2, 4, 5]
    for giay in moc:
        mau[giay * SR:giay * SR + len(t)] = xung
    do_duoc = [giay for giay, _ in nhac.chep(mau)["trong_tram"]]
    assert len(do_duoc) == len(moc)
    assert max(abs(a - b) for a, b in zip(do_duoc, moc)) < 0.024, do_duoc
    return "đủ mốc đầu và cuối; sai số xung dưới 24 ms"


@muc("CTA chừa điểm lặp và nhiệt kế rời khung")
def k_khung_lap():
    from . import dung, mau_de

    fr = np.zeros((640, 360, 3), np.uint8)
    khoang = dung.khoang_follow(96, 30)
    assert dung.ve_follow(fr, 85, khoang, "vi", "Pivolto", {})
    truoc = fr.copy()
    for i in range(86, 96):
        assert not dung.ve_follow(fr, i, khoang, "vi", "Pivolto", {})
    assert np.array_equal(fr, truoc)
    assert dung.khoang_follow(10, 30) == (0, 0)
    assert mau_de.SO_KHUNG_RA - mau_de.CTA[1] == 10
    canh = np.full((1280, 720, 3), (103, 88, 36), np.uint8)
    assert mau_de._muc_nhiet_ke(canh, False) is None
    assert dung.chu_dich({"id": "L1", "en": "55°F"}, "vi", {}, "") == "12,8°C"
    assert dung.chu_dich({"id": "L1", "en": "55°F"}, "en", {}, "") == "55°F"
    cong_thuc = "30 tiếng gáy + 40 = 70 °F ≈ 21 °C"
    assert dung.chu_dich({"id": "L1", "en": "30 CHIRPS + 40 = 70°F"}, "vi",
                         {"L1": {"vi": cong_thuc}}, "") == cong_thuc
    return "CTA biến mất trước điểm lặp; không vẽ nhãn khi mất vùng bám"


@muc("Mẫu con dế VI: cỡ thân chữ theo gốc, 24 fps, đủ lời đầu + lời cuối")
def k_mau_de_vi():
    from . import loi_binh, mau_de

    lech = []
    for a, b, dong in mau_de.CANH:
        for top, cap, spans in dong:
            do = mau_de.dong_chu(tuple(spans), cap)[2]
            if abs(do["than"] - cap) > 1:
                lech.append((a, "".join(t for t, _ in spans), do["than"], cap))
            assert do["rong_muc"] <= mau_de.RONG_TOI_DA
    for _, _, _, top, cap, spans in mau_de.CHU_PHU:
        do = mau_de.dong_chu(tuple(spans), cap)[2]
        if abs(do["than"] - cap) > 1:
            lech.append(("phụ", "".join(t for t, _ in spans), do["than"], cap))
    assert not lech, f"thân chữ lệch gốc: {lech}"
    assert mau_de.SO_KHUNG_RA == 717 and mau_de.FPS_RA == 24
    assert mau_de.khung_nguon(0) == 0 and mau_de.khung_nguon(716) == 895
    assert mau_de.SO_KHUNG_RA - mau_de.CTA[1] == 10
    # Bản dịch TH/KO/JA: thân chữ đo theo ký tự chuẩn từng thứ tiếng, dòng dài ngắt chứ không bóp.
    giam = []
    for n in ("th", "ko", "ja"):
        canh, d14, phu = mau_de.du_lieu_chu(n)
        for a, b, dong in canh:
            for _, _, _, do in mau_de.bo_cuc(list(dong) + ([d14] if a == 3 else []), n, giam):
                assert do["rong_muc"] <= mau_de.RONG_TOI_DA
        for a, b, x, top, cap, spans in phu:
            assert mau_de.dong_chu(tuple(spans), cap, n)[2]["rong_muc"] <= 320
    assert not giam, f"dòng dịch phải giảm cỡ: {giam}"
    # Dấu + vẽ pixel như nguồn: rộng 32, cao 30, nét dọc 8 / ngang 6 ở thân 42 px.
    t, dinh, _ = mau_de.dong_chu((("+", "k"),), 42, "vi")
    m = t[:, :, :3].max(2) > 200
    ys, xs = np.flatnonzero(m.any(1)), np.flatnonzero(m.any(0))
    assert (xs[-1] - xs[0] + 1, ys[-1] - ys[0] + 1) == (32, 30), "dấu + khác cỡ nguồn"
    assert abs((ys[0] + ys[-1]) / 2 - (dinh + 20.5)) <= 1, "dấu + lệch tâm thân chữ"
    assert mau_de.spans_dich("30 CHIRPS + 40", "30 ครั้ง + 40", "th") == (("30", "v"), (" ครั้ง + ", "k"), ("40", "v"))
    # Codex khai giu_tieng_goc phủ cả video: Xưởng vẫn giữ đủ hai câu, câu mở cố định.
    kq = mau_de.bo_sung_loi_binh({"loi_binh_vi": [{"tu": 0, "den": 1.4, "vi": "Thử nghe dế gáy!"}],
                                  "giu_tieng_goc": [{"tu": 1.4, "den": 28.5}]}, "SCIENCE OF PIVOLTO")
    assert kq["loi_binh_vi"][0]["vi"] == mau_de.LOI_MO_DAU
    doan2, _ = loi_binh.moc_doc(kq, 1, mau_de.SO_KHUNG_RA / mau_de.FPS_RA, mau_de.MOC_CHUA_LOI_BINH / 30)
    assert len(doan2) == 2, "giu_tieng_goc của Codex làm mất lời bình"
    kq = mau_de.bo_sung_loi_binh({"loi_binh_vi": [{"tu": .1, "den": 1.6, "vi": "Nghe tiếng dế, đoán nhiệt độ."}]},
                                 "SCIENCE OF PIVOLTO")
    mo, cuoi = kq["loi_binh_vi"]
    assert mo["den"] <= mau_de.KET_LOI_MO_DAU and cuoi["tu"] >= 24
    assert cuoi["den"] <= mau_de.KHUNG_BAM / mau_de.FPS_RA - .1, "lời cuối chồng tiếng ting"
    assert "Pivolto" in cuoi["vi"] and "Pi vôn tô" in loi_binh.doc_tts(cuoi["vi"])
    doan, _ = loi_binh.moc_doc({**kq, "giu_tieng_goc": [{"tu": 2.05, "den": 14.55}]}, 1,
                               mau_de.SO_KHUNG_RA / mau_de.FPS_RA, mau_de.MOC_CHUA_LOI_BINH / 30)
    assert len(doan) == 2, "lời cuối bị bỏ khi đổi mốc"
    return (f"{sum(len(c[2]) for c in mau_de.CANH)} dòng VI đúng cỡ, TH/KO/JA không giảm cỡ; 717 khung 24 fps; "
            f"lời cuối {cuoi['tu']}–{cuoi['den']} s")


@muc("Lời bình VI luồng chung: luôn câu mở + câu kết, chừa đuôi lặp và tiếng ting")
def k_loi_binh_vi():
    from .loi_binh import moc_doc

    # Codex khai giữ tiếng gần cả clip + câu kết sát cuối: trước 1.2.0 cả hai câu bị bỏ.
    kq = {"loi_binh_vi": [{"tu": 1, "den": 4, "vi": "Chồng đoạn đếm."},
                          {"tu": 10, "den": 14, "vi": "Bạn thử đếm nhé."},
                          {"tu": 20, "den": 23, "vi": "Bạn đếm được mấy? Theo dõi kênh nhé."}],
          "giu_tieng_goc": [{"tu": 0, "den": 8}]}
    doan, bao_ve = moc_doc(kq, 1.25, 19, 16.2, t_bam=17.4)
    assert [m["vai"] for m in doan] == ["mo", "ket"], doan
    mo, ket = doan
    assert mo["tu"] < 1 and ket["den"] <= 16.2 and ket["tu"] > mo["den"]
    assert (16.2, 19) in bao_ve and not any(a < ket["den"] and b > ket["tu"] for a, b in bao_ve)
    # Clip 12 s / 24 fps: câu kết xong trước tiếng ting và đuôi 10 khung.
    kq = {"loi_binh_vi": [{"tu": 0.1, "den": 2.0, "vi": "Ánh sáng đi qua kính ra sao?"},
                          {"tu": 9.0, "den": 11.5, "vi": "Bạn thấy gì? Theo dõi Pivolto nhé."}],
          "giu_tieng_goc": [{"tu": 2.0, "den": 9.5}]}
    doan, bao_ve = moc_doc(kq, 1, 12, None, t_bam=251 / 24)
    assert len(doan) == 2 and doan[1]["den"] <= 251 / 24 - .1 and doan[0]["den"] <= 2.0 + 1e-6
    return f"mở {doan[0]['tu']:.2f}–{doan[0]['den']:.2f}s, kết {doan[1]['tu']:.2f}–{doan[1]['den']:.2f}s (ting {251/24:.2f}s)"


@muc("Luồng chung: 24 fps CFR (nguồn 20 fps), thân chữ đo từ khung, chữ có dấu không bị thu")
def k_luong_chung():
    from PIL import Image, ImageDraw

    from . import chu_bynex as CB, dung, nen
    # Ánh xạ mốc thời gian: 12 s ở 20 fps → 288 khung 24 fps; 30 fps 896 khung → 717.
    assert dung.so_khung_ra(12.0, 1) == 288 and dung.khung_nguon(287, 1, 20) == 239
    assert dung.so_khung_ra(896 / 30, 1) == 717 and dung.khung_nguon(716, 1, 30) == 895
    # Video tổng hợp 20 fps 2 s có chữ → dựng ra 48 khung CFR.
    with nen.thu_muc_tam() as td:
        src = Path(td) / "n20.mp4"
        g = nen.GhiVideo(src, 360, 640, 20)
        for i in range(40):
            im = Image.new("RGB", (360, 640), (20, 30, 50))
            ImageDraw.Draw(im).text((40, 100), "LIGHT BENDS", font=CB.font("Regular", CB.co_theo_than(30, "en", "Regular")),
                                    fill=(240, 240, 240))
            g.ghi(np.asarray(im))
        g.xong()
        v = nen.mo_video(src)
        fr = next(iter(nen.DocKhung(v)))[1]
        d = {"id": "L01", "en": "LIGHT BENDS", "mau_chu": [240, 240, 240], "mau_nen": [20, 30, 50]}
        do = CB.do_dong(fr, d, [30, 90, 330, 150])
        assert do and abs(do["than"] - 30) <= 1, do
        tk = dung.dung(v, [{**d, "en_ocr": "LIGHT BENDS", "tu": 0, "den": 2, "hop": [30, 90, 330, 150],
                            "vet": [[0, 30, 90, 330, 150], [2, 30, 90, 330, 150]], "di_chuyen": False, "cao_chu": 30}],
                       {"L01": {"vi": "ÁNH SÁNG BẺ CONG"}}, {"vi": Path(td) / "vi.mp4"}, nen.NguCanh(),
                       toc_do=1.0, follow=False)
        assert tk["khung"] == 48 and tk["fps"] == 24 and tk["khung_lap_nguon"] == 8, tk["khung"]
        c = tk["chu"]["L01"]["vi"]
        assert c["font"] == "XFVN-Bynex-Regular" and abs(c["than_ve"] - 30) <= 1 and c["giam_co"] == 1.0, c
    # Cụm số + đơn vị không bị ngắt; JA ngắt ở dấu câu.
    f = CB.font("Bold", 40)
    assert all("70\u00a0°F" in x or "70" not in x for x in CB.ngat("NHIỆT ĐỘ LÀ 70 °F VÀO BAN ĐÊM HÈ", "vi", f, 30, 300, 2))
    return f"48 khung 24 fps từ nguồn 20 fps; thân đo {do['than']} px, VI vẽ {c['than_ve']} px Regular"


@muc("Đọc chữ: gộp mảnh cùng hàng, gộp dòng trùng, hàng xóm không ép cỡ")
def k_gop_dong():
    from . import doc_chu

    # Một khung đọc ra "SENO" | "THIS TO SOMEONE" và dòng dưới riêng → 2 hàng, hàng trên đủ câu.
    hang = doc_chu.gop_cung_hang([(95, 150, 170, 180, "SENO", .82), (183, 150, 500, 180, "THIS TO SOMEONE", .95),
                                  (128, 184, 470, 214, "WHO SAYS", .95), (300, 40, 330, 70, "5", .9)])
    chu = sorted(h[4] for h in hang)
    assert "SENO THIS TO SOMEONE" in chu and "WHO SAYS" in chu and len(hang) == 3, chu
    # Hai nhãn cùng hàng cách xa (> 1 chiều cao chữ) không bị gộp.
    assert len(doc_chu.gop_cung_hang([(20, 100, 120, 130, "THUMBS", .9), (400, 100, 520, 130, "PINKIES", .9)])) == 2
    # Chữ phóng to lúc hiện bị nối thành 2 dòng trùng → 1 dòng di chuyển.
    a = {"en": "OF YOUR 5", "tu": 0.0, "den": 2.17, "hop": [200, 180, 490, 230], "vet": [[0.0, 200, 180, 490, 230]],
         "di_chuyen": False, "cao_chu": 42}
    b = {"en": "OF YOUR 5", "tu": 1.83, "den": 2.84, "hop": [222, 175, 560, 230], "vet": [[2.0, 222, 175, 560, 230]],
         "di_chuyen": False, "cao_chu": 42}
    c = {"en": "FINGERS", "tu": 0.0, "den": 2.84, "hop": [238, 238, 486, 283], "vet": [[0.0, 238, 238, 486, 283]],
         "di_chuyen": False, "cao_chu": 42}
    ra = doc_chu.gop_trung([a, b, c])
    assert len(ra) == 2 and ra[0]["den"] == 2.84 and ra[0]["di_chuyen"], ra
    # Không lần đọc nào đủ câu: "1 OF'YOUR" | "OF YOUR 5" → "1 OF'YOUR 5", hộp = hợp hai hộp.
    from collections import Counter
    L = {"vet": [[0, 162, 180, 490, 229], [.33, 230, 180, 558, 229]], "doc": [("1 OF'YOUR", .9), ("OF YOUR 5", .9)],
         "anh_theo_chu": {"1 OF'YOUR": (.9, np.zeros((40, 300, 3), np.uint8)),
                          "OF YOUR 5": (.9, np.zeros((42, 280, 3), np.uint8))}}
    en, hop, _ = doc_chu.ghep_doc_thieu("1 OF'YOUR", np.array([162, 180, 490, 229.]), L["anh_theo_chu"]["1 OF'YOUR"][1],
                                        L, Counter({"1 OF'YOUR": 1.9, "OF YOUR 5": 1.8}), 1.9)
    assert en == "1 OF'YOUR 5" and hop[2] == 558, (en, hop)
    return "3 hàng từ 4 mảnh; nhãn xa giữ riêng; dòng trùng gộp 0–2,84 s; ghép «1 OF'YOUR» + «OF YOUR 5»"


@muc("Extension đi kèm có phiên bản + tự cập nhật")
def k_ext():
    from . import extension
    ban = extension.ban_di_kem()
    assert ban, "thiếu extension/manifest.json"
    with thu_muc_tam() as td:
        cu = extension.thu_muc_cai
        extension.thu_muc_cai = lambda: Path(td) / "ext"
        try:
            _, b1, c1 = extension.cap_nhat()
            _, b2, c2 = extension.cap_nhat()
        finally:
            extension.thu_muc_cai = cu
    assert c1 and not c2 and b1 == b2 == ban
    return ban


def k_video(mp4: str):
    @muc("Video mẫu: đọc chữ + xuất thử 4 giây (EN + VI, Pixel, 1,25×)")
    def k():
        from . import doc_chu, dung
        from .nen import GhiVideo, NguCanh, mo_video  # noqa: F401
        v = mo_video(Path(mp4))
        v.thoi_luong = min(v.thoi_luong, 6.0)
        im = NguCanh(lambda s: None)
        dong = doc_chu.doc(v, im)
        for d in dong:
            d.pop("_anh", None)
        with thu_muc_tam() as td:
            ra = {"en": Path(td) / "en.mp4", "vi": Path(td) / "vi.mp4"}
            ban = {d["id"]: {"vi": "THỬ " + d["en"]} for d in dong}
            tk = dung.dung(v, dong, ban, ra, im, "pixel", 1.25, [], [{"tu": 0.5, "den": 3, "en": "Hi", "vi": "Chào"}],
                           "Pivolto", True, t_den=4.0)
            assert all(p.stat().st_size > 10000 for p in ra.values())
        return f"{len(dong)} dòng, {tk['khung']} khung, xóa chữ {tk['dong_xoa']} lần"
    k()


@muc("Giao diện web: 6 khung, phát video (Range), tải xuống, khung trống")
def k_web():
    import os
    import urllib.request
    from . import web
    from .cong_viec import Viec

    class CauGia:
        def __init__(self, *a): pass
        def bat_dau(self): pass
        def ext_dang_ket_noi(self): return False
    with thu_muc_tam() as td:
        td = Path(td)
        cu_env, cu_cau, cu_hop = os.environ.get("XUONG_DU_LIEU"), web.CauNoi, web._hop_thoai
        os.environ["XUONG_DU_LIEU"] = str(td / "du_lieu")
        web.CauNoi = CauGia
        try:
            mp4 = td / "a_EN.mp4"
            mp4.write_bytes(bytes(range(256)) * 40)
            v = Viec.tao(str(mp4), {"ngon_ngu": ["en", "vi"]})
            v.dat(buoc="xong", video=str(mp4), tep={"en": str(mp4)})
            (td / "du_lieu" / "giao_dien.json").write_text(json.dumps({"viec": v.ma}), encoding="utf-8")
            sv, x = web.chay_may_chu(0)
            goc = f"http://127.0.0.1:{sv.server_address[1]}"
            trang = urllib.request.urlopen(goc + "/").read().decode("utf-8")
            assert 'id="luoi"' in trang and "Arial" in urllib.request.urlopen(goc + "/app.css").read().decode()
            tt = json.loads(urllib.request.urlopen(goc + "/api/trang_thai").read())
            assert list(tt["khung"]) == ["goc", "en", "vi", "ko", "th", "ja"], tt["khung"].keys()
            assert tt["khung"]["en"]["tt"] == "xong" and tt["khung"]["ja"]["tt"] == "trong"
            assert tt["khung"]["vi"]["tt"] == "trong" and tt["chu_td"] == ""
            rq = urllib.request.Request(goc + "/video/en", headers={"Range": "bytes=100-199"})
            r = urllib.request.urlopen(rq)
            assert r.status == 206 and r.read() == mp4.read_bytes()[100:200]
            # 1.2.7: đọc video cũng tính là cửa sổ còn mở (Edge giảm hẹn giờ khi thu nhỏ); trang báo đóng qua /api/dong
            web._XuLy.lan_ping[0] = 0
            urllib.request.urlopen(urllib.request.Request(goc + "/video/en", headers={"Range": "bytes=0-9"})).read()
            assert web._XuLy.lan_ping[0] > 0, "đọc video không giữ Xưởng sống"
            urllib.request.urlopen(urllib.request.Request(goc + "/api/dong", data=b"{}", method="POST")).read()
            assert web._XuLy.da_dong[0] > 0
            js = urllib.request.urlopen(goc + "/app.js").read().decode("utf-8")
            assert "sendBeacon(\"/api/dong\"" in js and "matKetNoi()" in js
            dich = td / "luu.mp4"
            web._hop_thoai = lambda *a, **k: str(dich)
            assert x.tai_xuong("en") == "" and dich.read_bytes() == mp4.read_bytes()
            assert x.tai_xuong("ja") != ""          # khung trống: không có gì để tải
            x.dang_chay = True
            assert x.lam_lai("vi") != ""            # đang chạy: không chạy chồng
            sv.shutdown()
        finally:
            web.CauNoi, web._hop_thoai = cu_cau, cu_hop
            if cu_env is None:
                os.environ.pop("XUONG_DU_LIEU", None)
            else:
                os.environ["XUONG_DU_LIEU"] = cu_env
    return "đủ 6 khung, Range 206, tải xuống chép đúng, đọc video giữ Xưởng sống, có tin đóng cửa sổ"


def chay(mp4: str | None = None) -> int:
    KQ.clear()
    for f in (k_moi_truong, k_thai, k_loc, k_zoom, k_doc_tra_loi, k_the, k_nhac, k_nhac_khop_hinh, k_khung_lap, k_mau_de_vi, k_loi_binh_vi, k_luong_chung, k_gop_dong, k_ext, k_web):
        f()
    if mp4:
        k_video(mp4)
    dat = sum(1 for _, ok, _ in KQ if ok)
    for ten, ok, ghi in KQ:
        print(f"[{'ĐẠT' if ok else 'HỎNG'}] {ten}: {ghi}")
    print(f"Tổng: {dat}/{len(KQ)} đạt")
    return 0 if dat == len(KQ) else 1
