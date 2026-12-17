"""Giao diện web của Xưởng Reels: máy chủ cục bộ 127.0.0.1 + cửa sổ Edge chế độ ứng dụng (hồ sơ riêng của Xưởng,
không đụng trình duyệt hằng ngày). Trái: thiết lập sản xuất. Phải: 6 khung kiểm duyệt (Bản gốc, EN, VI / KO, TH, JA),
mỗi khung phát video trực tiếp, sản xuất lại riêng, tải xuống. Logic xử lý giữ nguyên (Viec, Codex, extension)."""
from __future__ import annotations

import json
import mimetypes
import os
import shutil
import subprocess
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import PHIEN_BAN, TEN_UNG_DUNG, codex, extension
from .cau_noi import CauNoi
from .cong_viec import GIU_KHUNG_MAC_DINH, MAC_DINH, Viec
from .nen import KHONG_CUA_SO, DaHuy, LoiNguoiDung, NguCanh, doc_json, ghi_json, thu_muc_du_lieu, thu_muc_xuat_mac_dinh

KHUNG = ["goc", "en", "vi", "ko", "th", "ja"]
NGON = KHUNG[1:]
THU_WEB = Path(__file__).with_name("web")


def mo(p) -> None:
    try:
        os.startfile(str(p))   # noqa: S606 — mở thư mục / tệp của chính người dùng
    except OSError:
        subprocess.Popen(["explorer", str(p)])


def _hop_thoai(ham, **kw):
    """Hộp thoại tệp của Windows (Tk ẩn, tạo và hủy trong cùng luồng)."""
    import tkinter as tk
    from tkinter import filedialog
    r = tk.Tk()
    r.withdraw()
    r.attributes("-topmost", True)
    try:
        return getattr(filedialog, ham)(parent=r, **kw)
    finally:
        r.destroy()


def doc_clipboard() -> str:
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"], capture_output=True,
                           timeout=10, creationflags=KHONG_CUA_SO)
        return r.stdout.decode("utf-8", "replace").strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


class Xuong:
    """Trạng thái + các việc chạy nền; máy chủ web chỉ đọc/ghi qua lớp này."""

    def __init__(self):
        self.khoa = threading.RLock()
        self.huy = threading.Event()
        self.dang_chay = False
        self.td, self.chu_td = 0.0, ""
        self.nhat_ky: list[str] = []
        self.viec: Viec | None = None
        self.ngon_dang: list[str] = []        # các thứ tiếng của tác vụ đang chạy
        self.loi: dict[str, str] = {}
        self.cho_tra_loi: tuple[threading.Event, list] | None = None
        da_luu = doc_json(thu_muc_du_lieu() / "cai_dat.json", {}) or {}
        self.cai_dat = {**MAC_DINH, **da_luu}
        if not da_luu.get("mac_dinh_giu_khung_v1"):
            self.cai_dat.update(GIU_KHUNG_MAC_DINH)
        gd = doc_json(thu_muc_du_lieu() / "giao_dien.json", {}) or {}
        if gd.get("viec") and (thu_muc_du_lieu() / "viec" / gd["viec"] / "viec.json").is_file():
            self.viec = Viec(gd["viec"])
        self.co_codex = False
        threading.Thread(target=self._kiem_codex, daemon=True).start()
        self.cau = CauNoi(self._tra_loi_tu_ext, self.log)
        self.cau.bat_dau()
        try:
            thu, ban, chep = extension.cap_nhat()
            self.log(f"Extension {ban} ở: {thu}" + (" (vừa cập nhật — Chrome tự nạp lại)" if chep else ""))
        except OSError as exc:
            self.log(f"Không chép được extension: {exc}")

    # ------------------------------------------------------------- nhật ký, trạng thái
    def log(self, s: str) -> None:
        dong = time.strftime("%H:%M:%S ") + s
        with self.khoa:
            self.nhat_ky.append(dong)
            del self.nhat_ky[:-2000]
        try:
            with open(thu_muc_du_lieu() / "nhat_ky.txt", "a", encoding="utf-8") as fh:
                fh.write(time.strftime("%Y-%m-%d ") + dong + "\n")
        except OSError:
            pass

    def _kiem_codex(self):
        self.co_codex = codex.da_dang_nhap()
        self.log("Codex (ChatGPT) đã đăng nhập — Xưởng gọi thẳng Codex." if self.co_codex else
                 "Chưa có Codex đăng nhập — dùng extension ChatGPT hoặc dán tay.")

    def tep(self, k: str) -> Path | None:
        v = self.viec
        if not v:
            return None
        if k == "goc":
            p = v.tt.get("video")
            return Path(p) if p and Path(p).is_file() else None
        return v.tep_ra(k)

    def trang_thai(self) -> dict:
        v = self.viec
        khung = {}
        for k in KHUNG:
            p = self.tep(k)
            if k in self.ngon_dang and self.dang_chay:
                tt = "dang"
            elif k in self.loi:
                tt = "loi"
            elif p:
                tt = "xong"
            else:
                tt = "trong"
            khung[k] = {"tt": tt, "loi": self.loi.get(k, ""),
                        "phien": f"{p.stat().st_mtime_ns}" if p else "",
                        "ten": p.name if p else ""}
        noi = "codex" if self.co_codex else ("chatgpt" if self.cau.ext_dang_ket_noi() else "")
        return {"phien_ban": PHIEN_BAN, "ten": TEN_UNG_DUNG, "ket_noi": noi, "dang_chay": self.dang_chay,
                "td": round(self.td, 4), "chu_td": self.chu_td if self.dang_chay else "",
                "khung": khung, "cai_dat": self.cai_dat, "nguon": (v.tt.get("nguon") if v else "") or "",
                "co_ban_dich": bool(v and v.buoc in ("dung", "xong")),
                "cho_tay": bool(self.cho_tra_loi and not noi), "so_nhat_ky": len(self.nhat_ky)}

    def _ctx(self) -> NguCanh:
        def td(f, s):
            self.td, self.chu_td = f, s
        return NguCanh(self.log, td, self.huy)

    def _luu_gd(self):
        ghi_json(thu_muc_du_lieu() / "giao_dien.json", {"viec": self.viec.ma if self.viec else ""})

    # ------------------------------------------------------------- tác vụ
    def san_xuat(self, nguon: str, cd: dict) -> str:
        nguon = (nguon or "").strip().strip('"')
        if self.dang_chay:
            return "Đang có tác vụ chạy."
        if not nguon:
            return "Dán link video hoặc chọn tệp video trước."
        c = {**self.cai_dat, **{k: cd[k] for k in cd if k in MAC_DINH}}
        chon = [n for n in NGON if n in (c.get("ngon_ngu") or [])]
        c["ngon_ngu"] = chon or list(self.cai_dat.get("ngon_ngu") or MAC_DINH["ngon_ngu"])
        c["toc_do"] = float(c.get("toc_do") or 1.0)
        self.cai_dat = c
        ghi_json(thu_muc_du_lieu() / "cai_dat.json", {**c, "mac_dinh_giu_khung_v1": True})
        self.viec = Viec.tao(nguon, c)
        self._luu_gd()
        self._chay(c["ngon_ngu"], None)
        return ""

    def lam_lai(self, ngon: str) -> str:
        if self.dang_chay:
            return "Đang có tác vụ chạy."
        if ngon not in NGON or not self.viec:
            return "Chưa có video để sản xuất lại."
        self._chay([ngon], [ngon])
        return ""

    def _chay(self, ngon: list[str], chi: list[str] | None):
        self.huy.clear()
        self.dang_chay = True
        self.td, self.chu_td = 0.0, "Bắt đầu…"
        self.ngon_dang = list(ngon)
        for n in ngon:
            self.loi.pop(n, None)
        threading.Thread(target=self._chay_nen, args=(self.viec, chi), daemon=True).start()

    def _chay_nen(self, v: Viec, chi: list[str] | None):
        try:
            self.log(f"===== {'Sản xuất lại ' + chi[0].upper() if chi else 'Sản xuất'}: {v.tt.get('nguon')}")
            ra = self._mot(v, chi)
            self.log(f"XONG: {ra}")
        except DaHuy:
            self.log("Đã hủy.")
        except LoiNguoiDung as exc:
            self.log(f"LỖI: {exc}")
            self._dat_loi(str(exc))
        except Exception:  # noqa: BLE001 — báo mọi lỗi lên nhật ký
            self.log("LỖI không lường trước:\n" + traceback.format_exc())
            self._dat_loi("Lỗi không lường trước — xem Nhật ký.")
        finally:
            self.cho_tra_loi = None
            self.dang_chay = False
            self.ngon_dang = []

    def _dat_loi(self, s: str):
        ngan = s.strip().splitlines()[0][:120] if s.strip() else "Lỗi"
        for n in self.ngon_dang:
            self.loi[n] = ngan

    def _mot(self, v: Viec, chi: list[str] | None) -> Path:
        ctx = self._ctx()
        if v.buoc in ("dung", "xong"):
            return v.xuat(ctx.con(0, 1, "Xuất: "), chi)
        if v.buoc != "cho_chatgpt":
            v.chuan_bi(ctx.con(0, 0.35, "Chuẩn bị: "))
            if v.buoc == "dung":
                return v.xuat(ctx.con(0.35, 0.65, "Xuất: "), chi)
        cl, anh = v.cau_lenh()
        if self.co_codex:
            self.log(f"Việc {v.ma}: gửi Codex (ChatGPT) xem video + dịch…")
            for lan in (1, 2):
                try:
                    chu = codex.hoi(cl, anh, v.thu, ctx.con(0.35, 0.05, ""), f"codex_{lan}")
                    canh_bao = v.nhan_tra_loi(chu)
                    if canh_bao:
                        self.log("Lưu ý từ Codex: " + "; ".join(canh_bao[:8]))
                    return v.xuat(ctx.con(0.4, 0.6, "Xuất: "), chi)
                except LoiNguoiDung as exc:
                    self.log(f"Codex lần {lan}: {exc}")
            self.log("Codex không xong — chuyển sang extension / dán tay.")
        ev, hop = threading.Event(), []
        self.cho_tra_loi = (ev, hop)
        self.cau.giao(v.ma, cl, anh)
        self.log(f"Việc {v.ma}: đã sẵn câu lệnh. " + ("Extension sẽ gửi vào ChatGPT." if self.cau.ext_dang_ket_noi()
                                                      else "Bấm 'Chép câu lệnh', dán vào ChatGPT kèm các ảnh trong "
                                                           "thư mục vừa mở, rồi 'Dán trả lời'."))
        ctx.tien_do(0.36, "Chờ ChatGPT trả lời…")
        try:
            while True:
                ev.wait()
                ctx.kiem_huy()
                ev.clear()
                chu = hop.pop() if hop else ""
                try:
                    canh_bao = v.nhan_tra_loi(chu)
                    break
                except LoiNguoiDung as exc:
                    self.log(f"{exc}\nDán lại trả lời đúng.")
        finally:
            self.cau.rut(v.ma)
            self.cho_tra_loi = None
        if canh_bao:
            self.log("Lưu ý từ trả lời ChatGPT: " + "; ".join(canh_bao[:8]))
        return v.xuat(ctx.con(0.4, 0.6, "Xuất: "), chi)

    def huy_viec(self):
        self.huy.set()
        if self.cho_tra_loi:
            self.cho_tra_loi[0].set()

    def _tra_loi_tu_ext(self, ma: str, chu: str):
        x = self.cho_tra_loi
        if x and self.viec and self.viec.ma == ma:
            self.log(f"Nhận trả lời ChatGPT cho việc {ma} ({len(chu)} ký tự).")
            x[1].append(chu)
            x[0].set()

    # ------------------------------------------------------------- tệp
    def thu_muc(self):
        p = (self.viec and self.viec.tt.get("thu_muc_ra")) or self.cai_dat.get("thu_muc_xuat") \
            or str(thu_muc_xuat_mac_dinh())
        Path(p).mkdir(parents=True, exist_ok=True)
        mo(p)

    def tai_xuong(self, k: str) -> str:
        p = self.tep(k)
        if not p:
            return "Phiên bản này chưa có video."
        dich = _hop_thoai("asksaveasfilename", initialfile=p.name, defaultextension=".mp4",
                          filetypes=[("Video MP4", "*.mp4")], title="Lưu video để đăng bài")
        if not dich:
            return ""
        if Path(dich).resolve() != p.resolve():
            shutil.copy2(p, dich)
        self.log(f"Đã lưu {k.upper()}: {dich}")
        return ""


# ================================================================= máy chủ
class _XuLy(BaseHTTPRequestHandler):
    xuong: Xuong
    lan_ping = [0.0]
    da_dong = [0.0]

    def log_message(self, *a):   # yên lặng
        pass

    def _json(self, x, ma=200):
        b = json.dumps(x, ensure_ascii=False).encode("utf-8")
        self.send_response(ma)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _than(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return {}

    def _tep(self, p: Path):
        if not p or not p.is_file():
            self.send_error(404)
            return
        co = p.stat().st_size
        loai = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        tu, den = 0, co - 1
        rg = self.headers.get("Range")
        if rg and rg.startswith("bytes="):
            a, _, b = rg[6:].split(",")[0].partition("-")
            if a:
                tu, den = int(a), int(b) if b else co - 1
            else:
                tu = max(0, co - int(b))
            den = min(den, co - 1)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {tu}-{den}/{co}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", loai)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(den - tu + 1))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        with open(p, "rb") as fh:
            fh.seek(tu)
            con = den - tu + 1
            try:
                while con > 0:
                    b = fh.read(min(con, 1 << 20))
                    if not b:
                        break
                    self.wfile.write(b)
                    con -= len(b)
            except (ConnectionError, OSError):
                pass

    def do_GET(self):
        u = urlparse(self.path)
        x = self.xuong
        _XuLy.lan_ping[0] = time.time()
        if u.path in ("/", "/index.html"):
            return self._tep(THU_WEB / "index.html")
        if u.path in ("/app.css", "/app.js"):
            return self._tep(THU_WEB / u.path[1:])
        if u.path == "/logo.png":
            return self._tep(Path(__file__).with_name("logo.png"))
        if u.path.startswith("/video/"):
            return self._tep(x.tep(u.path[7:]))
        if u.path == "/api/trang_thai":
            _XuLy.lan_ping[0] = time.time()
            return self._json(x.trang_thai())
        if u.path == "/api/nhat_ky":
            tu = int((parse_qs(u.query).get("tu") or ["0"])[0])
            return self._json({"dong": x.nhat_ky[tu:], "tong": len(x.nhat_ky)})
        if u.path == "/api/clipboard":
            return self._json({"chu": doc_clipboard()})
        if u.path == "/api/cau_lenh":
            v = x.viec
            if not v or v.buoc != "cho_chatgpt":
                return self._json({"loi": "Chưa có việc nào đang chờ ChatGPT."})
            cl, anh = v.cau_lenh()
            mo(v.thu)
            x.log(f"Đã chép câu lệnh. Đính kèm vào ChatGPT các ảnh: {', '.join(p.name for p in anh)}.")
            return self._json({"chu": cl})
        self.send_error(404)

    def do_POST(self):
        u = urlparse(self.path)
        x, d = self.xuong, self._than()
        _XuLy.lan_ping[0] = time.time()
        if u.path == "/api/dong":          # cửa sổ báo đang đóng (pagehide)
            _XuLy.da_dong[0] = time.time()
            return self._json({"loi": ""})
        if u.path == "/api/san_xuat":
            return self._json({"loi": x.san_xuat(d.get("nguon", ""), d.get("cai_dat") or {})})
        if u.path == "/api/lam_lai":
            return self._json({"loi": x.lam_lai(d.get("ngon", ""))})
        if u.path == "/api/huy":
            x.huy_viec()
            return self._json({"loi": ""})
        if u.path == "/api/thu_muc":
            x.thu_muc()
            return self._json({"loi": ""})
        if u.path == "/api/mo_extension":
            mo(extension.thu_muc_cai())
            return self._json({"loi": ""})
        if u.path == "/api/chon_tep":
            p = _hop_thoai("askopenfilename", title="Chọn video nguồn",
                           filetypes=[("Video", "*.mp4 *.mov *.webm *.mkv"), ("Tất cả", "*.*")])
            return self._json({"duong_dan": p or ""})
        if u.path == "/api/tai":
            return self._json({"loi": x.tai_xuong(d.get("khung", ""))})
        if u.path == "/api/tra_loi":
            if not x.cho_tra_loi or not x.viec:
                return self._json({"loi": "Chưa có việc nào đang chờ ChatGPT."})
            x._tra_loi_tu_ext(x.viec.ma, d.get("chu", ""))
            return self._json({"loi": ""})
        self.send_error(404)


def tim_trinh_duyet() -> str | None:
    for p in (Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
              Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
              Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe"):
        if p.is_file():
            return str(p)
    return None


def kich_thuoc_cua_so() -> tuple[int, int, int, int]:
    """Cửa sổ vừa khít cột trái 320 px + 6 khung 9:16 cao bằng cột trái, đặt giữa màn hình."""
    try:
        import ctypes
        from ctypes import wintypes
        r = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)   # SPI_GETWORKAREA
        X, Y, W, H = r.left, r.top, r.right - r.left, r.bottom - r.top
    except (AttributeError, OSError):
        X, Y, W, H = 0, 0, 1920, 1040
    # Cột trái cao ~650 px; 6 khung cao bằng cột trái → cửa sổ ~820 × 700 (trang tự chỉnh khít khi mở).
    w, h = min(W, 820), min(H, 700)
    return X + (W - w) // 2, Y + (H - h) // 2, w, h


def chay_may_chu(cong: int = 0) -> tuple[ThreadingHTTPServer, Xuong]:
    x = Xuong()
    _XuLy.xuong = x
    sv = ThreadingHTTPServer(("127.0.0.1", cong), _XuLy)
    sv.daemon_threads = True
    threading.Thread(target=sv.serve_forever, daemon=True).start()
    return sv, x


def tat_dich_trong_ho_so(ho_so: Path) -> None:
    """Giao diện là tiếng Việt: tắt bảng "Translate page…" của Edge trong hồ sơ riêng của cửa sổ Xưởng (1.2.7)."""
    p = ho_so / "Default" / "Preferences"
    try:
        d = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except (OSError, ValueError):
        d = {}
    if (d.get("translate") or {}).get("enabled") is False:
        return
    d.setdefault("translate", {})["enabled"] = False
    d.setdefault("intl", {})["accept_languages"] = "vi,en"
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def main(mo_cua_so: bool = True, cong: int = 0):
    sv, x = chay_may_chu(int(os.environ.get("XUONG_CONG_WEB") or cong))
    url = f"http://127.0.0.1:{sv.server_address[1]}/"
    x.log(f"Giao diện: {url}")
    print("GIAO_DIEN", url, flush=True)
    cua_so = None
    if mo_cua_so:
        tdu = tim_trinh_duyet()
        if tdu:
            ho_so = thu_muc_du_lieu() / "cua_so"
            tat_dich_trong_ho_so(ho_so)
            x0, y0, w, h = kich_thuoc_cua_so()
            cua_so = subprocess.Popen([tdu, f"--app={url}", f"--user-data-dir={ho_so}", f"--window-size={w},{h}",
                                       f"--window-position={x0},{y0}",
                                       "--no-first-run", "--no-default-browser-check", "--disable-features=Translate,TranslateUI,msEdgeTranslate", "--lang=vi"])
        else:
            import webbrowser
            webbrowser.open(url)
    # Khi nào tắt Xưởng (1.2.7): Edge giảm hẹn giờ của cửa sổ thu nhỏ/bị che xuống ~1 lần/phút, nên "20 s không hỏi
    # trạng thái" từng làm Xưởng tự tắt khi cửa sổ vẫn mở → khung video không phát được. Giờ:
    #  - cửa sổ Edge riêng (hồ sơ riêng) còn sống → Xưởng sống; tiến trình đó thoát → cửa sổ đã đóng;
    #  - Edge chuyển giao cho tiến trình khác (thoát ngay trong 15 s đầu) → dựa vào tin "đóng" từ trang (pagehide)
    #    và một hạn dự phòng dài: 10 phút không có yêu cầu nào.
    bat_dau = time.time()
    thoat_thay = None
    _XuLy.lan_ping[0] = bat_dau + 60
    while True:
        time.sleep(3)
        if not mo_cua_so or x.dang_chay:
            continue
        bay_gio = time.time()
        if cua_so is not None:
            if cua_so.poll() is None:
                continue                               # cửa sổ còn mở
            if thoat_thay is None:
                thoat_thay = bay_gio
            if thoat_thay - bat_dau > 15 and bay_gio - thoat_thay > 3:
                break                                  # cửa sổ đã mở rồi mới thoát → người dùng đóng
        if _XuLy.da_dong[0] and bay_gio - _XuLy.da_dong[0] > 8 and _XuLy.lan_ping[0] < _XuLy.da_dong[0] + 1:
            break                                      # trang báo đóng và không mở lại
        if bay_gio - _XuLy.lan_ping[0] > 600:
            break
    sv.shutdown()
