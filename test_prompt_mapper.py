"""
Test suite for PromptSemanticMapper and prompt parsing endpoint in SongCanvas AI
"""

import unittest
from fastapi.testclient import TestClient
from prompt_semantic_mapper import PromptSemanticMapper, prompt_mapper
from main import app

class TestPromptSemanticMapper(unittest.TestCase):
    def setUp(self):
        self.mapper = PromptSemanticMapper()

    def test_melancholic_night_prompt(self):
        prompt = "새벽 달빛 아래 쓸쓸하고 애절한 그리움의 노래, 서정적인 어쿠스틱 분위기"
        result = self.mapper.map_prompt_to_music(prompt)

        # Scene and Emotion keyword extraction
        self.assertTrue(any("새벽" in s or "달빛" in s for s in result["scene"]))
        self.assertTrue(any("쓸쓸한" in e or "그리움" in e for e in result["emotion"]))

        # Genre, BPM, Scale checks
        self.assertIn(result["suggested_genre"], ["acoustic_pop", "ballad", "lofi"])
        self.assertIn("maj7", result["harmony"])

        # Energy & brightness
        self.assertLessEqual(result["energy"], 5)
        self.assertLessEqual(result["brightness"], 0.6)

    def test_hopeful_spring_prompt(self):
        prompt = "따뜻한 봄 햇살과 꽃잎, 희망차고 밝고 설레는 팝"
        result = self.mapper.map_prompt_to_music(prompt)

        self.assertTrue(any("봄" in s or "햇살" in s for s in result["scene"]))
        self.assertTrue(any("설레는" in e or "희망" in e for e in result["emotion"]))
        self.assertEqual(result["suggested_scale"], "major")
        self.assertGreaterEqual(result["brightness"], 0.7)
        self.assertIn("add9", result["harmony"])

    def test_dramatic_passionate_prompt(self):
        prompt = "폭풍우와 파도, 질주하는 강렬한 비트와 신나는 에너지의 폭발"
        result = self.mapper.map_prompt_to_music(prompt)

        self.assertGreaterEqual(result["energy"], 7)
        self.assertGreaterEqual(result["suggested_bpm"], 90)

    def test_vocal_delivery_mapping(self):
        prompt = "조용한 새벽의 어쿠스틱 노래"
        result = self.mapper.map_prompt_to_music(prompt)
        self.assertIn("vocal_delivery", result)
        self.assertIn("어쿠스틱", result["vocal_delivery"])

    def test_negative_prompt_filtering(self):
        prompt = "고요한 밤의 피아노 곡"
        negative = "비트없음, 드럼제외, 일렉트로닉"
        result = self.mapper.map_prompt_to_music(prompt, negative_prompt=negative)

        self.assertIn("비트없음", result["negative_tags"])
        self.assertIn("드럼제외", result["negative_tags"])
        self.assertIn("일렉트로닉", result["negative_tags"])


class TestPromptMapperAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_parse_free_prompt_endpoint(self):
        payload = {
            "prompt": "차가운 겨울 바람, 홀로 걷는 밤길의 쓸쓸한 독백",
            "negative_prompt": "드럼제외, 빠른템포"
        }
        res = self.client.post("/api/parse-free-prompt", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        self.assertIn("suggested_genre", data)
        self.assertIn("suggested_bpm", data)
        self.assertIn("suggested_key", data)
        self.assertIn("suggested_scale", data)
        self.assertIn("harmony", data)
        self.assertIn("scene", data)
        self.assertIn("emotion", data)
        self.assertIn("negative_tags", data)
        self.assertIn("instruction_summary", data)

        # Check that winter or wind was extracted
        self.assertTrue(any("겨울" in s or "바람" in s for s in data["scene"]))
        self.assertIn("드럼제외", data["negative_tags"])


if __name__ == "__main__":
    unittest.main()
