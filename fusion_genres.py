"""
LyricFlow AI - Modern genre definitions for the fusion rebirth (현대 장르 정의)

Chord progressions are written as major-scale degrees of the song's "do"
(0=I, 1=ii, 2=iii, 3=IV, 4=V, 5=vi). Minor-mood songs centre on la (vi).
Melodies use the Korean/pop shared pentatonic (도 레 미 솔 라); 국악 colour
comes from 시김새 (요성·꺾기) and the 국악기 theme track.
"""

from typing import Any, Dict

MAJOR_STEPS = [0, 2, 4, 5, 7, 9, 11]
PENTATONIC = [0, 2, 4, 7, 9]  # do re mi sol la (relative to do)

GENRES: Dict[str, Dict[str, Any]] = {
    "ballad_ost": {
        "name": "발라드·OST",
        "short": "발라드",
        "bpm": 72,
        "grid": 0.5,
        "syllables_per_beat": 1.7,
        "hold": 2.0,
        "swing": 0.0,
        "seventh": False,
        "key_shift": 0,
        "final_chorus_modulation": 2,
        "instruments": {"lead": "voice", "chords": "piano", "bass": "bass_finger", "drums": "kit_ballad", "gugak": "daegeum"},
        "track_names": {"lead": "보컬", "chords": "피아노", "bass": "베이스", "drums": "드럼", "gugak": "대금"},
        "progressions": {
            "major": {"verse": [0, 4, 5, 2, 3, 0, 1, 4], "pre": [3, 4, 2, 5, 1, 4], "chorus": [3, 4, 2, 5, 1, 4, 0, 0], "bridge": [5, 3, 0, 4]},
            "minor": {"verse": [5, 3, 0, 4], "pre": [3, 4, 2, 5], "chorus": [3, 4, 2, 5, 3, 4, 5, 5], "bridge": [1, 4, 0, 5]},
        },
        "ornament": {"yoseong_min_beats": 1.5, "yoseong_depth": 0.5, "rate": 5.0, "kkeokgi_prob": 0.5, "grace_prob": 0.3},
        "direction": "피아노 발라드 위에 대금이 주제 선율을 열고 닫는 드라마 OST 스타일. 마지막 후렴에서 키를 올려 감정을 끌어올립니다.",
        "recommended_use": "감성 영상, 드라마·다큐 OST, 낭송회 무대",
    },
    "indie_acoustic": {
        "name": "인디·어쿠스틱",
        "short": "어쿠스틱",
        "bpm": 92,
        "grid": 0.5,
        "syllables_per_beat": 2.0,
        "hold": 1.5,
        "swing": 0.0,
        "seventh": False,
        "key_shift": 2,
        "final_chorus_modulation": 0,
        "instruments": {"lead": "voice", "chords": "guitar", "bass": "bass_finger", "drums": "kit_indie", "gugak": "gayageum"},
        "track_names": {"lead": "보컬", "chords": "어쿠스틱 기타", "bass": "베이스", "drums": "드럼·셰이커", "gugak": "가야금"},
        "progressions": {
            "major": {"verse": [0, 3, 5, 4], "pre": [3, 4, 3, 4], "chorus": [3, 0, 4, 5], "bridge": [5, 3, 0, 4]},
            "minor": {"verse": [5, 3, 0, 4], "pre": [3, 4, 3, 4], "chorus": [5, 3, 0, 4], "bridge": [3, 4, 2, 5]},
        },
        "ornament": {"yoseong_min_beats": 2.0, "yoseong_depth": 0.35, "rate": 5.2, "kkeokgi_prob": 0.3, "grace_prob": 0.15},
        "direction": "핑거스타일 기타와 가야금이 서로 말을 주고받는 담백한 인디 포크. 시의 풍경을 그대로 살립니다.",
        "recommended_use": "브이로그·여행 영상, 카페 공연, 버스킹",
    },
    "kpop_fusion": {
        "name": "K-pop 퓨전",
        "short": "K-pop",
        "bpm": 118,
        "grid": 0.25,
        "syllables_per_beat": 2.6,
        "hold": 1.0,
        "swing": 0.0,
        "seventh": False,
        "key_shift": -1,
        "final_chorus_modulation": 0,
        "instruments": {"lead": "voice", "chords": "synth_keys", "bass": "bass_synth", "drums": "kit_kpop", "gugak": "haegeum"},
        "track_names": {"lead": "보컬", "chords": "신스", "bass": "신스 베이스", "drums": "비트·장구", "gugak": "해금"},
        "progressions": {
            "major": {"verse": [5, 3, 0, 4], "pre": [3, 4, 2, 5], "chorus": [5, 3, 0, 4], "bridge": [3, 4, 2, 5]},
            "minor": {"verse": [5, 5, 3, 4], "pre": [3, 4, 2, 5], "chorus": [5, 3, 0, 4], "bridge": [3, 4, 5, 5]},
        },
        "ornament": {"yoseong_min_beats": 1.0, "yoseong_depth": 0.5, "rate": 5.6, "kkeokgi_prob": 0.55, "grace_prob": 0.35},
        "direction": "신스 베이스와 4비트 킥 위에 장구가 엇박으로 얹히고, 해금이 훅을 함께 부르는 퓨전 댄스. 간주는 해금 훅 드롭.",
        "recommended_use": "숏폼·챌린지, 무대 퍼포먼스, 홍보 영상",
    },
    "hiphop_lofi": {
        "name": "힙합·로파이",
        "short": "로파이",
        "bpm": 84,
        "grid": 0.25,
        "syllables_per_beat": 2.2,
        "hold": 1.0,
        "swing": 0.08,
        "seventh": True,
        "key_shift": -2,
        "final_chorus_modulation": 0,
        "rap_verses": True,
        "instruments": {"lead": "voice", "chords": "epiano", "bass": "bass_upright", "drums": "kit_lofi", "gugak": "gayageum"},
        "track_names": {"lead": "보컬·랩", "chords": "로즈 피아노", "bass": "베이스", "drums": "붐뱁 비트", "gugak": "가야금 루프"},
        "progressions": {
            "major": {"verse": [1, 4, 0, 5], "pre": [3, 4, 3, 4], "chorus": [3, 2, 1, 4], "bridge": [3, 4, 2, 5]},
            "minor": {"verse": [5, 1, 4, 0], "pre": [3, 4, 3, 4], "chorus": [3, 2, 5, 5], "bridge": [1, 4, 0, 5]},
        },
        "ornament": {"yoseong_min_beats": 1.5, "yoseong_depth": 0.35, "rate": 4.8, "kkeokgi_prob": 0.35, "grace_prob": 0.1},
        "direction": "원문 벌스는 붐뱁 비트 위에서 랩처럼 읊고, 현대어 훅은 노래합니다. 가야금 루프가 샘플처럼 깔립니다.",
        "recommended_use": "공부·작업용 플레이리스트, 감성 숏폼, 시 낭독 콘텐츠",
    },
}

GM_PROGRAMS_MODERN = {
    "piano": 0,
    "epiano": 4,
    "guitar": 25,
    "synth_keys": 81,
    "bass_finger": 33,
    "bass_synth": 38,
    "bass_upright": 32,
}

VARIATIONS = [
    {"id": "melody", "name": "새 훅 선율", "description": "같은 장르·가사로 후렴 멜로디를 새로 씁니다."},
    {"id": "rhythm", "name": "리듬 변화", "description": "가사를 붙이는 리듬과 반주 패턴을 바꾸고 템포를 조금 올립니다."},
    {"id": "key", "name": "키·음역 변화", "description": "키를 바꾸고 선율의 음역을 달리해 분위기를 바꿉니다."},
]
