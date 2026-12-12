"""
Vocal Presets Manager and AI Singing/Narration Synthesis Engine.
Provides built-in and user-custom voice presets, pitch/rate audio tuning,
and section-timed neural vocal rendering using edge-tts.
"""

import os
import re
import json
import base64
import logging
from typing import Dict, Any, List, Optional
import edge_tts

logger = logging.getLogger(__name__)

# Override with LYRICFLOW_VOCAL_PRESETS_FILE (e.g. so tests don't touch the real file).
PRESETS_FILE = os.environ.get(
    "LYRICFLOW_VOCAL_PRESETS_FILE",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "vocal_presets.json"),
)

class VocalManager:
    def __init__(self, presets_file: str = PRESETS_FILE):
        self.presets_file = presets_file
        self._ensure_file_exists()

    def _ensure_file_exists(self):
        if not os.path.exists(self.presets_file):
            default_data = {
                "built_in": [
                    {
                        "id": "preset_sunhi",
                        "name": "맑은 인디 여성",
                        "gender": "female",
                        "voice_id": "ko-KR-SunHiNeural",
                        "pitch_offset": 0,
                        "rate_offset": 0,
                        "description": "맑고 깨끗한 감성 여성 음색으로 어쿠스틱 팝과 인디 발라드에 적합"
                    },
                    {
                        "id": "preset_injoon",
                        "name": "깊은 저음 남성",
                        "gender": "male",
                        "voice_id": "ko-KR-InJoonNeural",
                        "pitch_offset": -8,
                        "rate_offset": -5,
                        "description": "묵직하고 따뜻한 중저음 남성 음색으로 시 낭독 및 모던록에 적합"
                    },
                    {
                        "id": "preset_hyunsu",
                        "name": "부드러운 포크 남성",
                        "gender": "male",
                        "voice_id": "ko-KR-HyunsuMultilingualNeural",
                        "pitch_offset": 0,
                        "rate_offset": 0,
                        "description": "부드럽고 귓가에 속삭이는 담백한 포크 및 어쿠스틱 음색"
                    },
                    {
                        "id": "preset_minseo",
                        "name": "청량 팝 여성",
                        "gender": "female",
                        "voice_id": "ko-KR-SunHiNeural",
                        "pitch_offset": 22,
                        "rate_offset": 5,
                        "description": "높고 맑게 뻗어나가는 청량한 시티팝 및 발라드 고음역 음색"
                    },
                    {
                        "id": "preset_doyun",
                        "name": "몽환 로파이 남성",
                        "gender": "male",
                        "voice_id": "ko-KR-InJoonNeural",
                        "pitch_offset": -18,
                        "rate_offset": -10,
                        "description": "깊은 울림과 느린 호흡의 몽환적 로파이 및 새벽 감성 음색"
                    }
                ],
                "custom": []
            }
            with open(self.presets_file, "w", encoding="utf-8") as f:
                json.dump(default_data, f, ensure_ascii=False, indent=2)

    def load_data(self) -> Dict[str, Any]:
        try:
            with open(self.presets_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"built_in": [], "custom": []}

    def save_data(self, data: Dict[str, Any]):
        with open(self.presets_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def get_all_presets(self) -> List[Dict[str, Any]]:
        data = self.load_data()
        presets = []
        for p in data.get("built_in", []):
            item = dict(p)
            item["is_builtin"] = True
            item["pitch_hz"] = item.get("pitch_offset", 0)
            item["rate_pct"] = item.get("rate_offset", 0)
            item["voice"] = item.get("voice_id", "ko-KR-SunHiNeural")
            presets.append(item)
        for p in data.get("custom", []):
            item = dict(p)
            item["is_builtin"] = False
            item["pitch_hz"] = item.get("pitch_offset", 0)
            item["rate_pct"] = item.get("rate_offset", 0)
            item["voice"] = item.get("voice_id", "ko-KR-SunHiNeural")
            presets.append(item)
        return presets

    def get_presets_dict(self) -> Dict[str, List[Dict[str, Any]]]:
        all_presets = self.get_all_presets()
        return {
            "built_in": [p for p in all_presets if p.get("is_builtin")],
            "custom": [p for p in all_presets if not p.get("is_builtin")]
        }

    def get_preset(self, preset_id: str) -> Optional[Dict[str, Any]]:
        for p in self.get_all_presets():
            if p["id"] == preset_id:
                return p
        return None

    def save_custom_preset(self, preset_data: Dict[str, Any]) -> Dict[str, Any]:
        data = self.load_data()
        custom = data.setdefault("custom", [])

        preset_id = preset_data.get("id")
        if not preset_id:
            import uuid
            preset_id = f"custom_vocal_{uuid.uuid4().hex[:8]}"

        name = preset_data.get("name", "나만의 보컬 스타일").strip()
        if not name:
            raise ValueError("프리셋 이름을 입력해 주세요.")

        # Ethical guideline: prevent impersonation or celebrity imitation names
        forbidden_keywords = ["아이유", "임영웅", "bts", "방탄", "정국", "지민", "뷔", "태연", "성시경", "박효신", "이선희", "조용필", "뉴진스", "에스파"]
        lower_name = name.lower().replace(" ", "")
        for kw in forbidden_keywords:
            if kw in lower_name:
                raise ValueError("타인, 유명인 또는 실존 인물의 성명을 모사한 프리셋 이름은 사용할 수 없습니다.")

        voice_id = preset_data.get("voice_id") or preset_data.get("voice", "ko-KR-SunHiNeural")
        pitch = int(preset_data.get("pitch_offset", preset_data.get("pitch_hz", 0)))
        rate = int(preset_data.get("rate_offset", preset_data.get("rate_pct", 0)))

        new_item = {
            "id": preset_id,
            "name": name,
            "gender": preset_data.get("gender", "female"),
            "voice_id": voice_id,
            "voice": voice_id,
            "pitch_offset": pitch,
            "pitch_hz": pitch,
            "rate_offset": rate,
            "rate_pct": rate,
            "description": preset_data.get("description", "사용자 정의 보컬 스타일 프리셋")
        }

        # Check if updating existing custom preset
        updated = False
        for i, item in enumerate(custom):
            if item["id"] == preset_id:
                custom[i] = new_item
                updated = True
                break

        if not updated:
            custom.append(new_item)

        self.save_data(data)
        new_item["is_builtin"] = False
        return new_item

    def delete_custom_preset(self, preset_id: str) -> bool:
        data = self.load_data()
        custom = data.get("custom", [])
        initial_len = len(custom)
        custom = [c for c in custom if c["id"] != preset_id]
        if len(custom) < initial_len:
            data["custom"] = custom
            self.save_data(data)
            return True
        return False

    async def synthesize_audio(
        self,
        text: str,
        voice_id: str = "ko-KR-SunHiNeural",
        pitch_offset: int = 0,
        rate_offset: int = 0
    ) -> bytes:
        """
        Synthesizes Korean text to MP3 audio bytes using edge-tts.
        """
        pitch_str = f"{pitch_offset:+d}Hz"
        rate_str = f"{rate_offset:+d}%"
        communicate = edge_tts.Communicate(
            text=text,
            voice=voice_id,
            pitch=pitch_str,
            rate=rate_str
        )
        audio_data = b""
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_data += chunk["data"]
        if not audio_data:
            raise RuntimeError("TTS 서버가 빈 오디오를 반환했습니다.")
        return audio_data

    async def render_vocal_for_project(
        self,
        project_data: Dict[str, Any],
        preset: Dict[str, Any]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Synthesizes vocal clips for each section in the project.

        Returns {"clips": [...], "errors": [...]}:
          - clips: start_beat, duration_beats, lyrics and base64 MP3 audio per section
          - errors: one entry per section whose synthesis failed (section_name, error)

        Note: this is spoken TTS placed at each section's start beat. It does not
        follow the melody's pitch or rhythm.
        """
        sections = project_data.get("sections", [])
        voice_id = preset.get("voice_id", "ko-KR-SunHiNeural")
        pitch_offset = preset.get("pitch_offset", 0)
        rate_offset = preset.get("rate_offset", 0)

        current_measure = 0
        clips = []
        errors = []

        for sec in sections:
            m_bars = sec.get("measures", 8)
            sec_name = sec.get("name", "Section")
            start_beat = current_measure * 4.0
            duration_beats = m_bars * 4.0

            # Extract clean lyrics lines
            raw_lines = sec.get("lines", [])
            clean_texts = []
            for line_obj in raw_lines:
                raw_text = line_obj.get("text", "") if isinstance(line_obj, dict) else str(line_obj)
                # 1. Remove bracketed tags like [LOCK], [Verse 1], [Chorus]
                t = re.sub(r"\[.*?\]", "", raw_text)
                t = t.replace("🔒", "").replace("[LOCK]", "")
                # 2. Remove parenthesized stage directions like (피아노 솔로), (은은한 첼로 선율), (속삭이듯)
                t = re.sub(r"\(.*?\)", "", t)
                t = re.sub(r"（.*?）", "", t)
                t = re.sub(r"\s+", " ", t).strip()
                # 3. Only keep lines that contain actual verbal content (letters/numbers/Hangul)
                if t and any(c.isalnum() for c in t):
                    clean_texts.append(t)

            if clean_texts:
                section_lyric_text = "  \n".join(clean_texts)
                try:
                    audio_bytes = await self.synthesize_audio(
                        text=section_lyric_text,
                        voice_id=voice_id,
                        pitch_offset=pitch_offset,
                        rate_offset=rate_offset
                    )
                    b64_audio = base64.b64encode(audio_bytes).decode("utf-8")
                    clips.append({
                        "section_name": sec_name,
                        "start_beat": start_beat,
                        "duration_beats": duration_beats,
                        "lyrics": section_lyric_text,
                        "audio_base64": b64_audio
                    })
                except Exception as e:
                    logger.warning("Vocal synthesis failed for section %s: %s", sec_name, e)
                    errors.append({"section_name": sec_name, "error": str(e)})

            current_measure += m_bars

        return {"clips": clips, "errors": errors}

vocal_manager = VocalManager()
