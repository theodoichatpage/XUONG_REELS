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


@muc("Đọc trả lời ChatGPT (thiếu thứ tiếng → dùng tiếng Anh)")
def k_doc_tra_loi():
    from .dich import doc_tra_loi
    dong = [{"id": "L01", "en": "HELO"}, {"id": "L02", "en": "@OLDNAME"}]
    tl = "```json\n" + json.dumps({"dong": [{"id": "L01", "en": "HELLO", "vi": "XIN CHÀO", "ja": "こんにちは"},
                                            {"id": "L02", "en": "@OLDNAME", "ten_kenh": True}],
                                   "phong_to": [{"tu": 1, "den": 3, "vung": [0, 0, 100, 100]}],
                                   "binh_luan": [{"tu": 2, "den": 5, "en": "I love this.", "vi": "Mình thích."}],
                                   "dang_bai": {"en": {"tieu_de": "T"}}}, ensure_ascii=False) + "\n```"
    kq, loi = doc_tra_loi(tl, dong, 20)
    assert kq["ban"]["L01"]["vi"] == "XIN CHÀO" and kq["ban"]["L01"]["ko"] == "HELLO"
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
    assert mau_de.SO_KHUNG - mau_de.CTA[1] == 10
    canh = np.full((1280, 720, 3), (103, 88, 36), np.uint8)
    assert mau_de._muc_nhiet_ke(canh, False) is None
    assert dung.chu_dich({"id": "L1", "en": "55°F"}, "vi", {}, "") == "12,8°C"
    assert dung.chu_dich({"id": "L1", "en": "55°F"}, "en", {}, "") == "55°F"
    cong_thuc = "30 tiếng gáy + 40 = 70 °F ≈ 21 °C"
    assert dung.chu_dich({"id": "L1", "en": "30 CHIRPS + 40 = 70°F"}, "vi",
                         {"L1": {"vi": cong_thuc}}, "") == cong_thuc
    return "CTA biến mất trước điểm lặp; không vẽ nhãn khi mất vùng bám"


@muc("Lời bình VI đổi mốc và chừa tiếng gốc cùng điểm lặp")
def k_loi_binh_vi():
    from .loi_binh import moc_doc

    kq = {"loi_binh_vi": [{"tu": 1, "den": 4, "vi": "Chồng đoạn đếm."},
                          {"tu": 10, "den": 14, "vi": "Bạn thử đếm nhé."},
                          {"tu": 20, "den": 23, "vi": "Sát vòng lặp."}],
          "giu_tieng_goc": [{"tu": 0, "den": 8}]}
    doan, bao_ve = moc_doc(kq, 1.25, 19, 16.2)
    assert doan == [{"tu": 8.0, "den": 11.2, "vi": "Bạn thử đếm nhé."}]
    assert (0, 6.4) in bao_ve and (16.2, 19) in bao_ve
    return "khớp mốc video đã tua"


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
    return "đủ 6 khung, Range 206, tải xuống chép đúng"


def chay(mp4: str | None = None) -> int:
    KQ.clear()
    for f in (k_moi_truong, k_thai, k_loc, k_zoom, k_doc_tra_loi, k_the, k_nhac, k_nhac_khop_hinh, k_khung_lap, k_loi_binh_vi, k_ext, k_web):
        f()
    if mp4:
        k_video(mp4)
    dat = sum(1 for _, ok, _ in KQ if ok)
    for ten, ok, ghi in KQ:
        print(f"[{'ĐẠT' if ok else 'HỎNG'}] {ten}: {ghi}")
    print(f"Tổng: {dat}/{len(KQ)} đạt")
    return 0 if dat == len(KQ) else 1
