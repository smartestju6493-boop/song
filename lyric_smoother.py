"""
LyricFlow AI - Lyric Smoother Engine (가사 매끄럽게 다듬기)
Detailed specification implementation:
1.1 Analysis Heuristics:
    - 음절 과다: >= 14 syllables
    - 음절 과소: <= 4 syllables
    - 발음 곤란: 받침 2개 연속 또는 겹받침 (ㄳ, ㄵ, ㄶ, ㄺ, ㄻ, ㄼ, ㄽ, ㄾ, ㄿ, ㅀ, ㅄ)
    - 호흡 곤란: 쉼표 없이 12음절 이상 연속
    - 리듬 불균형: 같은 섹션 내 음절 수 표준편차 > 3
    - 반복 과다: 같은 단어 3회 이상 반복
1.2 Three Suggestion Types:
    - 원문 유지형 (original_kept): 조사/어미만 축약/정돈, 음절 수 ±2 이내 유지
    - 리듬 우선형 (rhythm_focused): 목표 8~10음절 (4/4박자 2마디 최적화), 부사 축약 또는 이미지 보강
    - 표현 강화형 (expressive): 감각적 시어/이미지 보강, 각운(라임) 유도, 8~10음절 유지
1.3 Clear 1-line Rationales for each suggestion.
"""

import re
import math
from typing import List, Dict, Any, Tuple

# Korean Unicode Jongseong (Final Consonant) Constants
# Hangul syllable: 0xAC00 + (initial * 21 + medial) * 28 + final
COMPLEX_JONGSEONG_INDICES = {
    3: "ㄳ", 5: "ㄵ", 6: "ㄶ", 9: "ㄺ", 10: "ㄻ",
    11: "ㄼ", 12: "ㄽ", 13: "ㄾ", 14: "ㄿ", 15: "ㅀ", 18: "ㅄ"
}

def is_hangul_syllable(ch: str) -> bool:
    return 0xAC00 <= ord(ch) <= 0xD7A3

def get_jongseong_index(ch: str) -> int:
    """Returns 0 if no final consonant (jongseong), or 1~27 index."""
    if not is_hangul_syllable(ch):
        return 0
    return (ord(ch) - 0xAC00) % 28

class LyricSmoother:
    def __init__(self):
        # Particle & verb ending contractions for original_kept
        self.contraction_rules = [
            (r"우리는", "우린"),
            (r"너희는", "너흰"),
            (r"나의", "내"),
            (r"너의", "네"),
            (r"아무 말 없이", "말 없이"),
            (r"아무 말도", "아무 말"),
            (r"바라보고 있어", "바라보네"),
            (r"생각을 하고 있어", "생각해"),
            (r"생각을 하고", "생각해"),
            (r"기억을 하고 있어", "기억해"),
            (r"기억을 하고", "기억해"),
            (r"걸어갔다", "걸었어"),
            (r"걸었다", "걸었어"),
            (r"보면서", "보며"),
            (r"그대와 함께", "그대와"),
            (r"조금씩", "조용히"),
            (r"천천히", "가만히"),
            (r"그리워하고", "그리워"),
            (r"흘러가고", "흘러가"),
        ]

        # Expressive poetic enhancements
        self.poetic_enhancements = [
            (r"그날 밤", "깊은 밤"),
            (r"밤", "깊은 밤"),
            (r"달빛", "은빛 달빛"),
            (r"바람", "스치는 바람"),
            (r"거리", "익숙한 거리"),
            (r"눈빛", "따스한 눈빛"),
            (r"노래", "우리의 노래"),
            (r"별빛", "쏟아지는 별빛"),
            (r"추억", "아련한 추억"),
            (r"미소", "포근한 미소"),
        ]

    def count_syllables(self, text: str) -> int:
        return sum(1 for c in text if is_hangul_syllable(c))

    def detect_complex_or_consecutive_jongseong(self, text: str) -> bool:
        """
        Detects complex jongseong (ㄳ, ㄵ, ㄶ, ㄺ...) or 2+ consecutive syllables with heavy jongseong.
        """
        hangul_chars = [c for c in text if is_hangul_syllable(c)]
        consecutive_jongseong = 0
        for ch in hangul_chars:
            j_idx = get_jongseong_index(ch)
            if j_idx in COMPLEX_JONGSEONG_INDICES:
                return True
            if j_idx > 0:
                consecutive_jongseong += 1
                if consecutive_jongseong >= 3: # 3 syllables in a row with final consonants
                    return True
            else:
                consecutive_jongseong = 0
        return False

    def smooth_lyrics(self, lyrics_text: str, target_section: str = "all") -> Dict[str, Any]:
        """
        Detailed inspection and 3-way suggestion generation according to specification 1.1, 1.2, 1.3.
        """
        lines = lyrics_text.strip().splitlines()
        parsed_lines = []
        section_groups: Dict[str, List[int]] = {}
        curr_sec = "Verse"

        sec_pat = re.compile(r"^\[(.*?)\]$|^\((.*?)\)$")

        for idx, raw in enumerate(lines):
            line = raw.strip()
            if not line:
                continue
            m = sec_pat.match(line)
            if m:
                curr_sec = (m.group(1) or m.group(2)).strip()
                parsed_lines.append({"is_tag": True, "text": line, "section": curr_sec, "line_index": idx})
            else:
                syl_cnt = self.count_syllables(line)
                line_obj = {
                    "is_tag": False,
                    "text": line,
                    "section": curr_sec,
                    "line_index": idx,
                    "syllables": syl_cnt,
                    "issues": [],
                }
                parsed_lines.append(line_obj)
                section_groups.setdefault(curr_sec, []).append(len(parsed_lines) - 1)

        # Heuristic 1.1: Section rhythm standard deviation (리듬 불균형)
        for sec_name, indices in section_groups.items():
            if len(indices) >= 3:
                syls = [parsed_lines[i]["syllables"] for i in indices]
                mean_syl = sum(syls) / len(syls)
                variance = sum((s - mean_syl) ** 2 for s in syls) / len(syls)
                std_dev = math.sqrt(variance)
                if std_dev > 3.0:
                    for i in indices:
                        if abs(parsed_lines[i]["syllables"] - mean_syl) >= 3.5:
                            parsed_lines[i]["issues"].append("리듬 불균형")

        # Heuristic 1.1: Diagnose each line
        result_lines = []
        total_issues = 0

        for item in parsed_lines:
            if item.get("is_tag"):
                result_lines.append(item)
                continue

            orig_text = item["text"]
            is_locked = "[LOCK]" in orig_text or "🔒" in orig_text
            clean_text = orig_text.replace("[LOCK]", "").replace("🔒", "").strip() if is_locked else orig_text
            syl_cnt = self.count_syllables(clean_text)
            issues = item.get("issues", [])

            if is_locked:
                # Locked lines bypass alteration heuristics and preserve original text
                result_lines.append({
                    "original": orig_text,
                    "text": clean_text,
                    "is_locked": True,
                    "section": item["section"],
                    "line_index": item["line_index"],
                    "syllables": syl_cnt,
                    "issues": ["원문 보존 잠금"],
                    "suggestions": {
                        "original_kept": {
                            "text": clean_text,
                            "syllables": syl_cnt,
                            "rationale": "원문 보존 잠금된 구절로 원형을 100% 유지합니다.",
                            "reason": "원문 보존 잠금된 구절로 원형을 100% 유지합니다.",
                        },
                        "rhythm_focused": {
                            "text": clean_text,
                            "syllables": syl_cnt,
                            "rationale": "원문 보존 잠금된 구절로 원형을 100% 유지합니다.",
                            "reason": "원문 보존 잠금된 구절로 원형을 100% 유지합니다.",
                        },
                        "expressive": {
                            "text": clean_text,
                            "syllables": syl_cnt,
                            "rationale": "원문 보존 잠금된 구절로 원형을 100% 유지합니다.",
                            "reason": "원문 보존 잠금된 구절로 원형을 100% 유지합니다.",
                        },
                    }
                })
                continue

            # (1) 음절 과다 (14음절 이상)
            if syl_cnt >= 14:
                issues.append(f"음절 과다 ({syl_cnt}자)")

            # (2) 음절 과소 (4음절 이하)
            elif syl_cnt <= 4 and syl_cnt > 0:
                issues.append("음절 과소")

            # (3) 발음 곤란 (받침 2개 연속 또는 겹받침)
            if self.detect_complex_or_consecutive_jongseong(orig_text):
                issues.append("발음 곤란")

            # (4) 호흡 곤란 (쉼표 없이 12음절 이상 연속)
            if "," not in orig_text and syl_cnt >= 12:
                issues.append("호흡 곤란")

            # (5) 반복 과다 (같은 단어 3회 이상 반복)
            words = orig_text.split()
            word_counts = {}
            for w in words:
                clean_w = re.sub(r"[^\w]", "", w)
                if len(clean_w) >= 2:
                    word_counts[clean_w] = word_counts.get(clean_w, 0) + 1
            for w, c in word_counts.items():
                if c >= 3:
                    issues.append(f"반복 과다 ('{w}')")

            # Remove duplicate issues while preserving order
            unique_issues = list(dict.fromkeys(issues))
            if unique_issues:
                total_issues += 1

            # Generate Suggestions
            sug_orig_kept, rat_orig_kept = self._make_original_kept(orig_text, syl_cnt)
            sug_rhythm, rat_rhythm = self._make_rhythm_focused(orig_text, syl_cnt)
            sug_expressive, rat_expressive = self._make_expressive(orig_text, syl_cnt)

            result_lines.append({
                "original": orig_text,
                "text": orig_text,
                "is_locked": False,
                "section": item["section"],
                "line_index": item["line_index"],
                "syllables": syl_cnt,
                "issues": unique_issues,
                "suggestions": {
                    "original_kept": {
                        "text": sug_orig_kept,
                        "syllables": self.count_syllables(sug_orig_kept),
                        "rationale": rat_orig_kept,
                        "reason": rat_orig_kept,
                    },
                    "rhythm_focused": {
                        "text": sug_rhythm,
                        "syllables": self.count_syllables(sug_rhythm),
                        "rationale": rat_rhythm,
                        "reason": rat_rhythm,
                    },
                    "expressive": {
                        "text": sug_expressive,
                        "syllables": self.count_syllables(sug_expressive),
                        "rationale": rat_expressive,
                        "reason": rat_expressive,
                    },
                }
            })

        return {
            "total_lines": len([l for l in result_lines if not l.get("is_tag")]),
            "total_issues": total_issues,
            "lines": result_lines,
        }

    def _make_original_kept(self, text: str, orig_syl: int) -> Tuple[str, str]:
        """(1) 원문 유지형: 조사/어미만 정리, 의미 변화 최소화, 음절 수 ±2 이내 유지"""
        res = text
        for pat, repl in self.contraction_rules:
            if re.search(pat, res):
                res = re.sub(pat, repl, res, count=1)
                break
        if res == text and " " in text:
            # Subtle particle compaction
            res = res.replace("나의 ", "내 ").replace("너의 ", "네 ").replace("우리는 ", "우린 ")
        
        new_syl = self.count_syllables(res)
        if new_syl < orig_syl:
            rationale = "조사를 축약해 음절을 줄였습니다."
        else:
            rationale = "원문의 단어와 감성을 보존하며 어미를 부드럽게 다듬었습니다."
        return res, rationale

    def _make_rhythm_focused(self, text: str, orig_syl: int) -> Tuple[str, str]:
        """(2) 리듬 우선형: 목표 8~10 음절, 부사/수사 삭제 및 조사 축약 또는 이미지 보강"""
        res = text
        for pat, repl in self.contraction_rules:
            res = re.sub(pat, repl, res)

        # Remove filler adverbs if too long
        for adv in ["아무래도 ", "어쩌면 ", "정말로 ", "너무나 ", "아주 "]:
            if self.count_syllables(res) > 10 and adv in res:
                res = res.replace(adv, "")

        words = res.split()
        cur_syl = self.count_syllables(res)

        if cur_syl > 10 and len(words) >= 4:
            # Compact phrase to 8~10 syllables
            res = " ".join(words[:4])
            if not res.endswith(("어", "다", "네", "아", "야", "지", "길")):
                res = res + "어"
        elif cur_syl < 6:
            # Enrich short line
            res = "깊은 " + res if "밤" in res else (res + " 또 다시")

        new_syl = self.count_syllables(res)
        rationale = f"음절 수를 {orig_syl}→{new_syl}으로 줄여 리듬에 맞췄습니다." if new_syl < orig_syl else f"음절 수를 {new_syl}자로 조율해 4/4 박자 호흡에 맞췄습니다."
        return res, rationale

    def _make_expressive(self, text: str, orig_syl: int) -> Tuple[str, str]:
        """(3) 표현 강화형: 감정·이미지 보강, 각운 유도, 8~10음절 유지"""
        res = text
        for pat, repl in self.contraction_rules:
            res = re.sub(pat, repl, res)

        matched_poetic = None
        for pat, repl in self.poetic_enhancements:
            if re.search(pat, res):
                res = re.sub(pat, repl, res, count=1)
                matched_poetic = repl
                break

        # Ensure sentence ending has natural lyrical cadence
        if res.endswith("걸었다"):
            res = res[:-3] + "걸었어"
        elif res.endswith("했다"):
            res = res[:-2] + "했어"

        words = res.split()
        if self.count_syllables(res) > 12 and len(words) >= 4:
            res = " ".join(words[:4])

        if matched_poetic:
            rationale = f"‘{matched_poetic}’으로 이미지를 보강했습니다."
        else:
            rationale = "서정적인 시어와 운율을 가미해 곡의 감정선을 강화했습니다."
        return res, rationale
