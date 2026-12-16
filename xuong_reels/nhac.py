"""Nhạc mới cho từng nước, dựa trên nhạc gốc: giữ NHỊP (BPM), GIỌNG (chủ âm, trưởng/thứ) và ĐỘ DÂNG-HẠ theo từng
ô nhịp của nhạc gốc; chơi bằng bộ nhạc cụ hợp văn hóa từng nước; lọc dải chói (> 5 kHz) và đo lại độ chói.
Nhạc dựng ở tốc độ thường (video tua 1,25× nhưng nhạc KHÔNG tua) và dài đúng video mới."""
from __future__ import annotations

import numpy as np
from scipy import signal

from .nen import SR

TEN_PHONG_CACH = {"en": "piano + guitar gảy", "ja": "koto + sáo trúc", "ko": "gayageum + trống janggu",
                  "th": "ranat (đàn gỗ) + trống thon", "vi": "đàn tranh + mõ"}
# thang âm (nửa cung so với chủ âm) cho giai điệu
THANG = {"en": None, "ja": (0, 1, 5, 7, 8), "ko": (0, 2, 5, 7, 9), "th": (0, 2, 4, 7, 9), "vi": (0, 2, 5, 7, 9)}
DUR_TRUONG, DUR_THU = (0, 2, 4, 7, 9), (0, 3, 5, 7, 10)
KRUMHANSL_TRUONG = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KRUMHANSL_THU = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


# ============================================================ đo nhạc gốc
def do_nhac(goc: np.ndarray) -> dict:
    """{bpm, chu_am (0=C), thu (bool), rms, nang_luong [mỗi ô nhịp 0,35..1], co_nhac}."""
    mono = goc.mean(1) if goc.ndim == 2 else goc
    rms = float(np.sqrt(np.mean(mono ** 2))) if len(mono) else 0.0
    kq = {"bpm": 96.0, "chu_am": 0, "thu": False, "rms": rms, "nang_luong": [], "co_nhac": rms > 0.004}
    if not kq["co_nhac"] or len(mono) < SR * 2:
        return kq
    x = signal.resample_poly(mono, 1, 4)              # 11 025 Hz
    sr = SR / 4
    f, t, Z = signal.stft(x, sr, nperseg=1024, noverlap=768)
    mag = np.abs(Z)
    flux = np.maximum(0, np.diff(mag, axis=1)).sum(0)
    flux = (flux - flux.mean()) / (flux.std() + 1e-9)
    hop = 256 / sr
    ac = np.correlate(flux, flux, "full")[len(flux) - 1:]
    tot, bpm = -1e9, 96.0
    for b in np.arange(70, 161, 0.5):
        lag = 60 / b / hop
        i = int(round(lag))
        if i + 1 >= len(ac):
            continue
        g = ac[i] + 0.5 * ac[min(len(ac) - 1, 2 * i)] - 0.002 * abs(b - 110) * ac[0]
        if g > tot:
            tot, bpm = g, float(b)
    kq["bpm"] = bpm
    # giọng: chroma từ phổ 60–2000 Hz → so mẫu Krumhansl 24 giọng
    sac = np.zeros(12)
    nang = mag.mean(1)
    for fi, a in zip(f, nang):
        if 60 <= fi <= 2000:
            sac[int(round(12 * np.log2(fi / 261.63))) % 12] += a
    tot = None
    for i in range(12):
        for thu, mau in ((False, KRUMHANSL_TRUONG), (True, KRUMHANSL_THU)):
            r = np.corrcoef(sac, np.roll(mau, i))[0, 1]
            if tot is None or r > tot[0]:
                tot = (r, i, thu)
    kq["chu_am"], kq["thu"] = tot[1], tot[2]
    # năng lượng từng ô nhịp (4 phách)
    o = int(4 * 60 / bpm * SR)
    nl = [float(np.sqrt(np.mean(mono[i:i + o] ** 2))) for i in range(0, len(mono), o) if len(mono[i:i + o]) > o // 4]
    m = max(nl) if nl else 1.0
    kq["nang_luong"] = [round(0.35 + 0.65 * (e / m if m else 1), 3) for e in nl]
    return kq


def mo_ta(m: dict) -> str:
    ten = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"][m["chu_am"]]
    return f"{m['bpm']:.0f} BPM, giọng {ten} {'thứ' if m['thu'] else 'trưởng'}" + ("" if m["co_nhac"] else
                                                                                 " (video gần như không có nhạc)")


# ============================================================ nhạc cụ (tổng hợp, không cần mẫu âm thanh)
def _t(d):
    return np.arange(int(d * SR)) / SR


def _hz(nua_cung: float) -> float:
    return 440.0 * 2 ** ((nua_cung - 69) / 12)


def gay(fq, d, sang=0.5, tat=3.0, lech=0.0):
    """Dây gảy (koto / gayageum / đàn tranh / guitar): bồi âm tắt nhanh dần theo bậc; lech = trượt cao độ lúc đầu."""
    t = _t(d)
    cao = fq * (1 + lech * np.exp(-t * 18))
    pha = 2 * np.pi * np.cumsum(cao) / SR
    x = np.zeros_like(t)
    for h in range(1, 7):
        x += (sang ** (h - 1)) / h * np.sin(h * pha * (1 + 0.0004 * h * h)) * np.exp(-t * tat * (1 + 0.55 * h))
    return x * np.minimum(1, t / 0.004)


def rung(fq, d, tat=2.2):
    """Đàn gỗ / phím gõ (ranat, marimba): bồi âm không điều hòa ×1, ×2.76, ×5.4."""
    t = _t(d)
    x = sum(a * np.sin(2 * np.pi * fq * r * t) * np.exp(-t * tat * r ** 0.7) for r, a in ((1, 1), (2.76, .3), (5.4, .08)))
    return x * np.minimum(1, t / 0.002)


def phim(fq, d, tat=1.4):
    """Piano điện mềm."""
    t = _t(d)
    x = np.sin(2 * np.pi * fq * t) + 0.3 * np.sin(4 * np.pi * fq * t) * np.exp(-t * 3) + \
        0.08 * np.sin(6 * np.pi * fq * t) * np.exp(-t * 6)
    return x * np.exp(-t * tat) * np.minimum(1, t / 0.006)


def thoi(fq, d, rung_do=0.004):
    """Sáo / đàn bầu: vào chậm, rung nhẹ."""
    t = _t(d)
    pha = 2 * np.pi * np.cumsum(fq * (1 + rung_do * np.sin(2 * np.pi * 5.2 * t))) / SR
    x = np.sin(pha) + 0.12 * np.sin(2 * pha)
    return x * np.minimum(1, t / 0.12) * np.minimum(1, (d - t) / 0.15).clip(0, 1)


def trong(f0=62, d=0.45, tat=9, nhieu=0.0):
    t = _t(d)
    pha = 2 * np.pi * np.cumsum(f0 * (1 + 0.8 * np.exp(-t * 30))) / SR
    x = np.sin(pha) * np.exp(-t * tat)
    if nhieu:
        x += nhieu * np.random.default_rng(1).standard_normal(len(t)) * np.exp(-t * 35)
    return x


def go(fq=900, d=0.12, hoa_am: int = 0):
    t = _t(d)
    x = np.sin(2 * np.pi * fq * t) * np.exp(-t * 45)
    if hoa_am:
        # Thêm một họa âm tắt nhanh để tiếng gõ nổi rõ lúc bắt đầu.
        x += 0.15 * np.sin(2 * np.pi * fq * hoa_am * t) * np.exp(-t * 105)
    return x


# ============================================================ dựng
def _hop_am(thu: bool):
    """4 hợp âm một vòng: (nền nửa cung so với chủ âm, các nốt)."""
    if thu:
        return [(0, (0, 3, 7)), (8, (0, 4, 7)), (3, (0, 4, 7)), (10, (0, 4, 7))]
    return [(0, (0, 4, 7)), (7, (0, 4, 7)), (9, (0, 3, 7)), (5, (0, 4, 7))]


def _dat(buf, x, i, muc):
    j = min(len(buf), i + len(x))
    if j > i >= 0:
        buf[i:j] += x[:j - i] * muc


def tao_sinh(ngon: str, m: dict, dai: float, toc_do: float = 1.0, hat: int = 7) -> np.ndarray:
    """Nhạc mới (stereo float32) dài `dai` giây. Năng lượng ô nhịp lấy theo nhạc gốc tại thời điểm video tương ứng
    (t × toc_do)."""
    rng = np.random.default_rng(hat + sum(map(ord, ngon)))
    n = int(dai * SR)
    L = np.zeros(n)
    R = np.zeros(n)
    bpm = m["bpm"]
    phach = 60 / bpm
    o = 4 * phach
    goc_am = 57 + m["chu_am"] if m["chu_am"] <= 6 else 45 + m["chu_am"]     # chủ âm quanh A3
    thang = THANG[ngon] or (DUR_THU if m["thu"] else DUR_TRUONG)
    hop = _hop_am(m["thu"])
    nl = m["nang_luong"] or [0.8]
    so_o = int(np.ceil(dai / o)) + 1
    # mô-típ 2 ô nhịp (8 nốt móc đơn mỗi ô) lặp có biến tấu
    motip = rng.integers(0, len(thang), 16)
    for b in range(so_o):
        t0 = b * o
        e = nl[min(len(nl) - 1, int(t0 * toc_do / o))]
        nen, not_ = hop[b % 4]
        goc_hop = goc_am + nen
        i0 = int(t0 * SR)
        # ---- hợp âm / nền
        if ngon == "en":
            for p in (0, 2):
                for k in not_:
                    _dat(L, phim(_hz(goc_hop + k), 2 * phach), i0 + int(p * phach * SR), 0.10 * e)
            for p in (0, 2):
                _dat(L, phim(_hz(goc_hop - 12), 1.6 * phach, 2.5), i0 + int(p * phach * SR), 0.16 * e)
        elif ngon == "ja":
            _dat(L, thoi(_hz(goc_hop + 12), o * 0.95), i0, 0.05 * e)
            _dat(L, gay(_hz(goc_hop - 12), 2 * phach, 0.35, 2.0), i0, 0.12 * e)
        elif ngon == "ko":
            _dat(L, gay(_hz(goc_hop - 12), 2 * phach, 0.4, 1.8, lech=0.03), i0, 0.13 * e)
            _dat(L, gay(_hz(goc_hop - 5), 2 * phach, 0.4, 2.0), i0 + int(2 * phach * SR), 0.08 * e)
        elif ngon == "th":
            for p in (0, 2):
                _dat(L, rung(_hz(goc_hop - 12), 1.5 * phach, 3.0), i0 + int(p * phach * SR), 0.14 * e)
        else:   # vi
            _dat(L, thoi(_hz(goc_hop), o * 0.9, 0.007), i0, 0.045 * e)
            _dat(L, gay(_hz(goc_hop - 12), 2 * phach, 0.35, 1.6, lech=-0.02), i0, 0.12 * e)
        # ---- giai điệu (mật độ theo năng lượng)
        for s in range(8):
            if rng.random() > 0.35 + 0.6 * e:
                continue
            idx = motip[(b % 2) * 8 + s]
            if b % 4 == 3 and s >= 4:
                idx = (idx + 2) % len(thang)              # biến tấu cuối vòng
            if s in (0, 4):                                # phách mạnh: nốt thuộc hợp âm
                cao = goc_hop + not_[s // 4 % len(not_)] + 12
            else:
                cao = goc_am + 12 + thang[idx]
            d = phach * (0.9 if ngon != "th" else 0.55)
            vi_tri = i0 + int((s * phach / 2 + (0.06 * phach if ngon == "ko" and s % 2 else 0)) * SR)
            if ngon == "en":
                x = gay(_hz(cao), d, 0.3, 3.5) * 0.9
            elif ngon == "ja":
                x = gay(_hz(cao), d * 1.4, 0.55, 2.2)
            elif ngon == "ko":
                x = gay(_hz(cao), d * 1.4, 0.5, 2.0, lech=0.025)
            elif ngon == "th":
                x = rung(_hz(cao), d * 1.2, 3.5)
            else:
                x = gay(_hz(cao), d * 1.5, 0.5, 1.8, lech=-0.03)
            _dat(R, x, vi_tri, 0.14 * e)
            _dat(L, x, vi_tri + int(0.012 * SR), 0.06 * e)
        # ---- bộ gõ (mềm, không cymbal chói)
        for p in range(4):
            i = i0 + int(p * phach * SR)
            if ngon == "en":
                if p in (0, 2):
                    _dat(L, trong(58, 0.4), i, 0.22 * e)
                else:
                    _dat(L, trong(180, 0.18, 25, nhieu=0.25), i, 0.07 * e)
            elif ngon == "ja":
                if p == 0:
                    _dat(L, trong(70, 0.6, 6), i, 0.25 * e)
                elif p == 2:
                    _dat(L, go(700), i, 0.05 * e)
            elif ngon == "ko":
                _dat(L, trong(95 if p in (0, 2) else 160, 0.3, 12), i, (0.2 if p == 0 else 0.09) * e)
            elif ngon == "th":
                _dat(L, trong(85, 0.35, 10), i, (0.18 if p in (0, 2) else 0.08) * e)
                _dat(L, go(1100, 0.08), i + int(phach / 2 * SR), 0.035 * e)
            else:
                if p == 0:
                    _dat(L, trong(66, 0.45, 8), i, 0.2 * e)
                if p in (1, 3):
                    _dat(L, go(880), i, 0.07 * e)
    L, R = L + 0.35 * R, R + 0.35 * L
    st = np.stack([L, R], 1)
    return hoan_thien(st, m)


def _vang(x: np.ndarray, muc=0.16) -> np.ndarray:
    """Vang nhẹ: vài tiếng dội trễ, tắt dần (không thêm dải cao)."""
    y = x.copy()
    for tre, a in ((0.031, 0.5), (0.047, 0.4), (0.071, 0.3), (0.113, 0.22), (0.173, 0.14)):
        k = int(tre * SR)
        y[k:] += a * muc * x[:-k]
    return y


def hoan_thien(st: np.ndarray, m: dict, cat_cao: float = 5000.0) -> np.ndarray:
    sos = signal.butter(4, cat_cao, "low", fs=SR, output="sos")
    y = signal.sosfiltfilt(sos, st, axis=0)
    y = _vang(y)
    y = np.tanh(y * 1.2) / 1.2
    rms_dich = min(0.16, max(0.045, (m.get("rms") or 0.08) * 0.9))
    r = float(np.sqrt(np.mean(y ** 2))) or 1.0
    y = y * (rms_dich / r)
    dinh = float(np.abs(y).max()) or 1.0
    if dinh > 0.89:
        y *= 0.89 / dinh
    n = len(y)
    vao, ra = min(n, int(0.2 * SR)), min(n, int(1.5 * SR))
    y[:vao] *= np.linspace(0, 1, vao)[:, None]
    y[n - ra:] *= np.linspace(1, 0, ra)[:, None]
    return y.astype(np.float32)


def do_choi(a: np.ndarray) -> float:
    """Phần trăm năng lượng ở dải 2–5 kHz và trên 5 kHz (dải tai nghe chói)."""
    mono = a.mean(1) if a.ndim == 2 else a
    if not len(mono) or not np.any(mono):
        return 0.0
    f, p = signal.welch(mono, SR, nperseg=4096)
    tong = p.sum() or 1.0
    return float(100 * p[f >= 2000].sum() / tong)


# ============================================================ chép nhạc gốc: nốt giai điệu, trống, hợp âm từng ô
def _dinh(env: np.ndarray, hop: float, cach: float, nguong_std: float = 0.6) -> list[tuple[float, float]]:
    """Đỉnh của đường năng lượng (ngưỡng động theo 1 giây quanh đó) → [(giây, độ mạnh 0..1)]."""
    if not len(env) or env.max() <= 0:
        return []
    w = max(3, int(1.0 / hop))
    nen = np.convolve(env, np.ones(w) / w, "same")
    lech = np.sqrt(np.convolve((env - nen) ** 2, np.ones(w) / w, "same"))
    ok = (env > nen + nguong_std * lech) & (env >= np.roll(env, 1)) & (env >= np.roll(env, -1))
    idx, cuoi = [], -1e9
    for i in np.nonzero(ok)[0]:
        if (i - cuoi) * hop >= cach:
            idx.append(i)
            cuoi = i
    m = float(env[idx].max()) if idx else 1.0
    return [(round(i * hop, 3), round(float(env[i]) / m, 3)) for i in idx]


def chep(goc: np.ndarray) -> dict:
    """Chép từ nhạc gốc: nốt giai điệu [(giây, cao độ MIDI, độ mạnh)], trống trầm / trống giòn [(giây, độ mạnh)],
    hợp âm theo nửa giây [(giây, nền 0..11, thứ?)], độ sáng (độ chói %)."""
    mono = goc.mean(1) if goc.ndim == 2 else goc
    kq = {"not": [], "trong_tram": [], "trong_gion": [], "hop_am": [], "do_choi": do_choi(goc)}
    if len(mono) < SR or float(np.sqrt(np.mean(mono ** 2))) < 0.004:
        return kq
    x = signal.resample_poly(mono, 1, 4)
    sr = SR / 4
    f, _, Z = signal.stft(x, sr, nperseg=2048, noverlap=2048 - 256)
    mag = np.abs(Z)
    hop = 256 / sr

    def flux(lo, hi):
        b = (f >= lo) & (f < hi)
        tang = np.maximum(0, np.diff(np.log1p(20 * mag[b]), axis=1)).sum(0)
        # Cửa sổ STFT nhìn trước khởi âm; đưa đỉnh flux về gần thời điểm
        # phát tiếng. Hai bước mẫu tương đương khoảng 46 ms ở đây.
        return np.pad(tang, (2, 0))

    kq["trong_tram"] = _dinh(flux(30, 150), hop, 0.12, 0.8)
    kq["trong_gion"] = _dinh(flux(3000, 5400), hop, 0.08, 0.8)
    # nốt giai điệu: khởi âm dải 200–2000 Hz, cao độ = tổng hòa âm (1/k) lớn nhất
    lg = np.log1p(20 * mag)
    ung = np.arange(55, 91)
    fq = 440 * 2 ** ((ung - 69) / 12)
    for t, s in _dinh(flux(200, 2000), hop, 0.08, 0.5):
        i = min(mag.shape[1] - 1, int(round(t / hop)) + 1)
        cot = lg[:, i]
        diem = []
        for f0 in fq:
            v = 0.0
            for k in range(1, 5):
                j = int(round(k * f0 / (f[1] - f[0])))
                if j < len(cot):
                    v += cot[max(0, j - 1):j + 2].max() / k
            diem.append(v)
        diem = np.array(diem)
        if diem.max() <= 0:
            continue
        kq["not"].append((t, int(ung[int(diem.argmax())]), s))
    # hợp âm mỗi nửa giây: chroma 80–1000 Hz so 24 hợp ba
    buoc = max(1, int(0.5 / hop))
    vi = (f >= 80) & (f <= 1000)
    lop = (np.round(12 * np.log2(f[vi] / 261.63)) % 12).astype(int)
    for i in range(0, mag.shape[1], buoc):
        sac = np.bincount(lop, mag[vi, i:i + buoc].mean(1), minlength=12)
        if sac.sum() <= 0:
            continue
        tot = max(((sac[r] + sac[(r + (3 if thu else 4)) % 12] + sac[(r + 7) % 12], r, thu)
                   for r in range(12) for thu in (False, True)))
        kq["hop_am"].append((round(i * hop, 2), tot[1], tot[2]))
    return kq


def _bat_thang(midi: int, chu_am: int, thang) -> int:
    """Đưa nốt về thang âm của nước đó (nốt gần nhất), giữ hướng đi giai điệu."""
    if thang is None:
        return midi
    bac = (midi - chu_am) % 12
    gan = min(thang, key=lambda b: min(abs(b - bac), 12 - abs(b - bac)))
    d = gan - bac
    if d > 6:
        d -= 12
    if d < -6:
        d += 12
    return midi + d


def _nhac_cu_giai_dieu(ngon: str, hz: float, d: float):
    if ngon == "en":
        return 0.6 * phim(hz, d, 2.2) + 0.5 * gay(hz, d, 0.45, 3.0)
    if ngon == "ja":
        return gay(hz, d * 1.3, 0.6, 2.4)
    if ngon == "ko":
        return gay(hz, d * 1.3, 0.55, 2.2, lech=0.02)
    if ngon == "th":
        return rung(hz, d * 1.1, 3.2)
    return gay(hz, d * 1.4, 0.55, 2.0, lech=-0.025)


def tao_chep(ngon: str, m: dict, c: dict, dai: float) -> np.ndarray:
    """Nhạc mới CHÉP nhịp, giai điệu, trống, hợp âm của nhạc gốc (đúng thời điểm, nhạc không tua) bằng nhạc cụ từng
    nước; độ sáng giữ gần gốc (chỉ hạ phần chói vượt quá gốc / quá 8 %)."""
    n = int(dai * SR)
    L, R = np.zeros(n), np.zeros(n)
    thang = THANG[ngon]
    chu = m["chu_am"]
    phach = 60 / m["bpm"]
    nots = [x for x in c["not"] if x[0] < dai]
    for k, (t, midi, s) in enumerate(nots):
        sau = nots[k + 1][0] if k + 1 < len(nots) else t + 0.5
        d = float(np.clip(sau - t, 0.12, 0.7)) + 0.15
        while midi < 62:
            midi += 12
        while midi > 86:
            midi -= 12
        x = _nhac_cu_giai_dieu(ngon, _hz(_bat_thang(midi, chu, thang)), d)
        i = int(t * SR)
        _dat(R, x, i, 0.17 * (0.45 + 0.55 * s))
        _dat(L, x, i + int(0.011 * SR), 0.09 * (0.45 + 0.55 * s))
    # hợp âm: mỗi lần đổi hợp âm (hoặc mỗi 2 phách) gảy / bấm nền
    cuoi = (-1, None)
    for t, r, thu in c["hop_am"]:
        if t >= dai:
            break
        if (r, thu) == cuoi[1] and t - cuoi[0] < 2 * phach:
            continue
        cuoi = (t, (r, thu))
        goc = 48 + r
        i = int(t * SR)
        not_ = (0, 3 if thu else 4, 7)
        if ngon == "en":
            for kk in not_:
                _dat(L, phim(_hz(goc + 12 + kk), 2 * phach, 1.8), i, 0.06)
            _dat(L, phim(_hz(goc), 1.5 * phach, 2.5), i, 0.12)
        elif ngon == "ja":
            _dat(L, gay(_hz(goc), 2 * phach, 0.35, 1.8), i, 0.11)
            _dat(R, thoi(_hz(goc + 24 + not_[1]), 2 * phach), i, 0.03)
        elif ngon == "ko":
            _dat(L, gay(_hz(goc), 2 * phach, 0.4, 1.6, lech=0.03), i, 0.12)
        elif ngon == "th":
            _dat(L, rung(_hz(goc + 12), 1.2 * phach, 3.0), i, 0.10)
            _dat(R, rung(_hz(goc + 19), 1.2 * phach, 3.0), i + int(phach / 2 * SR), 0.06)
        else:
            _dat(L, gay(_hz(goc), 2 * phach, 0.35, 1.5, lech=-0.02), i, 0.11)
            _dat(R, thoi(_hz(goc + 12 + not_[2]), 2 * phach, 0.008), i, 0.025)
    # trống: chép đúng vị trí, đổi tiếng theo nước
    for t, s in c["trong_tram"]:
        if t < dai:
            x = {"en": trong(58, 0.4), "ja": trong(72, 0.55, 6), "ko": trong(92, 0.35, 11),
                 "th": trong(85, 0.35, 10), "vi": trong(66, 0.45, 8)}[ngon]
            _dat(L, x, int(t * SR), 0.24 * s)
            _dat(R, x, int(t * SR), 0.24 * s)
    for t, s in c["trong_gion"]:
        if t < dai:
            x = {"en": trong(220, 0.14, 30, nhieu=0.5), "ja": go(760, 0.1, hoa_am=4), "ko": trong(170, 0.2, 18, nhieu=0.25),
                 "th": go(1150, 0.08, hoa_am=3), "vi": go(880, 0.12, hoa_am=4)}[ngon]
            _dat(R if (int(t / phach * 2) % 2) else L, x, int(t * SR), 0.08 * s)
    L, R = L + 0.3 * R, R + 0.3 * L
    return hoan_thien_sang(np.stack([L, R], 1), m, min(8.0, max(2.0, c.get("do_choi", 4.0))))


def hoan_thien_sang(st: np.ndarray, m: dict, choi_dich: float) -> np.ndarray:
    """Như hoan_thien nhưng giữ độ sáng: trộn bản đủ dải với bản lọc 4,5 kHz sao cho độ chói ≈ choi_dich."""
    sos = signal.butter(4, 9000, "low", fs=SR, output="sos")
    sang = signal.sosfiltfilt(sos, st, axis=0)
    sos2 = signal.butter(4, 4500, "low", fs=SR, output="sos")
    toi = signal.sosfiltfilt(sos2, st, axis=0)
    y = sang
    for w in (0.0, 0.25, 0.5, 0.75, 1.0):
        y = (1 - w) * sang + w * toi
        if do_choi(y) <= choi_dich:
            break
    return hoan_thien(y, m, cat_cao=12000.0)


def tao(ngon: str, m: dict, dai: float, toc_do: float = 1.0, c: dict | None = None) -> np.ndarray:
    """Nhạc mới cho nước `ngon`. Có bản chép nhạc gốc đủ nốt → chép nhịp/giai điệu/trống; không → tự sinh."""
    if c and len(c.get("not", [])) >= 8:
        # Đặt lại mốc nhạc theo thời gian của hình đã tua. Nhạc cụ vẫn
        # được tổng hợp ở 44,1 kHz, giữ cao độ và tiếng ngân tự nhiên.
        if toc_do != 1.0:
            c = {
                **c,
                **{
                    ten: [(t / toc_do, *gia_tri) for t, *gia_tri in c[ten]]
                    for ten in ("not", "trong_tram", "trong_gion", "hop_am")
                },
            }
        return tao_chep(ngon, m, c, dai)
    return tao_sinh(ngon, m, dai, toc_do)
