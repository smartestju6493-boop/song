"""
한국어 표준 발음 규칙 (노래용 간이판)

가사의 음절을 노래할 때 실제로 소리 나는 음절로 바꿉니다. 음절 수는 그대로입니다
(음표 하나 = 음절 하나). 받침이 다음 음절로 넘어가거나 바뀌기만 합니다.

  연음        산을 → 사늘, 읽어 → 일거, 좋아 → 조아
  구개음화    같이 → 가치, 굳이 → 구지
  격음화      축하 → 추카, 좋고 → 조코
  비음화      밥물 → 밤물, 국물 → 궁물
  유음화      신라 → 실라, 칼날 → 칼랄
  ㄹ의 비음화  종로 → 종노, 국립 → 궁닙
  경음화      학교 → 학꾜 (한 낱말 안에서만)
  받침 대표음  꽃 → 꼳, 닭 → 닥 (자음 앞이나 줄 끝)
  'ㅢ'        희망 → 히망, 나의 → 나에
"""

from typing import List, Optional, Sequence, Tuple

CHO = list("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ")
JUNG = list("ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ")
JONG = [""] + list("ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ")

# 받침 대표음 (음절 끝소리 규칙)
NEUTRAL = {
    "ㄱ": "ㄱ", "ㄲ": "ㄱ", "ㅋ": "ㄱ", "ㄳ": "ㄱ", "ㄺ": "ㄱ",
    "ㄴ": "ㄴ", "ㄵ": "ㄴ", "ㄶ": "ㄴ",
    "ㄷ": "ㄷ", "ㅅ": "ㄷ", "ㅆ": "ㄷ", "ㅈ": "ㄷ", "ㅊ": "ㄷ", "ㅌ": "ㄷ", "ㅎ": "ㄷ",
    "ㄹ": "ㄹ", "ㄼ": "ㄹ", "ㄽ": "ㄹ", "ㄾ": "ㄹ", "ㅀ": "ㄹ",
    "ㅁ": "ㅁ", "ㄻ": "ㅁ",
    "ㅂ": "ㅂ", "ㅍ": "ㅂ", "ㄿ": "ㅂ", "ㅄ": "ㅂ",
    "ㅇ": "ㅇ",
}
# 겹받침이 모음 앞에서 나뉘는 방식: (남는 받침, 넘어가는 자음)
SPLIT = {
    "ㄳ": ("ㄱ", "ㅆ"), "ㄵ": ("ㄴ", "ㅈ"), "ㄶ": ("", "ㄴ"), "ㄺ": ("ㄹ", "ㄱ"), "ㄻ": ("ㄹ", "ㅁ"),
    "ㄼ": ("ㄹ", "ㅂ"), "ㄽ": ("ㄹ", "ㅆ"), "ㄾ": ("ㄹ", "ㅌ"), "ㄿ": ("ㄹ", "ㅍ"), "ㅀ": ("", "ㄹ"),
    "ㅄ": ("ㅂ", "ㅆ"),
}
ASPIRATE = {"ㄱ": "ㅋ", "ㄷ": "ㅌ", "ㅂ": "ㅍ", "ㅈ": "ㅊ"}
TENSE = {"ㄱ": "ㄲ", "ㄷ": "ㄸ", "ㅂ": "ㅃ", "ㅅ": "ㅆ", "ㅈ": "ㅉ"}
NASAL = {"ㄱ": "ㅇ", "ㄷ": "ㄴ", "ㅂ": "ㅁ"}

SONORANT_CODAS = set("ㄴㄹㅁㅇ")
SONORANT_ONSETS = set("ㄴㄹㅁ")
GLIDE_VOWELS = set("ㅑㅒㅕㅖㅘㅙㅚㅛㅝㅞㅟㅠㅢ")


def split_syllable(ch: str) -> Optional[List[str]]:
    """'산' → ['ㅅ', 'ㅏ', 'ㄴ'];  한글 음절이 아니면 None."""
    if len(ch) != 1:
        return None
    code = ord(ch) - 0xAC00
    if not 0 <= code < 11172:
        return None
    return [CHO[code // 588], JUNG[(code % 588) // 28], JONG[code % 28]]


def join_syllable(cho: str, jung: str, jong: str = "") -> str:
    return chr(0xAC00 + CHO.index(cho) * 588 + JUNG.index(jung) * 28 + JONG.index(jong))


def _between(cur: List[str], nxt: List[str], same_word: bool) -> None:
    """앞 음절의 받침과 뒤 음절의 첫소리 사이의 규칙 (제자리에서 바꿈)."""
    coda, onset = cur[2], nxt[0]
    if not coda:
        return
    if onset == "ㅇ":  # 모음으로 시작 → 연음
        if coda == "ㅇ":
            return
        if not same_word:
            # 낱말 경계: 대표음으로 바꾼 뒤 넘김 (옷 안 → 오단)
            rep = NEUTRAL[coda]
            if rep == "ㅇ":
                return
            cur[2], nxt[0] = "", rep
        elif coda == "ㅎ":
            cur[2] = ""  # 좋아 → 조아
        elif coda in SPLIT:
            cur[2], nxt[0] = SPLIT[coda]
        else:
            cur[2], nxt[0] = "", coda
        # 구개음화: 굳이 → 구지, 같이 → 가치
        if nxt[1] == "ㅣ" and nxt[0] in ("ㄷ", "ㅌ"):
            nxt[0] = "ㅈ" if nxt[0] == "ㄷ" else "ㅊ"
        return

    # 격음화: ㅎ 받침 + ㄱㄷㅈ → ㅋㅌㅊ (좋고 → 조코), ㅎ + ㅅ → ㅆ, ㅎ + ㄴ → ㄴㄴ
    if coda in ("ㅎ", "ㄶ", "ㅀ"):
        keep = {"ㅎ": "", "ㄶ": "ㄴ", "ㅀ": "ㄹ"}[coda]
        if onset in ASPIRATE:
            cur[2], nxt[0] = keep, ASPIRATE[onset]
            return
        if onset == "ㅅ":
            cur[2], nxt[0] = keep, "ㅆ"
            return
        if onset == "ㄴ":
            cur[2] = keep or "ㄴ"
            if keep == "ㄹ":
                nxt[0] = "ㄹ"
            return
    # 격음화: ㄱㄷㅂㅈ 받침 + ㅎ → ㅋㅌㅍㅊ (축하 → 추카)
    if onset == "ㅎ" and NEUTRAL.get(coda) in ("ㄱ", "ㄷ", "ㅂ"):
        keep = {"ㄺ": "ㄹ", "ㄼ": "ㄹ", "ㄵ": "ㄴ"}.get(coda, "")
        src = {"ㄺ": "ㄱ", "ㄼ": "ㅂ", "ㄵ": "ㅈ", "ㅈ": "ㅈ", "ㅊ": "ㅈ"}.get(coda, NEUTRAL[coda])
        cur[2], nxt[0] = keep, ASPIRATE[src]
        if nxt[1] == "ㅣ" and nxt[0] == "ㅌ":
            nxt[0] = "ㅊ"
        return

    rep = NEUTRAL[coda]
    if rep in NASAL and onset in ("ㄴ", "ㅁ"):          # 비음화: 국물 → 궁물
        rep = NASAL[rep]
    elif onset == "ㄹ":
        if rep == "ㄴ":                                   # 유음화: 신라 → 실라
            rep = "ㄹ"
        elif rep in ("ㅁ", "ㅇ"):                         # 종로 → 종노
            nxt[0] = "ㄴ"
        elif rep in NASAL:                                # 국립 → 궁닙
            rep, nxt[0] = NASAL[rep], "ㄴ"
    elif rep == "ㄹ" and onset == "ㄴ":                   # 칼날 → 칼랄
        nxt[0] = "ㄹ"
    elif same_word and rep in NASAL and onset in TENSE:   # 경음화: 학교 → 학꾜
        nxt[0] = TENSE[onset]
    cur[2] = rep


def pronounce(syllables: Sequence[str], word_start: Optional[Sequence[bool]] = None,
              phrase_end: Optional[Sequence[bool]] = None) -> List[str]:
    """노래할 때 실제로 소리 나는 음절 목록 (입력과 같은 길이).

    word_start[i]: i번째 음절이 새 낱말(띄어쓰기 뒤)로 시작하는지.
    phrase_end[i]: i번째 음절 뒤에서 숨을 쉬는지(줄 끝) — 그 뒤로는 연음하지 않음."""
    n = len(syllables)
    word_start = list(word_start) if word_start is not None else [i == 0 for i in range(n)]
    phrase_end = list(phrase_end) if phrase_end is not None else [i == n - 1 for i in range(n)]
    jamo = [split_syllable(s) for s in syllables]
    for i in range(n - 1):
        a, b = jamo[i], jamo[i + 1]
        if a is None or b is None or phrase_end[i]:
            continue
        _between(a, b, same_word=not word_start[i + 1])
    out = []
    for i, j in enumerate(jamo):
        if j is None:
            out.append(syllables[i])
            continue
        if j[2] and (i == n - 1 or phrase_end[i] or jamo[i + 1] is None):
            j[2] = NEUTRAL[j[2]]
        if j[1] == "ㅢ":
            if j[0] != "ㅇ":
                j[1] = "ㅣ"                     # 희망 → 히망
            elif not word_start[i]:
                j[1] = "ㅔ"                     # 나의 → 나에
        if j[2] and j[2] not in NEUTRAL.values():
            j[2] = NEUTRAL[j[2]]
        out.append(join_syllable(*j))
    return out


def unit_parts(unit: str) -> Tuple[Optional[str], Optional[str], str]:
    """발음 음절의 (첫소리, 모음, 받침). 한글이 아니면 (None, None, '')."""
    j = split_syllable(unit)
    if j is None:
        return None, None, ""
    return j[0], j[1], j[2]
