"""
LyricFlow AI - Song lyrics arrangement for the modern rebirth (노래 가사 구성)

Turns a poem into a modern song structure:

  [Intro]                     instrumental — 국악기가 훅 선율(주제)을 먼저 들려줌
  [Verse 1 · 원문]            the poem's opening lines as written
  [Pre-Chorus · 원문]         the poem's key line (시조 종장 등)
  [Chorus · 훅]               repeated hook: key original phrase + modern words
  [Interlude]                 instrumental theme
  [Verse 2 · 현대어]          modern paraphrase (현대어 풀이)
  [Pre-Chorus 2 · 원문]
  [Chorus 2 · 훅]
  [Bridge · 원문]             an original phrase, chanted
  [Final Chorus · 훅]
  [Outro]                     instrumental theme

Presets carry hand-written hooks and paraphrases (classical_poems.REBIRTH).
For any other poem the hook is built from the poem's own key line, and the
user can edit every line before composing.
"""

from typing import Any, Dict, List, Optional

from poem_mood import analyze_mood
from poetry_form import analyze_poem, clean_sung_text, split_eumbo

ORIGIN_LABEL = {"original": "원문", "modern": "현대어", "hook": "훅"}


def _key_line(analysis: Dict[str, Any]) -> str:
    sections = [s for s in analysis["sections"] if s["lines"]]
    if not sections:
        return ""
    form = analysis["form"]
    first = sections[0]["lines"]
    if form in ("sijo", "saseol_sijo") and len(first) == 3:
        return first[2]["sung_text"]
    for s in sections:
        for l in s["lines"]:
            if l["refrain"]:
                return l["sung_text"]
    return first[-1]["sung_text"]


def _auto_hook(key_line: str, refrains: List[str]) -> List[str]:
    if len(refrains) >= 2:
        return [refrains[0], refrains[1], refrains[0], refrains[1]]
    if len(refrains) == 1:
        return [refrains[0], refrains[0], key_line, refrains[0]] if key_line != refrains[0] else [refrains[0]] * 3
    feet = ["".join(f) for f in split_eumbo(key_line)]
    if len(feet) >= 3:
        words = clean_sung_text(key_line).split(" ")
        # tail = the last two feet, sung as the catch phrase
        tail_syllables = sum(len(f) for f in feet[-2:])
        acc, cut = 0, len(words)
        for i in range(len(words) - 1, -1, -1):
            acc += len([c for c in words[i] if not c.isspace()])
            cut = i
            if acc >= tail_syllables:
                break
        tail = " ".join(words[cut:])
        head = " ".join(words[:cut]) or key_line
        return [tail, head, tail, tail]
    return [key_line, key_line]


LYRIC_STYLES = {
    "modern": "현대어 개사 — 요즘 노랫말로 다시 쓰고, 원문은 브리지에서 인용",
    "original": "원문 살리기 — 벌스는 원문 그대로, 후렴은 원문 구절 + 현대어",
}


def arrange_song(poem: str, rebirth: Optional[Dict[str, Any]] = None, form: Optional[str] = None,
                 lyric_style: str = "modern") -> Dict[str, Any]:
    analysis = analyze_poem(poem, form_override=form)
    sections = [s for s in analysis["sections"] if s["lines"] and s.get("mode") != "spoken"]
    form_id = analysis["form"]
    key_line = _key_line(analysis)

    refrains: List[str] = []
    for s in sections:
        for l in s["lines"]:
            if l["refrain"] and l["sung_text"] not in refrains:
                refrains.append(l["sung_text"])

    stanzas = [[l["sung_text"] for l in s["lines"] if not l["refrain"] and l["syllables"]] for s in sections]
    stanzas = [st for st in stanzas if st]
    first = stanzas[0] if stanzas else [key_line]

    if form_id in ("sijo", "saseol_sijo") and len(first) == 3:
        verse1, pre = first[:2], [first[2]]
    elif len(first) >= 3:
        verse1, pre = first[:-1][:4], [first[-1]]
    else:
        verse1, pre = first[:4], []

    hook = list(rebirth["hook"]) if rebirth and rebirth.get("hook") else _auto_hook(key_line, refrains)
    if rebirth and rebirth.get("modern_verse"):
        verse2, verse2_origin = list(rebirth["modern_verse"]), "modern"
    elif len(stanzas) > 1:
        verse2, verse2_origin = stanzas[1][:4], "original"
    else:
        verse2, verse2_origin = verse1, "original"
    if rebirth and rebirth.get("bridge"):
        bridge = list(rebirth["bridge"])
    elif len(stanzas) > 2:
        bridge = stanzas[-1][:2]
    else:
        bridge = [key_line]

    modern = (rebirth or {}).get("modern")
    use_modern = lyric_style == "modern" and bool(modern)
    if use_modern:
        hook = list(modern["hook"])
        plan = [
            ("Intro", "instrumental", []),
            ("Verse 1 · 현대어", "modern", list(modern["verse1"])),
            ("Pre-Chorus · 현대어", "modern", list(modern["pre"])),
            ("Chorus · 훅", "hook", hook),
            ("Interlude", "instrumental", []),
            ("Verse 2 · 현대어", "modern", list(modern["verse2"])),
            ("Pre-Chorus 2 · 현대어", "modern", list(modern["pre"])),
            ("Chorus 2 · 훅", "hook", hook),
            ("Bridge · 원문", "original", list(modern["bridge"])),
            ("Final Chorus · 훅", "hook", hook),
            ("Outro", "instrumental", []),
        ]
    else:
        plan = None
    plan = plan or [
        ("Intro", "instrumental", []),
        ("Verse 1 · 원문", "original", verse1),
        ("Pre-Chorus · 원문", "original", pre),
        ("Chorus · 훅", "hook", hook),
        ("Interlude", "instrumental", []),
        (f"Verse 2 · {ORIGIN_LABEL[verse2_origin]}", verse2_origin, verse2),
        ("Pre-Chorus 2 · 원문", "original", pre),
        ("Chorus 2 · 훅", "hook", hook),
        ("Bridge · 원문", "original", bridge),
        ("Final Chorus · 훅", "hook", hook),
        ("Outro", "instrumental", []),
    ]
    out_sections = []
    text_parts = []
    for name, origin, lines in plan:
        if origin != "instrumental" and not lines:
            continue
        out_sections.append({"name": name, "origin": origin, "lines": lines})
        text_parts.append(f"[{name}]" + ("\n" + "\n".join(lines) if lines else ""))

    all_text = poem + "\n" + "\n".join(hook)
    mood = analyze_mood(all_text, form_id, (rebirth or {}).get("theme"))
    return {
        "song_lyrics": "\n\n".join(text_parts),
        "sections": out_sections,
        "form": form_id,
        "form_name": analysis["form_name"],
        "key_line": key_line,
        "mood": mood,
        "has_preset_rewrite": bool(rebirth),
        "lyric_style": "modern" if use_modern else "original",
        "modern_available": bool(modern),
    }
