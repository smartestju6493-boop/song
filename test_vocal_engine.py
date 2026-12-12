import os
import unittest
import json
import asyncio
from unittest.mock import patch
from fastapi.testclient import TestClient
from main import app
from vocal_manager import vocal_manager
from composer import composer, compose_song

# Fake MP3 payload used instead of calling the real edge-tts service, so the
# suite runs offline and deterministically.
FAKE_AUDIO = b"ID3" + b"\x00" * 300


async def _fake_synthesize_audio(text, voice_id="ko-KR-SunHiNeural", pitch_offset=0, rate_offset=0):
    return FAKE_AUDIO


class TestVocalEngine(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        patcher = patch.object(vocal_manager, "synthesize_audio", side_effect=_fake_synthesize_audio)
        self.mock_tts = patcher.start()
        self.addCleanup(patcher.stop)

    def test_get_vocal_presets(self):
        response = self.client.get("/api/vocal-presets")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("built_in", data)
        self.assertIn("custom", data)
        self.assertGreaterEqual(len(data["built_in"]), 5)
        ids = [p["id"] for p in data["built_in"]]
        self.assertIn("preset_sunhi", ids)
        self.assertIn("preset_injoon", ids)

    def test_create_and_delete_custom_preset(self):
        # 1. Create custom preset
        new_preset_payload = {
            "name": "테스트 커스텀 보컬",
            "description": "단위 테스트용 프리셋",
            "voice": "ko-KR-SunHiNeural",
            "pitch_hz": 5,
            "rate_pct": -2
        }
        res_create = self.client.post("/api/vocal-presets", json=new_preset_payload)
        self.assertEqual(res_create.status_code, 200)
        created = res_create.json()
        preset_id = created["id"]
        self.assertEqual(created["name"], "테스트 커스텀 보컬")
        self.assertEqual(created["pitch_hz"], 5)
        self.assertEqual(created["rate_pct"], -2)

        # 2. Check it appears in list
        res_list = self.client.get("/api/vocal-presets")
        custom_ids = [p["id"] for p in res_list.json()["custom"]]
        self.assertIn(preset_id, custom_ids)

        # 3. Delete custom preset
        res_del = self.client.delete(f"/api/vocal-presets/{preset_id}")
        self.assertEqual(res_del.status_code, 200)
        self.assertTrue(res_del.json().get("success"))

        # 4. Verify it's removed
        res_list_after = self.client.get("/api/vocal-presets")
        custom_ids_after = [p["id"] for p in res_list_after.json()["custom"]]
        self.assertNotIn(preset_id, custom_ids_after)

    def test_render_vocal_preview(self):
        payload = {
            "voice": "ko-KR-SunHiNeural",
            "pitch_hz": 0,
            "rate_pct": 0,
            "text": "테스트 음성입니다"
        }
        response = self.client.post("/api/render-vocal-preview", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get("success"))
        self.assertIn("audio_base64", data)
        self.assertGreater(len(data["audio_base64"]), 100)

    def test_render_vocal_for_project(self):
        sample_project = {
            "title": "서시",
            "bpm": 92,
            "sections": [
                {
                    "name": "Intro",
                    "start_measure": 0,
                    "measures": 4,
                    "lines": [{"text": "(연주)"}]
                },
                {
                    "name": "Verse 1",
                    "start_measure": 4,
                    "measures": 4,
                    "lines": [
                        {"text": "죽는 날까지 하늘을 우러러"},
                        {"text": "한 점 부끄럼이 없기를"}
                    ]
                }
            ]
        }
        payload = {
            "project": sample_project,
            "preset_id": "preset_sunhi"
        }
        response = self.client.post("/api/render-vocal", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get("success"))
        self.assertIn("clips", data)
        # Should have 1 clip for Verse 1 (Intro has no lyrics)
        self.assertEqual(len(data["clips"]), 1)
        clip = data["clips"][0]
        self.assertEqual(clip["section_name"], "Verse 1")
        self.assertEqual(clip["start_beat"], 16) # measure 4 * 4 = 16
        self.assertGreater(len(clip["audio_base64"]), 100)

    def test_ethical_name_validation(self):
        # Attempt to save with celebrity imitation name should be rejected
        bad_payload = {
            "name": "아이유 스타일 보컬",
            "voice": "ko-KR-SunHiNeural",
            "pitch_hz": 0,
            "rate_pct": 0
        }
        res = self.client.post("/api/vocal-presets", json=bad_payload)
        self.assertEqual(res.status_code, 400)
        self.assertIn("타인, 유명인 또는 실존 인물의 성명을 모사한", res.json()["detail"])

    def test_built_in_preset_names_are_role_based(self):
        res = self.client.get("/api/vocal-presets")
        self.assertEqual(res.status_code, 200)
        built_ins = res.json()["built_in"]
        names = [p["name"] for p in built_ins]
        # Verify neutral role-based naming without real individual identities
        self.assertIn("맑은 인디 여성", names)
        self.assertIn("깊은 저음 남성", names)
        self.assertIn("부드러운 포크 남성", names)
        self.assertIn("청량 팝 여성", names)
        self.assertIn("몽환 로파이 남성", names)

    def test_instrumental_and_lock_tags_sanitization(self):
        project = {
            "title": "테스트 곡",
            "bpm": 116,
            "sections": [
                {
                    "name": "Intro",
                    "measures": 4,
                    "lines": [{"text": "(피아노 솔로 전주)"}]
                },
                {
                    "name": "Verse 1",
                    "measures": 8,
                    "lines": [
                        {"text": "[LOCK] 🔒 죽는 날까지 하늘을 우러러 (속삭이듯)"},
                        {"text": "(기타 간주)"},
                        {"text": "한 점 부끄럼이 없기를"}
                    ]
                },
                {
                    "name": "Interlude",
                    "measures": 4,
                    "lines": [{"text": "（은은한 첼로 선율）"}]
                }
            ]
        }
        res = self.client.post("/api/render-vocal", json={"project": project, "preset_id": "preset_sunhi"})
        self.assertEqual(res.status_code, 200)
        clips = res.json()["clips"]
        # Intro and Interlude should be skipped because they are pure stage directions
        self.assertEqual(len(clips), 1)
        self.assertEqual(clips[0]["section_name"], "Verse 1")
        # Verbal lyrics should not contain LOCK or parenthesis directions
        self.assertNotIn("LOCK", clips[0]["lyrics"])
        self.assertNotIn("🔒", clips[0]["lyrics"])
        self.assertNotIn("속삭이듯", clips[0]["lyrics"])
        self.assertNotIn("기타 간주", clips[0]["lyrics"])
        self.assertIn("죽는 날까지 하늘을 우러러", clips[0]["lyrics"])
        self.assertIn("한 점 부끄럼이 없기를", clips[0]["lyrics"])

    def test_vocal_meta_pre_svs_schema(self):
        project = compose_song(lyrics="[Verse 1]\n바람이 불어오는 곳\n그곳으로 가네", genre="folk", mood="calm")
        self.assertIn("vocal_meta", project)
        meta = project["vocal_meta"]
        self.assertEqual(meta["vocal_mode"], "guide_tts")
        self.assertEqual(meta["lyrics_revision"], 1)
        self.assertEqual(meta["melody_revision"], 1)
        self.assertFalse(meta["requires_rerender"])
        
        # Updating single line lyrics increments lyrics_revision & requires_rerender
        updated = composer.update_single_line_lyrics(project, "Verse 1", 1, "새로운 가사 한 줄")
        self.assertEqual(updated["vocal_meta"]["lyrics_revision"], 2)
        self.assertTrue(updated["vocal_meta"]["requires_rerender"])
        
        # Regenerating section increments melody_revision & requires_rerender
        regen = composer.regenerate_section(updated, "Verse 1", track_target="lead", modifier="energy_up")
        self.assertEqual(regen["vocal_meta"]["melody_revision"], 2)
        self.assertTrue(regen["vocal_meta"]["requires_rerender"])

    def test_lock_preservation_in_tuning_and_regeneration(self):
        lyrics = "[Verse 1]\n[LOCK] 🔒 별 헤는 밤 바람은 차고\n계절이 지나가는 하늘에는"
        project = compose_song(lyrics=lyrics, genre="ballad", mood="emotional")
        sec = project["sections"][0]
        self.assertIn("[LOCK]", sec["lines"][0]["text"])
        
        # Attempting to update a locked line should return unchanged project
        attempt_tune = composer.update_single_line_lyrics(project, "Verse 1", 0, "바꿔치기 시도 가사")
        self.assertEqual(attempt_tune["sections"][0]["lines"][0]["text"], "[LOCK] 🔒 별 헤는 밤 바람은 차고")
        
        # In regenerate_section, verify notes in locked line range are preserved
        active_ver = project.get("active_version", "A")
        initial_lead_notes = list(project["versions"][active_ver]["tracks"]["lead"]["notes"])
        m_per_l = sec["measures"] / 2.0
        locked_end_beat = (sec["start_measure"] + m_per_l) * 4.0
        locked_notes = [n for n in initial_lead_notes if n["time"] < locked_end_beat]
        
        # Regenerate section
        after_regen = composer.regenerate_section(project, "Verse 1", track_target="lead")
        regen_lead_notes = after_regen["versions"][active_ver]["tracks"]["lead"]["notes"]
        regen_locked_notes = [n for n in regen_lead_notes if n["time"] < locked_end_beat]
        
        # Pitches and times in locked line range should match exactly
        self.assertEqual(
            [(n["time"], n["pitch"]) for n in locked_notes],
            [(n["time"], n["pitch"]) for n in regen_locked_notes]
        )

    # --- Failure reporting -------------------------------------------------

    def _two_section_project(self):
        return {
            "title": "실패 테스트",
            "sections": [
                {"name": "Verse 1", "measures": 4, "lines": [{"text": "첫 번째 가사"}]},
                {"name": "Chorus", "measures": 4, "lines": [{"text": "두 번째 가사"}]},
            ],
        }

    def test_render_vocal_all_sections_fail_returns_502(self):
        self.mock_tts.side_effect = ConnectionError("Cannot connect to host")
        res = self.client.post("/api/render-vocal", json={"project": self._two_section_project()})
        self.assertEqual(res.status_code, 502)
        self.assertIn("인터넷 연결", res.json()["detail"])
        self.assertIn("Cannot connect to host", res.json()["detail"])

    def test_render_vocal_partial_failure_is_reported(self):
        async def flaky(text, **kwargs):
            if "두 번째" in text:
                raise ConnectionError("timeout")
            return FAKE_AUDIO

        self.mock_tts.side_effect = flaky
        res = self.client.post("/api/render-vocal", json={"project": self._two_section_project()})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["partial"])
        self.assertEqual(data["status"], "partial")
        self.assertEqual([c["section_name"] for c in data["clips"]], ["Verse 1"])
        self.assertEqual(data["errors"], [{"section_name": "Chorus", "error": "timeout"}])

    def test_render_vocal_no_lyrics_is_success_with_no_clips(self):
        project = {"sections": [{"name": "Intro", "measures": 4, "lines": [{"text": "(피아노 솔로)"}]}]}
        res = self.client.post("/api/render-vocal", json={"project": project})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["clips"], [])
        self.assertEqual(data["errors"], [])
        self.assertFalse(data["partial"])
        self.mock_tts.assert_not_called()


@unittest.skipUnless(
    os.environ.get("LYRICFLOW_LIVE_TTS") == "1",
    "Set LYRICFLOW_LIVE_TTS=1 to call the real edge-tts service (needs internet).",
)
class TestLiveEdgeTTS(unittest.TestCase):
    def test_real_synthesis_returns_audio(self):
        audio = asyncio.run(vocal_manager.synthesize_audio("테스트 음성입니다"))
        self.assertGreater(len(audio), 1000)


if __name__ == "__main__":
    unittest.main()
