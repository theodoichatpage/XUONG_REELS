"""Tổng hợp và phối lời bình theo ngôn ngữ trên timeline xuất."""
from __future__ import annotations

import json
import shutil
import os
import re
import subprocess
import time
from pathlib import Path

import numpy as np

from .nen import (KHONG_CUA_SO, SR, LoiNguoiDung, NguCanh, Video, chay,
                  doc_tieng, ghi_wav, thu_muc_du_lieu, thu_muc_ung_dung, tim_ffmpeg)

DUOI_SACH = .7
DEM = .08
PYTHON_FILE = "vieneu-python.local.txt"
GIONG = {"vi": "Hải Đăng", "en": "en-US-JennyNeural", "ko": "ko-KR-SunHiNeural",
         "th": "th-TH-NiwatNeural", "ja": "ja-JP-NanamiNeural"}
DOC_DA_NGU = """
import asyncio
import json
import sys
from pathlib import Path
import edge_tts

job = Path(sys.argv[1])
items = json.loads(job.read_text(encoding="utf8"))

async def main():
    for i, text in enumerate(items):
        await edge_tts.Communicate(text, sys.argv[2], connect_timeout=15, receive_timeout=30).save(
            str(job.parent / f"voice_{i}.mp3"))

asyncio.run(main())
"""
DOC_VI = """
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
from vieneu import Vieneu

job = Path(sys.argv[1])
texts = json.loads(job.read_text(encoding="utf-8"))
tts = Vieneu(backend="onnx")
for i, text in enumerate(texts):
    audio = tts.infer(text, voice="Hải Đăng")
    tts.save(audio, str(job.parent / f"vieneu_{i}.wav"))
"""


# Cách viết theo âm cho VieNeu (chữ trên hình giữ nguyên). Đã nghe lại bằng Whisper:
# "Pivolto" đọc thẳng thành "bì phụ tổ"; "Pi vôn tô" nghe ra "Pivonto".
PHAT_AM = {"pivolto": "Pi vôn tô"}


def doc_tts(chu: str) -> str:
    import re
    for goc, doc in PHAT_AM.items():
        chu = re.sub(rf"\b{goc}\b", doc, chu, flags=re.IGNORECASE)
    return chu


def tim_python() -> Path:
    dat = os.environ.get("XUONG_VIENEU_PYTHON")
    if dat and Path(dat).is_file():
        return Path(dat)
    for goc in (thu_muc_du_lieu(), thu_muc_ung_dung()):
        tep = goc / PYTHON_FILE
        if tep.is_file():
            duong = Path(tep.read_text(encoding="utf-8-sig").strip()).expanduser()
            if duong.is_absolute() and duong.is_file():
                return duong
    duong = thu_muc_ung_dung() / ".venv-vieneu" / "Scripts" / "python.exe"
    if duong.is_file():
        return duong
    raise LoiNguoiDung("Chưa tìm thấy Python có VieNeu. Kiểm tra cấu hình VieNeu của Xưởng.")


def am_tiet(chu: str) -> int:
    return max(1, len(re.findall(r"\w+", doc_tts(chu))))


def _tru(khoang: list, cat: list) -> list:
    """Bỏ các đoạn `cat` khỏi danh sách khoảng."""
    ra = []
    for a, b in khoang:
        doan = [(a, b)]
        for x, y in cat:
            doan = [p for u, v in doan for p in ((u, min(v, x)), (max(u, y), v)) if p[1] - p[0] > .05]
        ra += doan
    return ra


def moc_doc(kq: dict, toc: float, dai: float, diem_lap: float | None = None, t_bam: float | None = None):
    """Xếp lời bình VI trên timeline xuất: luôn một câu MỞ đầu clip và một câu KẾT trước tiếng ting / đuôi lặp.

    Ưu tiên khoảng Codex chọn khi nó nằm trong chỗ trống; không vừa thì dời vào chỗ trống gần nhất; vẫn không có chỗ
    thì câu bắt buộc thắng đoạn giữ tiếng gốc (đoạn đó bị cắt bớt, ghi vào báo cáo). Đuôi lặp + 10 khung sạch luôn
    được giữ. Trước 1.2.0 câu chạm đoạn giữ tiếng bị bỏ, nên bản VI hay mất câu kết."""
    ket = max(0.0, min(dai - DUOI_SACH, diem_lap if diem_lap is not None else dai))
    if t_bam is not None:
        ket = max(0.0, min(ket, t_bam - .12))
    duoi = (ket, dai)
    giu = sorted((max(0, m["tu"] / toc), min(dai, m["den"] / toc)) for m in kq.get("giu_tieng_goc", []))
    giu = [(a, b) for a, b in giu if b - a > .05]
    cau = sorted(kq.get("loi_binh_vi", []), key=lambda m: m["tu"])
    doan = []
    if cau:
        trong = _tru([(DEM, ket)], giu)

        def can(m):
            return min(3.6, max(1.2, (m["den"] - m["tu"]) / toc, am_tiet(m["vi"]) / 4.5 + .3))

        mo, cuoi = cau[0], (cau[-1] if len(cau) > 1 else None)
        d_mo = can(mo)
        han_mo = max(3.0, .25 * dai)
        a0, b0 = max(DEM, mo["tu"] / toc), min(ket, mo["den"] / toc)
        o = next(((x, y) for x, y in trong if x <= a0 and b0 <= y and b0 - a0 >= 1.0 and a0 <= han_mo), None)
        if o:
            khoang_mo = (a0, b0)
        else:
            o = next(((x, y) for x, y in trong if y - x >= min(d_mo, 1.6) and x <= han_mo), None)
            khoang_mo = (o[0], min(o[1], o[0] + d_mo)) if o else (DEM, min(ket, DEM + d_mo))
        doan.append({"tu": khoang_mo[0], "den": khoang_mo[1], "vi": mo["vi"], "vai": "mo"})
        if cuoi is not None:
            d_c = can(cuoi)
            a1, b1 = cuoi["tu"] / toc, min(ket, cuoi["den"] / toc)
            trong2 = [(max(x, khoang_mo[1] + .4), y) for x, y in trong if y > khoang_mo[1] + .4]
            o = next(((x, y) for x, y in reversed(trong2) if x <= a1 and b1 <= y and b1 - a1 >= 1.0
                      and b1 >= ket - max(4.0, .3 * dai)), None)
            if o:
                khoang_ket = (a1, b1)
            else:
                o = next(((x, y) for x, y in reversed(trong2) if y - x >= min(d_c, 1.6)
                          and y >= ket - max(4.0, .3 * dai)), None)
                khoang_ket = (max(o[0], o[1] - d_c), o[1]) if o else (max(khoang_mo[1] + .4, ket - d_c), ket)
            if khoang_ket[1] - khoang_ket[0] >= .8:
                doan.append({"tu": khoang_ket[0], "den": khoang_ket[1], "vi": cuoi["vi"], "vai": "ket"})
    bao_ve = [duoi] + _tru(giu, [(m["tu"] - DEM, m["den"] + DEM) for m in doan])
    return doan, bao_ve


def _doc_vi(doan: list[dict], thu: Path, ctx: NguCanh) -> list[Path]:
    job = thu / "vieneu.json"
    job.write_text(json.dumps([doc_tts(m["vi"]) for m in doan], ensure_ascii=False), encoding="utf-8")
    log = thu / "vieneu.log"
    ctx.log(f"VieNeu đang đọc {len(doan)} đoạn lời bình VI.")
    with log.open("wb") as f:
        p = subprocess.Popen([str(tim_python()), "-I", "-X", "utf8", "-c", DOC_VI, str(job)],
                             stdout=f, stderr=subprocess.STDOUT, creationflags=KHONG_CUA_SO)
        try:
            han = time.monotonic() + 600
            while p.poll() is None:
                ctx.kiem_huy()
                if time.monotonic() > han:
                    raise LoiNguoiDung("VieNeu đọc quá thời gian cho phép.")
                ctx.huy.wait(.15)
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
    ra = [thu / f"vieneu_{i}.wav" for i in range(len(doan))]
    if p.returncode or not all(x.is_file() for x in ra):
        raise LoiNguoiDung("VieNeu chưa tạo được lời bình VI:\n" + log.read_text(encoding="utf-8", errors="replace")[-900:])
    return ra


def _doc_da_ngu(doan: list[dict], thu: Path, ctx: NguCanh, ngon: str) -> list[Path]:
    job = thu / "voice.json"
    job.write_text(json.dumps([m["vi"] for m in doan], ensure_ascii=False), encoding="utf8")
    py = os.environ.get("XUONG_TTS_PYTHON")
    if not py:
        try:
            py = str(tim_python())
        except LoiNguoiDung:
            py = shutil.which("python")
    if not py:
        raise LoiNguoiDung("Cần Python có gói edge-tts để đọc lời bình ngoài tiếng Việt.")
    log = thu / "voice.log"
    ctx.log(f"Đọc {len(doan)} câu {ngon.upper()} bằng {GIONG[ngon]}.")
    ra = [thu / f"voice_{i}.mp3" for i in range(len(doan))]
    for tep in ra:
        tep.unlink(missing_ok=True)
    with log.open("wb") as f:
        process = subprocess.Popen([py, "-X", "utf8", "-c", DOC_DA_NGU, str(job), GIONG[ngon]],
                                   stdout=f, stderr=subprocess.STDOUT, creationflags=KHONG_CUA_SO)
        try:
            deadline = time.monotonic() + 100
            while process.poll() is None:
                ctx.kiem_huy()
                if time.monotonic() > deadline:
                    raise LoiNguoiDung(f"Tạo lời bình {ngon.upper()} quá thời gian.")
                ctx.huy.wait(.15)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
    if process.returncode or not all(x.is_file() and x.stat().st_size for x in ra):
        raise LoiNguoiDung(f"Chưa tạo được lời bình {ngon.upper()}: " +
                           log.read_text(encoding="utf8", errors="replace")[-700:])
    return ra


def _doc_mono(tep: Path, he_so: float = 1.0) -> np.ndarray:
    code, raw, err = chay([tim_ffmpeg(), "-v", "error", "-i", str(tep), "-af", f"atempo={he_so:.6f}",
                           "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], timeout=60)
    if code:
        raise LoiNguoiDung("Không đọc được âm thanh lời bình:\n" + err[-300:])
    return np.frombuffer(raw, np.float32).copy()


def _co_dai(x: np.ndarray, n: int) -> np.ndarray:
    return np.pad(x[:n], ((0, max(0, n-len(x))), (0, 0)))


def _tieng_goc(v: Video, toc: float, dai: float, thu: Path) -> np.ndarray:
    if not v.co_tieng:
        return np.zeros((round(dai*SR), 2), np.float32)
    if abs(toc - 1) < .001:
        return doc_tieng(v.path, dai)
    tep = thu / "vieneu_goc.wav"
    code, _, err = chay([tim_ffmpeg(), "-v", "error", "-y", "-i", str(v.path), "-vn",
                         "-af", f"atempo={toc}", "-ac", "2", "-ar", str(SR), str(tep)], timeout=600)
    if code:
        raise LoiNguoiDung("Không lấy được tiếng gốc theo tốc độ xuất:\n" + err[-300:])
    return doc_tieng(tep, dai)


def phoi(v: Video, nen: Path, kq: dict, toc: float, dai: float, thu: Path,
         ctx: NguCanh, diem_lap: float | None = None, t_bam: float | None = None, ngon: str = "vi") -> tuple[Path, dict]:
    """Phối lời bình, giữ tiếng từ nguồn tại các khoảng bảo vệ."""
    if ngon != "vi":
        kq = {**kq, "loi_binh_vi": [{**m, "vi": m[ngon]} for m in kq.get("loi_binh_vi", []) if m.get(ngon)]}
    doan, bao_ve = moc_doc(kq, toc, dai, diem_lap, t_bam)
    report = {"giong": GIONG[ngon], "doan": [], "giu_tieng_goc": bao_ve}
    if not kq.get("giu_tieng_goc") and not kq.get("loi_binh_vi"):
        return nen, report
    if kq.get("loi_binh_vi") and not doan:
        ctx.log("Lời bình VI nằm trong đoạn cần giữ tiếng hoặc sát điểm lặp; đã bỏ.")
    n = round(dai * SR)
    mix = _co_dai(doc_tieng(nen, dai), n)
    goc = _co_dai(_tieng_goc(v, toc, dai, thu), n)
    bao = np.zeros(n, dtype=np.float32)
    fade = round(DEM * SR)
    for a, b in bao_ve:
        i, j = round(a * SR), min(n, round(b * SR))
        left, right = max(0, i-fade), min(n, j+fade)
        bao[left:i] = np.maximum(bao[left:i], np.linspace(0, 1, i-left, endpoint=False))
        bao[i:j] = 1
        bao[j:right] = np.maximum(bao[j:right], np.linspace(1, 0, right-j, endpoint=False))
    mix *= 1-bao[:, None]
    mix += goc * bao[:, None]

    if doan:
        tep_doc = _doc_vi(doan, thu, ctx) if ngon == "vi" else _doc_da_ngu(doan, thu, ctx, ngon)
    else:
        tep_doc = []
    for k_doan, (m, tep) in enumerate(zip(doan, tep_doc)):
        ctx.kiem_huy()
        x = _doc_mono(tep)
        if not len(x) or not np.isfinite(x).all() or np.max(np.abs(x)) < .001:
            ctx.log("VieNeu tạo đoạn im lặng; đã bỏ đoạn lời bình VI.")
            continue
        idx = np.flatnonzero(np.abs(x) > .015*np.max(np.abs(x)))
        x = x[max(0, idx[0]-round(.06*SR)):idx[-1]+round(.1*SR)+1]
        a, end = round((m["tu"]+DEM)*SR), round((m["den"]-DEM)*SR)
        room = end-a
        if len(x) > room * 1.2:
            # Câu bắt buộc dài hơn chỗ: nới khoảng (câu kết lùi về trước, câu mở kéo dài) thay vì bỏ câu.
            them = round(len(x) / 1.2) - room
            if m.get("vai") == "ket":
                truoc = doan[k_doan - 1]["den"] + .3 if k_doan else DEM
                a = max(round(truoc * SR), a - them)
            else:
                sau = doan[k_doan + 1]["tu"] - .3 if k_doan + 1 < len(doan) else m["den"] + 1.5
                end = min(round(sau * SR), end + them)
            room = end - a
            m = {**m, "tu": a / SR - DEM, "den": end / SR + DEM}
        if len(x) > room:
            ratio = len(x)/room * 1.015
            if ratio > 1.4:
                ctx.log(f"Lời bình VI ở {m['tu']:.2f}s dài hơn chỗ trống; đã bỏ đoạn.")
                continue
            temp = tep.with_suffix(".trim.wav")
            ghi_wav(np.repeat(x[:, None], 2, axis=1), temp)
            x = _doc_mono(temp, ratio)
            if len(x) > room:
                ctx.log(f"Lời bình VI ở {m['tu']:.2f}s chưa vừa chỗ trống; đã bỏ đoạn.")
                continue
        x *= min(.113 / float(np.sqrt(np.mean(x*x))), .48 / float(np.max(np.abs(x))))
        f = min(round(.012*SR), len(x)//4)
        if f:
            x[:f] *= np.linspace(0,1,f)
            x[-f:] *= np.linspace(1,0,f)
        b = a+len(x)
        # Round the ramps against the planned interval so they never touch protected audio.
        l, r = max(round(m["tu"]*SR), a-fade), min(round(m["den"]*SR), b+fade)
        mix[l:a] *= np.linspace(1,.5,a-l,endpoint=False)[:, None]
        mix[a:b] = .5*mix[a:b] + x[:, None]
        mix[b:r] *= np.linspace(.5,1,r-b,endpoint=False)[:, None]
        report["doan"].append({"tu": round(a/SR,3), "den": round(b/SR,3), ngon: m["vi"], "vai": m.get("vai")})

    tep_ra = thu / f"loi_binh_phoi_{ngon}.wav"
    ghi_wav(np.clip(mix,-1,1), tep_ra)
    return tep_ra, report


def them_ting(nguon: Path, ra: Path, thong_ke: dict) -> Path:
    khung = thong_ke.get("khung_bam_follow")
    if khung is None:
        return nguon
    fps = thong_ke["fps"]
    dai = thong_ke["khung"] / fps
    mix = _co_dai(doc_tieng(nguon, dai), round(dai * SR))
    a = round(khung / fps * SR)
    ket_sach = round((thong_ke["khung"] - 10) / fps * SR)
    n = min(round(.16 * SR), ket_sach - a)
    if n < 2:
        return nguon
    t = np.arange(n) / SR
    bao = np.minimum(t / .004, 1) * np.exp(-t * 27) * (1 - t / (n / SR))
    ting = .13 * bao * (np.sin(2*np.pi*1318.51*t) + .32*np.sin(2*np.pi*1975.53*t))
    mix[a:a+n] = np.clip(mix[a:a+n] + ting[:, None], -1, 1)
    ghi_wav(mix, ra)
    return ra

