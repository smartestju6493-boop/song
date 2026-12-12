"""
SongCanvas AI - Free-form Scene & Emotion Prompt Semantic Mapper
Parses natural language scene and emotional descriptions into structured
musical parameters, tension harmony recommendations, and synthesis instructions.
"""

import re
from typing import Dict, Any, List, Optional

class PromptSemanticMapper:
    def __init__(self):
        # Scene imagery dictionaries
        self.scene_keywords = {
            "비/비 내리는": ["비", "비가", "빗소리", "빗방울", "소나기", "젖은", "물기"],
            "오후/햇살": ["오후", "햇살", "햇빛", "따스한", "노을", "황혼", "해질녘"],
            "새벽/밤": ["새벽", "깊은 밤", "달빛", "별빛", "어둠", "자정", "침묵"],
            "계절/바람": ["봄", "여름", "가을", "겨울", "낙엽", "바람", "눈꽃", "꽃잎"],
            "거리/도시": ["아스팔트", "도로", "거리", "골목", "네온", "빌딩", "카페"],
            "자연/바다": ["바다", "파도", "모래사장", "숲", "들판", "호수", "강물", "언덕"],
        }

        # Emotion dictionaries
        self.emotion_keywords = {
            "설렘/풋풋함": ["설렘", "설레는", "수줍은", "첫사랑", "두근", "풋풋한", "미소"],
            "아련함/그리움": ["아련한", "그리움", "추억", "기억", "잊혀진", "회상", "머무는"],
            "쓸쓸함/슬픔": ["쓸쓸한", "외로운", "슬픈", "눈물", "이별", "차분한", "적막", "공허"],
            "따뜻함/위로": ["따뜻한", "포근한", "위로", "안식", "평화로운", "다정한", "안온한"],
            "벅참/희망": ["벅찬", "웅장한", "희망", "감동", "빛나는", "비상", "자유"],
            "질주/긴장": ["질주", "긴장", "에너지", "달리는", "속도", "심장", "비트"],
        }

        # Texture and instrument suggestions by mood
        self.texture_mappings = {
            "acoustic": ["맑은 어쿠스틱 기타", "얕은 리버브", "부드러운 피아노", "따뜻한 콘트라베이스"],
            "ballad": ["서정적인 그랜드 피아노", "풍성한 스트링 패드", "어쿠스틱 드럼 브러시"],
            "lofi": ["빈티지 웜 일렉트릭 피아노", "테이프 새츄레이션", "은은한 바이닐 텍스처"],
            "city_pop": ["그루비한 베이스라인", "반짝이는 FM 신스", "경쾌한 림샷"],
            "synthwave": ["아날로그 신디사이저 아르페지오", "80년대 게이트 리버브", "묵직한 808 킥"],
        }

    def parse_negative_tags(self, negative_input: Optional[str]) -> List[str]:
        """Extracts prohibited musical styles from negative prompt."""
        if not negative_input:
            return []
        tokens = [t.strip() for t in re.split(r"[,/|;]+", negative_input) if t.strip()]
        return tokens

    def map_prompt_to_music(
        self,
        prompt_text: str,
        negative_prompt: Optional[str] = None,
        overrides: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Transforms free-form Korean descriptive prompt into comprehensive music parameters.
        """
        text = prompt_text.strip()
        tokens = re.split(r"[\s,./?!]+", text)
        lower_text = text.lower()

        # 1. Scene Extraction
        detected_scenes = []
        for category, kws in self.scene_keywords.items():
            for kw in kws:
                if kw in lower_text:
                    detected_scenes.append(kw)
        detected_scenes = list(dict.fromkeys(detected_scenes))[:4]
        if not detected_scenes:
            detected_scenes = ["평온한 일상의 공간"]

        # 2. Emotion Extraction
        detected_emotions = []
        for category, kws in self.emotion_keywords.items():
            for kw in kws:
                if kw in lower_text:
                    detected_emotions.append(kw)
        detected_emotions = list(dict.fromkeys(detected_emotions))[:4]
        if not detected_emotions:
            detected_emotions = ["서정적인 감성"]

        # 3. Energy & Brightness calculation
        energy = 4 # default mid-gentle
        brightness = 0.6 # default slightly warm major

        if any(w in lower_text for w in ["질주", "신나는", "달리는", "강렬한", "빠른", "폭발"]):
            energy = 8
            brightness = 0.85
        elif any(w in lower_text for w in ["벅찬", "희망", "감동", "찬란한"]):
            energy = 7
            brightness = 0.8
        elif any(w in lower_text for w in ["설렘", "설레는", "수줍은", "햇살", "봄", "첫사랑"]):
            energy = 5
            brightness = 0.75
        elif any(w in lower_text for w in ["쓸쓸한", "슬픈", "눈물", "외로운", "이별", "어둠"]):
            energy = 2
            brightness = 0.3
        elif any(w in lower_text for w in ["나른한", "비", "새벽", "식어가는", "노을"]):
            energy = 3
            brightness = 0.45

        # 4. Genre & BPM Mapping
        if any(w in lower_text for w in ["신스팝", "네온", "시티팝", "드라이브"]):
            genre = "city_pop"
            base_bpm = 114
            tempo_range = [108, 122]
            scale_type = "major"
            harmony = ["maj7", "9th", "sus4"]
            vocal_delivery = "경쾌하고 그루브 있는 보컬"
            texture = self.texture_mappings["city_pop"]
        elif any(w in lower_text for w in ["신스웨이브", "레트로", "질주", "미드나잇"]):
            genre = "synthwave"
            base_bpm = 124
            tempo_range = [120, 132]
            scale_type = "minor"
            harmony = ["sus4", "add9"]
            vocal_delivery = "공간감 있는 에너지 보컬"
            texture = self.texture_mappings["synthwave"]
        elif any(w in lower_text for w in ["로파이", "lofi", "카페", "커피", "나른한", "비"]):
            genre = "lofi"
            base_bpm = 82
            tempo_range = [75, 88]
            scale_type = "major"
            harmony = ["maj7", "add9"]
            vocal_delivery = "편안하고 로우파이한 속삭임"
            texture = self.texture_mappings["lofi"]
        elif any(w in lower_text for w in ["발라드", "슬픈", "눈물", "이별", "고뇌", "통곡"]):
            genre = "ballad"
            base_bpm = 74
            tempo_range = [68, 82]
            scale_type = "minor" if brightness < 0.4 else "major"
            harmony = ["add9", "sus4", "maj7"]
            vocal_delivery = "호소력 짙고 감성적인 보컬"
            texture = self.texture_mappings["ballad"]
        else:
            # Default to acoustic pop (very suitable for poetry song adaptation)
            genre = "acoustic_pop"
            base_bpm = 94
            tempo_range = [88, 102]
            scale_type = "major"
            harmony = ["add9", "maj7"]
            vocal_delivery = "속삭이듯 가깝고 담백한 어쿠스틱 보컬"
            texture = self.texture_mappings["acoustic"]

        # 5. Key mapping
        if scale_type == "major":
            key_candidates = ["C", "G", "F", "D"]
            key = "C" if brightness >= 0.7 else ("F" if "비" in lower_text else "G")
        else:
            key_candidates = ["A", "D", "E"]
            key = "A" if brightness < 0.35 else "D"

        # 6. Parse negative tags
        negative_tags = self.parse_negative_tags(negative_prompt)
        # Filter out conflicting textures if negative tags match
        for neg in negative_tags:
            if "edm" in neg.lower() or "일렉" in neg.lower():
                texture = [t for t in texture if "신스" not in t]
            if "드럼" in neg.lower():
                texture.append("절제된 퍼커션 (스네어 최소화)")

        # 7. Apply overrides if specified
        if overrides:
            if overrides.get("genre"): genre = overrides["genre"]
            if overrides.get("bpm"): base_bpm = int(overrides["bpm"])
            if overrides.get("key"): key = overrides["key"]
            if overrides.get("scale_type"): scale_type = overrides["scale_type"]

        # 8. Formulate descriptive instruction summary
        scene_str = ", ".join(detected_scenes)
        emotion_str = ", ".join(detected_emotions)
        instruction_summary = (
            f"한국 시 노래화 편곡 지시: {scene_str}의 정경과 {emotion_str}의 감정을 "
            f"{genre}({base_bpm} BPM, {key} {scale_type})로 표현. "
            f"화성 텐션({', '.join(harmony)})과 {vocal_delivery} 중심 연출."
        )

        return {
            "scene": detected_scenes,
            "emotion": detected_emotions,
            "energy": energy,
            "brightness": brightness,
            "tempo_range": tempo_range,
            "suggested_bpm": base_bpm,
            "suggested_genre": genre,
            "suggested_key": key,
            "suggested_scale": scale_type,
            "texture": texture,
            "harmony": harmony,
            "vocal_delivery": vocal_delivery,
            "negative_tags": negative_tags,
            "instruction_summary": instruction_summary,
            "raw_prompt": text,
        }

# Singleton instance
prompt_mapper = PromptSemanticMapper()
