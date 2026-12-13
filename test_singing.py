"""
Tests for the sung-lyrics vocal (가사 노래 보컬):
Korean pronunciation rules, TTS chunking, syllable alignment, phrase synthesis
(pitch / coverage / loudness), engine fallback, cache and the /api/sing endpoint.

A fake TTS engine makes vowel-like test audio so the tests run offline.
"""

import asyncio
import base64
import io
import json
import os
import tempfile
import unittest
import wave

import numpy as np

import singing_voice as sv
from korean_pron import pronounce, split_syllable

try:
    import pyworld as pw
except Exception:  # pragma: no cover
    pw = None

VOWEL_F = {"ㅏ": (750, 1250), "ㅓ": (600, 1000), "ㅗ": (450, 800), "ㅜ": (350, 750), "ㅡ": (350, 1350),
           "ㅣ": (300, 2300), "ㅐ": (550, 1800), "ㅔ": (500, 1900)}


class FakeEngine:
    """Vowel-like test 'speech': noise for obstruent onsets, formant-shaped harmonics for vowels."""

    name = "fake"
    concurrency = 2

    def __init__(self, fail=False, tag="v1"):
        self.calls = 0
        self.fail = fail
        self.key = f"fake|{tag}"

    async def synth(self, text):
        self.calls += 1
        if self.fail:
            raise ConnectionError("offline")
        fs = 16000
        rng = np.random.default_rng(len(text))
        parts = []
        for ch in text:
            if ch == " ":
                parts.append(np.zeros(int(0.03 * fs)))
                continue
            j = split_syllable(ch) or [None, "ㅏ", ""]
            onset, vowel, coda = j
            if onset in sv.OBSTRUENTS:
                parts.append(0.05 * rng.standard_normal(int(0.05 * fs)))
            t = np.arange(int(0.22 * fs)) / fs
            f1, f2 = VOWEL_F.get(vowel, (650, 1300))
            sig = sum(np.sin(2 * np.pi * 200 * k * t) * (1 / (1 + ((200 * k - f1) / 150) ** 2) + 0.6 / (1 + ((200 * k - f2) / 200) ** 2))
                      for k in range(1, 30))
            env = np.minimum(1, np.minimum(t / 0.02, (t[-1] - t + 1e-3) / 0.03))
            parts.append(0.3 * sig * env)
            if coda:
                parts.append(0.1 * np.sin(2 * np.pi * 200 * np.arange(int(0.06 * fs)) / fs))
        return np.concatenate(parts).astype(np.float32), fs


def mini_project(lines=("푸른 산 사이로 흐르는 너", "쉬어 간들 어떠리"), bpm=90, pitches=(64, 67, 69, 71, 72)):
    """A small project: each syllable an 8th note, the last one held 2 beats, a beat of rest between lines."""
    notes, sec_lines, t = [], [], 0.0
    for li, text in enumerate(lines):
        syl = [c for c in text if not c.isspace()]
        for k, ch in enumerate(syl):
            last = k == len(syl) - 1
            n = {"time": t, "duration": 2.0 if last else 0.45, "pitch": pitches[(k + li) % len(pitches)],
                 "velocity": 85, "lyric": ch}
            if last:
                n["ornament"] = {"type": "yoseong", "depth": 0.28, "rate": 5.4, "onset": 0.55}
            elif k == 2:
                n["ornament"] = {"type": "scoop", "depth": 1}
            notes.append(n)
            t += 2.0 if last else 0.5
        t += 1.0
        sec_lines.append({"text": text, "sung_text": text, "syllables": syl})
    return {
        "style": "fusion", "bpm": bpm, "vocal_range": "female",
        "sections": [{"name": "Verse", "lines": sec_lines}],
        "versions": {"A": {"bpm": bpm, "tracks": {"lead": {"instrument": "voice", "notes": notes}}}},
        "total_measures": int(t // 4) + 2,
    }


def decode(clip):
    w = wave.open(io.BytesIO(base64.b64decode(clip["audio_base64"])))
    return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768, w.getframerate()


class TestPronunciation(unittest.TestCase):
    CASES = {
        "산을": "사늘", "읽어": "일거", "좋아": "조아", "같이": "가치", "굳이": "구지", "축하": "추카",
        "좋고": "조코", "밥물": "밤물", "국물": "궁물", "신라": "실라", "칼날": "칼랄", "종로": "종노",
        "국립": "궁닙", "학교": "학꾜", "꽃": "꼳", "닭": "닥", "희망": "히망", "나의": "나에", "없어": "업써",
        "않아": "아나", "싫어": "시러", "앉아": "안자", "옷 안": "오단", "밝히": "발키", "놓는": "논는",
        "쉬어 간들 어떠리": "쉬어간드러떠리", "흐르는 너": "흐르는너",
    }

    def test_rules(self):
        for text, want in self.CASES.items():
            syl = [c for w in text.split() for c in w]
            ws = [i == 0 for w in text.split() for i, _ in enumerate(w)]
            with self.subTest(text=text):
                self.assertEqual("".join(pronounce(syl, ws)), want)

    def test_same_length_and_breath_stops_liaison(self):
        syl = list("간들어떠리")
        out = pronounce(syl, [True, False, True, False, False], [False, True, False, False, True])
        self.assertEqual(len(out), len(syl))
        self.assertEqual(out[1], "들")  # 숨 쉬는 곳에서는 받침이 넘어가지 않음

    def test_non_hangul_passes_through(self):
        self.assertEqual(pronounce(["L", "o", "v", "e"]), ["L", "o", "v", "e"])


class TestChunking(unittest.TestCase):
    def test_chunks_follow_breaths_and_split_long_lines(self):
        ws = [True, False, True, False, False, True, False]
        br = [False, False, False, False, True, False, True]
        self.assertEqual(sv.plan_chunks(ws, br), [[0, 1, 2, 3, 4], [5, 6]])
        long_ws = [i % 3 == 0 for i in range(30)]
        chunks = sv.plan_chunks(long_ws, [False] * 29 + [True], max_len=14)
        self.assertTrue(all(len(c) <= 14 for c in chunks))
        self.assertEqual(sum(chunks, []), list(range(30)))
        self.assertTrue(all(long_ws[c[0]] for c in chunks))  # cut at word starts

    def test_chunk_text_keeps_spacing(self):
        syl = list("푸른산사이로")
        self.assertEqual(sv.chunk_text(syl, range(6), [True, False, True, True, False, False]), "푸른 산 사이로")

    def test_lyric_layout_aligns_words(self):
        p = mini_project()
        lead = p["versions"]["A"]["tracks"]["lead"]["notes"]
        ws, le = sv.lyric_layout(p, lead)
        self.assertEqual(len(ws), len(lead))
        self.assertEqual([i for i, w in enumerate(ws) if w][:5], [0, 2, 3, 6, 9])
        self.assertTrue(le[9] and le[-1])


@unittest.skipIf(pw is None, "pyworld not installed")
class TestAlignment(unittest.TestCase):
    def test_split_finds_consonant_dips(self):
        # 3 syllables with low-energy, unvoiced gaps at frames 40 and 95
        T = 140
        energy = np.full(T, 20.0)
        voiced = np.ones(T, dtype=bool)
        for d in (40, 95):
            energy[d:d + 6] = -10
            voiced[d:d + 6] = False
        logsp = np.zeros((T, 8))
        b = sv._split_word(energy, voiced, logsp, ["ㅍ", "ㅅ", "ㄷ"])
        self.assertEqual((b[0], b[-1]), (0, T))
        self.assertTrue(39 <= b[1] <= 46, b)   # inside the first dip
        self.assertTrue(94 <= b[2] <= 101, b)

    def test_analyze_word_gives_one_unit_per_syllable(self):
        x, fs = asyncio.run(FakeEngine().synth("사이로"))
        units = sv.analyze_word(x, fs, list("사이로"))
        self.assertEqual([u["unit"] for u in units], list("사이로"))
        for u in units:
            self.assertLess(u["vowel"][0], u["vowel"][1])
            self.assertTrue(u["voiced"][u["vowel"][0]:u["vowel"][1]].any())


@unittest.skipIf(pw is None, "pyworld not installed")
class TestSinging(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        sv.CACHE_DIR = cls.tmp
        cls.project = mini_project()
        cls.engine = FakeEngine()
        cls.result = asyncio.run(sv.sing(cls.project, "A", engines=[cls.engine]))

    def test_clips_cover_every_sung_note(self):
        clips = self.result["clips"]
        self.assertEqual(len(clips), 2)  # one per breath phrase
        spb = 60 / self.project["bpm"]
        for n in self.project["versions"]["A"]["tracks"]["lead"]["notes"]:
            self.assertTrue(any(c["start_beat"] <= n["time"] and n["time"] + n["duration"] <= c["start_beat"] + c["duration_beats"]
                                for c in clips), n)
        self.assertEqual(clips[1]["pronounced"], "쉬어간드러떠리")
        self.assertEqual(self.result["engine"], "fake")
        for c in clips:
            y, fs = decode(c)
            self.assertAlmostEqual(len(y) / fs / spb, c["duration_beats"], places=2)

    def test_pitch_follows_the_melody(self):
        spb = 60 / self.project["bpm"]
        notes = [n for n in self.project["versions"]["A"]["tracks"]["lead"]["notes"] if n["duration"] >= 2]
        for n in notes:
            clip = next(c for c in self.result["clips"] if c["start_beat"] <= n["time"] < c["start_beat"] + c["duration_beats"])
            y, fs = decode(clip)
            a = int(((n["time"] - clip["start_beat"]) * spb + 0.15) * fs)
            b = int(((n["time"] - clip["start_beat"]) * spb + 0.6) * fs)
            f0, _ = pw.harvest(y[a:b], fs, f0_floor=100, f0_ceil=1000, frame_period=5)
            f0 = f0[f0 > 0]
            self.assertGreater(len(f0), 20)
            cents = 1200 * np.log2(np.median(f0) / (440 * 2 ** ((n["pitch"] - 69) / 12)))
            with self.subTest(pitch=n["pitch"]):
                self.assertLess(abs(cents), 30)

    def test_even_loudness_and_no_clipping(self):
        ys = [decode(c)[0] for c in self.result["clips"]]
        y = np.concatenate(ys)
        self.assertLess(np.abs(y).max(), 0.95)
        win = 1600
        r = np.sqrt(np.mean(y[: len(y) // win * win].reshape(-1, win) ** 2, axis=1))
        r = r[r > r.max() * 0.1]
        self.assertLess(np.percentile(r, 95) / np.median(r), 3.0)

    def test_cache_skips_tts_second_time(self):
        eng = FakeEngine()
        asyncio.run(sv.sing(self.project, "A", engines=[eng]))
        self.assertEqual(eng.calls, 0)

    def test_falls_back_to_next_engine_then_fails_cleanly(self):
        offline, backup = FakeEngine(fail=True, tag="off"), FakeEngine(tag="backup")
        res = asyncio.run(sv.sing(self.project, "A", engines=[offline, backup], use_cache=False))
        self.assertEqual(res["engine"], "fake")
        self.assertEqual(offline.calls, 1)
        self.assertGreater(backup.calls, 0)
        with self.assertRaises(sv.SingingUnavailable):
            asyncio.run(sv.sing(self.project, "A", engines=[FakeEngine(fail=True, tag="x")], use_cache=False))

    def test_melisma_and_composed_song(self):
        from classical_poems import get_preset
        from fusion_composer import FusionComposer, apply_layout

        p = get_preset("sijo_cheongsanri")
        proj = FusionComposer().compose(p["lyrics"], rebirth=p["rebirth"], seed=3, genres=["ballad_ost"])
        proj = apply_layout(proj, "A")
        res = asyncio.run(sv.sing(proj, "A", engines=[FakeEngine(tag="song")], use_cache=False))
        lead = [n for n in proj["versions"]["A"]["tracks"]["lead"]["notes"] if n.get("lyric")]
        self.assertEqual("".join(c["lyrics"] for c in res["clips"]), "".join(n["lyric"] for n in lead))
        starts = [c["start_beat"] for c in res["clips"]]
        self.assertEqual(starts, sorted(starts))
        self.assertGreaterEqual(starts[0], 0)


@unittest.skipIf(pw is None, "pyworld not installed")
class TestSingApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from main import app

        cls.client = TestClient(app)
        sv.CACHE_DIR = tempfile.mkdtemp()

    def test_sing_endpoint(self):
        orig = sv.make_engine
        sv.make_engine = lambda voice: [FakeEngine(tag="api")]
        try:
            res = self.client.post("/api/sing", json={"project": mini_project(), "version": "A"})
            self.assertEqual(res.status_code, 200, res.text)
            data = res.json()
            self.assertEqual(len(data["clips"]), 2)
            self.assertTrue(data["clips"][0]["audio_base64"])
            self.assertEqual(self.client.post("/api/sing", json={"project": mini_project(), "version": "Z"}).status_code, 400)
            sv.make_engine = lambda voice: [FakeEngine(fail=True, tag="api-off")]
            res = self.client.post("/api/sing", json={"project": mini_project(), "version": "A"})
            self.assertEqual(res.status_code, 502)
            self.assertIn("인터넷", res.json()["detail"])
        finally:
            sv.make_engine = orig

    def test_status_and_missing_packages(self):
        self.assertTrue(self.client.get("/api/sing/status").json()["available"])
        orig = sv.pw
        sv.pw = None
        try:
            res = self.client.post("/api/sing", json={"project": mini_project(), "version": "A"})
            self.assertEqual(res.status_code, 503)
            self.assertIn("pyworld", res.json()["detail"])
        finally:
            sv.pw = orig


if __name__ == "__main__":
    unittest.main()
