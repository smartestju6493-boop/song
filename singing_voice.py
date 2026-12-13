"""
가사 노래 보컬 (AI singing guide vocal)

한국어 음성 합성(TTS)으로 음절 소리를 만든 뒤 WORLD 보코더로 분석해서, 리드 멜로디의
음높이·박자에 맞춰 늘이고 이어 붙여 실제로 가사를 '부르는' 보컬을 만듭니다.

1. 리드 음표 ↔ 가사 음절을 맞추고, 노래할 때 나는 소리로 바꿈 (korean_pron: 연음·비음화 …)
2. 발음 음절마다 TTS 한 번 → WORLD 분석(f0·스펙트럼 포락·비주기성), 첫소리·모음·받침 구간 찾기.
   결과는 디스크에 캐시하므로 같은 목소리로 두 번째부터는 빠릅니다.
3. 프레이즈(숨 쉬는 단위)마다
   - 첫소리는 박보다 살짝 먼저(선행 발음), 모음은 음 길이만큼 늘이고, 받침은 음 끝에
   - 음높이: 멜로디 + 음 사이 포르타멘토, 스쿱, 늦게 시작하는 비브라토(요성), 미세한 흔들림
   - 음량: 음 시작의 부드러운 어택, 긴 음의 작은 부풀림, 프레이즈 끝 릴리스, 들숨
4. WORLD 합성 → 프레이즈별 모노 WAV 클립 (브라우저가 리버브 버스로 재생)

TTS 엔진
- edge-tts (기본): 앱에 이미 쓰는 Microsoft 신경망 음성 (SunHi·InJoon 등). 인터넷 필요.
- sherpa-onnx (선택, 오프라인): LYRICFLOW_SING_TTS_MODEL 에 VITS 한국어 모델 폴더를 지정.
  LYRICFLOW_SING_TTS=sherpa 로 강제, 기본(auto)은 edge-tts가 안 되면 sherpa로 대체.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import io
import math
import os
import random
import re
import wave
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from korean_pron import GLIDE_VOWELS, SONORANT_CODAS, SONORANT_ONSETS, pronounce, unit_parts

try:  # 노래 합성에만 필요한 패키지 — 없으면 이 기능만 꺼짐
    import pyworld as pw
except Exception:  # pragma: no cover - depends on the environment
    pw = None
try:
    import soundfile as sf
except Exception:  # pragma: no cover
    sf = None

FRAME_MS = 5.0
FP = FRAME_MS / 1000.0
ANALYSIS_VERSION = 5
CACHE_DIR = os.environ.get(
    "LYRICFLOW_VOICEBANK_DIR",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "voicebank_cache"),
)


class SingingUnavailable(RuntimeError):
    """노래 합성에 필요한 패키지나 음성 엔진을 쓸 수 없음."""


def available() -> Tuple[bool, str]:
    if pw is None:
        return False, "가사 노래 보컬에는 pyworld 패키지가 필요합니다: pip install -r requirements.txt"
    return True, ""


# ====================================================================== TTS
class EdgeTTSEngine:
    """Microsoft edge-tts 신경망 음성 (인터넷 필요)."""

    name = "edge"

    def __init__(self, voice: str = "ko-KR-SunHiNeural", rate: str = "-10%"):
        self.voice = voice
        self.rate = rate
        self.concurrency = 6

    @property
    def key(self) -> str:
        return f"edge|{self.voice}|{self.rate}"

    async def synth(self, text: str) -> Tuple[np.ndarray, int]:
        import edge_tts

        if sf is None:
            raise SingingUnavailable("edge-tts 음성을 읽으려면 soundfile 패키지가 필요합니다.")
        comm = edge_tts.Communicate(text=text, voice=self.voice, rate=self.rate)
        data = b""
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                data += chunk["data"]
        if not data:
            raise RuntimeError("TTS 서버가 빈 오디오를 반환했습니다.")
        x, fs = sf.read(io.BytesIO(data), dtype="float32")
        if x.ndim > 1:
            x = x.mean(axis=1)
        return x, int(fs)


class SherpaTTSEngine:
    """sherpa-onnx VITS 한국어 모델 (오프라인)."""

    name = "sherpa"
    _cache: Dict[str, Any] = {}

    def __init__(self, model_dir: str, speed: float = 0.8):
        self.model_dir = model_dir
        self.speed = speed
        self.concurrency = 1

    @property
    def key(self) -> str:
        return f"sherpa|{os.path.basename(os.path.normpath(self.model_dir))}|{self.speed}"

    def _tts(self):
        if self.model_dir in self._cache:
            return self._cache[self.model_dir]
        import sherpa_onnx

        d = self.model_dir
        onnx = [f for f in os.listdir(d) if f.endswith(".onnx")]
        if not onnx:
            raise SingingUnavailable(f"VITS 모델(.onnx)을 찾을 수 없습니다: {d}")
        vits = sherpa_onnx.OfflineTtsVitsModelConfig(
            model=os.path.join(d, onnx[0]),
            tokens=os.path.join(d, "tokens.txt"),
            lexicon=os.path.join(d, "lexicon.txt") if os.path.exists(os.path.join(d, "lexicon.txt")) else "",
            data_dir=os.path.join(d, "espeak-ng-data") if os.path.isdir(os.path.join(d, "espeak-ng-data")) else "",
        )
        cfg = sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(vits=vits, num_threads=2))
        tts = sherpa_onnx.OfflineTts(cfg)
        self._cache[self.model_dir] = tts
        return tts

    async def synth(self, text: str) -> Tuple[np.ndarray, int]:
        def run():
            a = self._tts().generate(text, sid=0, speed=self.speed)
            return np.asarray(a.samples, dtype=np.float32), int(a.sample_rate)

        x, fs = await asyncio.to_thread(run)
        if len(x) == 0:
            raise RuntimeError(f"오프라인 TTS가 '{text}'를 읽지 못했습니다.")
        return x, fs


def make_engine(voice: str) -> List[Any]:
    """설정에 맞는 TTS 엔진 후보 (앞에서부터 시도)."""
    pref = os.environ.get("LYRICFLOW_SING_TTS", "auto").lower()
    model = os.environ.get("LYRICFLOW_SING_TTS_MODEL", "")
    engines: List[Any] = []
    if pref in ("auto", "edge"):
        engines.append(EdgeTTSEngine(voice))
    if pref in ("auto", "sherpa") and model and os.path.isdir(model):
        engines.append(SherpaTTSEngine(model))
    if not engines:
        raise SingingUnavailable("사용할 수 있는 TTS 엔진이 없습니다. LYRICFLOW_SING_TTS 설정을 확인하세요.")
    return engines


# ================================================================ analysis
def _runs(mask: np.ndarray) -> List[Tuple[int, int]]:
    out, start = [], None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i))
            start = None
    if start is not None:
        out.append((start, len(mask)))
    return out


OBSTRUENTS = set("ㄱㄲㄷㄸㅂㅃㅅㅆㅈㅉㅊㅋㅌㅍㅎ")


def _segment_unit(f0, sp, ap, energy, unit: str, fs: int) -> Dict[str, Any]:
    """음절 하나 분량의 프레임에서 첫소리·모음·받침 구간을 찾습니다."""
    n = len(f0)
    voiced = f0 > 0
    merged: List[List[int]] = []
    for r in _runs(voiced):
        if merged and r[0] - merged[-1][1] <= 3:
            merged[-1][1] = r[1]
        else:
            merged.append([r[0], r[1]])
    if merged:
        vs, ve = max(merged, key=lambda r: (r[1] - r[0]) + 0.05 * float(np.mean(energy[r[0]:r[1]])))
    else:  # 유성음을 못 찾음: 가장 큰 곳 둘레를 모음으로
        c = int(np.argmax(energy))
        vs, ve = max(0, c - max(2, n // 4)), min(n, c + max(2, n // 4))
    onset, vowel, coda = unit_parts(unit)
    vlen = max(1, ve - vs)
    if onset is None or onset == "ㅇ":
        on_end = vs + min(2, vlen // 6)
    elif onset in SONORANT_ONSETS:
        on_end = vs + min(8, vlen // 4)
    else:
        on_end = vs + min(4, vlen // 5)
    if vowel in GLIDE_VOWELS:
        on_end += min(8, max(0, (ve - on_end) // 3))
    coda_kind = None
    co_start, co_end = ve, ve
    if coda:
        if coda in SONORANT_CODAS:
            coda_kind = "son"
            k = int(np.clip((ve - on_end) * 0.35, 4, 16))
            co_start, co_end = max(on_end + 2, ve - k), ve
        else:
            coda_kind = "obs"
            co_start, co_end = max(on_end + 2, ve - 1), min(n, ve + 5)
    v_a = min(on_end, n - 2)
    v_b = co_start if coda else ve - min(2, vlen // 8)
    v_b = min(max(v_b, v_a + 2), n)
    level = float(np.median(energy[v_a:v_b])) if v_b > v_a else float(energy.max())
    return {
        "unit": unit,
        "fs": int(fs),
        "f0": f0.astype(np.float32),
        "sp": sp.astype(np.float32),
        "ap": ap.astype(np.float32),
        "voiced": voiced,
        "on": (0, int(v_a)),
        "vowel": (int(v_a), int(v_b)),
        "coda": (int(co_start), int(min(co_end, n))) if coda else None,
        "coda_kind": coda_kind,
        "level": level,
        "src_f0": float(np.median(f0[voiced])) if voiced.any() else 200.0,
    }


def _split_word(energy: np.ndarray, voiced: np.ndarray, logsp: np.ndarray, onsets: List[Optional[str]],
                band: Optional[np.ndarray] = None) -> List[int]:
    """낱말 녹음을 음절 수에 맞게 나눌 경계 (프레임). 음절 길이가 고르다는 가정 + 자음 자리의 에너지 골.

    동적 계획법: 경계마다 '그 자리가 다음 음절 첫소리답게 보이는지' 비용과 길이 사전확률을 더해 최소화."""
    T, N = len(energy), len(onsets)
    if N <= 1 or T < N * 3:
        return [round(T * i / max(1, N)) for i in range(N + 1)]
    e = np.convolve(energy, np.ones(3) / 3, mode="same")
    e_n = (e - e.min()) / (e.max() - e.min() + 1e-9)
    if band is not None:  # 자음 자리는 중고역(0.8~4kHz) 에너지가 더 뚜렷하게 꺼진다
        bnd = np.convolve(band, np.ones(3) / 3, mode="same")
        b_n = (bnd - bnd.min()) / (bnd.max() - bnd.min() + 1e-9)
        e_n = 0.4 * e_n + 0.6 * b_n
    flux = np.r_[0.0, np.sqrt(np.mean(np.diff(logsp, axis=0) ** 2, axis=1))]
    flux = np.convolve(flux, np.ones(3) / 3, mode="same")
    f_n = flux / (flux.max() + 1e-9)
    v = voiced.astype(float)

    def bcost(onset: Optional[str]) -> np.ndarray:
        if onset in OBSTRUENTS:
            return 1.6 * e_n + 0.8 * v - 0.3 * f_n
        if onset in SONORANT_ONSETS:
            return 1.0 * e_n - 0.6 * f_n
        return 0.3 * e_n - 1.0 * f_n  # 모음으로 시작: 소리 빛깔이 바뀌는 곳

    mean = T / N
    minlen = max(3, int(mean * 0.3))
    ds = np.arange(1, T + 1)
    dur_pen = 2.5 * np.log(ds / mean) ** 2
    INF = 1e9
    D = np.full((N, T + 1), INF)
    back = np.zeros((N, T + 1), dtype=int)
    D[0, 0] = 0.0
    for i in range(1, N):
        bc = bcost(onsets[i])
        for t in range(i * minlen, T - (N - i) * minlen + 1):
            prev = np.arange(0, t - minlen + 1)
            if len(prev) == 0:
                continue
            cand = D[i - 1, prev] + dur_pen[t - prev - 1]
            j = int(np.argmin(cand))
            D[i, t] = cand[j] + bc[min(t, T - 1)]
            back[i, t] = prev[j]
    ends = np.arange(0, T - minlen + 1)
    final = D[N - 1, ends] + dur_pen[T - ends - 1]
    t = int(ends[int(np.argmin(final))])
    bounds = [T]
    for i in range(N - 1, 0, -1):
        bounds.append(t)
        t = back[i, t]
    bounds.append(0)
    return bounds[::-1]


def analyze_word(x: np.ndarray, fs: int, syllables: Sequence[str]) -> List[Dict[str, Any]]:
    """TTS로 읽은 낱말 하나를 WORLD로 분석해 음절별 소리 조각으로 나눕니다."""
    x = np.asarray(x, dtype=np.float64)
    x = x / (np.abs(x).max() + 1e-9) * 0.5
    pad = int(0.08 * fs)
    xp = np.pad(x, (pad, pad))
    f0, t = pw.harvest(xp, fs, f0_floor=75.0, f0_ceil=700.0, frame_period=FRAME_MS)
    fft = pw.get_cheaptrick_fft_size(fs)
    sp = pw.cheaptrick(xp, f0, t, fs, fft_size=fft)
    ap = pw.d4c(xp, f0, t, fs, fft_size=fft)
    energy = 10 * np.log10(sp.sum(axis=1) + 1e-12)
    keep = np.where(energy > energy.max() - 38)[0]
    a = max(0, int(keep[0]) - 1) if len(keep) else 0
    b = min(len(f0), int(keep[-1]) + 3) if len(keep) else len(f0)
    if b - a < 4 * len(syllables):
        a, b = 0, len(f0)
    f0, sp, ap, energy = f0[a:b], sp[a:b], ap[a:b], energy[a:b]
    onsets = [unit_parts(s)[0] for s in syllables]
    freqs = np.arange(sp.shape[1]) * fs / fft
    band = 10 * np.log10(sp[:, (freqs > 800) & (freqs < 4000)].sum(axis=1) + 1e-12)
    bounds = _split_word(energy, f0 > 0, np.log(sp + 1e-12), onsets, band)
    out = []
    for i, syl in enumerate(syllables):
        s0, s1 = bounds[i], max(bounds[i + 1], bounds[i] + 3)
        s1 = min(s1, len(f0))
        s0 = min(s0, s1 - 3)
        out.append(_segment_unit(f0[s0:s1], sp[s0:s1], ap[s0:s1], energy[s0:s1], syl, fs))
    return out


def _cache_path(engine_key: str, word: str) -> str:
    h = hashlib.sha1(f"{ANALYSIS_VERSION}|{engine_key}|{word}".encode("utf-8")).hexdigest()[:24]
    return os.path.join(CACHE_DIR, h + ".npz")


def _save(path: str, units: List[Dict[str, Any]]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp.npz"
    arrays: Dict[str, Any] = {"count": np.array([len(units)])}
    for i, u in enumerate(units):
        arrays[f"f0_{i}"] = u["f0"]
        arrays[f"sp_{i}"] = u["sp"]
        arrays[f"ap_{i}"] = u["ap"]
        arrays[f"voiced_{i}"] = u["voiced"]
        arrays[f"meta_{i}"] = np.array([u["fs"], u["on"][0], u["on"][1], u["vowel"][0], u["vowel"][1],
                                        (u["coda"] or (-1, -1))[0], (u["coda"] or (-1, -1))[1],
                                        {"son": 1, "obs": 2}.get(u["coda_kind"], 0)], dtype=np.int64)
        arrays[f"level_{i}"] = np.array([u["level"], u["src_f0"]])
        arrays[f"unit_{i}"] = np.array([u["unit"]])
    np.savez_compressed(tmp, **arrays)
    os.replace(tmp, path)


def _load(path: str) -> Optional[List[Dict[str, Any]]]:
    if not os.path.exists(path):
        return None
    try:
        z = np.load(path, allow_pickle=False)
        out = []
        for i in range(int(z["count"][0])):
            m = z[f"meta_{i}"]
            out.append({
                "unit": str(z[f"unit_{i}"][0]), "fs": int(m[0]), "f0": z[f"f0_{i}"], "sp": z[f"sp_{i}"],
                "ap": z[f"ap_{i}"], "voiced": z[f"voiced_{i}"], "on": (int(m[1]), int(m[2])),
                "vowel": (int(m[3]), int(m[4])), "coda": (int(m[5]), int(m[6])) if m[5] >= 0 else None,
                "coda_kind": {1: "son", 2: "obs"}.get(int(m[7])), "level": float(z[f"level_{i}"][0]),
                "src_f0": float(z[f"level_{i}"][1]),
            })
        return out
    except Exception:
        return None


def plan_chunks(word_start: Sequence[bool], breaks: Sequence[bool], max_len: int = 14) -> List[List[int]]:
    """TTS로 한 번에 읽을 묶음 (음절 번호 목록). 숨 쉬는 곳마다 나누고, 너무 길면 가운데쯤 띄어쓰기에서 자름.

    한 줄을 통째로 읽혀야 억양·연음이 자연스럽고 음절 소리도 안정적이다 (한 음절씩 읽히면 짧고 뭉개짐)."""
    chunks: List[List[int]] = []
    cur: List[int] = []
    for i in range(len(word_start)):
        cur.append(i)
        if breaks[i] or i == len(word_start) - 1:
            chunks.append(cur)
            cur = []
    out: List[List[int]] = []
    for c in chunks:
        stack = [c]
        while stack:
            part = stack.pop(0)
            if len(part) <= max_len:
                out.append(part)
                continue
            cuts = [j for j in range(1, len(part)) if word_start[part[j]]] or [len(part) // 2]
            j = min(cuts, key=lambda j: abs(j - len(part) / 2))
            stack[0:0] = [part[:j], part[j:]]
    return out


def chunk_text(syllables: Sequence[str], group: Sequence[int], word_start: Sequence[bool]) -> str:
    """TTS에 줄 글자 (원래 철자와 띄어쓰기 — 발음은 TTS가 자연스럽게 함)."""
    out = ""
    for j, k in enumerate(group):
        if j and word_start[k]:
            out += " "
        out += syllables[k]
    return out


async def build_voicebank(words: Sequence[str], engines: List[Any], use_cache: bool = True,
                          pron: Optional[Dict[str, List[str]]] = None
                          ) -> Tuple[Dict[str, List[Dict[str, Any]]], Any, List[str]]:
    """필요한 줄 소리를 모두 준비 (캐시 → TTS → 분석·음절 나누기). (줄별 음절 조각, 쓴 엔진, 실패한 줄).

    pron[text]: 그 줄을 노래할 때의 발음 음절 (음절 나누기에서 첫소리 종류를 아는 데 씀)."""
    pron = pron or {}
    unique = list(dict.fromkeys(w for w in words if w.strip()))
    last_err: Optional[Exception] = None
    for engine in engines:
        bank: Dict[str, List[Dict[str, Any]]] = {}
        todo = []
        for w in unique:
            got = _load(_cache_path(engine.key, w)) if use_cache else None
            if got is not None and len(got) == len(w.replace(" ", "")):
                bank[w] = got
            else:
                todo.append(w)
        failed: List[str] = []
        if todo:
            sem = asyncio.Semaphore(getattr(engine, "concurrency", 4))

            async def one(w):
                async with sem:
                    x, fs = await engine.synth(w)
                return w, x, fs

            # 먼저 하나로 엔진이 동작하는지 확인 (인터넷이 없으면 바로 다음 엔진으로)
            try:
                first = await one(todo[0])
            except SingingUnavailable:
                raise
            except Exception as e:  # network / engine failure
                last_err = e
                continue
            results = [first]
            rest = await asyncio.gather(*(one(w) for w in todo[1:]), return_exceptions=True)
            for w, r in zip(todo[1:], rest):
                if isinstance(r, Exception):
                    failed.append(w)
                else:
                    results.append(r)
            for w, x, fs in results:
                syl = pron.get(w) or [c for c in w if not c.isspace()]
                units = await asyncio.to_thread(analyze_word, x, fs, syl)
                bank[w] = units
                if use_cache:
                    try:
                        _save(_cache_path(engine.key, w), units)
                    except OSError:
                        pass
        return bank, engine, failed
    raise SingingUnavailable(f"음성 합성(TTS)에 연결할 수 없습니다: {last_err}")


# ================================================================ alignment
def lyric_layout(project: Dict[str, Any], lead: Sequence[Dict[str, Any]]) -> Tuple[List[bool], List[bool]]:
    """가사 음표마다 (새 낱말로 시작?, 줄 끝?) — 프로젝트의 가사 줄에서 띄어쓰기를 찾아 맞춤."""
    sung = [n["lyric"] for n in lead if n.get("lyric")]
    word_start: List[bool] = []
    line_end: List[bool] = []
    for sec in project.get("sections", []):
        for line in sec.get("lines", []):
            if not isinstance(line, dict):
                continue
            text = line.get("sung_text") or line.get("text") or ""
            syl = line.get("syllables") or [c for c in text if not c.isspace()]
            # 낱말 경계: 텍스트의 글자를 음절 목록과 차례로 맞춤
            flags, k, new_word = [], 0, True
            for ch in text:
                if ch.isspace():
                    new_word = True
                    continue
                if k < len(syl) and ch == syl[k]:
                    flags.append(new_word)
                    new_word = False
                    k += 1
            if len(flags) != len(syl):
                flags = [i == 0 for i in range(len(syl))]
            word_start.extend(flags)
            line_end.extend([i == len(syl) - 1 for i in range(len(syl))])
    if len(word_start) != len(sung):
        # 음표를 직접 고쳐 가사 줄과 맞지 않음: 낱말 정보 없이 처리
        return [True] * len(sung), [False] * len(sung)
    return word_start, line_end


# ================================================================ synthesis
def _midi_hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def _phrases(lead: List[Dict[str, Any]], spb: float, gap_s: float = 0.14) -> List[List[int]]:
    out: List[List[int]] = []
    for i, n in enumerate(lead):
        if out:
            p = lead[out[-1][-1]]
            gap = (n["time"] - (p["time"] + p["duration"])) * spb
            if gap <= gap_s or not n.get("lyric"):
                out[-1].append(i)
                continue
        if not n.get("lyric") and out:
            out[-1].append(i)
            continue
        out.append([i])
    return out


def _interp_frames(arr: np.ndarray, idx: np.ndarray) -> np.ndarray:
    i0 = np.clip(np.floor(idx).astype(int), 0, len(arr) - 1)
    i1 = np.clip(i0 + 1, 0, len(arr) - 1)
    w = (idx - np.floor(idx))[:, None]
    return arr[i0] * (1 - w) + arr[i1] * w


def _ornament_cents(n: Dict[str, Any], t_rel: np.ndarray, dur: float) -> np.ndarray:
    """음 하나 안에서의 음높이 장식 (센트)."""
    orn = n.get("ornament") or {}
    c = np.zeros_like(t_rel)
    kind = orn.get("type")
    if kind == "scoop":
        d = min(0.12, dur * 0.3)
        r = np.clip(t_rel / d, 0, 1)
        c += -(orn.get("depth") or 1) * 100 * (1 - (0.5 - 0.5 * np.cos(np.pi * r)))
    elif kind == "grace_above":
        hold = min(0.09, dur * 0.25)
        r = np.clip((t_rel - hold) / 0.05, 0, 1)
        c += (orn.get("depth") or 2) * 100 * (1 - r)
    elif kind == "toeseong":
        at = orn.get("at", 0.55)
        r = np.clip((t_rel - dur * at) / max(0.05, dur * (0.92 - at)), 0, 1)
        c += -(orn.get("depth") or 1) * 100 * (0.5 - 0.5 * np.cos(np.pi * r))
    elif kind == "chuseong":
        r = np.clip((t_rel - dur * 0.5) / max(0.05, dur * 0.38), 0, 1)
        c += (orn.get("depth") or 1) * 100 * (0.5 - 0.5 * np.cos(np.pi * r))
    if kind == "yoseong" and dur > 0.25:
        depth = (orn.get("depth") or 0.6) * 75 * 0.8
        rate = orn.get("rate") or 5.2
        on = dur * (orn.get("onset") if orn.get("onset") is not None else 0.4)
        ramp = np.clip((t_rel - on) / 0.35, 0, 1)
        c += depth * ramp * np.sin(2 * np.pi * rate * np.clip(t_rel - on, 0, None))
    elif dur > 0.9 and not n.get("rap") and kind not in ("toeseong", "chuseong"):
        # 긴 음은 장식이 없어도 끝 무렵 가볍게 떤다
        on = dur * 0.6
        ramp = np.clip((t_rel - on) / 0.3, 0, 1)
        c += 14 * ramp * np.sin(2 * np.pi * 5.3 * np.clip(t_rel - on, 0, None))
    return c


def render_phrase(notes: List[Dict[str, Any]], units: List[Optional[Dict[str, Any]]], spb: float,
                  fs: int, rng: random.Random, breath: bool, ref_level: Optional[float] = None,
                  vowel_ap: Optional[np.ndarray] = None) -> Tuple[float, np.ndarray]:
    """한 프레이즈를 합성. (시작 시각[초], 오디오)."""
    # --- 음절 단위로 묶기 (멜리스마 음표는 앞 음절의 모음을 이어 부름)
    syls: List[Dict[str, Any]] = []
    for k, n in enumerate(notes):
        t0 = n["time"] * spb
        t1 = (n["time"] + n["duration"]) * spb
        if k + 1 < len(notes):
            t1 = max(t1, notes[k + 1]["time"] * spb)  # 레가토: 다음 음까지 이어 부름
        if n.get("lyric") or not syls:
            syls.append({"notes": [k], "t0": t0, "t1": t1, "u": units[k]})
        else:
            syls[-1]["notes"].append(k)
            syls[-1]["t1"] = t1
    # --- 각 음절의 첫소리·모음·받침 배치 (초)
    lead_in = 0.015
    for i, s in enumerate(syls):
        u = s["u"]
        on_len = (u["on"][1] - u["on"][0]) * FP if u else 0.0
        limit = 0.12 if i == 0 else min(0.12, 0.45 * (s["t0"] - syls[i - 1]["t0"]))
        s["on_dur"] = min(on_len, max(0.0, limit))
        s["start"] = s["t0"] + lead_in - s["on_dur"]
    for i, s in enumerate(syls):
        end = syls[i + 1]["start"] if i + 1 < len(syls) else s["t1"]
        s["end"] = max(end, s["start"] + s["on_dur"] + 0.04)
        u = s["u"]
        coda = u["coda"] if u else None
        span = s["end"] - (s["t0"] + lead_in)
        s["coda_dur"] = min((coda[1] - coda[0]) * FP, 0.4 * span) if coda else 0.0
    release = 0.09
    p_start = syls[0]["start"] - (0.22 if breath else 0.0)
    p_end = syls[-1]["end"] + release
    nf = int(math.ceil((p_end - p_start) / FP)) + 1
    times = p_start + np.arange(nf) * FP

    ref = next(u for u in units if u)
    if ref_level is None:
        ref_level = ref["level"]
    bins = ref["sp"].shape[1]
    sp = np.full((nf, bins), 1e-12, dtype=np.float64)
    ap = np.ones((nf, bins), dtype=np.float64)
    voiced = np.zeros(nf, dtype=bool)
    gain = np.zeros(nf)
    owner = np.full(nf, -1)  # 어느 음절의 프레임인지 (크로스페이드용)

    def fill(fa: int, fb: int, u: Dict[str, Any], src_a: float, src_b: float, si: int, kind: str):
        if fb <= fa:
            return
        m = fb - fa
        idx = np.linspace(src_a, max(src_a, src_b - 1), m) if m > 1 else np.array([src_a])
        sp[fa:fb] = np.exp(_interp_frames(np.log(u["sp"].astype(np.float64) + 1e-12), idx))
        ap[fa:fb] = _interp_frames(u["ap"].astype(np.float64), idx)
        if kind == "on":
            voiced[fa:fb] = u["voiced"][np.clip(np.round(idx).astype(int), 0, len(u["voiced"]) - 1)]
        elif kind == "obs":
            voiced[fa:fb] = False
        else:
            voiced[fa:fb] = True
        owner[fa:fb] = si

    def fr(t: float) -> int:
        return int(np.clip(round((t - p_start) / FP), 0, nf))

    for si, s in enumerate(syls):
        u = s["u"]
        if u is None:
            continue
        v_from = s["t0"] + lead_in
        v_to = s["end"] - s["coda_dur"]
        fill(fr(s["start"]), fr(v_from), u, u["on"][0], u["on"][1], si, "on")
        fill(fr(v_from), fr(v_to), u, u["vowel"][0], u["vowel"][1], si, "vowel")
        if u["coda"] and s["coda_dur"] > 0:
            fill(fr(v_to), fr(s["end"]), u, u["coda"][0], u["coda"][1], si,
                 "obs" if u["coda_kind"] == "obs" else "son")
        # 음량: 실제로 채운 모음 프레임의 크기로 음절마다 맞추고(TTS 음절마다 크기가 다름), 셈여림을 붙임
        fa, fb = fr(v_from), fr(v_to)
        e_frames = 10 * np.log10(sp[fa:fb].sum(axis=1) + 1e-12) if fb > fa else np.array([u["level"]])
        e_vowel = float(np.median(e_frames))
        norm = 10 ** (np.clip(ref_level - e_vowel, -12, 12) / 10)
        # 자음·받침 프레임이 모음보다 크게 튀지 않게
        a_on, b_end = fr(s["start"]), fr(s["end"])
        for lo, hi in ((a_on, fa), (fr(v_to), b_end)):
            if hi > lo:
                e = 10 * np.log10(sp[lo:hi].sum(axis=1) + 1e-12)
                over = np.clip(e - (e_vowel + 2.0), 0, None)
                sp[lo:hi] *= (10 ** (-over / 10))[:, None]
        vel = np.mean([notes[k].get("velocity", 80) for k in s["notes"]]) / 90.0
        a, b = fr(s["start"]), fr(s["end"])
        tt = times[a:b] - (s["t0"] + lead_in)
        dur = max(0.05, s["end"] - (s["t0"] + lead_in))
        env = np.ones(b - a)
        if dur > 0.6:  # 긴 음: 살짝 부풀었다가 끝에서 조금 줄임
            x = np.clip(tt / dur, 0, 1)
            env *= 10 ** ((1.2 * np.sin(np.pi * np.clip(x / 0.7, 0, 1)) - 2.0 * np.clip((x - 0.7) / 0.3, 0, 1)) / 20)
        if u["coda_kind"] == "obs" and s["coda_dur"] > 0:
            cut = fr(v_to) - a
            env[cut:] *= 0.12
        gain[a:b] = norm * (vel ** 2) * env
    # 음절 경계 크로스페이드 (모음끼리 이어질 때 특히 매끄럽게)
    logsp = np.log(sp + 1e-12)
    for si in range(1, len(syls)):
        a = fr(syls[si]["start"])
        u = syls[si]["u"]
        w = 8 if (u and unit_parts(u["unit"])[0] in ("ㅇ", None)) else 3
        if a - 1 < 0 or a + w > nf or owner[a - 1] < 0:
            continue
        prev = logsp[a - 1].copy()
        for j in range(w):
            r = (j + 1) / (w + 1)
            logsp[a + j] = prev * (1 - r) + logsp[a + j] * r
    sp = np.exp(logsp)

    # --- 음높이 곡선 (센트 단위로 만들고 Hz로)
    cents = np.zeros(nf)
    note_of = np.zeros(nf, dtype=int)
    bounds = [notes[k]["time"] * spb + lead_in for k in range(len(notes))]
    for k in range(len(notes)):
        a = fr(bounds[k] if k else p_start)
        note_of[a:] = k
    base = np.array([notes[note_of[j]]["pitch"] * 100.0 for j in range(nf)])
    # 포르타멘토: 음이 바뀌는 곳을 60~90ms에 걸쳐 매끄럽게
    smooth = base.copy()
    for k in range(1, len(notes)):
        t = bounds[k]
        gap = (notes[k]["time"] - notes[k - 1]["time"] - notes[k - 1]["duration"]) * spb
        if gap > 0.12:
            continue
        g = 0.05 if notes[k].get("rap") else 0.085
        a, b = fr(t - g * 0.45), fr(t + g * 0.55)
        if b - a < 2:
            continue
        r = np.linspace(0, 1, b - a)
        smooth[a:b] = base[a - 1] + (base[b - 1] - base[a - 1]) * (0.5 - 0.5 * np.cos(np.pi * r))
    cents = smooth
    for k, n in enumerate(notes):
        t0 = bounds[k]
        t1 = bounds[k + 1] if k + 1 < len(notes) else syls[-1]["end"]
        a, b = fr(t0), fr(t1)
        if b > a:
            cents[a:b] += _ornament_cents(n, times[a:b] - t0, t1 - t0)
    # 사람 목소리 같은 느린 흔들림
    ph1, ph2 = rng.random() * 6.28, rng.random() * 6.28
    cents = cents + 4.0 * np.sin(2 * np.pi * 0.8 * times + ph1) + 2.0 * np.sin(2 * np.pi * 2.3 * times + ph2)
    f0 = 440.0 * 2 ** ((cents / 100.0 - 69) / 12)
    f0 = np.where(voiced & (gain > 0), f0, 0.0)

    # 모음은 조금 더 맑게 (비주기성 낮춤). 원본에서 유성음을 못 찾은 조각이 '쉿' 소리로 나지 않도록
    # 모음 구간의 비주기성은 목소리 전체의 전형적인 모음 값을 넘지 않게 함
    vowel_mask = voiced[:, None]
    ap = np.where(vowel_mask, ap ** 1.25, ap)
    if vowel_ap is not None:
        ap = np.where(vowel_mask, np.minimum(ap, vowel_ap[None, :]), ap)

    # 프레이즈 시작·끝 다듬기
    a0 = fr(syls[0]["start"])
    fade = np.ones(nf)
    fade[:a0] = 0
    fade[a0:a0 + 3] = np.linspace(0.3, 1, min(3, nf - a0))
    e0 = fr(syls[-1]["end"])
    tail = nf - e0
    if tail > 0:
        fade[e0:] = np.linspace(1, 0, tail) ** 1.5
        gain[e0:] = gain[e0 - 1] if e0 > 0 else 0
        sp[e0:] = sp[e0 - 1] if e0 > 0 else sp[e0:]
        f0[e0:] = np.where(f0[e0 - 1] > 0, f0[e0 - 1] * (1 - 0.01 * np.linspace(0, 1, tail)), 0) if e0 > 0 else 0
    g = gain * fade
    sp = sp * (g[:, None] ** 2 + 1e-20)
    sp = np.maximum(sp, 1e-16)
    y = pw.synthesize(np.ascontiguousarray(f0), np.ascontiguousarray(sp), np.ascontiguousarray(ap), fs, FRAME_MS)
    # 합성한 뒤 음절마다 실제 크기를 재서 고르게 맞춤 (음높이·음절에 따라 WORLD 출력 크기가 많이 달라짐)
    seg_gain = []
    for si, s in enumerate(syls):
        a = int((s["t0"] + lead_in - p_start) * fs)
        b = int((s["end"] - s["coda_dur"] - p_start) * fs)
        a, b = max(0, a), min(len(y), b)
        if b - a < int(0.03 * fs):
            seg_gain.append(1.0)
            continue
        rms = float(np.sqrt(np.mean(y[a:b] ** 2)) + 1e-9)
        vel = np.mean([notes[k].get("velocity", 80) for k in s["notes"]]) / 90.0
        seg_gain.append(float(np.clip(0.1 * vel / rms, 0.2, 10.0)))
    env = np.ones(len(y))
    ramp = int(0.02 * fs)
    for si, s in enumerate(syls):
        a = max(0, int((s["start"] - p_start) * fs))
        b = len(y) if si == len(syls) - 1 else max(a, int((syls[si + 1]["start"] - p_start) * fs))
        env[a:b] = seg_gain[si]
        if si and ramp and a - ramp >= 0:
            env[a - ramp:a + ramp] = np.linspace(seg_gain[si - 1], seg_gain[si], 2 * ramp)[: len(env[a - ramp:a + ramp])]
    first = max(0, int((syls[0]["start"] - p_start) * fs))
    env[:first] = seg_gain[0] if seg_gain else 1.0
    y = y * env
    if breath:  # 들숨
        nb = int(0.2 * fs)
        noise = np.random.default_rng(rng.randrange(1 << 30)).standard_normal(nb)
        spec = np.fft.rfft(noise)
        freqs = np.fft.rfftfreq(nb, 1 / fs)
        spec *= ((freqs > 600) & (freqs < 5000)) * (1 - 0.6 * (freqs > 2500))
        br = np.fft.irfft(spec, nb)
        br *= np.sin(np.pi * np.linspace(0, 1, nb)) ** 2
        br *= 0.03 * (np.sqrt(np.mean(y ** 2)) + 1e-6) / (np.sqrt(np.mean(br ** 2)) + 1e-9)
        s0 = max(0, int((syls[0]["start"] - p_start - 0.21) * fs))
        y[s0:s0 + nb] += br[:max(0, min(nb, len(y) - s0))]
    return p_start, y.astype(np.float32)


def _limit(y: np.ndarray, fs: int, ceiling: float = 0.89) -> np.ndarray:
    """간단한 피크 리미터 (1ms 어택, 60ms 릴리스): 튀는 소리만 눌러 전체 크기는 유지."""
    a = np.abs(y)
    if a.max() <= ceiling:
        return y
    need = np.minimum(1.0, ceiling / (a + 1e-9))
    hop = max(1, int(0.001 * fs))
    n = int(math.ceil(len(y) / hop))
    blocks = np.pad(need, (0, n * hop - len(y)), constant_values=1.0).reshape(n, hop).min(axis=1)
    rel = math.exp(-1.0 / (0.06 * 1000))
    g = np.empty(n)
    cur = 1.0
    for i in range(n - 1, -1, -1):  # 앞을 내다보는 어택: 뒤에서부터 최소값을 끌어옴
        cur = min(blocks[i], cur + (1 - cur) * (1 - rel))
        g[i] = cur
    cur = 1.0
    for i in range(n):
        cur = min(g[i], cur + (1 - cur) * (1 - rel))
        g[i] = cur
    gain = np.repeat(g, hop)[: len(y)]
    return (y * gain).astype(np.float32)


def _wav_b64(y: np.ndarray, fs: int) -> str:
    pcm = (np.clip(y, -1, 1) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(fs)
        w.writeframes(pcm.tobytes())
    return base64.b64encode(buf.getvalue()).decode("ascii")


async def sing(project: Dict[str, Any], version: str, voice: str = "ko-KR-SunHiNeural",
               engines: Optional[List[Any]] = None, seed: int = 7,
               use_cache: bool = True) -> Dict[str, Any]:
    """프로젝트의 한 버전 리드 멜로디로 가사를 부른 보컬 클립들을 만듭니다."""
    ok, msg = available()
    if not ok:
        raise SingingUnavailable(msg)
    ver = (project.get("versions") or {}).get(version)
    if not ver:
        raise ValueError(f"버전 {version} 이 없습니다.")
    lead = sorted((ver.get("tracks", {}).get("lead", {}).get("notes") or []), key=lambda n: n["time"])
    lead = [n for n in lead if n.get("duration", 0) > 0]
    if not any(n.get("lyric") for n in lead):
        raise ValueError("가사가 붙은 리드 음표가 없습니다.")
    bpm = float(ver.get("bpm") or project.get("bpm") or 90)
    spb = 60.0 / bpm

    sung_idx = [i for i, n in enumerate(lead) if n.get("lyric")]
    word_start, line_end = lyric_layout(project, lead)
    phrases = _phrases(lead, spb)
    # 숨 쉬는 곳(프레이즈 끝)에서는 연음하지 않음
    breaks = set()
    for p in phrases:
        last_sung = [i for i in p if lead[i].get("lyric")]
        if last_sung:
            breaks.add(last_sung[-1])
    pos_of = {i: k for k, i in enumerate(sung_idx)}
    phrase_end = [line_end[k] or (i in breaks) for k, i in enumerate(sung_idx)]
    pron = pronounce([lead[i]["lyric"] for i in sung_idx], word_start, phrase_end)

    engines = engines if engines is not None else make_engine(voice)
    sung_syl = [lead[i]["lyric"] for i in sung_idx]
    groups = plan_chunks(word_start, phrase_end)
    texts = [chunk_text(sung_syl, g, word_start) for g in groups]
    bank, engine, failed = await build_voicebank(
        texts, engines, use_cache=use_cache, pron={t: [pron[k] for k in g] for t, g in zip(texts, groups)})
    if not bank:
        raise SingingUnavailable("음절 소리를 하나도 만들지 못했습니다.")
    fs = next(iter(bank.values()))[0]["fs"]
    unit_of_syl: List[Optional[Dict[str, Any]]] = [None] * len(pron)
    for g, wtext in zip(groups, texts):
        units = bank.get(wtext)
        if units:
            for k, u in zip(g, units):
                unit_of_syl[k] = u
    # 음량 기준: 모든 음절 모음 크기의 중앙값, 모음의 전형적인 비주기성
    levels = [u["level"] for u in unit_of_syl if u]
    ref_level = float(np.median(levels)) if levels else 0.0
    vframes = [u["ap"][u["vowel"][0]:u["vowel"][1]][u["voiced"][u["vowel"][0]:u["vowel"][1]]]
               for u in unit_of_syl if u]
    vframes = [v for v in vframes if len(v)]
    vowel_ap = np.median(np.concatenate(vframes), axis=0) + 0.02 if vframes else None

    unit_of_note: List[Optional[Dict[str, Any]]] = []
    current = None
    for i, n in enumerate(lead):
        if n.get("lyric"):
            current = unit_of_syl[pos_of[i]]
        unit_of_note.append(current)

    rng = random.Random(seed)
    clips = []
    rendered = []
    for pi, p in enumerate(phrases):
        notes = [lead[i] for i in p]
        units = [unit_of_note[i] for i in p]
        if not any(units):
            continue
        # 소리를 못 만든 음절은 앞뒤 음절 소리로 대신 (가사 한 글자가 비지 않도록)
        last = next(u for u in units if u)
        units = [u if u else last for u in units]
        gap_before = (notes[0]["time"] - (lead[p[0] - 1]["time"] + lead[p[0] - 1]["duration"])) * spb if p[0] > 0 else 9
        start, y = await asyncio.to_thread(render_phrase, notes, units, spb, fs, rng, gap_before > 0.6,
                                           ref_level, vowel_ap)
        rendered.append((p, notes, start, y))
    # 전체 음량을 한 번에 맞춤: 노래하는 부분의 100ms 구간 크기 중앙값을 기준으로
    win = max(1, int(0.1 * fs))
    loud_parts = []
    for *_, y in rendered:
        if len(y) >= win:
            r = np.sqrt(np.mean(y[: len(y) // win * win].reshape(-1, win) ** 2, axis=1))
            loud_parts.append(r)
    allr = np.concatenate(loud_parts) if loud_parts else np.array([1.0])
    voiced_r = allr[allr > allr.max() * 0.05]
    loud = float(np.median(voiced_r)) if len(voiced_r) else 1.0
    scale = 0.17 / (loud + 1e-9)
    rendered = [(p, notes, start, _limit(y * scale, fs)) for p, notes, start, y in rendered]
    scale = 1.0
    for p, notes, start, y in rendered:
        lyr = "".join(n.get("lyric") or "" for n in notes)
        clips.append({
            "section_name": f"AI 보컬 · {lyr[:12]}",
            "start_beat": round(start / spb, 5),
            "duration_beats": round(len(y) / fs / spb, 4),
            "lyrics": lyr,
            "pronounced": "".join(pron[pos_of[i]] for i in p if lead[i].get("lyric")),
            "audio_base64": _wav_b64(y * scale, fs),
        })
    return {
        "clips": clips,
        "engine": engine.name,
        "voice": getattr(engine, "voice", getattr(engine, "model_dir", "")),
        "sample_rate": fs,
        "units": len(bank),
        "failed_units": failed,
        "version": version,
    }

