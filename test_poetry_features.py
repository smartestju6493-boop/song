"""
Test suite for Korean Poetry features in SongCanvas AI:
- Original text locking ([LOCK], 🔒) in LyricSmoother
- Poetry metadata and YouTube credit description generator
- Composer support for custom template sections and tension harmony
"""

import unittest
from fastapi.testclient import TestClient
from lyric_smoother import LyricSmoother
from composer import compose_song
from main import app

class TestPoetryLyricLock(unittest.TestCase):
    def setUp(self):
        self.smoother = LyricSmoother()

    def test_locked_line_bracket(self):
        text = "[Verse 1]\n[LOCK] 죽는 날까지 하늘을 우러러 한 점 부끄럼이 없기를\n잎새에 이는 바람에도 나는 괴로워했다"
        diagnosis = self.smoother.smooth_lyrics(text)
        content_lines = [l for l in diagnosis["lines"] if not l.get("is_tag")]
        self.assertEqual(len(content_lines), 2)

        locked_line = content_lines[0]
        self.assertTrue(locked_line["is_locked"])
        self.assertIn("원문 보존 잠금", locked_line["issues"])
        self.assertIn("죽는 날까지 하늘을 우러러 한 점 부끄럼이 없기를", locked_line["suggestions"]["original_kept"]["text"])
        self.assertEqual(locked_line["suggestions"]["original_kept"]["rationale"], "원문 보존 잠금된 구절로 원형을 100% 유지합니다.")

        # Second line should NOT be locked and should be evaluated normally
        normal_line = content_lines[1]
        self.assertFalse(normal_line["is_locked"])

    def test_locked_line_emoji(self):
        text = "[Chorus]\n🔒 별을 노래하는 마음으로 모든 죽어가는 것을 사랑해야지"
        diagnosis = self.smoother.smooth_lyrics(text)
        content_lines = [l for l in diagnosis["lines"] if not l.get("is_tag")]
        self.assertEqual(len(content_lines), 1)
        line = content_lines[0]
        self.assertTrue(line["is_locked"])
        self.assertIn("원문 보존 잠금", line["issues"])
        self.assertIn("별을 노래하는 마음으로 모든 죽어가는 것을 사랑해야지", line["suggestions"]["original_kept"]["text"])


class TestPoetryMetadataEndpoint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_poetry_metadata_generation(self):
        payload = {
            "poem_title": "서시",
            "poet": "윤동주",
            "year": "1941",
            "anthology": "하늘과 바람과 별과 시",
            "background": "일제강점기 청년 윤동주의 순결한 성찰과 부끄러움의 미학",
            "adapted_by": "LyricFlow AI Creator",
            "song_title": "서시 (별을 노래하는 마음으로)"
        }
        res = self.client.post("/api/poetry-metadata", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        self.assertEqual(data["poem_title"], "서시")
        self.assertEqual(data["poet"], "윤동주")
        self.assertIn("youtube_description", data)

        desc = data["youtube_description"]
        self.assertIn("서시", desc)
        self.assertIn("윤동주", desc)
        self.assertIn("1941", desc)
        self.assertIn("하늘과 바람과 별과 시", desc)
        self.assertIn("LyricFlow AI Studio", desc)


class TestComposerPoetryAndHarmony(unittest.TestCase):
    def test_compose_with_template_sections_and_harmony(self):
        lyrics = "[Intro]\n고요한 밤의 시작\n\n[Verse 1]\n별 하나에 추억과\n별 하나에 사랑과\n\n[Chorus]\n내 마음에 비친 그대"
        custom_sections = [
            {"name": "Intro", "type": "intro", "bars": 4, "energy": 2, "lyric_mode": "spoken"},
            {"name": "Verse 1", "type": "verse", "bars": 8, "energy": 5, "lyric_mode": "preserve"},
            {"name": "Chorus", "type": "chorus", "bars": 8, "energy": 8, "lyric_mode": "repeat_core_phrase"}
        ]
        harmony = ["maj7", "add9", "sus4"]

        result = compose_song(
            lyrics=lyrics,
            genre="indie_ballad",
            mood="emotional",
            bpm=80,
            key="C",
            scale_type="major",
            harmony=harmony,
            template_sections=custom_sections
        )

        self.assertIn("versions", result)
        version_a = result["versions"]["A"]

        # Check section measures & energy matching template
        sections = result["sections"]
        self.assertEqual(len(sections), 3)

        self.assertEqual(sections[0]["name"], "Intro")
        self.assertEqual(sections[0]["measures"], 4)
        self.assertEqual(sections[0]["energy"], 2)
        self.assertEqual(sections[0]["lyric_mode"], "spoken")

        self.assertEqual(sections[1]["name"], "Verse 1")
        self.assertEqual(sections[1]["measures"], 8)
        self.assertEqual(sections[1]["energy"], 5)
        self.assertEqual(sections[1]["lyric_mode"], "preserve")

        self.assertEqual(sections[2]["name"], "Chorus")
        self.assertEqual(sections[2]["measures"], 8)
        self.assertEqual(sections[2]["energy"], 8)

        # Check that chords track notes exist
        chords_notes = version_a["tracks"]["chords"]["notes"]
        self.assertGreater(len(chords_notes), 0)


if __name__ == "__main__":
    unittest.main()
