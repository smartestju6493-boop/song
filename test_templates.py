"""
Test suite for Template Manager and Template Endpoints in SongCanvas AI
"""

import unittest
import os
import json
import tempfile
from fastapi.testclient import TestClient
from template_manager import TemplateManager, DEFAULT_TEMPLATES
from main import app

class TestTemplateManager(unittest.TestCase):
    def setUp(self):
        # Create a temporary file for TemplateManager to isolate tests from templates.json
        self.temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".json", mode="w", encoding="utf-8")
        self.temp_file.write(json.dumps(DEFAULT_TEMPLATES, ensure_ascii=False, indent=2))
        self.temp_file.close()
        self.mgr = TemplateManager(storage_path=self.temp_file.name)

    def tearDown(self):
        if os.path.exists(self.temp_file.name):
            os.remove(self.temp_file.name)

    def test_load_default_templates(self):
        templates = self.mgr.list_templates()
        self.assertGreaterEqual(len(templates), 6)
        ids = [t["id"] for t in templates]
        self.assertIn("poetry_recitation", ids)
        self.assertIn("poetry_refrain", ids)
        self.assertIn("poetry_narrative", ids)
        self.assertIn("poetry_spoken_music", ids)
        self.assertIn("pop_standard", ids)
        self.assertIn("ballad_buildup", ids)

    def test_get_template_by_id(self):
        t = self.mgr.get_template("poetry_recitation")
        self.assertIsNotNone(t)
        self.assertEqual(t["name"], "시 원문 낭독형")
        self.assertTrue(t.get("is_builtin", False))

    def test_duplicate_template(self):
        dup = self.mgr.duplicate_template("poetry_refrain", new_name="내 후렴 템플릿")
        self.assertIsNotNone(dup)
        self.assertFalse(dup["is_builtin"])
        self.assertEqual(dup["name"], "내 후렴 템플릿")
        self.assertTrue(dup["id"].startswith("custom_"))

        # Verify it exists in all templates
        all_t = self.mgr.list_templates()
        found = any(t["id"] == dup["id"] for t in all_t)
        self.assertTrue(found)

    def test_add_and_delete_custom_template(self):
        new_data = {
            "name": "완전 새로운 구조",
            "category": "user",
            "description": "커스텀 테스트 템플릿",
            "sections": [
                {"id": "sec_1", "name": "Intro", "type": "Intro", "bars": 4, "energy": 2, "lyric_mode": "spoken"},
                {"id": "sec_2", "name": "Verse", "type": "Verse", "bars": 8, "energy": 4, "lyric_mode": "preserve"}
            ]
        }
        created = self.mgr.create_template(new_data)
        self.assertIsNotNone(created)
        created_id = created["id"]
        self.assertTrue(created_id.startswith("custom_"))

        # Delete it
        deleted = self.mgr.delete_template(created_id)
        self.assertTrue(deleted)
        self.assertIsNone(self.mgr.get_template(created_id))

    def test_prevent_deleting_builtin_template(self):
        result = self.mgr.delete_template("poetry_recitation")
        self.assertFalse(result)
        self.assertIsNotNone(self.mgr.get_template("poetry_recitation"))

    def test_placeholder_lyrics_generation(self):
        t = self.mgr.get_template("poetry_recitation")
        lyrics = self.mgr.generate_lyrics_placeholder(t)
        self.assertIn("[Intro]", lyrics)
        self.assertIn("[Verse 1]", lyrics)
        self.assertIn("[Outro]", lyrics)


class TestTemplateAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_get_templates(self):
        res = self.client.get("/api/templates")
        self.assertEqual(res.status_code, 200)
        templates = res.json()
        self.assertIsInstance(templates, list)
        self.assertGreaterEqual(len(templates), 6)

    def test_get_template_by_id(self):
        res = self.client.get("/api/templates/poetry_recitation")
        self.assertEqual(res.status_code, 200)
        t = res.json()
        self.assertEqual(t["id"], "poetry_recitation")

    def test_get_template_placeholder(self):
        res = self.client.get("/api/templates/poetry_recitation/placeholder")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("placeholder_lyrics", data)
        self.assertIn("[Intro]", data["placeholder_lyrics"])

    def test_create_update_delete_template_flow(self):
        # 1. Create
        create_payload = {
            "name": "API 테스트 템플릿",
            "category": "poetry",
            "description": "API를 통해 생성된 템플릿",
            "sections": [
                {"id": "s1", "name": "Verse", "type": "Verse", "bars": 8, "energy": 5, "lyric_mode": "preserve"}
            ]
        }
        res_create = self.client.post("/api/templates", json=create_payload)
        self.assertEqual(res_create.status_code, 200)
        created = res_create.json()
        template_id = created["id"]

        # 2. Update
        update_payload = {
            "name": "수정된 API 테스트 템플릿",
            "sections": [
                {"id": "s1", "name": "Verse 1", "type": "Verse", "bars": 4, "energy": 3, "lyric_mode": "preserve"},
                {"id": "s2", "name": "Chorus", "type": "Chorus", "bars": 8, "energy": 8, "lyric_mode": "repeat_core_phrase"}
            ]
        }
        res_update = self.client.put(f"/api/templates/{template_id}", json=update_payload)
        self.assertEqual(res_update.status_code, 200)
        updated = res_update.json()
        self.assertEqual(updated["name"], "수정된 API 테스트 템플릿")
        self.assertEqual(len(updated["sections"]), 2)

        # 3. Duplicate
        res_dup = self.client.post(f"/api/templates/{template_id}/duplicate")
        self.assertEqual(res_dup.status_code, 200)
        dup = res_dup.json()
        self.assertIn("(복제본)", dup["name"])

        # 4. Delete duplicated & created
        res_del1 = self.client.delete(f"/api/templates/{dup['id']}")
        self.assertEqual(res_del1.status_code, 200)
        res_del2 = self.client.delete(f"/api/templates/{template_id}")
        self.assertEqual(res_del2.status_code, 200)

    def test_cannot_delete_builtin_via_api(self):
        res = self.client.delete("/api/templates/poetry_recitation")
        self.assertEqual(res.status_code, 400)


if __name__ == "__main__":
    unittest.main()
