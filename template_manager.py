"""
LyricFlow AI - Song Structure Template Manager
Provides CRUD, duplication, and lyrics scaffolding for both
poetry-specialized and contemporary song structure templates.
"""

import os
import json
import uuid
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

DEFAULT_TEMPLATES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates.json")
# Override with LYRICFLOW_TEMPLATES_FILE (e.g. so tests don't touch the real file).
TEMPLATES_FILE = os.environ.get("LYRICFLOW_TEMPLATES_FILE", DEFAULT_TEMPLATES_FILE)

try:
    with open(DEFAULT_TEMPLATES_FILE, "r", encoding="utf-8") as _f:
        DEFAULT_TEMPLATES = json.load(_f)
except Exception:
    DEFAULT_TEMPLATES = []


class TemplateManager:
    def __init__(self, storage_path: str = TEMPLATES_FILE):
        self.storage_path = storage_path
        self._ensure_storage()

    def _now_iso(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def _ensure_storage(self):
        # A new storage file starts from the bundled default templates.
        if not os.path.exists(self.storage_path):
            self._save_templates(json.loads(json.dumps(DEFAULT_TEMPLATES)))

    def _load_templates(self) -> List[Dict[str, Any]]:
        try:
            with open(self.storage_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[TemplateManager] Failed to load templates: {e}")
            return []

    def _save_templates(self, templates: List[Dict[str, Any]]) -> bool:
        try:
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(templates, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"[TemplateManager] Failed to save templates: {e}")
            return False

    def list_templates(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns all templates, optionally filtered by category (poetry, general)."""
        all_tpls = self._load_templates()
        if category:
            return [t for t in all_tpls if t.get("category") == category]
        return all_tpls

    def get_template(self, template_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single template by ID."""
        for tpl in self._load_templates():
            if tpl.get("id") == template_id:
                return tpl
        return None

    def create_template(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Creates a new user-defined template."""
        templates = self._load_templates()
        now = self._now_iso()
        
        tpl_id = data.get("id") or f"custom_{uuid.uuid4().hex[:8]}"
        new_tpl = {
            "id": tpl_id,
            "name": data.get("name", "새로운 곡 구조"),
            "category": data.get("category", "user"),
            "is_builtin": False,
            "description": data.get("description", "사용자 정의 곡 구조 템플릿"),
            "created_at": now,
            "updated_at": now,
            "sections": data.get("sections", [
                {"id": "sec_1", "name": "Verse 1", "type": "Verse", "bars": 8, "energy": 3, "lyric_mode": "preserve"},
                {"id": "sec_2", "name": "Chorus", "type": "Chorus", "bars": 8, "energy": 8, "lyric_mode": "repeat_core_phrase"}
            ])
        }
        
        templates.append(new_tpl)
        self._save_templates(templates)
        return new_tpl

    def update_template(self, template_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Updates an existing template. Built-in templates can be modified or custom saved."""
        templates = self._load_templates()
        target = None
        for tpl in templates:
            if tpl.get("id") == template_id:
                target = tpl
                break
        
        if not target:
            return None

        # Disallow changing is_builtin
        target["name"] = data.get("name", target["name"])
        target["description"] = data.get("description", target.get("description", ""))
        target["category"] = data.get("category", target.get("category", "user"))
        if "sections" in data:
            target["sections"] = data["sections"]
        target["updated_at"] = self._now_iso()

        self._save_templates(templates)
        return target

    def delete_template(self, template_id: str) -> bool:
        """Deletes a user-defined template. Prevents deletion of built-in templates."""
        templates = self._load_templates()
        initial_len = len(templates)
        
        filtered = []
        for tpl in templates:
            if tpl.get("id") == template_id:
                if tpl.get("is_builtin"):
                    # Cannot delete built-in template
                    return False
                continue
            filtered.append(tpl)
            
        if len(filtered) < initial_len:
            self._save_templates(filtered)
            return True
        return False

    def duplicate_template(self, template_id: str, new_name: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Duplicates an existing template (including built-ins) as a new user template."""
        orig = self.get_template(template_id)
        if not orig:
            return None

        dup_name = new_name or f"{orig['name']} (복제본)"
        dup_data = {
            "name": dup_name,
            "category": "user",
            "description": f"{orig.get('description', '')} (복제)",
            "sections": [dict(s) for s in orig.get("sections", [])]
        }
        return self.create_template(dup_data)

    def generate_lyrics_placeholder(self, template: Dict[str, Any]) -> str:
        """
        Generates structured lyrics placeholder text matching the template's sections.
        """
        lines = []
        for sec in template.get("sections", []):
            name = sec.get("name", "Verse")
            lyric_mode = sec.get("lyric_mode", "general")
            directive = sec.get("directive", "")
            
            lines.append(f"[{name}]")
            if lyric_mode == "instrumental":
                lines.append(f"({directive or '간주/연주 구간'})")
            elif lyric_mode == "spoken":
                lines.append(f"({directive or '낭독'} - 조용히 시의 구절을 읊는 부분)")
                lines.append("달빛이 스며드는 창가에 서서\n가만히 바람의 소리를 듣는다")
            elif lyric_mode == "repeat_core_phrase":
                lines.append("우리가 노래하는 이 계절의 끝에서\n영원히 변하지 않을 그대의 이름")
            else:
                lines.append("새벽이 찾아오는 고요한 길목에\n남겨진 발자국을 하나씩 따라 걸어가네")
            lines.append("") # blank line between sections

        return "\n".join(lines).strip()

# Singleton instance
template_manager = TemplateManager()
