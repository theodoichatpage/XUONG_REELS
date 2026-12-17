"""Một việc = một video gốc → các bản ngôn ngữ. Các bước, lưu trạng thái sau mỗi bước (tắt Xưởng vẫn làm tiếp được):
  1. lấy video   2. đọc chữ   3. chuẩn bị câu lệnh ChatGPT (ảnh dòng chữ + ảnh khung)   4. chờ trả lời
  5. dựng hình các bản   6. nhạc mới từng nước (hoặc giữ tiếng gốc)   7. ghép tiếng + nội dung đăng bài."""
from __future__ import annotations

import datetime as dt
import random
import shutil
from pathlib import Path

import numpy as np

from . import dich, doc_chu, dung, loi_binh, mau_de, nhac
from .nen import (NGON_NGU, LoiNguoiDung, NguCanh, chay, doc_json, doc_tieng, ghep_tieng, ghi_json, ghi_wav,
                  mo_video, ten_an_toan, thu_muc_du_lieu, thu_muc_moi, thu_muc_tam, thu_muc_xuat_mac_dinh, tim_ffmpeg)
from .tai import lay_video

GIU_KHUNG_MAC_DINH = {"phong_cach": "goc", "toc_do": 1.0, "binh_luan": False,
                     "follow": True, "phong_to": False, "am_thanh": "giu_goc"}
MAC_DINH = {**GIU_KHUNG_MAC_DINH, "ngon_ngu": ["en", "ja", "ko", "th", "vi"],
            "ten_kenh": "Pivolto", "thu_muc_xuat": ""}


def thu_muc_viec() -> Path:
    p = thu_muc_du_lieu() / "viec"
    p.mkdir(parents=True, exist_ok=True)
    return p


def ma_moi() -> str:
    return dt.datetime.now().strftime("V%Y%m%d-%H%M%S-") + "%04X" % random.randrange(65536)


class Viec:
    def __init__(self, ma: str):
        self.ma = ma
        self.thu = thu_muc_viec() / ma
        self.tt = doc_json(self.thu / "viec.json", {}) or {}

    # --------------------------------------------------------- trạng thái
    @classmethod
    def tao(cls, nguon: str, cai_dat: dict) -> "Viec":
        v = cls(ma_moi())
        v.thu.mkdir(parents=True)
        v.tt = {"ma": v.ma, "nguon": nguon, "cai_dat": {**MAC_DINH, **(cai_dat or {})}, "buoc": "moi",
                "tao_luc": dt.datetime.now().isoformat(timespec="seconds")}
        v.luu()
        return v

    @classmethod
    def tat_ca(cls) -> list["Viec"]:
        return [cls(p.name) for p in sorted(thu_muc_viec().iterdir(), reverse=True) if (p / "viec.json").is_file()]

    def luu(self):
        ghi_json(self.thu / "viec.json", self.tt)

    @property
    def buoc(self) -> str:
        return self.tt.get("buoc", "moi")

    def dat(self, **kw):
        self.tt.update(kw)
        self.luu()

    @property
    def cd(self) -> dict:
        return self.tt["cai_dat"]

    def ten(self) -> str:
        return self.tt.get("ten") or self.tt.get("nguon", "")[:50]

    # --------------------------------------------------------- bước 1–3
    def chuan_bi(self, ctx: NguCanh) -> None:
        """Lấy video, đọc chữ, viết câu lệnh. Xong → buoc = 'cho_chatgpt'."""
        p, ten = lay_video(self.tt["nguon"], ctx.con(0, 0.1, ""))
        self.dat(video=str(p), ten=ten_an_toan(ten))
        v = mo_video(p)
        mau_vi = "vi" in self.cd["ngon_ngu"] and mau_de.khop(v)
        de_vi = mau_vi and self.cd["ngon_ngu"] == ["vi"]
        if mau_vi:
            ctx.log("Đã nhận diện mẫu con dế VI; ChatGPT sẽ viết lời bình, hình dùng bản dựng đã kiểm.")
        ctx.log(f"Video: {v.rong}×{v.cao}, {v.fps:g} hình/giây, {v.thoi_luong:.1f} giây, "
                f"{'có' if v.co_tieng else 'không có'} tiếng.")
        dong = [] if de_vi else doc_chu.doc(v, ctx.con(0.1, 0.75, ""))
        ctx.log(f"Đọc được {len(dong)} dòng chữ.")
        anh_dong = doc_chu.anh_cac_dong(dong, self.thu / "dong_chu.jpg")
        for d in dong:
            d.pop("_anh", None)
        ghi_json(self.thu / "dong.json", dong)
        ctx.tien_do(0.88, "Chụp khung cho ChatGPT")
        anh_c = self.thu / "khung_video.jpg"
        dich.anh_canh(v, anh_c)
        cl = dich.cau_lenh(self.ma, dong, v, anh_dong, anh_c, self.cd.get("ten_kenh", ""))
        if mau_vi:
            cl += ("\nBối cảnh đã kiểm: video tiếng dế và nhiệt độ. Đếm tiếng trong 14 giây, "
                   "phép tính gốc 30 tiếng gáy + 40 = 70 độ F, xấp xỉ 21 độ C. "
                   "Bản này chạy 1×, 24 hình/giây và quay về cảnh đầu sau 29,16 giây. "
                   f"Viết một câu hỏi mở thật ngắn trong 0–{mau_de.KET_LOI_MO_DAU:g} giây, đọc đủ nguyên câu: Nghe tiếng dế, đoán nhiệt độ. "
                   f"Chừa từ {mau_de.KET_LOI_MO_DAU:g} đến {mau_de.KET_DOAN_NGHE_DE:g} giây cho tiếng dế. "
                   f"Bắt buộc thêm đúng một câu cuối trong {mau_de.LOI_CUOI_TU:g}–{mau_de.LOI_CUOI_DEN:g} giây "
                   "(đọc tối đa khoảng 2,4 giây, ~10 âm tiết): hỏi người xem trả lời và mời theo dõi kênh "
                   f"{mau_de.ten_doc(self.cd.get('ten_kenh', ''))}, ví dụ: Ở chỗ bạn bao nhiêu độ? Theo dõi "
                   f"{mau_de.ten_doc(self.cd.get('ten_kenh', ''))} nhé. Không thêm lời nào khác. "
                   '"loi_binh_vi" phải có đúng 2 phần tử. Dùng tình huống phù hợp với nội dung. '
                   + ('Trả "dong": [].' if de_vi else
                      "Bản VI của mẫu này dùng chữ đã đo sẵn; vẫn dịch đủ các dòng cho EN/JA/KO/TH."))
        (self.thu / "cau_lenh.txt").write_text(cl, encoding="utf-8")
        self.dat(buoc="cho_chatgpt", anh=[str(p) for p in anh_dong + [anh_c]])
        ctx.tien_do(1.0, "Chờ ChatGPT")

    def cau_lenh(self) -> tuple[str, list[Path]]:
        return (self.thu / "cau_lenh.txt").read_text(encoding="utf-8"), [Path(p) for p in self.tt.get("anh", [])]

    # --------------------------------------------------------- bước 4
    def nhan_tra_loi(self, chu: str) -> list[str]:
        """Đọc trả lời ChatGPT; hợp lệ → buoc = 'dung'. Trả danh sách cảnh báo (rỗng = ổn)."""
        dong = doc_json(self.thu / "dong.json", [])
        v = mo_video(Path(self.tt["video"]))
        (self.thu / "tra_loi_chatgpt.txt").write_text(chu, encoding="utf-8")
        du_lieu = dich.tim_json(chu)
        if isinstance(du_lieu, dict) and "vi" in self.cd["ngon_ngu"] and mau_de.khop(v):
            tieng = du_lieu.get("giu_tieng_goc")
            du_lieu["giu_tieng_goc"] = (tieng if isinstance(tieng, list) else []) + [{"tu": mau_de.KET_LOI_MO_DAU, "den": mau_de.KET_DOAN_NGHE_DE}]
        kq, loi = dich.doc_tra_loi(du_lieu, dong, v.thoi_luong)
        if not kq:
            raise LoiNguoiDung("Trả lời của ChatGPT không có khối JSON đúng mẫu:\n" + "; ".join(loi))
        if not mau_de.khop(v):
            thieu = dich.thieu_ban_dich(dong, kq, self.cd["ngon_ngu"])
            if thieu:
                raise LoiNguoiDung("Thiếu nội dung đã dịch ở: " + ", ".join(thieu))
        ghi_json(self.thu / "ban_dich.json", kq)
        self.dat(buoc="dung", canh_bao=loi)
        return loi

    # --------------------------------------------------------- bước 5–7
    def tep_ra(self, ngon: str) -> Path | None:
        """Tệp MP4 đã xuất gần nhất của một thứ tiếng (None nếu chưa có)."""
        p = (self.tt.get("tep") or {}).get(ngon)
        return Path(p) if p and Path(p).is_file() else None

    def xuat(self, ctx: NguCanh, ngon_chon: list[str] | None = None) -> Path:
        """Dựng các bản; ngon_chon = chỉ làm lại vài thứ tiếng (thư mục _NN mới, bản cũ giữ nguyên)."""
        cd = self.cd
        v = mo_video(Path(self.tt["video"]))
        dong = doc_json(self.thu / "dong.json", [])
        kq = doc_json(self.thu / "ban_dich.json", {}) or {}
        bo_sung = dich.dong_bo_sung(kq.get("dong_bo_sung"), v.thoi_luong)
        if bo_sung:
            them = [d for d in bo_sung if d["hop"][2] <= v.rong and d["hop"][3] <= v.cao]
            dong = [*dong, *them]
            kq = {**kq, "ban": {**kq.get("ban", {}), **{
                d["id"]: {ng: d[ng] for ng in NGON_NGU} for d in them}}}
        bo = set(kq.get("bo", []))
        kenh = set(kq.get("ten_kenh", []))
        dong = [{**d, "en_ocr": d["en"], "en": (kq.get("ban", {}).get(d["id"]) or {}).get("en", d["en"]),
                 "ten_kenh": d["id"] in kenh}
                for d in dong if d["id"] not in bo]
        ngon = [n for n in (ngon_chon or cd["ngon_ngu"]) if n in NGON_NGU] or ["en"]
        if not mau_de.khop(v):
            thieu = dich.thieu_ban_dich(dong, kq, ngon)
            if thieu:
                raise LoiNguoiDung("Thiếu nội dung đã dịch ở: " + ", ".join(thieu))
        goc = Path(cd.get("thu_muc_xuat") or thu_muc_xuat_mac_dinh())
        ra = thu_muc_moi(goc, ten_an_toan(self.tt.get("ten") or "video", 60))
        self.dat(thu_muc_ra=str(ra))
        ctx.log(f"Xuất vào {ra}")
        if mau_de.khop(v):
            return self._xuat_mau_de(ctx, v, kq, ngon, ra)
        toc = float(cd.get("toc_do") or 1.0)
        tam = self.thu / "tam"
        shutil.rmtree(tam, ignore_errors=True)
        tam.mkdir()
        hinh = {n: tam / f"hinh_{n}.mp4" for n in ngon}
        tk = dung.dung(v, dong, kq.get("ban", {}), hinh, ctx.con(0, 0.85, ""), phong_cach=cd["phong_cach"],
                       toc_do=toc, phong_to=kq.get("phong_to") if cd.get("phong_to") else [],
                       binh_luan=kq.get("binh_luan") if cd.get("binh_luan") else [], ten_kenh=cd.get("ten_kenh", ""),
                       follow=bool(cd.get("follow", True)))
        tk.pop("binh_luan", None)
        ctx.log(f"Dựng xong {tk['khung']} khung {tk['fps']:g} fps CFR ({tk['thoi_luong_ra']} giây; nguồn "
                f"{tk['fps_nguon']:g} fps, {tk['khung_lap_nguon']} khung lặp lại), phóng to {len(tk['phong_to'])} đoạn.")
        for ma_dong, c in tk["chu"].items():
            ve = "; ".join(f"{n.upper()} {x['font'].removeprefix('XFVN-Bynex-')} cỡ {x['co']} thân {x['than_ve']}"
                           f"{' ' + str(x['so_dong']) + ' dòng' if x['so_dong'] > 1 else ''}"
                           f"{' GIẢM ' + str(x['giam_co']) if x['giam_co'] < 1 else ''}"
                           for n, x in c.items() if isinstance(x, dict) and "font" in x)
            ctx.log(f"Chữ {ma_dong} «{c['en_nguon'][:28]}»: thân nguồn {c['than_nguon']} px"
                    f"{'' if c['nguon_hoa'] else ' (chữ thường: chiều cao x)'}, nét/thân {c['ti_le_net_nguon']} → {ve}")
        dai = tk["thoi_luong_ra"]
        goc_tieng = doc_tieng(v.path, v.thoi_luong)
        bao_cao = {"thong_ke": tk, "am_thanh": {}}
        if cd.get("am_thanh") == "giu_goc":
            wav = tam / "tieng_goc.wav"
            loc = f"atempo={toc}" if abs(toc - 1) > 0.01 else "anull"
            code, _, err = chay([tim_ffmpeg(), "-v", "error", "-y", "-i", str(v.path), "-vn", "-af", loc, "-ac", "2",
                                 "-ar", "44100", str(wav)], timeout=600)
            if code:
                raise LoiNguoiDung("Không tua được tiếng gốc:\n" + err[-300:])
            tieng = {n: wav for n in ngon}
        else:
            m = nhac.do_nhac(goc_tieng)
            chep = nhac.chep(goc_tieng)
            ctx.log(f"Chép nhạc gốc: {len(chep['not'])} nốt, {len(chep['trong_tram'])} trống trầm, {len(chep['trong_gion'])} trống giòn.")
            ctx.log(f"Nhạc gốc: {nhac.mo_ta(m)}; độ chói gốc {nhac.do_choi(goc_tieng):.1f}%.")
            tieng = {}
            for n in ngon:
                x = nhac.tao(n, m, dai, toc, chep)
                tieng[n] = tam / f"nhac_{n}.wav"
                ghi_wav(x, tieng[n])
                bao_cao["am_thanh"][n] = {"phong_cach": nhac.TEN_PHONG_CACH[n], "do_choi": round(nhac.do_choi(x), 2)}
            bao_cao["nhac_goc"] = {**{k: m[k] for k in ("bpm", "chu_am", "thu", "co_nhac")},
                                   "do_choi": round(nhac.do_choi(goc_tieng), 2)}
        doc_ngon = [n for n in ngon if n == "vi" or cd.get("binh_luan")]
        if doc_ngon:
            ctx.tien_do(.89, "Đọc và phối lời bình theo ngôn ngữ…")
            dai_chinh_xac = tk["khung"] / tk["fps"]
            t_bam = tk["khung_bam_follow"] / tk["fps"] if tk.get("khung_bam_follow") is not None else None
            for n in doc_ngon:
                if len(kq.get("loi_binh_vi", [])) != 2 or not all(
                        m.get(n) for m in kq["loi_binh_vi"]):
                    raise LoiNguoiDung(f"Thiếu câu mở hoặc câu kết {n.upper()}. Cần tạo lại lời bình theo ngôn ngữ.")
                thu_doc = tam / f"loi_binh_{n}"
                thu_doc.mkdir()
                tieng[n], phoi = loi_binh.phoi(v, tieng[n], kq, toc, dai_chinh_xac, thu_doc, ctx,
                                              tk.get("bat_dau_lap"), t_bam, ngon=n)
                if len(phoi["doan"]) != 2:
                    raise LoiNguoiDung(f"Lời bình {n.upper()} chưa có đủ câu mở và câu kết vừa thời lượng.")
                bao_cao[f"loi_binh_{n}"] = phoi
                ghi_json(ra / f"loi_binh_{n}.json", phoi)
        ten = ten_an_toan(self.tt.get("ten") or "video", 60)
        for i, n in enumerate(ngon):
            ctx.kiem_huy()
            ctx.tien_do(0.9 + 0.1 * i / len(ngon), f"Ghép tiếng bản {n.upper()}")
            am = loi_binh.them_ting(tieng[n], tam / f"ting_{n}.wav", tk)
            ghep_tieng(hinh[n], am, ra / f"{ten}_{n.upper()}.mp4")
        db = kq.get("dang_bai") or {}
        (ra / "dang_bai.txt").write_text(dich.van_ban_dang_bai(db, ngon), encoding="utf-8")
        ghi_json(ra / "dang_bai.json", db)
        ghi_json(ra / "bao_cao.json", bao_cao)
        shutil.rmtree(tam, ignore_errors=True)
        self._ghi_tep(ra, ngon)
        ctx.tien_do(1.0, "Xong")
        return ra

    def _xuat_mau_de(self, ctx: NguCanh, v, kq: dict, ngon: list[str], ra: Path) -> Path:
        """Mẫu con dế đã đo: mọi bản dựng trên hình gốc, 24 fps, chữ theo cỡ đo từ nguồn.

        EN giữ chữ gốc; TH/KO/JA dùng bản dịch Codex; VI dùng chữ đã duyệt + lời VieNeu đầu/cuối.
        Tiếng: tiếng gốc (dế + bộ đếm) cho mọi bản, VI phối thêm lời; tiếng ting đúng khung bấm."""
        cd = self.cd
        ten = ten_an_toan(self.tt.get("ten") or "video", 60)
        if cd.get("am_thanh") != "giu_goc":
            ctx.log("Mẫu con dế: giữ tiếng gốc (tiếng dế + bộ đếm là nội dung bài), không thay nhạc.")
        bang = mau_de.bang_dich(doc_json(self.thu / "dong.json", []), kq.get("ban", {}))
        bao_cao = {"mau": "con_de", "am_thanh": "luong_goc", "toc_do": 1}
        with thu_muc_tam() as tam:
            hinh = {n: tam / f"hinh_{n}.mp4" for n in ngon}
            tk = mau_de.dung(v, hinh, ctx.con(0, .85, ""), cd.get("ten_kenh"), bool(cd.get("follow", True)), bang)
            ctx.log(f"Dựng xong {tk['khung']} khung 24 fps ({tk['thoi_luong_ra']:.3f} s) cho {', '.join(n.upper() for n in ngon)}.")
            if tk.get("giam_co"):
                ctx.log("Dòng phải giảm cỡ vì quá rộng: " + "; ".join(f"{x['ngon']} {x['chu']} {x['cap_goc']}→{x['cap']}" for x in tk["giam_co"]))
            bao_cao["thong_ke"] = tk
            for i, n in enumerate(ngon):
                ctx.kiem_huy()
                ctx.tien_do(.86 + .14 * i / len(ngon), f"Ghép tiếng bản {n.upper()}")
                am = v.path
                if n == "vi" or cd.get("binh_luan"):
                    kq_doc = mau_de.bo_sung_loi_binh(dict(kq), cd.get("ten_kenh")) if n == "vi" else kq
                    if len(kq_doc.get("loi_binh_vi", [])) != 2 or not all(
                            m.get(n) for m in kq_doc["loi_binh_vi"]):
                        raise LoiNguoiDung(f"Mẫu con dế thiếu lời mở hoặc kết {n.upper()}.")
                    thu_doc = tam / f"loi_binh_{n}"
                    thu_doc.mkdir()
                    am, phoi = loi_binh.phoi(v, v.path, kq_doc, 1, tk["thoi_luong_ra"], thu_doc, ctx,
                                             mau_de.MOC_CHUA_LOI_BINH / 30, mau_de.KHUNG_BAM / mau_de.FPS_RA, ngon=n)
                    if len(phoi["doan"]) != 2:
                        raise LoiNguoiDung(f"Lời bình {n.upper()} của video con dế chưa vừa thời lượng.")
                    bao_cao[f"loi_binh_{n}"] = phoi
                    ghi_json(ra / f"loi_binh_{n}.json", phoi)
                am = loi_binh.them_ting(am, tam / f"ting_{n}.wav", tk)
                if am == v.path:
                    wav = tam / f"goc_{n}.wav"
                    ghi_wav(doc_tieng(v.path, tk["thoi_luong_ra"]), wav)
                    am = wav
                ghep_tieng(hinh[n], am, ra / f"{ten}_{n.upper()}.mp4")
        db = kq.get("dang_bai") or {}
        (ra / "dang_bai.txt").write_text(dich.van_ban_dang_bai(db, ngon), encoding="utf-8")
        ghi_json(ra / "dang_bai.json", db)
        ghi_json(ra / "bao_cao.json", bao_cao)
        self._ghi_tep(ra, ngon)
        ctx.tien_do(1.0, "Xong")
        return ra

    def _ghi_tep(self, ra: Path, ngon: list[str]) -> None:
        ten = ten_an_toan(self.tt.get("ten") or "video", 60)
        tep = dict(self.tt.get("tep") or {})
        for n in ngon:
            p = ra / f"{ten}_{n.upper()}.mp4"
            if p.is_file():
                tep[n] = str(p)
        self.dat(buoc="xong", tep=tep, xong_luc=dt.datetime.now().isoformat(timespec="seconds"))


def _rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0
