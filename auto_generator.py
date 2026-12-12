"""
LyricFlow AI - Auto Generator Engine (키워드 자동 생성 모드)
Detailed specification implementation:
2.1 Keyword Parser:
    - Splits by commas
    - Classifies tokens into Mood, Genre, BPM, Vocal, Instruments
2.2 Mapping Rules:
    - Keywords to genre, mood, bpm, vocal type, instruments
2.3 Title Candidates & Lyrics Draft:
    - 3 title candidates (e.g. "Summer Drive", "Neon Night", "City Breeze")
    - Lyrics breakdown: intro, verse, chorus, outro (target 8~10 syllables per line)
    - Output schema matching specification 3.2.
"""

import re
from typing import Dict, Any, List

class KeywordAutoGenerator:
    def __init__(self):
        # Keyword categories
        self.genre_dict = {
            "Synth-pop": ["신스팝", "synthpop", "synth-pop", "시티팝", "city pop", "네온"],
            "Ballad": ["발라드", "ballad", "이별", "슬픈", "눈물", "그리움", "애절"],
            "Acoustic Pop": ["어쿠스틱", "acoustic", "기타", "포크", "통기타", "봄날", "산책"],
            "Lofi Chill": ["로파이", "lofi", "chill", "칠", "노을", "카페", "커피"],
            "Synthwave": ["신스웨이브", "synthwave", "레트로", "질주", "미드나잇"],
            "R&B": ["알앤비", "r&b", "rnb", "그루브", "소울"],
            "Hip-hop": ["힙합", "hiphop", "비트", "트랩"],
        }

        self.mood_dict = {
            "몽환적": ["몽환", "몽환적", "아련한", "환상", "구름"],
            "설레는": ["설레는", "설렘", "두근", "청량한", "여름밤", "드라이브"],
            "밝은": ["밝은", "경쾌", "신나는", "화창한", "햇살"],
            "슬픈": ["슬픈", "이별", "눈물", "외로운", "쓸쓸한", "새벽"],
            "따뜻한": ["따뜻한", "포근한", "위로", "편안한"],
            "긴장감": ["질주", "긴장", "비트", "속도", "에너지"],
            "웅장한": ["웅장", "벅찬", "감동", "희망"],
        }

        self.instrument_dict = {
            "신스": ["신스", "synth", "신디사이저"],
            "808 드럼": ["808", "드럼", "비트"],
            "피아노": ["피아노", "piano", "건반"],
            "기타": ["기타", "guitar", "통기타", "일렉"],
            "베이스": ["베이스", "bass"],
            "오케스트라": ["오케스트라", "스트링", "현악"],
            "밴드": ["밴드", "드럼기타"],
        }

    def parse_keywords(self, raw_input: str) -> Dict[str, Any]:
        """Classify comma-separated tokens into musical categories."""
        tokens = [t.strip() for t in re.split(r"[,/|]+", raw_input) if t.strip()]
        full_text = " ".join(tokens).lower()

        parsed = {
            "mood": None,
            "genre": None,
            "bpm": None,
            "vocal": None,
            "instruments": [],
        }

        # 1. Detect Genre
        for g_name, kws in self.genre_dict.items():
            if any(kw in full_text for kw in kws):
                parsed["genre"] = g_name
                break
        if not parsed["genre"]:
            parsed["genre"] = "Synth-pop"

        # 2. Detect Mood
        for m_name, kws in self.mood_dict.items():
            if any(kw in full_text for kw in kws):
                parsed["mood"] = m_name
                break
        if not parsed["mood"]:
            parsed["mood"] = "몽환적"

        # 3. Detect BPM (number + bpm or words or genre defaults)
        bpm_match = re.search(r"(\d{2,3})\s*(?:bpm|비피엠)?", full_text)
        if bpm_match:
            val = int(bpm_match.group(1))
            if 50 <= val <= 220:
                parsed["bpm"] = val

        if not parsed["bpm"]:
            if any(w in full_text for w in ["빠름", "fast", "신나는", "질주"]):
                parsed["bpm"] = 124
            elif any(w in full_text for w in ["느림", "slow", "차분한", "잔잔한", "쓸쓸한", "새벽", "슬픈"]):
                parsed["bpm"] = 75
            elif parsed["genre"] == "Ballad":
                parsed["bpm"] = 75
            elif parsed["genre"] == "Lofi Chill":
                parsed["bpm"] = 80
            elif parsed["genre"] == "Acoustic Pop":
                parsed["bpm"] = 92
            elif parsed["genre"] == "Synthwave":
                parsed["bpm"] = 124
            else:
                parsed["bpm"] = 110 # default Synth-pop

        # 4. Detect Vocal
        if any(w in full_text for w in ["여성", "여자", "female"]):
            parsed["vocal"] = "female"
        elif any(w in full_text for w in ["남성", "남자", "male"]):
            parsed["vocal"] = "male"
        elif any(w in full_text for w in ["보컬 없음", "inst", "연주곡"]):
            parsed["vocal"] = "none"
        else:
            parsed["vocal"] = "female"

        # 5. Detect Instruments
        for inst_name, kws in self.instrument_dict.items():
            if any(kw in full_text for kw in kws):
                parsed["instruments"].append(inst_name)
        if not parsed["instruments"]:
            if parsed["genre"] == "Synth-pop":
                parsed["instruments"] = ["신스", "808 드럼"]
            elif parsed["genre"] == "Ballad":
                parsed["instruments"] = ["피아노", "스트링"]
            elif parsed["genre"] == "Acoustic Pop":
                parsed["instruments"] = ["어쿠스틱 기타", "피아노"]
            elif parsed["genre"] == "Lofi Chill":
                parsed["instruments"] = ["빈티지 EP", "로파이 드럼"]
            else:
                parsed["instruments"] = ["신스", "베이스", "드럼"]

        return parsed

    def generate_from_keywords(self, prompt_text: str) -> Dict[str, Any]:
        """
        Builds title candidates, settings, and lyrics matching API spec 3.2.
        """
        parsed = self.parse_keywords(prompt_text)
        genre = parsed["genre"]
        mood = parsed["mood"]
        bpm = parsed["bpm"]
        vocal = parsed["vocal"]
        instruments = parsed["instruments"]

        # Map to application internal genre ID
        genre_id_map = {
            "Synth-pop": "city_pop",
            "Ballad": "ballad",
            "Acoustic Pop": "acoustic_pop",
            "Lofi Chill": "lofi",
            "Synthwave": "synthwave",
            "R&B": "city_pop",
            "Hip-hop": "lofi",
        }
        app_genre_id = genre_id_map.get(genre, "city_pop")

        # Title candidates based on genre/mood
        title_map = {
            "Synth-pop": ["Summer Drive", "Neon Night", "City Breeze"],
            "Ballad": ["새벽 세 시의 기억", "머물지 못한 시간", "아련한 이름"],
            "Acoustic Pop": ["햇살 스케치", "너와 걷는 오후", "따스한 커피 한 잔"],
            "Lofi Chill": ["노을빛 창가", "식어가는 라떼", "비 내리는 방"],
            "Synthwave": ["미드나잇 러너", "네온 시티의 지평선", "붉은 헤드라이트"],
        }
        title_candidates = title_map.get(genre, ["Summer Drive", "Neon Night", "City Breeze"])

        # Structured section lyrics (intro, verse, chorus, outro)
        lyrics_templates = {
            "Synth-pop": {
                "intro": "네온 사인이 번져가는 밤",
                "verse": "창가에 기대어 널 기다려\n여름 바람이 살며시 스쳐가",
                "chorus": "달려가 저 끝까지 멈추지 마\n우리만의 찬란한 드라이브",
                "outro": "아침이 오기 전까지 영원히"
            },
            "Ballad": {
                "intro": "조용히 내려앉는 새벽의 공기",
                "verse": "너의 흔적을 천천히 정리해\n닫혀진 기억 속에 머무는 얼굴",
                "chorus": "우리가 나눈 그 계절의 노래\n여전히 내 귓가에 맴돌고 있어",
                "outro": "안녕 나의 소중했던 그날들"
            },
            "Acoustic Pop": {
                "intro": "창문 틈으로 스며드는 아침 햇살",
                "verse": "작은 발걸음 맞춰 걸어가는 길\n불어오는 바람이 기분 좋은 날",
                "chorus": "푸른 하늘 아래 울리는 멜로디\n너와 함께라면 매일이 눈부셔",
                "outro": "너와 함께 걷는 이 길 끝까지"
            },
            "Lofi Chill": {
                "intro": "창밖엔 부슬부슬 내리는 빗소리",
                "verse": "식어가는 커피잔을 바라보며\n조용히 흘러가는 시간 속에 머물러",
                "chorus": "천천히 흩어지는 오후의 노을처럼\n마음속에 스며드는 따뜻한 기억",
                "outro": "잠시 쉬어가도 괜찮은 오늘"
            },
            "Synthwave": {
                "intro": "어둠이 짙게 깔린 텅 빈 도로",
                "verse": "헤드라이트 빛만 길을 가르고\n심장은 묵직한 비트에 맞춰 뛰어",
                "chorus": "질주하는 이 밤의 미드나잇\n붉게 타오르는 지평선 너머로",
                "outro": "새벽의 끝이 보일 때까지"
            }
        }

        sec_lyrics = lyrics_templates.get(genre, lyrics_templates["Synth-pop"])

        # Formatted string version with tags for editor loading
        formatted_lyrics = f"""[Intro]
{sec_lyrics['intro']}

[Verse 1]
{sec_lyrics['verse']}

[Chorus]
{sec_lyrics['chorus']}

[Outro]
{sec_lyrics['outro']}"""

        mood_id_map = {
            "몽환적": "dreamy",
            "설레는": "bright",
            "밝은": "bright",
            "슬픈": "emotional",
            "따뜻한": "emotional",
            "긴장감": "tense",
            "웅장한": "grand",
        }
        app_mood_id = mood_id_map.get(mood, "emotional")

        return {
            "title_candidates": title_candidates,
            "chosen_title": title_candidates[0],
            "settings": {
                "mood": mood,
                "genre": genre,
                "app_genre_id": app_genre_id,
                "app_mood_id": app_mood_id,
                "bpm": bpm,
                "vocal": vocal,
                "instruments": instruments,
                "key": "C" if genre in ("Acoustic Pop", "Synth-pop") else ("F" if genre == "Lofi Chill" else "A"),
                "scale_type": "major" if genre not in ("Ballad", "Synthwave") else "minor",
            },
            # Top-level convenience keys
            "genre": app_genre_id,
            "mood": app_mood_id,
            "bpm": bpm,
            "vocal_range": vocal,
            "key": "C" if genre in ("Acoustic Pop", "Synth-pop") else ("F" if genre == "Lofi Chill" else "A"),
            "scale_type": "major" if genre not in ("Ballad", "Synthwave") else "minor",
            "lyrics": sec_lyrics,
            "formatted_lyrics": formatted_lyrics,
        }


