"""Thành phần giao diện tối dùng chung: nút bo góc 32 px, ô nhập, menu chọn, khung bo góc, vùng cuộn.

Góc bo được vẽ bằng ảnh khử răng cưa (Pillow) đặt trên Canvas, nên mép mịn trên mọi nền.
"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont

from PIL import Image, ImageDraw, ImageTk

from .theme import BO, BO_KHUNG, CAO, CHU, MAU

# Biểu tượng Segoe MDL2 Assets (có sẵn trên Windows 10/11); thiếu font thì dùng ký tự thay thế.
_GLYPH = {
    "them": ("", "+"), "sua": ("", "✎"), "lam_moi": ("", "↻"), "dong": ("", "✕"),
    "trai": ("", "‹"), "phai": ("", "›"), "thu_muc": ("", "▭"), "phat": ("", "▶"),
    "xong": ("", "✓"), "lien_ket": ("", "🔗"), "xuong": ("", "▾"), "loi": ("", "!"),
    "cho": ("", "○"), "tai": ("", "↓"), "cai_dat": ("", "⚙"), "nhat_ky": ("", "≡"),
    "chon_file": ("", "…"), "am_thanh": ("", "♪"),
}
_co_mdl2: bool | None = None


def co_mdl2(w) -> bool:
    global _co_mdl2
    if _co_mdl2 is None:
        _co_mdl2 = "Segoe MDL2 Assets" in tkfont.families(w)
    return _co_mdl2


def glyph(w, ten: str) -> str:
    g, thay = _GLYPH[ten]
    return g if co_mdl2(w) else thay


def font_glyph(w, co=14):
    return ("Segoe MDL2 Assets", -co) if co_mdl2(w) else (CHU["thuong"][0], -co)


# ------------------------------------------------------------------ ảnh nền bo góc
_anh_cache: dict = {}


def anh_bo(w: int, h: int, r: int, fill: str, vien: str | None, nen: str, day_vien=1):
    """Ảnh chữ nhật bo góc khử răng cưa (vẽ gấp 3 rồi thu nhỏ). Có bộ nhớ đệm theo kích thước + màu."""
    w, h = max(2, int(w)), max(2, int(h))
    import tkinter as _tk
    goc = getattr(_tk, "_default_root", None)
    k = (id(goc), w, h, r, fill, vien, nen, day_vien)   # ảnh thuộc về cửa sổ Tk đang chạy
    if k in _anh_cache:
        return _anh_cache[k]
    s = 3
    im = Image.new("RGB", (w * s, h * s), nen)
    d = ImageDraw.Draw(im)
    rr = min(r, h // 2, w // 2) * s
    if vien and vien != fill:
        d.rounded_rectangle((0, 0, w * s - 1, h * s - 1), radius=rr, fill=vien)
        b = day_vien * s
        d.rounded_rectangle((b, b, w * s - 1 - b, h * s - 1 - b), radius=max(0, rr - b), fill=fill)
    else:
        d.rounded_rectangle((0, 0, w * s - 1, h * s - 1), radius=rr, fill=fill)
    ph = ImageTk.PhotoImage(im.resize((w, h), Image.LANCZOS))
    if len(_anh_cache) > 600:
        _anh_cache.clear()
    _anh_cache[k] = ph
    return ph


def _do_chu(font, text) -> int:
    return tkfont.Font(font=font).measure(text)


# ------------------------------------------------------------------ nút
class Nut(tk.Canvas):
    """Nút bo góc cao 32 px. kieu: 'chinh' (nền xanh chuối), 'vien_xanh', 'vien_xam', 'nav', 'nav_chon', 'chon'
    (nền ô liu viền xanh – nút đang được chọn trong nhóm)."""

    def __init__(self, parent, text="", command=None, kieu="vien_xanh", icon=None, font=None, padx=14, pady=None,
                 nen_cha=None, width=None, cao=CAO, can="giua"):
        self.nen_cha = nen_cha or parent.cget("bg")
        super().__init__(parent, height=cao, bg=self.nen_cha, highlightthickness=0, bd=0, cursor="hand2")
        self.text, self.command, self.kieu, self.icon = text, command, kieu, icon
        self.font, self.padx, self.cao, self.can = font or CHU["nut"], padx, cao, can
        self.co_dinh = width            # bề rộng cố định theo ký tự (giống tk) hoặc None = theo chữ
        self.bat, self._re = True, False
        self._dat_rong()
        self.bind("<Enter>", lambda e: self._doi_re(True))
        self.bind("<Leave>", lambda e: self._doi_re(False))
        self.bind("<Button-1>", self._bam)
        self.bind("<Configure>", lambda e: self._ve())

    def _rong_noi_dung(self):
        w = _do_chu(self.font, self.text) if self.text else 0
        if self.icon:
            w += 18 + (8 if self.text else 0)
        return w

    def _dat_rong(self):
        if self.co_dinh:
            w = _do_chu(self.font, "0") * self.co_dinh + 2 * self.padx
        else:
            w = self._rong_noi_dung() + 2 * self.padx
        self.configure(width=max(self.cao, w))

    def _mau(self):
        k, re = self.kieu, self._re and self.bat
        if not self.bat:
            return (MAU["vien"] if k == "chinh" else MAU["nen_the"], MAU["vien"], MAU["chu_phu"])
        if k == "chinh":
            n = MAU["xanh_re"] if re else MAU["xanh"]
            return (n, None, MAU["chu_tren_xanh"])
        if k == "nav_chon":
            return (MAU["xanh"], None, MAU["chu_tren_xanh"])
        if k == "nav":
            return (MAU["nen_re"] if re else MAU["nen_nav"], None, MAU["chu"])
        if k == "chon":
            return (MAU["nen_chon"], MAU["xanh"], MAU["xanh"])
        if k == "vien_xanh":
            return (MAU["nen_re"] if re else MAU["nen_the"], MAU["xanh_re"] if re else MAU["xanh"],
                    MAU["xanh"] if not self.text else MAU["chu"])
        return (MAU["nen_re"] if re else MAU["nen_the"], MAU["chu_phu"] if re else MAU["vien"], MAU["chu"])

    def _ve(self):
        self.delete("all")
        w, h = max(self.winfo_width(), int(self.cget("width"))), self.cao
        if self.winfo_width() > 1:
            w = self.winfo_width()
        fill, vien, chu = self._mau()
        self._img = anh_bo(w, h, BO, fill, vien, self.nen_cha, 1 if self.kieu != "chon" else 2)
        self.create_image(0, 0, image=self._img, anchor="nw")
        cy = h // 2
        nd = self._rong_noi_dung()
        x = self.padx if self.can == "trai" else (w - nd) // 2
        if self.icon:
            mau_icon = MAU["xanh"] if self.kieu == "vien_xanh" and self.bat else chu
            self.create_text(x + 9, cy, text=glyph(self, self.icon), font=font_glyph(self, 14), fill=mau_icon)
            x += 18 + (8 if self.text else 0)
        if self.text:
            self.create_text(x, cy, text=self.text, font=self.font, fill=chu, anchor="w")
        self._ve_them(w, h, chu)

    def _ve_them(self, w, h, chu):
        pass

    def _doi_re(self, re):
        self._re = re
        self._ve()

    def _bam(self, _e=None):
        if self.bat and self.command:
            self.command()

    def dat(self, text=None, bat=None, kieu=None):
        if text is not None and text != self.text:
            self.text = text
            self._dat_rong()
        if bat is not None:
            self.bat = bat
            self.configure(cursor="hand2" if bat else "arrow")
        if kieu is not None:
            self.kieu = kieu
        self._ve()


class NutMenu(Nut):
    """Ô chọn (dropdown) viền xám: chữ canh trái, mũi tên bên phải, menu mở ngay dưới ô."""

    def __init__(self, parent, lua_chon: dict, gia_tri: str, khi_chon, **kw):
        self.lua_chon, self.gia_tri, self.khi_chon = lua_chon, gia_tri, khi_chon
        kw.setdefault("can", "trai")
        super().__init__(parent, text=lua_chon.get(gia_tri, "—"), command=self._mo, kieu="vien_xam", **kw)

    def _rong_noi_dung(self):
        return super()._rong_noi_dung() + 26

    def _ve_them(self, w, h, chu):
        x, y = w - self.padx - 6, h // 2
        self.create_line(x - 5, y - 2, x, y + 3, x + 5, y - 2, fill=chu, width=2, capstyle="round",
                         joinstyle="round")

    def _mo(self):
        m = tk.Menu(self, tearoff=0, bg=MAU["nen_the"], fg=MAU["chu"], activebackground=MAU["nen_chon"],
                    activeforeground=MAU["chu"], font=CHU["thuong"], bd=0)
        for k, ten in self.lua_chon.items():
            m.add_command(label=("✓  " if k == self.gia_tri else "     ") + ten, command=lambda k=k: self._chon(k))
        m.tk_popup(self.winfo_rootx(), self.winfo_rooty() + self.winfo_height() + 2)

    def _chon(self, k):
        self.gia_tri = k
        self.dat(text=self.lua_chon[k])
        self.khi_chon(k)

    def doi_lua_chon(self, lua_chon: dict, gia_tri):
        self.lua_chon, self.gia_tri = lua_chon, gia_tri
        self.dat(text=lua_chon.get(gia_tri, "—"))


class NutTron(tk.Canvas):
    """Nút tròn viền xanh chuối với mũi tên ‹ hoặc ›."""

    def __init__(self, parent, huong: str, command=None, d=36):
        super().__init__(parent, width=d, height=d, bg=parent.cget("bg"), highlightthickness=0, bd=0)
        self.huong, self.command, self.d, self.bat = huong, command, d, True
        self.bind("<Button-1>", lambda e: self.bat and self.command and self.command())
        self.bind("<Enter>", lambda e: self._ve(True))
        self.bind("<Leave>", lambda e: self._ve(False))
        self._ve(False)

    def _ve(self, re=False):
        self.delete("all")
        d = self.d
        col = MAU["vien"] if not self.bat else (MAU["xanh_re"] if re else MAU["xanh"])
        self._img = anh_bo(d, d, d // 2, MAU["nen_re"] if re and self.bat else self.cget("bg"), col, self.cget("bg"), 2)
        self.create_image(0, 0, image=self._img, anchor="nw")
        c, s = d / 2, d * 0.13
        if self.huong == "trai":
            pts = (c + s * 0.5, c - s * 1.2, c - s * 0.7, c, c + s * 0.5, c + s * 1.2)
        else:
            pts = (c - s * 0.5, c - s * 1.2, c + s * 0.7, c, c - s * 0.5, c + s * 1.2)
        self.create_line(*pts, fill=col, width=2.4, capstyle="round", joinstyle="round")
        self.configure(cursor="hand2" if self.bat else "arrow")

    def dat(self, bat: bool):
        self.bat = bat
        self._ve(False)


# ------------------------------------------------------------------ ô nhập
class ONhap(tk.Canvas):
    """Ô nhập bo góc cao 32 px. Dùng .e (tk.Entry) để bind phím, đặt tiêu điểm…"""

    def __init__(self, parent, var, width=200, **kw):
        self.nen_cha = parent.cget("bg")
        super().__init__(parent, height=CAO, width=width, bg=self.nen_cha, highlightthickness=0, bd=0)
        self.e = tk.Entry(self, textvariable=var, bg=MAU["nen_the"], fg=MAU["chu"], insertbackground=MAU["chu"],
                          relief="flat", font=CHU["thuong"], bd=0, highlightthickness=0,
                          disabledbackground=MAU["nen_the"], **kw)
        self._win = self.create_window(12, CAO // 2, window=self.e, anchor="w")
        self._focus = False
        self.e.bind("<FocusIn>", lambda e: self._doi(True), add="+")
        self.e.bind("<FocusOut>", lambda e: self._doi(False), add="+")
        self.bind("<Configure>", lambda e: self._ve())
        self.bind("<Button-1>", lambda e: self.e.focus_set())

    def _doi(self, f):
        self._focus = f
        self._ve()

    def _ve(self):
        w = max(40, self.winfo_width())
        self.delete("nen")
        self._img = anh_bo(w, CAO, BO, MAU["nen_the"], MAU["xanh"] if self._focus else MAU["vien"], self.nen_cha)
        self.create_image(0, 0, image=self._img, anchor="nw", tags="nen")
        self.tag_lower("nen")
        self.itemconfigure(self._win, width=w - 24)


# ------------------------------------------------------------------ khung bo góc
class KhungBo(tk.Canvas):
    """Khung bo góc có viền. Đặt nội dung vào .trong.

    lap_day=False: chiều cao theo nội dung (thẻ, khối). lap_day=True: nội dung giãn theo khung (vùng cuộn)."""

    def __init__(self, parent, bg=None, vien=None, lap_day=False, r=BO_KHUNG, dem=3):
        self.nen_cha = parent.cget("bg")
        super().__init__(parent, bg=self.nen_cha, highlightthickness=0, bd=0, width=40, height=40)
        self.fill, self.vien, self.lap_day, self.r, self.dem = bg or MAU["nen_the"], vien or MAU["vien"], lap_day, r, dem
        self.trong = tk.Frame(self, bg=self.fill, bd=0, highlightthickness=0)
        self._win = self.create_window(dem, dem, window=self.trong, anchor="nw")
        self.bind("<Configure>", self._doi_khung)
        if not lap_day:
            self.trong.bind("<Configure>", self._doi_noi_dung)

    def doi_mau(self, fill, vien=None):
        self.fill, self.vien = fill, vien or fill
        self.trong.configure(bg=fill)
        if self.winfo_width() > 1:
            self._ve_nen(self.winfo_width(), self.winfo_height())

    def _ve_nen(self, w, h):
        self.delete("nen")
        self._img = anh_bo(w, h, self.r, self.fill, self.vien, self.nen_cha)
        self.create_image(0, 0, image=self._img, anchor="nw", tags="nen")
        self.tag_lower("nen")

    def _doi_noi_dung(self, _e=None):
        d = 2 * self.dem
        self.configure(height=self.trong.winfo_reqheight() + d, width=self.trong.winfo_reqwidth() + d)

    def _doi_khung(self, e):
        d = 2 * self.dem
        self.itemconfigure(self._win, width=max(1, e.width - d))
        if self.lap_day:
            self.itemconfigure(self._win, height=max(1, e.height - d))
        self._ve_nen(e.width, e.height)


def khung_vien(parent, bg=None, vien=None, lap_day=False, r=BO_KHUNG, dem=3):
    """Khung bo góc 1px viền: trả (khung ngoài để pack/grid, khung trong để đặt nội dung)."""
    k = KhungBo(parent, bg=bg, vien=vien, lap_day=lap_day, r=r, dem=dem)
    return k, k.trong


# ------------------------------------------------------------------ vùng cuộn
class VungCuon(tk.Frame):
    """Khung cuộn dọc nền tối. Đặt nội dung vào .ben_trong. Lăn chuột khi con trỏ ở trong vùng."""

    def __init__(self, parent, bg=None):
        bg = bg or parent.cget("bg")
        super().__init__(parent, bg=bg, bd=0, highlightthickness=0)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.thanh = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview, width=10)
        self.ben_trong = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window(0, 0, window=self.ben_trong, anchor="nw")
        self.canvas.configure(yscrollcommand=self._dat_thanh)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.ben_trong.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        for w in (self.canvas, self.ben_trong):
            w.bind("<Enter>", lambda e: self.bind_all("<MouseWheel>", self._lan))
            w.bind("<Leave>", lambda e: self.unbind_all("<MouseWheel>"))

    def _dat_thanh(self, a, b):
        if float(a) <= 0 and float(b) >= 1:
            self.thanh.pack_forget()
        elif not self.thanh.winfo_ismapped():
            self.thanh.pack(side="right", fill="y")
        self.thanh.set(a, b)

    def _lan(self, e):
        if self.canvas.yview() != (0.0, 1.0):
            self.canvas.yview_scroll(int(-e.delta / 120) * 3, "units")

    def len_dau(self):
        self.canvas.yview_moveto(0)


def nhan(parent, text="", font=None, fg=None, bg=None, **kw):
    return tk.Label(parent, text=text, font=font or CHU["thuong"], fg=fg or MAU["chu"], bg=bg or parent.cget("bg"),
                    bd=0, **kw)


def o_nhap(parent, var, **kw):
    return ONhap(parent, var, **kw)


def dat_giua(cua_so: tk.Toplevel, cha: tk.Misc):
    """Đặt cửa sổ con vào giữa cửa sổ chính."""
    cua_so.update_idletasks()
    goc = cha.winfo_toplevel()
    w, h = cua_so.winfo_reqwidth(), cua_so.winfo_reqheight()
    x = goc.winfo_rootx() + (goc.winfo_width() - w) // 2
    y = goc.winfo_rooty() + (goc.winfo_height() - h) // 2
    cua_so.geometry(f"+{max(0, x)}+{max(0, y)}")
