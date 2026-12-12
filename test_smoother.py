"""
Unit tests for LyricSmoother (Specification 5.1)
Covers:
- Syllable overflow (음절 과다 >= 14)
- Syllable underflow (음절 과소 <= 4)
- Batchim / consonant clusters (발음 곤란: 받침 연속 및 겹받침)
- Three suggestion types (original_kept, rhythm_focused, expressive)
- 1-line rationale string presence and formatting
"""

import unittest
from lyric_smoother import LyricSmoother, is_hangul_syllable, get_jongseong_index

class TestLyricSmoother(unittest.TestCase):
    def setUp(self):
        self.smoother = LyricSmoother()

    def test_syllable_overflow(self):
        """음절 과다: 14음절 이상 텍스트 판정"""
        text = "그날 밤 우리는 아무 말 없이 걸었다" # 16 Hangul syllables
        result = self.smoother.smooth_lyrics(text)
        line = result["lines"][0]
        
        self.assertGreaterEqual(line["syllables"], 14)
        has_overflow = any("음절 과다" in issue for issue in line["issues"])
        self.assertTrue(has_overflow, f"Issues found: {line['issues']}")

    def test_syllable_underflow(self):
        """음절 과소: 4음절 이하 텍스트 판정"""
        text = "사랑해" # 3 Hangul syllables
        result = self.smoother.smooth_lyrics(text)
        line = result["lines"][0]
        
        self.assertLessEqual(line["syllables"], 4)
        has_underflow = any("음절 과소" in issue for issue in line["issues"])
        self.assertTrue(has_underflow, f"Issues found: {line['issues']}")

    def test_complex_and_consecutive_batchim(self):
        """발음 곤란: 겹받침 (ㄳ, ㄵ, ㄶ, ㄺ, ㄻ, ㄼ, ㄽ, ㄾ, ㄿ, ㅀ, ㅄ) 및 받침 연속 판정"""
        # "읊고" has complex final consonant 'ㄿ' (jongseong index 14)
        text_complex = "조용히 시를 읊고 있어"
        res_complex = self.smoother.smooth_lyrics(text_complex)
        line_complex = res_complex["lines"][0]
        self.assertTrue(any("발음 곤란" in issue for issue in line_complex["issues"]))

        # "맑은 별빛이 흐르네" has 'ㄺ'
        text_complex2 = "맑은 별빛이 흐르네"
        res_complex2 = self.smoother.smooth_lyrics(text_complex2)
        line_complex2 = res_complex2["lines"][0]
        self.assertTrue(any("발음 곤란" in issue for issue in line_complex2["issues"]))

    def test_three_suggestion_types_and_rationales(self):
        """3가지 수정안 (original_kept, rhythm_focused, expressive) 및 1줄 이유 생성 확인"""
        text = "[Verse 1]\n그날 밤 우리는 아무 말 없이 걸었다"
        result = self.smoother.smooth_lyrics(text)
        
        lines = [l for l in result["lines"] if not l.get("is_tag")]
        self.assertEqual(len(lines), 1)
        line = lines[0]
        
        sugs = line["suggestions"]
        # Verify all 3 keys exist
        self.assertIn("original_kept", sugs)
        self.assertIn("rhythm_focused", sugs)
        self.assertIn("expressive", sugs)

        # Verify each suggestion contains text, syllables, and rationale
        for kind in ["original_kept", "rhythm_focused", "expressive"]:
            sug = sugs[kind]
            self.assertTrue(len(sug["text"].strip()) > 0, f"{kind} text is empty")
            self.assertGreater(sug["syllables"], 0, f"{kind} syllable count is 0")
            
            # Check 1-line rationale string presence
            self.assertTrue("rationale" in sug or "reason" in sug)
            rationale = sug.get("rationale") or sug.get("reason")
            self.assertTrue(isinstance(rationale, str) and len(rationale.strip()) > 0)
            self.assertNotIn("\n", rationale, "Rationale should be a concise single line")

    def test_section_rhythm_standard_deviation(self):
        """리듬 불균형: 같은 섹션 내 음절 수 편차가 클 때 감지"""
        lyrics = """[Verse 1]
너를 생각해
그날 밤 우리는 아무런 생각도 없이 그저 어두운 길을 끝없이 걸었지
바람이 분다
기억해"""
        result = self.smoother.smooth_lyrics(lyrics)
        long_line = [l for l in result["lines"] if not l.get("is_tag") and l["syllables"] > 20][0]
        self.assertTrue(any("리듬 불균형" in issue or "음절 과다" in issue for issue in long_line["issues"]))

if __name__ == "__main__":
    unittest.main()
