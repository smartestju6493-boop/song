"""
LyricFlow AI - Korean Poetic Form Analyzer (시가 형식 분석기)

Splits a poem into stanzas / lines / 음보 (metrical feet) and detects its form:
  시조 · 사설시조 · 가사(歌辭) · 고려가요 · 민요 · 근대시/자유시

Korean classical verse is organised by 음보 (feet of ~3-4 syllables), not by
syllable stress: 시조 has 4 음보 per 장 (3 장), 가사 runs 4-음보 lines on and
on, 고려가요·민요 lean on 3 음보 with refrains (여음/후렴). The composer uses
the 음보 as the unit it places onto each 장단.
"""

import re
from typing import Any, Dict, List, Optional

from traditional_theory import FORMS

HANGUL_START, HANGUL_END = 0xAC00, 0xD7A3

LOCK_RE = re.compile(r"\[LOCK\]|🔒")
TAG_RE = re.compile(r"^\s*\[(.+?)\]\s*$")
# Parenthesised text: hanja glosses "대평성대(大平盛代)" or stage directions "(피아노)"
PAREN_RE = re.compile(r"[\(（][^\)）]*[\)）]")

# Refrain / 여음 vocables typical of 고려가요 and 민요
GORYEO_REFRAIN_RE = re.compile(
    r"위\s*증즐가|얄리\s*얄리|얄라셩|얄랑셩|얄라리|아으\s*다롱디리|다롱디리|어긔야|"
    r"위\s*두어렁셩|두어렁셩|다링디리|아롱디리|위\s*덩더둥셩|덩더둥셩|대평성대"
)
MINYO_REFRAIN_RE = re.compile(
    r"아리랑|아라리|쓰리랑|에헤야|에헤라|에야디야|어기여차|어야디야|닐리리|늴리리|"
    r"쾌지나\s*칭칭|옹헤야|에루화|에헤|얼씨구|절씨구|지화자|어허야|강강술래"
)


def is_hangul(ch: str) -> bool:
    return HANGUL_START <= ord(ch) <= HANGUL_END


def clean_sung_text(text: str) -> str:
    """Text that is actually sung: no lock markers, no parenthesised glosses."""
    t = LOCK_RE.sub("", text)
    t = PAREN_RE.sub("", t)
    return re.sub(r"\s+", " ", t).strip()


def syllables_of(text: str) -> List[str]:
    """Sung syllables (Hangul + alphanumerics) of a text."""
    return [c for c in clean_sung_text(text) if is_hangul(c) or c.isalnum()]


def _words(text: str) -> List[List[str]]:
    words = []
    for w in clean_sung_text(text).split(" "):
        syl = [c for c in w if is_hangul(c) or c.isalnum()]
        if syl:
            words.append(syl)
    return words


# One-syllable words that attach to the PREVIOUS word (의존명사: 일백 번, 간 데, 할 제)
BOUND_NOUNS = set("번년데줄수제것적바듯채뿐등리양체척만")
# One-syllable words that attach to the NEXT word (관형사·부사: 이 몸이, 한 허리, 못 가서)
FORWARD_WORDS = set("이그저한두세네새온첫몇각딴헌뭇못안잘더또다꼭곧늘좀왜웬참및")


def _split_long_word(g: List[str]) -> int:
    """Split index for a long foot: before a 하-ending (독야청청|하리라) or in the middle."""
    for k in range(2, len(g) - 2):
        if g[k] == "하" and len(g) - k >= 3:
            return k
    return len(g) // 2


def split_eumbo(text: str, target: Optional[int] = None, keep_first: bool = False) -> List[List[str]]:
    """
    Groups the words of a line into 음보 (feet of ~3-4 syllables).

    - 1-syllable bound nouns join the previous word ("일백 번", "간 데"),
      determiners/adverbs join the next ("이 몸이", "한 허리를"), other
      1-syllable nouns join the previous ("어론 님", "오신 날").
    - Two short words (<=2 syllables) merge when the foot stays <= 5 syllables.
    - With `target`, feet are merged/split until exactly `target` remain.
      `keep_first` protects a 3-syllable first foot (시조 종장 첫 음보).
    """
    words = _words(text)
    if not words:
        return []

    # 1) attachment of 1-syllable words
    units: List[List[str]] = []
    pending_forward: List[str] = []
    for idx, w in enumerate(words):
        nxt = words[idx + 1] if idx + 1 < len(words) else None
        if len(w) == 1:
            ch = w[0]
            next_is_bound = nxt is not None and len(nxt) == 1 and nxt[0] in BOUND_NOUNS
            if ch in BOUND_NOUNS and (units or pending_forward) and not pending_forward:
                units[-1] = units[-1] + w
                continue
            if (ch in FORWARD_WORDS or next_is_bound or not units) and nxt is not None:
                pending_forward += w
                continue
            if units and not pending_forward:
                units[-1] = units[-1] + w
                continue
        units.append(pending_forward + w)
        pending_forward = []
    if pending_forward:
        if units:
            units[-1] = units[-1] + pending_forward
        else:
            units.append(pending_forward)

    # 2) merge short neighbours into one foot
    groups: List[List[str]] = []
    for u in units:
        if groups and len(groups[-1]) <= 2 and len(groups[-1]) + len(u) <= 5 :
            groups[-1] = groups[-1] + u
        else:
            groups.append(list(u))

    if target:
        protect0 = keep_first and len(groups[0]) == 3
        while len(groups) > target:
            pairs = [k for k in range(len(groups) - 1) if not (protect0 and k == 0)]
            if not pairs:
                break
            best = min(pairs, key=lambda k: len(groups[k]) + len(groups[k + 1]))
            groups[best:best + 2] = [groups[best] + groups[best + 1]]
        while len(groups) < target:
            longest = max(range(len(groups)), key=lambda k: len(groups[k]))
            g = groups[longest]
            if len(g) < 2:
                break
            cut = _split_long_word(g)
            groups[longest:longest + 1] = [g[:cut], g[cut:]]
    return groups


def _parse_raw_sections(text: str) -> List[Dict[str, Any]]:
    """Splits text into sections by [tags] or, failing that, by blank lines."""
    raw_lines = text.replace("\r\n", "\n").split("\n")
    has_tags = any(TAG_RE.match(l) and not LOCK_RE.fullmatch(l.strip()) for l in raw_lines)
    sections: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None

    def new_section(tag: Optional[str]) -> Dict[str, Any]:
        sec = {"tag": tag, "lines": []}
        sections.append(sec)
        return sec

    for raw in raw_lines:
        line = raw.strip()
        tag_m = TAG_RE.match(line)
        if tag_m and tag_m.group(1).strip().upper() != "LOCK":
            current = new_section(tag_m.group(1).strip())
            continue
        if not line:
            if not has_tags and current is not None and current["lines"]:
                current = None  # blank line closes a stanza
            continue
        if current is None:
            current = new_section(None)
        current["lines"].append(line)
    return [s for s in sections if s["lines"] or s["tag"]]


def _section_kind_from_tag(tag: Optional[str]) -> Dict[str, Any]:
    if not tag:
        return {"type": "Verse", "refrain": False, "mode": "sung"}
    t = tag.lower()
    if any(k in t for k in ("후렴", "받는", "refrain", "chorus", "여음")):
        return {"type": "Chorus", "refrain": True, "mode": "sung"}
    if any(k in t for k in ("전주", "intro", "도입")):
        return {"type": "Intro", "refrain": False, "mode": "sung"}
    if any(k in t for k in ("간주", "interlude")):
        return {"type": "Interlude", "refrain": False, "mode": "sung"}
    if any(k in t for k in ("아니리", "낭독", "spoken", "말")):
        return {"type": "Spoken", "refrain": False, "mode": "spoken"}
    if any(k in t for k in ("outro", "마무리", "종결")):
        return {"type": "Outro", "refrain": False, "mode": "sung"}
    return {"type": "Verse", "refrain": False, "mode": "sung"}


def _normalize_sijo_lines(lines: List[str]) -> List[str]:
    """시조 written as 6 half-lines or one long line -> 3 장."""
    if len(lines) == 6:
        return [f"{lines[i]} {lines[i + 1]}" for i in (0, 2, 4)]
    if len(lines) == 1:
        feet = split_eumbo(lines[0])
        if 10 <= len(feet) <= 14:
            words = clean_sung_text(lines[0]).split(" ")
            n = len(words)
            cut1, cut2 = round(n / 3), round(2 * n / 3)
            return [" ".join(words[:cut1]), " ".join(words[cut1:cut2]), " ".join(words[cut2:])]
    return lines


def _looks_like_sijo(lines: List[str]) -> Optional[str]:
    """Returns 'sijo' / 'saseol_sijo' / None for a 3-line stanza."""
    if len(lines) != 3:
        return None
    feet = [split_eumbo(l) for l in lines]
    syl = [sum(len(f) for f in fl) for fl in feet]
    total = sum(syl)
    if all(3 <= len(f) <= 5 for f in feet) and 34 <= total <= 56:
        return "sijo"
    if syl[1] >= 22 and syl[0] <= 24 and syl[2] <= 24:
        return "saseol_sijo"
    return None


def analyze_poem(text: str, form_override: Optional[str] = None) -> Dict[str, Any]:
    """
    Full analysis used by the traditional composer and the UI preview.
    Returns {form, form_name, sections:[{name, type, refrain, mode, lines:[...]}], checks, notes}
    """
    raw_sections = _parse_raw_sections(text or "")
    notes: List[str] = []

    # Detect refrains: vocable patterns or lines repeated in 2+ sections
    line_count: Dict[str, int] = {}
    for sec in raw_sections:
        for l in set(clean_sung_text(x) for x in sec["lines"]):
            line_count[l] = line_count.get(l, 0) + 1
    repeated = {l for l, c in line_count.items() if c >= 2 and len(syllables_of(l)) >= 3}

    all_text = "\n".join(l for s in raw_sections for l in s["lines"])
    has_goryeo_refrain = bool(GORYEO_REFRAIN_RE.search(all_text))
    has_minyo_refrain = bool(MINYO_REFRAIN_RE.search(all_text))
    has_call_response_tags = any(
        s["tag"] and any(k in s["tag"] for k in ("받는", "메기는", "후렴")) for s in raw_sections
    )

    # Form detection
    sung_sections = [s for s in raw_sections if s["lines"]]
    if form_override and form_override in FORMS:
        form = form_override
        notes.append(f"형식을 '{FORMS[form]['name']}'(으)로 직접 지정했습니다.")
    else:
        sijo_kinds = [_looks_like_sijo(_normalize_sijo_lines(s["lines"])) for s in sung_sections]
        if has_goryeo_refrain:
            form = "goryeo_gayo"
        elif has_call_response_tags or (has_minyo_refrain and repeated):
            form = "minyo"
        elif sung_sections and all(k in ("sijo", "saseol_sijo") for k in sijo_kinds):
            form = "saseol_sijo" if "saseol_sijo" in sijo_kinds else "sijo"
        else:
            lines = [l for s in sung_sections for l in s["lines"]]
            feet = [split_eumbo(l) for l in lines]
            four_feet = sum(1 for f in feet if len(f) == 4)
            if len(lines) >= 4 and four_feet / max(1, len(lines)) >= 0.6 and not repeated:
                form = "gasa"
            elif has_minyo_refrain:
                form = "minyo"
            else:
                form = "free_verse"

    # Build sections
    sections: List[Dict[str, Any]] = []
    stanza_no = 0
    for sec in raw_sections:
        kind = _section_kind_from_tag(sec["tag"])
        lines = sec["lines"]
        if form in ("sijo", "saseol_sijo"):
            lines = _normalize_sijo_lines(lines)

        if kind["type"] == "Verse":
            stanza_no += 1
        if sec["tag"]:
            name = sec["tag"]
        elif form in ("sijo", "saseol_sijo"):
            name = "시조" if len(sung_sections) == 1 else f"제{stanza_no}수"
        elif form == "gasa":
            name = f"{stanza_no}단"
        else:
            name = f"{stanza_no}연"

        out_lines = []
        for li, raw in enumerate(lines):
            sung = clean_sung_text(raw)
            target = 4 if form in ("sijo", "gasa") or (form == "saseol_sijo" and li != 1) else None
            is_jongjang = form in ("sijo", "saseol_sijo") and len(lines) == 3 and li == 2
            feet = split_eumbo(raw, target=target, keep_first=is_jongjang)
            syl = [s for f in feet for s in f]
            is_refrain = (
                kind["refrain"]
                or sung in repeated
                or bool(GORYEO_REFRAIN_RE.search(sung))
                or (form == "minyo" and bool(MINYO_REFRAIN_RE.search(sung)) and sung in repeated)
            )
            label = ""
            if form in ("sijo", "saseol_sijo") and len(lines) == 3:
                label = ("초장", "중장", "종장")[li]
            elif is_refrain:
                if GORYEO_REFRAIN_RE.search(sung) or MINYO_REFRAIN_RE.search(sung) or kind["refrain"]:
                    label = "여음" if form == "goryeo_gayo" else "후렴"
                else:
                    label = "반복구"
            out_lines.append({
                "text": raw,
                "sung_text": sung,
                "syllables": syl,
                "syllable_count": len(syl),
                "eumbo": feet,
                "eumbo_text": ["".join(f) for f in feet],
                "label": label,
                "refrain": is_refrain,
                "locked": bool(LOCK_RE.search(raw)),
            })

        sections.append({
            "name": name,
            "type": kind["type"],
            "refrain": kind["refrain"],
            "mode": kind["mode"],
            "lines": out_lines,
        })

    # 유절형식: later stanzas of a 민요/고려가요 follow the first stanza's foot count
    # per line (e.g. 아리랑 메기는소리 "우리네 / 가슴엔 / 수심도 많다" = 3 feet like the 후렴)
    if form in ("minyo", "goryeo_gayo"):
        sung = [sec for sec in sections if sec["lines"] and sec["mode"] == "sung"]
        if sung:
            model = [len(l["eumbo"]) for l in sung[0]["lines"]]
            for sec in sung[1:]:
                if len(sec["lines"]) != len(model):
                    continue
                for li, line in enumerate(sec["lines"]):
                    want = model[li]
                    if want and abs(len(line["eumbo"]) - want) == 1:
                        feet = split_eumbo(line["text"], target=want)
                        line["eumbo"] = feet
                        line["eumbo_text"] = ["".join(f) for f in feet]

    # Make section names unique (timeline & regeneration select by name)
    seen: Dict[str, int] = {}
    for sec in sections:
        base = sec["name"]
        if base in seen:
            seen[base] += 1
            sec["name"] = f"{base} ({seen[base]})"
        else:
            seen[base] = 1

    checks = _form_checks(form, sections)
    return {
        "form": form,
        "form_name": FORMS[form]["name"],
        "form_description": FORMS[form]["description"],
        "sections": sections,
        "checks": checks,
        "notes": notes,
        "total_syllables": sum(l["syllable_count"] for s in sections for l in s["lines"]),
    }


def _form_checks(form: str, sections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Human-readable checks of the 율격 shown in the UI."""
    checks: List[Dict[str, Any]] = []
    if form in ("sijo", "saseol_sijo"):
        for sec in sections:
            lines = sec["lines"]
            if len(lines) != 3:
                checks.append({"ok": False, "message": f"[{sec['name']}] 시조는 3장이어야 하는데 {len(lines)}줄입니다."})
                continue
            total = sum(l["syllable_count"] for l in lines)
            if form == "sijo":
                checks.append({"ok": 38 <= total <= 50,
                               "message": f"[{sec['name']}] 전체 {total}음절 (평시조는 45자 안팎)"})
            jong = lines[2]["eumbo"]
            if jong:
                first = len(jong[0])
                checks.append({"ok": first == 3,
                               "message": f"[{sec['name']}] 종장 첫 음보 '{''.join(jong[0])}' {first}음절 (정격은 3음절)"})
            if len(jong) > 1:
                second = len(jong[1])
                checks.append({"ok": second >= 5,
                               "message": f"[{sec['name']}] 종장 둘째 음보 '{''.join(jong[1])}' {second}음절 (5음절 이상이 정격)"})
    elif form == "gasa":
        lines = [l for s in sections for l in s["lines"]]
        four = sum(1 for l in lines if len(l["eumbo"]) == 4)
        checks.append({"ok": four == len(lines), "message": f"4음보 줄 {four}/{len(lines)}"})
    elif form in ("goryeo_gayo", "minyo"):
        refrains = sum(1 for s in sections for l in s["lines"] if l["refrain"])
        checks.append({"ok": refrains > 0, "message": f"여음·후렴으로 인식한 줄 {refrains}개"})
        feet3 = sum(1 for s in sections for l in s["lines"] if len(l["eumbo"]) == 3)
        total = sum(len(s["lines"]) for s in sections)
        checks.append({"ok": True, "message": f"3음보 줄 {feet3}/{total}"})
    return checks
