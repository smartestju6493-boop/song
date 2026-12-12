"""
Unit and integration tests for LyricSmoother and KeywordAutoGenerator in LyricFlow AI
"""

import unittest
from fastapi.testclient import TestClient
from main import app
from lyric_smoother import LyricSmoother
from auto_generator import KeywordAutoGenerator

class TestLyricSmootherAndAuto(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.smoother = LyricSmoother()
        self.auto_gen = KeywordAutoGenerator()

    def test_lyric_smoother_engine(self):
        sample_lyrics = """[Verse 1]
새벽 세 시 잠들지 못한 밤에 너의 모습을 생각하고 있어
작은 창가에 비친 달빛을 바라보고 있어

[Chorus]
우리가 나눈 그 계절의 노래를 기억을 하고 있어"""
        
        result = self.smoother.smooth_lyrics(sample_lyrics)
        self.assertIn("lines", result)
        self.assertGreater(result["total_lines"], 0)
        
        # Check first line proposal
        first_line = [l for l in result["lines"] if not l.get("is_tag")][0]
        self.assertIn("suggestions", first_line)
        self.assertIn("original_kept", first_line["suggestions"])
        self.assertIn("rhythm_focused", first_line["suggestions"])
        self.assertIn("expressive", first_line["suggestions"])
        
        # Check rationales
        self.assertTrue(len(first_line["suggestions"]["original_kept"]["reason"]) > 0)
        self.assertTrue(len(first_line["suggestions"]["rhythm_focused"]["reason"]) > 0)

    def test_keyword_auto_generator(self):
        prompt = "여름밤 드라이브, 청량한 신스팝, 여성 보컬, 110 BPM"
        result = self.auto_gen.generate_from_keywords(prompt)
        
        self.assertIn("title_candidates", result)
        self.assertGreaterEqual(len(result["title_candidates"]), 3)
        self.assertEqual(result["genre"], "city_pop")
        self.assertEqual(result["mood"], "bright")
        self.assertEqual(result["bpm"], 110)
        self.assertIn("chorus", result["lyrics"])
        self.assertIn("[Chorus]", result["formatted_lyrics"])

    def test_api_smooth_lyrics_endpoint(self):
        res = self.client.post("/api/smooth-lyrics", json={
            "lyrics": "[Verse 1]\n너를 바라보고 있어\n[Chorus]\n우리의 노래"
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("lines", data)

    def test_api_auto_generate_endpoint(self):
        res = self.client.post("/api/auto-generate", json={
            "prompt": "새벽 이별 감성, 쓸쓸한 어쿠스틱 발라드"
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["genre"], "ballad")
        self.assertIn("verse", data["lyrics"])
        self.assertIn("[Verse 1]", data["formatted_lyrics"])

if __name__ == "__main__":
    unittest.main()
