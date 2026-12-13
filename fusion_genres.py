"""
LyricFlow AI - Modern genre definitions for the fusion rebirth (현대 장르 정의)

Written in contemporary pop terms so the result does not fall into the trot
(뽕짝) formula. Trot is built from the major pentatonic (요나누키), dotted
"쿵짝" rhythms, root-fifth oom-pah bass and 꺾기 in the voice; here:
  * the voice uses the full 7-note scale with 9th / sus / maj7 colours,
  * rhythms are 16th-note phrases with pickups, syncopation and rests,
  * bass lines are sustained or step-wise (slash chords, 808), never root-fifth,
  * 국악 colour lives in the instruments (대금·해금·가야금 themes, 장구 accents),
    not in trot-style vocal bends.

Chords are written as Roman numerals relative to the song's "do":
  "IVmaj7", "V/3" (first inversion: G/B in C), "vi7", "Vsus4", "Iadd9", "ii9" ...
Minor-centred songs simply live around vi (natural minor).
"""

from typing import Any, Dict

MAJOR_STEPS = [0, 2, 4, 5, 7, 9, 11]
PENTATONIC = [0, 2, 4, 7, 9]  # used by the 국악기 lines (도 레 미 솔 라)

# Listener preference from feedback (발라드 > 힙합 > K-pop > 어쿠스틱), added to the
# mood-fit score so close calls follow this taste.
USER_GENRE_PRIOR = {"ballad_ost": 6, "hiphop_lofi": 4, "kpop_fusion": 2, "indie_acoustic": 0}

GENRES: Dict[str, Dict[str, Any]] = {
    "ballad_ost": {
        "name": "발라드·OST",
        "short": "발라드",
        "bpm": 70,
        "mode_pref": "poem",
        "swing": 0.0,
        "key_shift": 0,
        "final_chorus_modulation": 1,
        "instruments": {"lead": "voice", "chords": "piano", "bass": "bass_finger", "drums": "kit_ballad", "gugak": "daegeum"},
        "track_names": {"lead": "보컬", "chords": "피아노·스트링", "bass": "베이스", "drums": "드럼", "gugak": "대금"},
        "progressions": {
            "major": {
                "verse": ["Iadd9", "V/3", "vi7", "iii/3", "IVmaj7", "I/3", "ii7", "Vsus4"],
                "pre": ["IVmaj7", "V", "iii7", "vi7", "ii7", "Vsus4"],
                "chorus": ["IVmaj7", "V", "iii7", "vi7", "ii7", "V", "Iadd9", "Iadd9"],
                "bridge": ["vi7", "V/3", "IVmaj7", "Vsus4"],
            },
            "minor": {
                "verse": ["vi7", "IVmaj7", "Iadd9", "V", "vi7", "V/3", "IVmaj7", "Vsus4"],
                "pre": ["ii7", "iii7", "IVmaj7", "Vsus4"],
                "chorus": ["IVmaj7", "V", "iii7", "vi7", "IVmaj7", "V", "vi7", "vi7"],
                "bridge": ["IVmaj7", "I/3", "ii7", "Vsus4"],
            },
        },
        "melody": {
            "verse_center": 2, "chorus_center": 6, "repeat_prob": 0.22,
            "cells": "ballad", "rest_choices": [0, 0, 0.5],
            "start_choices": {"verse": [0.5, 1.0, 0.5], "chorus": [0, 0.5], "pre": [0.5], "bridge": [0.5, 1.0]},
            "hold": {"verse": 1.5, "pre": 1.5, "chorus": 2.5, "bridge": 2.0},
            "appoggiatura_prob": 0.35, "run_prob": 0.25, "scoop_prob": 0.35,
            "vibrato": {"min_beats": 1.5, "depth": 0.28, "rate": 5.4, "onset": 0.55},
        },
        "direction": "피아노와 스트링 위로 대금이 주제를 열고 닫는 드라마 OST 발라드. 베이스가 한 음씩 내려가는 진행, 하프타임 드럼, 마지막 후렴 키 올림.",
        "recommended_use": "감성 영상, 드라마·다큐 OST, 낭송회 무대",
    },
    "hiphop_lofi": {
        "name": "힙합·R&B",
        "short": "힙합",
        "bpm": 84,
        "mode_pref": "minor",
        "swing": 0.08,
        "key_shift": -2,
        "final_chorus_modulation": 0,
        "rap_verses": True,
        "instruments": {"lead": "voice", "chords": "epiano", "bass": "bass_808", "drums": "kit_lofi", "gugak": "gayageum"},
        "track_names": {"lead": "보컬·랩", "chords": "로즈 피아노", "bass": "808 베이스", "drums": "붐뱁 비트", "gugak": "가야금 루프"},
        "progressions": {
            "major": {"verse": ["ii9", "V9", "Imaj7", "vi9"], "pre": ["IVmaj7", "V9"], "chorus": ["IVmaj7", "iii7", "vi9", "V9"], "bridge": ["IVmaj7", "V9", "iii7", "vi9"]},
            "minor": {"verse": ["vi9", "ii9", "IVmaj7", "iii7"], "pre": ["ii9", "Vsus4"], "chorus": ["IVmaj7", "iii7", "vi9", "vi9"], "bridge": ["IVmaj7", "V9", "iii7", "vi9"]},
        },
        "melody": {
            "verse_center": 1, "chorus_center": 5, "repeat_prob": 0.3,
            "cells": "rnb", "rest_choices": [0, 0.25, 0.5],
            "start_choices": {"verse": [0, 0.25], "chorus": [0.5, 0, 0.25], "pre": [0.5], "bridge": [0.5]},
            "hold": {"verse": 0.5, "pre": 1.5, "chorus": 1.5, "bridge": 1.5},
            "appoggiatura_prob": 0.15, "run_prob": 0.45, "scoop_prob": 0.4,
            "vibrato": {"min_beats": 1.5, "depth": 0.22, "rate": 5.8, "onset": 0.6},
        },
        "direction": "원문 대신 현대어 벌스를 붐뱁 비트 위에서 랩으로, 훅은 R&B 보컬로. 9화음 로즈와 808, 가야금 루프가 샘플처럼 깔립니다.",
        "recommended_use": "공부·작업용 플레이리스트, 감성 숏폼, 시 낭독 콘텐츠",
    },
    "kpop_fusion": {
        "name": "K-pop 퓨전",
        "short": "K-pop",
        "bpm": 116,
        "mode_pref": "minor",
        "swing": 0.0,
        "key_shift": -1,
        "final_chorus_modulation": 0,
        "instruments": {"lead": "voice", "chords": "synth_keys", "bass": "bass_synth", "drums": "kit_kpop", "gugak": "haegeum"},
        "track_names": {"lead": "보컬", "chords": "신스", "bass": "신스 베이스", "drums": "비트·장구", "gugak": "해금"},
        "progressions": {
            "major": {"verse": ["vi", "IV", "I", "V"], "pre": ["IV", "V", "iii7", "vi"], "chorus": ["IV", "V", "vi", "I"], "bridge": ["IVmaj7", "V", "vi", "vi"]},
            "minor": {"verse": ["vi", "IV", "I", "V"], "pre": ["IV", "V", "iii7", "vi"], "chorus": ["vi", "IV", "I", "V"], "bridge": ["IVmaj7", "V", "vi", "vi"]},
        },
        "melody": {
            "verse_center": 2, "chorus_center": 5, "repeat_prob": 0.4,
            "cells": "kpop", "rest_choices": [0, 0.25, 0.25, 0.5],
            "start_choices": {"verse": [0, 0.25, 0.5], "chorus": [0, 0.5], "pre": [0.5], "bridge": [0.5]},
            "hold": {"verse": 1.0, "pre": 1.0, "chorus": 1.5, "bridge": 1.5},
            "appoggiatura_prob": 0.1, "run_prob": 0.15, "scoop_prob": 0.3,
            "vibrato": {"min_beats": 1.5, "depth": 0.2, "rate": 5.8, "onset": 0.6},
        },
        "direction": "마이너 신스 팝 위에 해금 훅이 반복되고, 장구는 빌드업과 간주 드롭에서 터집니다.",
        "recommended_use": "숏폼·챌린지, 무대 퍼포먼스, 홍보 영상",
    },
    "indie_acoustic": {
        "name": "인디·어쿠스틱",
        "short": "어쿠스틱",
        "bpm": 88,
        "mode_pref": "poem",
        "swing": 0.0,
        "key_shift": 2,
        "final_chorus_modulation": 0,
        "instruments": {"lead": "voice", "chords": "guitar", "bass": "bass_finger", "drums": "kit_indie", "gugak": "gayageum"},
        "track_names": {"lead": "보컬", "chords": "어쿠스틱 기타", "bass": "베이스", "drums": "드럼·셰이커", "gugak": "가야금"},
        "progressions": {
            "major": {"verse": ["Imaj7", "IVmaj7", "vi7", "Vsus4"], "pre": ["ii7", "Vsus4"], "chorus": ["IVadd9", "I/3", "V", "vi7"], "bridge": ["vi7", "IVmaj7", "Iadd9", "V"]},
            "minor": {"verse": ["vi7", "IVmaj7", "Imaj7", "Vsus4"], "pre": ["ii7", "Vsus4"], "chorus": ["IVadd9", "V", "vi7", "I/3"], "bridge": ["IVmaj7", "V", "iii7", "vi7"]},
        },
        "melody": {
            "verse_center": 2, "chorus_center": 5, "repeat_prob": 0.3,
            "cells": "acoustic", "rest_choices": [0, 0, 0.5],
            "start_choices": {"verse": [0.5, 0], "chorus": [0, 0.5], "pre": [0.5], "bridge": [0.5]},
            "hold": {"verse": 1.5, "pre": 1.5, "chorus": 2.0, "bridge": 2.0},
            "appoggiatura_prob": 0.2, "run_prob": 0.1, "scoop_prob": 0.2,
            "vibrato": {"min_beats": 2.0, "depth": 0.2, "rate": 5.4, "onset": 0.6},
        },
        "direction": "maj7·add9 핑거스타일 기타와 가야금이 서로 말을 주고받는 담백한 인디 포크.",
        "recommended_use": "브이로그·여행 영상, 카페 공연, 버스킹",
    },
}

# Rhythm cells (durations in beats) per syllable count, per style.
# The last value of every cell is the foot-final (longer) syllable.
RHYTHM_CELLS = {
    "ballad": {
        1: [[1.0], [1.5], [2.0]],
        2: [[0.5, 1.0], [0.5, 1.5], [0.25, 0.75], [0.5, 0.5]],
        3: [[0.5, 0.5, 1.0], [0.25, 0.25, 1.0], [0.5, 0.25, 0.75], [0.5, 0.5, 1.5]],
        4: [[0.5, 0.5, 0.5, 1.0], [0.25, 0.25, 0.5, 1.0], [0.5, 0.25, 0.25, 1.0], [0.25, 0.25, 0.25, 0.75]],
        5: [[0.25, 0.25, 0.5, 0.5, 1.0], [0.5, 0.25, 0.25, 0.5, 1.0], [0.25, 0.25, 0.25, 0.25, 1.0]],
    },
    "rnb": {
        1: [[0.75], [1.0], [0.5]],
        2: [[0.25, 0.75], [0.5, 0.5], [0.25, 0.5], [0.5, 1.0]],
        3: [[0.25, 0.25, 0.5], [0.25, 0.5, 0.75], [0.5, 0.25, 0.75], [1 / 3, 1 / 3, 1 / 3]],
        4: [[0.25, 0.25, 0.25, 0.75], [0.25, 0.25, 0.5, 0.5], [1 / 3, 1 / 3, 1 / 3, 0.5]],
        5: [[0.25, 0.25, 0.25, 0.25, 0.5], [0.25, 0.25, 0.5, 0.25, 0.75]],
    },
    "kpop": {
        1: [[0.5], [0.75], [1.0]],
        2: [[0.25, 0.75], [0.5, 0.5], [0.25, 0.25], [0.5, 1.0]],
        3: [[0.25, 0.25, 0.5], [0.5, 0.25, 0.75], [0.25, 0.5, 0.75], [0.25, 0.25, 1.0]],
        4: [[0.25, 0.25, 0.25, 0.75], [0.5, 0.25, 0.25, 0.5], [0.25, 0.25, 0.5, 1.0]],
        5: [[0.25, 0.25, 0.25, 0.25, 0.5], [0.25, 0.25, 0.5, 0.25, 0.75]],
    },
    "acoustic": {
        1: [[1.0], [1.5]],
        2: [[0.5, 1.0], [0.5, 0.5], [0.25, 0.75]],
        3: [[0.5, 0.5, 1.0], [0.5, 0.25, 0.75], [0.25, 0.25, 1.0]],
        4: [[0.5, 0.5, 0.5, 1.0], [0.25, 0.25, 0.5, 1.0], [0.5, 0.25, 0.25, 1.0]],
        5: [[0.25, 0.25, 0.5, 0.5, 1.0], [0.5, 0.25, 0.25, 0.5, 1.0]],
    },
}

GM_PROGRAMS_MODERN = {
    "piano": 0,
    "epiano": 4,
    "guitar": 25,
    "synth_keys": 81,
    "strings": 48,
    "pad": 89,
    "bass_finger": 33,
    "bass_synth": 38,
    "bass_upright": 32,
    "bass_808": 38,
}

VARIATIONS = [
    {"id": "melody", "name": "새 훅 선율", "description": "같은 장르·가사로 후렴 멜로디를 새로 씁니다."},
    {"id": "rhythm", "name": "리듬 변화", "description": "가사를 붙이는 리듬과 반주 패턴을 바꾸고 템포를 조금 올립니다."},
    {"id": "key", "name": "키·음역 변화", "description": "키를 바꾸고 선율의 음역을 달리해 분위기를 바꿉니다."},
]
