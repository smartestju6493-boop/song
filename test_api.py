"""
Test suite for FastAPI endpoints in SongCanvas AI
"""

import unittest
from fastapi.testclient import TestClient
from main import app

class TestSongCanvasAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_index_page(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("LyricFlow AI", response.text)

    def test_samples_endpoint(self):
        response = self.client.get("/api/samples")
        self.assertEqual(response.status_code, 200)
        samples = response.json()
        self.assertIsInstance(samples, list)
        self.assertGreaterEqual(len(samples), 4)

    def test_compose_endpoint(self):
        payload = {
            "lyrics": "[Verse 1]\n테스트 가사입니다\n작은 바람이 불어오네\n\n[Chorus]\n우리들의 노래여\n영원히 빛나라",
            "genre": "acoustic_pop",
            "mood": "emotional",
            "bpm": 90,
            "key": "C",
            "scale_type": "major",
            "vocal_range": "female"
        }
        response = self.client.post("/api/compose", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("versions", data)
        self.assertIn("A", data["versions"])
        self.assertIn("B", data["versions"])
        self.assertIn("C", data["versions"])
        self.assertEqual(data["active_version"], "A")

        # Test regeneration endpoint
        regen_payload = {
            "project": data,
            "section_name": "Chorus",
            "track_target": "lead",
            "modifier": "더 고조되게"
        }
        regen_res = self.client.post("/api/regenerate", json=regen_payload)
        self.assertEqual(regen_res.status_code, 200)
        regen_data = regen_res.json()
        self.assertIn("versions", regen_data)

        # Test MIDI export endpoint
        midi_payload = {
            "project": data,
            "version": "A"
        }
        midi_res = self.client.post("/api/export-midi", json=midi_payload)
        self.assertEqual(midi_res.status_code, 200)
        self.assertEqual(midi_res.headers.get("content-type"), "audio/midi")
        self.assertTrue(midi_res.content.startswith(b'MThd'))

        # Test single-line update endpoint
        line_payload = {
            "project": data,
            "section_name": "Chorus",
            "line_index": 0,
            "new_text": "새로운 가사로 부르는 노래"
        }
        line_res = self.client.post("/api/update-line", json=line_payload)
        self.assertEqual(line_res.status_code, 200)
        line_data = line_res.json()
        self.assertIn("versions", line_data)

if __name__ == "__main__":
    unittest.main()
