"""Dựng lời bình VI bằng VieNeu cục bộ và phối trên timeline đã xuất."""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

import numpy as np

from .nen import (KHONG_CUA_SO, SR, LoiNguoiDung, NguCanh, Video, chay,
                  doc_tieng, ghi_wav, thu_muc_du_lieu, thu_muc_ung_dung, tim_ffmpeg)

DUOI_SACH = .7
DEM = .08
PYTHON_FILE = "vieneu-python.local.txt"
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


def moc_doc(kq: dict, toc: float, dai: float, diem_lap: float | None = None):
    """Đổi mốc nguồn sang timeline xuất rồi kiểm lại đoạn bảo vệ."""
    ket = max(0.0, min(dai - DUOI_SACH, diem_lap if diem_lap is not None else dai))
    bao_ve = [(ket, dai)]
    for m in kq.get("giu_tieng_goc", []):
        a, b = max(0, m["tu"] / toc), min(dai, m["den"] / toc)
        if a < b:
            bao_ve.append((a, b))
    doan = []
    for m in kq.get("loi_binh_vi", []):
        a, b = max(0, m["tu"] / toc), min(ket, m["den"] / toc)
        if b - a < 2 * DEM + .5 or any(a < y and b > x for x, y in bao_ve):
            continue
        if doan and a < doan[-1]["den"]:
            continue
        doan.append({"tu": a, "den": b, "vi": m["vi"]})
    return doan, bao_ve


def _doc(doan: list[dict], thu: Path, ctx: NguCanh) -> list[Path]:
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


def _doc_mono(tep: Path, he_so: float = 1.0) -> np.ndarray:
    code, raw, err = chay([tim_ffmpeg(), "-v", "error", "-i", str(tep), "-af", f"atempo={he_so:.6f}",
                           "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], timeout=60)
    if code:
        raise LoiNguoiDung("Không đọc được âm thanh VieNeu:\n" + err[-300:])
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
         ctx: NguCanh, diem_lap: float | None = None) -> tuple[Path, dict]:
    """Phối riêng bản VI. Các khoảng bảo vệ dùng tiếng từ nguồn."""
    doan, bao_ve = moc_doc(kq, toc, dai, diem_lap)
    report = {"giong": "Hải Đăng", "doan": [], "giu_tieng_goc": bao_ve}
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

    for m, tep in zip(doan, _doc(doan, thu, ctx) if doan else []):
        ctx.kiem_huy()
        x = _doc_mono(tep)
        if not len(x) or not np.isfinite(x).all() or np.max(np.abs(x)) < .001:
            ctx.log("VieNeu tạo đoạn im lặng; đã bỏ đoạn lời bình VI.")
            continue
        idx = np.flatnonzero(np.abs(x) > .015*np.max(np.abs(x)))
        x = x[max(0, idx[0]-round(.06*SR)):idx[-1]+round(.1*SR)+1]
        a, end = round((m["tu"]+DEM)*SR), round((m["den"]-DEM)*SR)
        room = end-a
        if len(x) > room:
            ratio = len(x)/room * 1.015
            if ratio > 1.22:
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
        report["doan"].append({"tu": round(a/SR,3), "den": round(b/SR,3), "vi": m["vi"]})

    tep_ra = thu / "vieneu_phoi_vi.wav"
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
