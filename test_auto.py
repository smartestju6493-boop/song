"""
Unit tests for KeywordAutoGenerator (Specification 5.2)
Covers:
- Keyword parsing (comma separation, genre/bpm/mood/vocal/instruments classification)
- Title candidates (3 candidates generation)
- Section-structured lyrics draft ([Intro]-[Verse]-[Chorus]-[Outro])
"""

import unittest
from auto_generator import KeywordAutoGenerator

class TestAutoGenerator(unittest.TestCase):
    def setUp(self):
        self.generator = KeywordAutoGenerator()

    def test_keyword_parsing_classification(self):
        """쉼표 분리 및 장르, BPM, 분위기, 보컬, 악기 분류 테스트"""
        prompt = "여름밤 드라이브, 청량한 신스팝, 110 BPM, 여성 보컬, 신스, 808 드럼"
        parsed = self.generator.parse_keywords(prompt)

        self.assertEqual(parsed["genre"], "Synth-pop")
        self.assertEqual(parsed["bpm"], 110)
        self.assertEqual(parsed["mood"], "설레는")
        self.assertEqual(parsed["vocal"], "female")
        self.assertTrue(any("신스" in inst for inst in parsed["instruments"]))
        self.assertTrue(any("808" in inst for inst in parsed["instruments"]))

    def test_keyword_parsing_ballad_defaults(self):
        """발라드 키워드 파싱 및 디폴트 테스트"""
        prompt = "새벽 세 시 방, 쓸쓸한 발라드, 남성"
        parsed = self.generator.parse_keywords(prompt)

        self.assertEqual(parsed["genre"], "Ballad")
        self.assertEqual(parsed["vocal"], "male")
        self.assertEqual(parsed["bpm"], 75) # slow default
        self.assertEqual(parsed["mood"], "슬픈")

    def test_three_title_candidates_generation(self):
        """제목 후보 3개 생성 및 선정 확인"""
        prompt = "여름밤 드라이브, 청량한 신스팝, 110 BPM"
        result = self.generator.generate_from_keywords(prompt)

        self.assertIn("title_candidates", result)
        self.assertIsInstance(result["title_candidates"], list)
        self.assertGreaterEqual(len(result["title_candidates"]), 3)
        self.assertIn("chosen_title", result)
        self.assertIn(result["chosen_title"], result["title_candidates"])

    def test_structured_lyrics_sections(self):
        """구조화된 가사 ([Intro]-[Verse]-[Chorus]-[Outro]) 생성 확인"""
        prompt = "여름밤 드라이브, 청량한 신스팝, 110 BPM, 여성 보컬"
        result = self.generator.generate_from_keywords(prompt)

        # 1. Check structured dictionary (spec 3.2 schema)
        self.assertIn("lyrics", result)
        lyrics_dict = result["lyrics"]
        self.assertIn("intro", lyrics_dict)
        self.assertIn("verse", lyrics_dict)
        self.assertIn("chorus", lyrics_dict)
        self.assertIn("outro", lyrics_dict)

        for sec in ["intro", "verse", "chorus", "outro"]:
            self.assertTrue(len(lyrics_dict[sec].strip()) > 0, f"Section {sec} is empty")

        # 2. Check formatted string contains section headers
        self.assertIn("formatted_lyrics", result)
        fmt = result["formatted_lyrics"]
        self.assertIn("[Intro]", fmt)
        self.assertIn("[Verse 1]", fmt)
        self.assertIn("[Chorus]", fmt)
        self.assertIn("[Outro]", fmt)

    def test_settings_schema(self):
        """API 명세 3.2 settings 객체 무결성 검증"""
        prompt = "비 내리는 카페, 나른한 로파이, 80 BPM"
        result = self.generator.generate_from_keywords(prompt)

        self.assertIn("settings", result)
        settings = result["settings"]
        self.assertEqual(settings["genre"], "Lofi Chill")
        self.assertEqual(settings["bpm"], 80)
        self.assertIn("mood", settings)
        self.assertIn("vocal", settings)
        self.assertIn("instruments", settings)
        self.assertIn("key", settings)
        self.assertIn("scale_type", settings)

if __name__ == "__main__":
    unittest.main()
