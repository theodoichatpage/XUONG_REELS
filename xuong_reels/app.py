"""Giao diện Xưởng Reels (Tk): dán link / chọn tệp → chọn phong cách, tốc độ, âm thanh, ngôn ngữ → Bắt đầu.
Mỗi video: đọc chữ → ChatGPT (tự động qua extension, hoặc Chép câu lệnh / Dán trả lời bằng tay) → xuất các bản."""
from __future__ import annotations

import os
import queue
import subprocess
import threading
import time
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from . import PHIEN_BAN, TEN_UNG_DUNG, extension
from . import codex
from .cau_noi import CauNoi
from .cong_viec import GIU_KHUNG_MAC_DINH, MAC_DINH, Viec
from .theme import CHU, MAU
from .widgets import Nut, ONhap, khung_vien, nhan
from .nen import (NGON_NGU, PHONG_CACH, DaHuy, LoiNguoiDung, NguCanh, doc_json, ghi_json, thu_muc_du_lieu,
                  thu_muc_xuat_mac_dinh)

AM_THANH = {"nhac_moi": "Nhạc mới hợp từng nước", "giu_goc": "Giữ tiếng gốc (tua theo tốc độ)"}


def mo(p) -> None:
    try:
        os.startfile(str(p))   # noqa: S606 — mở thư mục / tệp của chính người dùng
    except OSError:
        subprocess.Popen(["explorer", str(p)])


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title(f"{TEN_UNG_DUNG} {PHIEN_BAN}")
        root.geometry("860x640")
        root.minsize(760, 560)
        ico = Path(__file__).with_name("xuong_reels.ico")
        if ico.is_file():
            try:
                root.iconbitmap(str(ico))
            except tk.TclError:
                pass
        self.q: queue.Queue = queue.Queue()
        self.huy = threading.Event()
        self.dang_chay = False
        self.viec_hien: Viec | None = None
        self.cho_tra_loi: dict[str, tuple[threading.Event, list]] = {}
        da_luu = doc_json(thu_muc_du_lieu() / "cai_dat.json", {}) or {}
        self.cai_dat = {**MAC_DINH, **da_luu}
        if not da_luu.get("mac_dinh_giu_khung_v1"):
            self.cai_dat.update(GIU_KHUNG_MAC_DINH)
        self._giao_dien()
        self.co_codex = False
        threading.Thread(target=self._kiem_codex, daemon=True).start()
        self.cau = CauNoi(self._tra_loi_tu_ext, lambda s: self.q.put(("log", s)))
        self.cau.bat_dau()
        try:
            thu, ban, chep = extension.cap_nhat()
            self.log(f"Extension {ban} ở: {thu}" + (" (vừa cập nhật — Chrome tự nạp lại)" if chep else ""))
        except OSError as exc:
            self.log(f"Không chép được extension: {exc}")
        self.root.after(150, self._xu_ly_q)
        self.root.after(2000, self._trang_thai_ext)

    # ------------------------------------------------------------- giao diện (kiểu Xưởng cũ: nền tối, xanh chuối)
    def _nhom(self, cha, ten, lua_chon: dict, var: tk.StringVar):
        """Một hàng nút chọn một (nút đang chọn: nền ô liu viền xanh)."""
        h = tk.Frame(cha, bg=MAU["nen"])
        h.pack(fill="x", pady=4)
        nhan(h, ten, font=CHU["dam"], fg=MAU["chu_phu"], width=11, anchor="w").pack(side="left")
        nut = {}

        def chon(k):
            var.set(k)
            for kk, n in nut.items():
                n.dat(kieu="chon" if kk == k else "vien_xam")
        for k, t in lua_chon.items():
            nut[k] = Nut(h, t, lambda k=k: chon(k), kieu="chon" if var.get() == k else "vien_xam")
            nut[k].pack(side="left", padx=3)
        return h

    def _bat_tat(self, cha, ten, muc: list[tuple[str, str, tk.BooleanVar]]):
        """Một hàng nút bật/tắt (bật: nền ô liu viền xanh)."""
        h = tk.Frame(cha, bg=MAU["nen"])
        h.pack(fill="x", pady=4)
        nhan(h, ten, font=CHU["dam"], fg=MAU["chu_phu"], width=11, anchor="w").pack(side="left")
        for _k, t, v in muc:
            n = Nut(h, t, kieu="chon" if v.get() else "vien_xam")

            def doi(n=n, v=v):
                v.set(not v.get())
                n.dat(kieu="chon" if v.get() else "vien_xam")
            n.command = doi
            n.pack(side="left", padx=3)
        return h

    def _giao_dien(self):
        r = self.root
        r.configure(bg=MAU["nen"])
        r.option_add("*Font", CHU["thuong"])
        st = ttk.Style()
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure("X.Horizontal.TProgressbar", troughcolor=MAU["nen_the"], background=MAU["xanh"],
                     bordercolor=MAU["nen_the"], lightcolor=MAU["xanh"], darkcolor=MAU["xanh"])
        # ---- thanh trên: logo + tên + trạng thái ChatGPT
        nav = tk.Frame(r, bg=MAU["nen_cot"], height=58)
        nav.pack(fill="x")
        nav.pack_propagate(False)
        logo = Path(__file__).with_name("logo.png")
        if logo.is_file():
            from PIL import Image, ImageTk
            self._logo = ImageTk.PhotoImage(Image.open(logo).resize((32, 32), Image.LANCZOS))
            tk.Label(nav, image=self._logo, bg=MAU["nen_cot"]).pack(side="left", padx=(18, 10))
        nhan(nav, TEN_UNG_DUNG, font=CHU["tieu_de"], bg=MAU["nen_cot"]).pack(side="left")
        nhan(nav, PHIEN_BAN, fg=MAU["chu_phu"], bg=MAU["nen_cot"]).pack(side="left", padx=8)
        self.l_ext = nhan(nav, "● ChatGPT", fg=MAU["chu_phu"], bg=MAU["nen_cot"], cursor="hand2")
        self.l_ext.pack(side="right", padx=18)
        self.l_ext.bind("<Button-1>", lambda e: mo(extension.thu_muc_cai()))
        tk.Frame(r, bg=MAU["vien"], height=1).pack(fill="x")

        f = tk.Frame(r, bg=MAU["nen"])
        f.pack(fill="both", expand=True, padx=24, pady=16)
        # ---- link
        h = tk.Frame(f, bg=MAU["nen"])
        h.pack(fill="x")
        k, trong = khung_vien(h)
        k.pack(side="left", fill="x", expand=True)
        self.o_nguon = tk.Text(trong, height=3, wrap="none", bg=MAU["nen_the"], fg=MAU["chu"], relief="flat",
                               insertbackground=MAU["chu"], font=CHU["thuong"], bd=0, highlightthickness=0)
        self.o_nguon.pack(fill="x", padx=10, pady=8)
        self._goi_y = "Dán link video (mỗi dòng một video)"
        self.o_nguon.insert("1.0", self._goi_y)
        self.o_nguon.configure(fg=MAU["chu_phu"])

        def vao(_e):
            if self.o_nguon.get("1.0", "end").strip() == self._goi_y:
                self.o_nguon.delete("1.0", "end")
                self.o_nguon.configure(fg=MAU["chu"])
        self.o_nguon.bind("<FocusIn>", vao)
        Nut(h, "Tệp…", self._chon_tep, kieu="vien_xam").pack(side="left", padx=(8, 0), anchor="n")

        # ---- lựa chọn
        c = self.cai_dat
        self.v_kenh = tk.StringVar(value=c["ten_kenh"])
        self.v_pc = tk.StringVar(value=c["phong_cach"])
        self.v_toc = tk.StringVar(value=str(float(c["toc_do"])))
        self.v_am = tk.StringVar(value=c["am_thanh"])
        self.v_bl = tk.BooleanVar(value=c["binh_luan"])
        self.v_fl = tk.BooleanVar(value=c["follow"])
        self.v_pt = tk.BooleanVar(value=c["phong_to"])
        self.v_ra = tk.StringVar(value=c.get("thu_muc_xuat") or str(thu_muc_xuat_mac_dinh()))
        self.v_ng = {n: tk.BooleanVar(value=n in c["ngon_ngu"]) for n in NGON_NGU}
        o = tk.Frame(f, bg=MAU["nen"])
        o.pack(fill="x", pady=(14, 4))
        h = tk.Frame(o, bg=MAU["nen"])
        h.pack(fill="x", pady=4)
        nhan(h, "Kênh", font=CHU["dam"], fg=MAU["chu_phu"], width=11, anchor="w").pack(side="left")
        ONhap(h, self.v_kenh, width=220).pack(side="left", padx=3)
        self._nhom(o, "Phong cách", {"goc": "Gốc", "pixel": "Pixel", "2d": "2D"}, self.v_pc)
        self._nhom(o, "Tốc độ", {"1.0": "1×", "1.25": "1,25×"}, self.v_toc)
        self._nhom(o, "Âm thanh", {"nhac_moi": "Nhạc mới", "giu_goc": "Tiếng gốc"}, self.v_am)
        self._bat_tat(o, "Ngôn ngữ", [(n, n.upper(), v) for n, v in self.v_ng.items()])
        self._bat_tat(o, "Thêm", [("bl", "Bình luận", self.v_bl), ("fl", "Theo dõi pixel", self.v_fl),
                                  ("pt", "Phóng to", self.v_pt)])

        # ---- nút chính
        h = tk.Frame(f, bg=MAU["nen"])
        h.pack(fill="x", pady=(14, 6))
        self.b_chay = Nut(h, "Xuất", self._bat_dau, kieu="chinh", padx=28)
        self.b_chay.pack(side="left")
        Nut(h, "Hủy", self._huy, kieu="vien_xam").pack(side="left", padx=6)
        Nut(h, "Thư mục", lambda: mo(self.v_ra.get()), kieu="vien_xam").pack(side="left")
        self.h_tay = tk.Frame(h, bg=MAU["nen"])          # chỉ hiện khi chờ ChatGPT mà extension chưa nối
        Nut(self.h_tay, "Chép câu lệnh", self._chep_cau_lenh, kieu="vien_xanh").pack(side="left", padx=6)
        Nut(self.h_tay, "Dán trả lời", self._dan_tra_loi, kieu="vien_xanh").pack(side="left")
        self.b_nk = Nut(h, "Nhật ký", self._bat_tat_nhat_ky, kieu="vien_xam")
        self.b_nk.pack(side="right")

        self.pb = ttk.Progressbar(f, maximum=1000, style="X.Horizontal.TProgressbar")
        self.pb.pack(fill="x", pady=(10, 4))
        self.l_td = nhan(f, "Sẵn sàng.", fg=MAU["chu_phu"], anchor="w")
        self.l_td.pack(fill="x")
        self.o_log = scrolledtext.ScrolledText(f, height=10, state="disabled", wrap="word", font=("Consolas", 9),
                                               bg=MAU["nen_the"], fg=MAU["chu"], relief="flat", bd=0)
        self._hien_log = False

    def _bat_tat_nhat_ky(self):
        self._hien_log = not self._hien_log
        if self._hien_log:
            self.o_log.pack(fill="both", expand=True, pady=(8, 0))
        else:
            self.o_log.pack_forget()

    def _chon_tep(self):
        ds = filedialog.askopenfilenames(filetypes=[("Video", "*.mp4 *.mov *.webm *.mkv"), ("Tất cả", "*.*")])
        if ds and self.o_nguon.get("1.0", "end").strip() == self._goi_y:
            self.o_nguon.delete("1.0", "end")
            self.o_nguon.configure(fg=MAU["chu"])
        for p in ds:
            self.o_nguon.insert("end", p + "\n")

    def log(self, s: str):
        self.o_log.configure(state="normal")
        self.o_log.insert("end", time.strftime("%H:%M:%S ") + s + "\n")
        self.o_log.see("end")
        self.o_log.configure(state="disabled")
        if s.startswith(("LỖI", "XONG")):
            self.l_td.configure(text=s.splitlines()[0][:140], fg=MAU["loi"] if s.startswith("LỖI") else MAU["xanh"])
        try:
            with open(thu_muc_du_lieu() / "nhat_ky.txt", "a", encoding="utf-8") as fh:
                fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + s + "\n")
        except OSError:
            pass

    def _xu_ly_q(self):
        try:
            while True:
                loai, x = self.q.get_nowait()
                if loai == "log":
                    self.log(x)
                elif loai == "td":
                    self.pb["value"] = int(x[0] * 1000)
                    self.l_td.configure(text=x[1], fg=MAU["chu_phu"])
                elif loai == "xong":
                    self.dang_chay = False
                    self.b_chay.dat(bat=True)
        except queue.Empty:
            pass
        self.root.after(150, self._xu_ly_q)

    def _kiem_codex(self):
        self.co_codex = codex.da_dang_nhap()
        self.q.put(("log", "Codex (ChatGPT) đã đăng nhập — Xưởng gọi thẳng Codex." if self.co_codex else
                    "Chưa có Codex đăng nhập — dùng extension ChatGPT hoặc dán tay."))

    def _trang_thai_ext(self):
        noi = self.co_codex or self.cau.ext_dang_ket_noi()
        self.l_ext.configure(text=("● Codex" if self.co_codex else "● ChatGPT") if noi else "○ ChatGPT",
                             fg=MAU["xanh"] if noi else MAU["chu_phu"])
        can_tay = bool(self.viec_hien and self.viec_hien.ma in self.cho_tra_loi and not noi)
        if can_tay and not self.h_tay.winfo_ismapped():
            self.h_tay.pack(side="left")
        elif not can_tay and self.h_tay.winfo_ismapped():
            self.h_tay.pack_forget()
        self.root.after(2000, self._trang_thai_ext)

    # ------------------------------------------------------------- chạy
    def _doc_cai_dat(self) -> dict:
        c = {"ten_kenh": self.v_kenh.get().strip(), "phong_cach": self.v_pc.get(), "toc_do": float(self.v_toc.get()),
             "am_thanh": self.v_am.get(), "binh_luan": self.v_bl.get(), "follow": self.v_fl.get(),
             "phong_to": self.v_pt.get(), "thu_muc_xuat": self.v_ra.get().strip(),
             "ngon_ngu": [n for n, v in self.v_ng.items() if v.get()]}
        ghi_json(thu_muc_du_lieu() / "cai_dat.json", {**c, "mac_dinh_giu_khung_v1": True})
        return c

    def _bat_dau(self):
        if self.dang_chay:
            return
        nguon = [s.strip().strip('"') for s in self.o_nguon.get("1.0", "end").splitlines()
                 if s.strip() and s.strip() != self._goi_y]
        if not nguon:
            messagebox.showinfo(TEN_UNG_DUNG, "Dán link video hoặc chọn tệp MP4 trước.")
            return
        c = self._doc_cai_dat()
        if not c["ngon_ngu"]:
            messagebox.showinfo(TEN_UNG_DUNG, "Chọn ít nhất một ngôn ngữ.")
            return
        self.huy.clear()
        self.dang_chay = True
        self.b_chay.dat(bat=False)
        threading.Thread(target=self._chay_lo, args=(nguon, c), daemon=True).start()

    def _huy(self):
        self.huy.set()
        for ev, _ in self.cho_tra_loi.values():
            ev.set()

    def _ctx(self) -> NguCanh:
        return NguCanh(lambda s: self.q.put(("log", s)), lambda f, s: self.q.put(("td", (f, s))), self.huy)

    def _chay_lo(self, nguon: list[str], c: dict):
        xong = []
        try:
            for i, n in enumerate(nguon, 1):
                if self.huy.is_set():
                    break
                self.q.put(("log", f"===== Video {i}/{len(nguon)}: {n}"))
                try:
                    ra = self._chay_mot(Viec.tao(n, c))
                    if ra:
                        xong.append(ra)
                except DaHuy:
                    self.q.put(("log", "Đã hủy."))
                    break
                except LoiNguoiDung as exc:
                    self.q.put(("log", f"LỖI: {exc}"))
                except Exception:   # noqa: BLE001 — báo mọi lỗi lên nhật ký, làm tiếp video sau
                    self.q.put(("log", "LỖI không lường trước:\n" + traceback.format_exc()))
        finally:
            self.viec_hien = None
            self.q.put(("td", (1.0 if xong else 0.0, f"Xong {len(xong)}/{len(nguon)} video.")))
            self.q.put(("xong", None))
            for ra in xong[-1:]:
                mo(ra)

    def _chay_mot(self, v: Viec):
        self.viec_hien = v
        ctx = self._ctx()
        v.chuan_bi(ctx.con(0, 0.35, "Chuẩn bị: "))
        if v.buoc == "dung":
            ra = v.xuat(ctx.con(0.35, 0.65, "Xuất: "))
            self.q.put(("log", f"XONG: {ra}"))
            return ra
        cl, anh = v.cau_lenh()
        if self.co_codex:
            self.q.put(("log", f"Việc {v.ma}: gửi Codex (ChatGPT) xem video + dịch…"))
            for lan in (1, 2):
                try:
                    chu = codex.hoi(cl, anh, v.thu, ctx.con(0.35, 0.05, ""), f"codex_{lan}")
                    canh_bao = v.nhan_tra_loi(chu)
                    if canh_bao:
                        self.q.put(("log", "Lưu ý từ Codex: " + "; ".join(canh_bao[:8])))
                    ra = v.xuat(ctx.con(0.4, 0.6, "Xuất: "))
                    self.q.put(("log", f"XONG: {ra}"))
                    return ra
                except LoiNguoiDung as exc:
                    self.q.put(("log", f"Codex lần {lan}: {exc}"))
            self.q.put(("log", "Codex không xong — chuyển sang extension / dán tay."))
        ev, hop = threading.Event(), []
        self.cho_tra_loi[v.ma] = (ev, hop)
        self.cau.giao(v.ma, cl, anh)
        self.q.put(("log", f"Việc {v.ma}: đã sẵn câu lệnh. "
                    + ("Extension sẽ gửi vào ChatGPT." if self.cau.ext_dang_ket_noi() else
                       "Extension chưa kết nối — bấm 'Chép câu lệnh ChatGPT', dán vào ChatGPT kèm các ảnh trong thư "
                       "mục vừa mở, rồi 'Dán trả lời ChatGPT…'.")))
        ctx.tien_do(0.36, "Chờ ChatGPT trả lời…")
        while True:
            ev.wait()
            ctx.kiem_huy()
            ev.clear()
            chu = hop.pop() if hop else ""
            try:
                canh_bao = v.nhan_tra_loi(chu)
                break
            except LoiNguoiDung as exc:
                self.q.put(("log", f"{exc}\nDán lại trả lời đúng (bấm 'Dán trả lời ChatGPT…')."))
        self.cho_tra_loi.pop(v.ma, None)
        self.cau.rut(v.ma)
        if canh_bao:
            self.q.put(("log", "Lưu ý từ trả lời ChatGPT: " + "; ".join(canh_bao[:8])))
        ra = v.xuat(ctx.con(0.4, 0.6, "Xuất: "))
        self.q.put(("log", f"XONG: {ra}"))
        return ra

    # ------------------------------------------------------------- ChatGPT bằng tay
    def _tra_loi_tu_ext(self, ma: str, chu: str):
        x = self.cho_tra_loi.get(ma)
        if x:
            self.q.put(("log", f"Nhận trả lời ChatGPT cho việc {ma} ({len(chu)} ký tự)."))
            x[1].append(chu)
            x[0].set()

    def _chep_cau_lenh(self):
        v = self.viec_hien
        if not v or v.buoc != "cho_chatgpt":
            messagebox.showinfo(TEN_UNG_DUNG, "Chưa có việc nào đang chờ ChatGPT.")
            return
        cl, anh = v.cau_lenh()
        self.root.clipboard_clear()
        self.root.clipboard_append(cl)
        mo(v.thu)
        self.log(f"Đã chép câu lệnh. Đính kèm vào ChatGPT các ảnh: {', '.join(p.name for p in anh)} (thư mục vừa mở).")

    def _dan_tra_loi(self):
        v = self.viec_hien
        if not v or v.ma not in self.cho_tra_loi:
            messagebox.showinfo(TEN_UNG_DUNG, "Chưa có việc nào đang chờ ChatGPT.")
            return
        w = tk.Toplevel(self.root)
        w.title("Dán trả lời ChatGPT")
        w.geometry("700x500")
        o = scrolledtext.ScrolledText(w, wrap="word")
        o.pack(fill="both", expand=True)
        try:
            o.insert("1.0", self.root.clipboard_get())
        except tk.TclError:
            pass

        def xong():
            self._tra_loi_tu_ext(v.ma, o.get("1.0", "end"))
            w.destroy()
        ttk.Button(w, text="Dùng trả lời này", command=xong).pack(pady=6)


def main():
    root = tk.Tk()
    try:
        root.tk.call("tk", "scaling", root.winfo_fpixels("1i") / 72)
    except tk.TclError:
        pass
    App(root)
    root.mainloop()
