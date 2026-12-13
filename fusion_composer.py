"""
LyricFlow AI - Fusion Composer (고전시가 → 현대 음악 재탄생)

Composes a modern song (발라드·OST / 인디·어쿠스틱 / K-pop 퓨전 / 힙합·로파이)
from an arranged song lyric (fusion_lyrics.arrange_song):

  * Melody: pentatonic (도 레 미 솔 라 — shared by 국악 and pop) built around a
    HOOK MOTIF. Chorus lines with the same text always get the same melody,
    the chorus' first two lines form the song's theme (주제 선율), and the
    国악기 track plays that theme in the intro, interlude and outro.
  * Lyrics keep Korean phrasing: each 음보 starts on the beat grid and the
    last syllable of a line is held.
  * 국악 colour (퓨전 반반): 요성 on long notes, 꺾기 (do→si) at phrase ends,
    앞꾸밈음, 장구 grooves layered on modern drums, and a 대금/가야금/해금
    track that states the theme and answers the voice.
  * One version per genre, ordered by how well the genre fits the poem's mood;
    `make_variations` turns a chosen version into new variants of the same genre.

Deterministic for a given seed: editing a line or regenerating a section only
changes what was asked.
"""

import math
import random
from typing import Any, Dict, List, Optional, Tuple

from fusion_genres import GENRES, MAJOR_STEPS, PENTATONIC, VARIATIONS
from fusion_lyrics import arrange_song
from music_theory import NOTE_NAMES, NOTE_TO_SEMITONE
from poem_mood import analyze_mood
from poetry_form import LOCK_RE, TAG_RE, clean_sung_text, split_eumbo

VOCAL_RANGES = {
    "female": {"center": 67, "min": 59, "max": 81},
    "male": {"center": 55, "min": 47, "max": 69},
    "neutral": {"center": 62, "min": 53, "max": 75},
}
VERSION_KEYS = ["A", "B", "C", "D", "E", "F"]

# Drum-kit note numbers (GM). 장구: 쿵 41, 덕 37
K, S, CL, HH, OH, CR, SH, RIM, JK, JD = 36, 38, 39, 42, 46, 49, 70, 75, 41, 37


def _rng(*parts: Any) -> random.Random:
    return random.Random("|".join(str(p) for p in parts))


def _snap(x: float, q: float) -> float:
    return round(x / q) * q


# ---------------------------------------------------------------------------
# Song lyrics parsing
# ---------------------------------------------------------------------------
def section_type_of(name: str) -> str:
    t = name.lower()
    if "pre" in t or "프리" in t:
        return "pre"
    if "chorus" in t or "훅" in t or "후렴" in t:
        return "chorus"
    if "bridge" in t or "브리지" in t:
        return "bridge"
    if "intro" in t or "전주" in t:
        return "intro"
    if "interlude" in t or "간주" in t:
        return "interlude"
    if "outro" in t or "마무리" in t or "아웃트로" in t:
        return "outro"
    return "verse"


def origin_of(name: str, sec_type: str) -> str:
    if "원문" in name:
        return "original"
    if "현대어" in name or "풀이" in name:
        return "modern"
    if "훅" in name or sec_type == "chorus":
        return "hook"
    return "original"


def has_tags(text: str) -> bool:
    return any(TAG_RE.match(l.strip()) and l.strip().upper() != "[LOCK]" for l in (text or "").splitlines())


def parse_song_lyrics(text: str) -> List[Dict[str, Any]]:
    sections: List[Dict[str, Any]] = []
    cur = None
    for raw in (text or "").replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        m = TAG_RE.match(line)
        if m and m.group(1).strip().upper() != "LOCK":
            name = m.group(1).strip()
            st = section_type_of(name)
            cur = {"name": name, "type": st, "origin": origin_of(name, st), "final": "final" in name.lower() or "마지막" in name,
                   "lines": []}
            sections.append(cur)
            continue
        if not line:
            continue
        if cur is None:
            cur = {"name": "Verse 1", "type": "verse", "origin": "original", "final": False, "lines": []}
            sections.append(cur)
        sung = clean_sung_text(line)
        feet = split_eumbo(line)
        syl = [c for f in feet for c in f]
        if not syl:
            continue
        cur["lines"].append({
            "text": line, "sung_text": sung, "syllables": syl, "syllable_count": len(syl),
            "eumbo": feet, "eumbo_text": ["".join(f) for f in feet],
            "origin": cur["origin"], "locked": bool(LOCK_RE.search(line)),
        })
    # unique names
    seen: Dict[str, int] = {}
    for s in sections:
        if s["name"] in seen:
            seen[s["name"]] += 1
            s["name"] = f"{s['name']} ({seen[s['name']]})"
        else:
            seen[s["name"]] = 1
        s["lyric_mode"] = "general" if s["lines"] else "instrumental"
    return sections


def sections_to_text(sections: List[Dict[str, Any]]) -> str:
    parts = []
    for s in sections:
        parts.append(f"[{s['name']}]" + ("\n" + "\n".join(l["text"] for l in s["lines"]) if s.get("lines") else ""))
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Composer
# ---------------------------------------------------------------------------
class FusionComposer:
    # ------------------------------------------------------------------ API
    def compose(
        self,
        poem: str = "",
        song_lyrics: Optional[str] = None,
        rebirth: Optional[Dict[str, Any]] = None,
        key: str = "auto",
        vocal_range: str = "female",
        seed: Optional[int] = None,
        title: Optional[str] = None,
        genres: Optional[List[str]] = None,
        preset_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        arrangement = arrange_song(poem or song_lyrics or "", rebirth)
        if not song_lyrics or not has_tags(song_lyrics):
            song_lyrics = arrangement["song_lyrics"]
        mood = arrangement["mood"]
        if not poem:
            mood = analyze_mood(song_lyrics, arrangement["form"], (rebirth or {}).get("theme"))
        ranked = [x["genre"] for x in mood["genres"]]
        chosen = set(g for g in (genres or ranked) if g in GENRES)
        order = [g for g in ranked if g in chosen] or ranked  # always best fit first
        fit = {x["genre"]: x for x in mood["genres"]}

        settings = {
            "seed": seed if seed is not None else random.randint(1000, 999999),
            "key": key or "auto",
            "vocal_range": vocal_range if vocal_range in VOCAL_RANGES else "female",
            "mode": mood["mode"],
            "salts": {},
            "versions": {},
            "variation_round": 0,
        }
        for i, g in enumerate(order[:len(VERSION_KEYS)]):
            settings["versions"][VERSION_KEYS[i]] = {
                "genre": g, "var": {}, "fit": fit.get(g, {}).get("fit"), "reason": fit.get(g, {}).get("reason", ""),
                "label": GENRES[g]["name"],
            }

        project = {
            "style": "fusion",
            "title": title or self._title_from(poem or song_lyrics),
            "genre": "fusion",
            "mood": mood["primary_theme"],
            "scale_type": "pentatonic",
            "vocal_range": settings["vocal_range"],
            "poem": {"text": poem, "form": arrangement["form"], "form_name": arrangement["form_name"],
                     "key_line": arrangement["key_line"], "preset_id": preset_id},
            "mood_analysis": mood,
            "lyrics": song_lyrics,
            "fusion_settings": settings,
            "sections": parse_song_lyrics(song_lyrics),
            "vocal_meta": {"vocal_mode": "guide_chang", "vocal_preset_id": "preset_sunhi", "lyrics_revision": 1,
                           "melody_revision": 1, "render_revision": 1, "requires_rerender": False},
            "versions": {},
            "active_version": "A",
        }
        for v in settings["versions"]:
            project["versions"][v] = self._compose_version(project, v)
        return apply_layout(project, "A")

    def recompose(self, project: Dict[str, Any], versions: Optional[List[str]] = None) -> Dict[str, Any]:
        active = project.get("active_version", "A")
        for v in versions or list(project["fusion_settings"]["versions"]):
            project["versions"][v] = self._compose_version(project, v)
        return apply_layout(project, active if active in project["versions"] else "A")

    def make_variations(self, project: Dict[str, Any], base_version: str) -> Dict[str, Any]:
        """Keeps the chosen version as A and adds same-genre variants B, C, D."""
        st = project["fusion_settings"]
        base = st["versions"].get(base_version)
        if not base:
            return project
        st["variation_round"] = st.get("variation_round", 0) + 1
        rnd = st["variation_round"]
        g = base["genre"]
        new_versions = {"A": {**base, "label": f"{GENRES[g]['name']} · 선택본"}}
        base_var = dict(base.get("var", {}))
        for i, spec in enumerate(VARIATIONS):
            var = dict(base_var)
            if spec["id"] == "melody":
                var["melody_salt"] = f"r{rnd}m"
            elif spec["id"] == "rhythm":
                var["rhythm_salt"] = f"r{rnd}r"
                var["pattern"] = (var.get("pattern", 0) + 1) % 2
                var["tempo_delta"] = var.get("tempo_delta", 0) + 6
            elif spec["id"] == "key":
                var["key_shift"] = var.get("key_shift", 0) + (3 if rnd % 2 else -2)
                var["melody_salt"] = f"r{rnd}k"
            new_versions[VERSION_KEYS[i + 1]] = {
                "genre": g, "var": var, "fit": base.get("fit"), "reason": spec["description"],
                "label": f"{GENRES[g]['name']} · {spec['name']}",
            }
        old_salts = st.get("salts", {}).get(base_version, {})
        st["versions"] = new_versions
        st["salts"] = {"A": old_salts}
        project["versions"] = {}
        project["active_version"] = "A"
        return self.recompose(project)

    def regenerate_section(self, project, section_name, track_target=None, modifier=None) -> Dict[str, Any]:
        v = project.get("active_version", "A")
        st = project["fusion_settings"]
        sec = next((s for s in project["sections"] if s["name"].lower() == (section_name or "").lower()), None)
        if sec is None:
            return project
        key = "#hook" if sec["type"] == "chorus" and (track_target in (None, "", "lead")) else sec["name"]
        salts = st.setdefault("salts", {}).setdefault(v, {}).setdefault(key, {})
        tracks = [track_target] if track_target in ("lead", "chords", "bass", "drums", "gugak") else ["lead", "chords", "bass", "drums", "gugak"]
        for t in tracks:
            salts[t] = salts.get(t, 0) + random.randint(1, 10_000)
        if key == "#hook" and len(tracks) > 1:
            sec_salts = st["salts"][v].setdefault(sec["name"], {})
            for t in tracks:
                if t != "lead":
                    sec_salts[t] = sec_salts.get(t, 0) + random.randint(1, 10_000)
        mod = (modifier or "").lower()
        target = st["salts"][v].setdefault(sec["name"], {})
        if any(w in mod for w in ("고조", "에너지", "강하", "빌드업", "신나", "높", "up", "energy")):
            target["mod"] = "up"
        elif any(w in mod for w in ("차분", "담백", "부드럽", "잔잔", "낮", "calm", "down", "slow")):
            target["mod"] = "down"
        else:
            target.pop("mod", None)
        project["versions"][v] = self._compose_version(project, v)
        self._bump(project, melody=True)
        return apply_layout(project, v)

    def update_line(self, project, section_name, line_index, new_text) -> Dict[str, Any]:
        sec = next((s for s in project["sections"] if s["name"].lower() == (section_name or "").lower()), None)
        if not sec or not sec.get("lines"):
            return project
        idx = max(0, min(len(sec["lines"]) - 1, int(line_index)))
        if sec["lines"][idx].get("locked"):
            return project
        feet = split_eumbo(new_text)
        syl = [c for f in feet for c in f]
        if not syl:
            return project
        sec["lines"][idx] = {**sec["lines"][idx], "text": new_text, "sung_text": clean_sung_text(new_text),
                             "syllables": syl, "syllable_count": len(syl), "eumbo": feet,
                             "eumbo_text": ["".join(f) for f in feet]}
        project["lyrics"] = sections_to_text(project["sections"])
        self._bump(project, lyrics=True, melody=True)
        return self.recompose(project)

    def resync(self, project, new_lyrics: Optional[str] = None) -> Dict[str, Any]:
        if new_lyrics:
            if has_tags(new_lyrics):
                project["lyrics"] = new_lyrics
                project["sections"] = parse_song_lyrics(new_lyrics)
            else:
                arr = arrange_song(new_lyrics)
                project["poem"].update({"text": new_lyrics, "form": arr["form"], "form_name": arr["form_name"]})
                project["lyrics"] = arr["song_lyrics"]
                project["sections"] = parse_song_lyrics(arr["song_lyrics"])
        self._bump(project, lyrics=True, melody=True)
        return self.recompose(project)

    # -------------------------------------------------------------- helpers
    @staticmethod
    def _title_from(text: str) -> str:
        for line in (text or "").splitlines():
            t = clean_sung_text(line)
            if t and not TAG_RE.match(line.strip()):
                return t[:18]
        return "LyricFlow 재탄생"

    @staticmethod
    def _bump(project, lyrics=False, melody=False):
        meta = project.setdefault("vocal_meta", {})
        if lyrics:
            meta["lyrics_revision"] = meta.get("lyrics_revision", 1) + 1
        if melody:
            meta["melody_revision"] = meta.get("melody_revision", 1) + 1
        meta["requires_rerender"] = True

    # ---------------------------------------------------------- pitch space
    def _tonal(self, st, G, var) -> Dict[str, Any]:
        vr = VOCAL_RANGES[st["vocal_range"]]
        mode = st["mode"]
        shift = G["key_shift"] + var.get("key_shift", 0)
        if st["key"] != "auto" and st["key"] in NOTE_TO_SEMITONE:
            pc = NOTE_TO_SEMITONE[st["key"]]
            anchor = vr["center"] - 5
            tonic = min((n for n in range(anchor - 6, anchor + 7) if n % 12 == pc), key=lambda n: abs(n - anchor))
        else:
            tonic = vr["center"] - 5 + shift
            # keep the chorus inside the range
            while tonic + 14 > vr["max"]:
                tonic -= 1
            while tonic - 4 < vr["min"] - 3:
                tonic += 1
        do_pc = (tonic - (0 if mode == "major" else 9)) % 12
        return {"tonic": tonic, "do_pc": do_pc, "mode": mode, "vr": vr,
                "key_name": NOTE_NAMES[tonic % 12] + ("" if mode == "major" else "m")}

    @staticmethod
    def _ladder(tonal, transpose=0) -> Tuple[List[int], int]:
        do_pc = (tonal["do_pc"] + transpose) % 12
        tonic = tonal["tonic"] + transpose
        lad = [n for n in range(tonic - 14, tonic + 26) if (n - do_pc) % 12 in PENTATONIC]
        return lad, lad.index(tonic)

    @staticmethod
    def _chord(do_pc: int, degree: int, seventh: bool) -> Dict[str, Any]:
        idx = [degree, degree + 2, degree + 4] + ([degree + 6] if seventh else [])
        rel = [MAJOR_STEPS[i % 7] + 12 * (i // 7) for i in idx]
        root_pc = (do_pc + rel[0]) % 12
        return {"degree": degree, "root_pc": root_pc, "pcs": [(do_pc + r) % 12 for r in rel], "rel": rel}

    # ------------------------------------------------------------ rhythm
    def _line_bars(self, line, G, sec_type, origin) -> int:
        n = line["syllable_count"]
        rap = bool(G.get("rap_verses")) and sec_type == "verse" and origin == "original"
        spb = 3.6 if rap else G["syllables_per_beat"]
        hold = 0.5 if rap else G["hold"]
        beats = n / spb + hold
        if beats <= 8.5:
            return 2
        if beats <= 12.5 and not rap:
            return 3 if sec_type in ("verse", "bridge") else 4
        return 4

    def _line_rhythm(self, line, bars, G, sec_type, origin, rng) -> List[Tuple[float, float]]:
        """(onset, duration) in beats from the start of the line, one per syllable."""
        P = bars * 4.0
        rap = bool(G.get("rap_verses")) and sec_type == "verse" and origin == "original"
        g = 0.25 if rap else G["grid"]
        hold = 0.5 if rap else G["hold"] + (0.5 if sec_type == "chorus" and G["grid"] >= 0.5 else 0.0)
        feet = [len(f) for f in line["eumbo"]] or [line["syllable_count"]]
        n = sum(feet)
        start = 0.0
        if sec_type == "chorus" and G["grid"] <= 0.25 and rng.random() < 0.5:
            start = 0.5  # K-pop: 반 박 늦게 들어가는 훅
        content = max(g * n, P - hold - start)
        weights = [k + 1.0 for k in feet]
        tot = sum(weights)
        windows = [max(g * k, _snap(content * w / tot, g)) for k, w in zip(feet, weights)]
        # keep the windows inside the content area
        over = sum(windows) - content
        i = len(windows) - 1
        while over > 1e-6 and i >= 0:
            cut = min(over, windows[i] - g * feet[i])
            windows[i] -= cut
            over -= cut
            i -= 1
        max_step = {0.5: 1.0, 0.25: 0.5}.get(G["grid"], 1.0)
        if rap:
            max_step = 0.25
        out: List[Tuple[float, float]] = []
        t = start
        for k, w in zip(feet, windows):
            q = g
            step = math.floor((w / (k + 0.5)) / q) * q
            while step < q and q > 0.125:
                q /= 2
                step = math.floor((w / (k + 0.5)) / q) * q
            step = max(q, min(step, max_step))
            onsets = [t + j * step for j in range(k)]
            # dotted lilt (긴-짧은) on pairs, a Korean-pop favourite
            if not rap and step == 0.5 and k >= 3 and rng.random() < 0.4:
                for j in range(0, k - 1, 2):
                    onsets[j + 1] = onsets[j] + 0.75 if j + 1 < k - 1 else onsets[j + 1]
            for j in range(k):
                nxt = onsets[j + 1] if j + 1 < k else t + w
                out.append((onsets[j], max(0.1, nxt - onsets[j])))
            t += w
        # last syllable of the line is held to the end of the phrase (breath kept)
        if out:
            o, _ = out[-1]
            out[-1] = (o, max(out[-1][1], P - o - 0.35))
        return out

    # ------------------------------------------------------------- melody
    def _contour(self, sec_type, li, n_lines, mode, is_final, rap, mod) -> Tuple[List[Tuple[float, float]], int]:
        """Contour points [(x, pentatonic step)] and the end step."""
        bump = 1 if mod == "up" else (-1 if mod == "down" else 0)
        if rap:
            return [(0.0, 1), (1.0, 1)], 0
        if sec_type == "verse":
            end = 3 if li % 2 == 0 and li != n_lines - 1 else 0
            return [(0.0, 0), (0.45, 3 + bump), (1.0, end)], end
        if sec_type == "pre":
            return [(0.0, 1), (0.7, 4 + bump), (1.0, 4)], 4
        if sec_type == "bridge":
            return [(0.0, 2), (0.5, 4 + bump), (1.0, 3)], 3
        # chorus: antecedent (A) / consequent (B)
        part = li % 4
        last = li == n_lines - 1
        if part in (0, 2):
            end = 4 if not last else 0
            return [(0.0, 3 + bump), (0.15, 5 + bump), (0.6, 4 + bump), (1.0, end)], end
        end = 0 if (last or part == 3) else 2
        if last and is_final:
            end = 5  # 마지막 후렴은 높은 으뜸음으로 맺음
        return [(0.0, 4 + bump), (0.5, 3 + bump), (1.0, end)], end

    def _line_pitches(self, onsets, line, contour, end_step, ladder, ti, chords_at, rap, rng) -> List[int]:
        def target(x):
            for (x0, y0), (x1, y1) in zip(contour, contour[1:]):
                if x0 <= x <= x1:
                    return y0 + (y1 - y0) * ((x - x0) / (x1 - x0) if x1 > x0 else 0)
            return contour[-1][1]

        n = len(onsets)
        span = (onsets[-1] - onsets[0]) or 1.0
        steps: List[int] = []
        prev = None
        feet = line["eumbo"]
        foot_of = [fi for fi, f in enumerate(feet) for _ in f]
        for i, o in enumerate(onsets):
            x = (o - onsets[0]) / span
            s = target(x)
            if rap:
                s = 2 if (i == 0 or foot_of[i] != foot_of[i - 1]) else (1 if rng.random() < 0.7 else 0)
            elif i not in (0, n - 1) and rng.random() < 0.3:
                s += rng.choice((-1, 1))
            s = int(round(s))
            if prev is not None and abs(s - prev) > 2 and not (i == 1 and contour[1][1] - contour[0][1] >= 2):
                s = prev + (2 if s > prev else -2)
            # strong beats prefer chord tones
            if not rap and abs(o - round(o)) < 1e-6:
                pcs = chords_at(o)
                cand = [s, s + 1, s - 1]
                for c in cand:
                    j = ti + c
                    if 0 <= j < len(ladder) and ladder[j] % 12 in pcs:
                        s = c
                        break
            steps.append(s)
            prev = s
        steps[-1] = end_step
        # repeated words within a line repeat their tune ("아리랑 아리랑")
        pos = 0
        starts = []
        for f in feet:
            starts.append(pos)
            pos += len(f)
        for fi in range(1, len(feet)):
            if feet[fi] == feet[fi - 1] and fi != len(feet) - 1:
                a, b = starts[fi - 1], starts[fi]
                for k in range(len(feet[fi])):
                    steps[b + k] = steps[a + k]
        return [ladder[max(0, min(len(ladder) - 1, ti + s))] for s in steps]

    def _ornaments(self, notes, G, tonal, ladder, sec_type, rng) -> None:
        orn = G["ornament"]
        bpm_factor = 1.0
        do_pc = tonal["do_pc"]
        for i, n in enumerate(notes):
            if n.get("rap"):
                continue
            last = i == len(notes) - 1
            pc_rel = (n["pitch"] - do_pc) % 12
            if last and tonal["mode"] == "minor" and pc_rel == 0 and rng.random() < orn["kkeokgi_prob"]:
                n["ornament"] = {"type": "toeseong", "depth": 1, "at": 0.55}   # 꺾기: 도 → 시
            elif last and sec_type == "chorus" and G["grid"] <= 0.25 and rng.random() < orn["kkeokgi_prob"] * 0.6:
                n["ornament"] = {"type": "toeseong", "depth": 2, "at": 0.7}    # 끝음 떨어뜨리기
            elif n["duration"] * bpm_factor >= orn["yoseong_min_beats"]:
                n["ornament"] = {"type": "yoseong", "depth": orn["yoseong_depth"], "rate": orn["rate"], "onset": 0.45}
            elif i == 0 and sec_type == "chorus" and rng.random() < orn["grace_prob"]:
                n["ornament"] = {"type": "grace_above", "depth": 2}

    # -------------------------------------------------------- version build
    def _compose_version(self, project: Dict[str, Any], v: str) -> Dict[str, Any]:
        st = project["fusion_settings"]
        vs = st["versions"][v]
        g = vs["genre"]
        G = GENRES[g]
        var = vs.get("var", {})
        seed = st["seed"]
        tonal = self._tonal(st, G, var)
        bpm = G["bpm"] + var.get("tempo_delta", 0)
        pattern = var.get("pattern", 0)
        salts_v = st.get("salts", {}).get(v, {})
        mel_salt = var.get("melody_salt", "")
        rhy_salt = var.get("rhythm_salt", "")

        tracks = {
            "lead": {"name": G["track_names"]["lead"], "instrument": "voice", "color": "#10B981", "notes": []},
            "chords": {"name": G["track_names"]["chords"], "instrument": G["instruments"]["chords"], "color": "#C084FC", "notes": []},
            "bass": {"name": G["track_names"]["bass"], "instrument": G["instruments"]["bass"], "color": "#38BDF8", "notes": []},
            "drums": {"name": G["track_names"]["drums"], "instrument": G["instruments"]["drums"], "color": "#F59E0B", "notes": []},
            "gugak": {"name": G["track_names"]["gugak"], "instrument": G["instruments"]["gugak"], "color": "#F97316", "notes": []},
        }

        sections = project["sections"]
        # bars for every sung line
        line_bars = {}
        for si, sec in enumerate(sections):
            for li, line in enumerate(sec["lines"]):
                line_bars[(si, li)] = self._line_bars(line, G, sec["type"], line.get("origin", sec["origin"]))

        # theme = first chorus' first two lines (fallback: first sung lines)
        theme_src = next(((si, sec) for si, sec in enumerate(sections) if sec["type"] == "chorus" and sec["lines"]), None) \
            or next(((si, sec) for si, sec in enumerate(sections) if sec["lines"]), None)
        theme_lines = theme_src[1]["lines"][:2] if theme_src else []
        theme_bars = sum(line_bars[(theme_src[0], i)] for i in range(len(theme_lines))) if theme_src else 4
        theme_bars = max(4, theme_bars)

        hook_cache: Dict[str, Tuple[List[Tuple[float, float]], List[int]]] = {}
        motif_cache: Dict[Tuple, List[Tuple[float, float]]] = {}
        theme_notes: List[Dict[str, Any]] = []
        layout = []
        sheet = []
        bar = 0
        total_sung_sections = [s for s in sections if s["lines"]]
        final_idx = max((i for i, s in enumerate(sections) if s["type"] == "chorus" and s["lines"]), default=-1)
        mod_semis = G.get("final_chorus_modulation", 0)
        if mod_semis and tonal["tonic"] + 12 + mod_semis + 2 > tonal["vr"]["max"] + 1:
            mod_semis = 1 if tonal["tonic"] + 13 + 2 <= tonal["vr"]["max"] + 1 else 0

        pending_instrumental = []
        for si, sec in enumerate(sections):
            st_type = sec["type"]
            transpose = mod_semis if (mod_semis and si >= final_idx >= 0) else 0
            ladder, ti = self._ladder(tonal, transpose)
            sec_salts = salts_v.get(sec["name"], {})
            hook_salts = salts_v.get("#hook", {})
            prog_key = {"verse": "verse", "pre": "pre", "chorus": "chorus", "bridge": "bridge"}.get(st_type, "chorus")
            prog = G["progressions"][tonal["mode"]][prog_key]
            sec_start_bar = bar
            lines_layout = []

            if not sec["lines"]:
                n_bars = theme_bars + (2 if st_type == "outro" else 0)
                chords = [self._chord((tonal["do_pc"] + transpose) % 12, prog[b % len(prog)], G["seventh"]) for b in range(n_bars)]
                if st_type == "outro":
                    chords[-1] = self._chord((tonal["do_pc"] + transpose) % 12, 0 if tonal["mode"] == "major" else 5, G["seventh"])
                pending_instrumental.append((si, sec_start_bar, n_bars, transpose))
                self._render_accompaniment(tracks, G, sec, st_type, sec_start_bar, n_bars, chords, tonal, transpose,
                                           pattern + sec_salts.get("chords", 0), sec_salts.get("drums", 0), sec_salts.get("mod"), [])
                bar += n_bars
            else:
                chords_all = []
                lead_lines = []
                for li, line in enumerate(sec["lines"]):
                    nb = line_bars[(si, li)]
                    line_start = bar * 4.0
                    origin = line.get("origin", sec["origin"])
                    rap = bool(G.get("rap_verses")) and st_type == "verse" and origin == "original"
                    line_chords = [self._chord((tonal["do_pc"] + transpose) % 12, prog[(bar - sec_start_bar + b) % len(prog)], G["seventh"])
                                   for b in range(nb)]
                    chords_all += line_chords

                    sig = (st_type, tuple(len(f) for f in line["eumbo"]), nb, rap)
                    lead_salt = (hook_salts if st_type == "chorus" else sec_salts).get("lead", 0)
                    if line.get("locked"):
                        lead_salt = 0
                    hook_key = f"{line['sung_text']}|{nb}|{transpose}"
                    if st_type == "chorus" and hook_key in hook_cache:
                        rhythm, pitches = hook_cache[hook_key]
                    else:
                        if sig in motif_cache:
                            rhythm = motif_cache[sig]
                        else:
                            rhythm = self._line_rhythm(line, nb, G, st_type, origin,
                                                       _rng(seed, g, "rhythm", sig, rhy_salt, lead_salt))
                            motif_cache[sig] = rhythm
                        contour, end_step = self._contour(st_type, li, len(sec["lines"]), tonal["mode"],
                                                          si == final_idx, rap, sec_salts.get("mod"))
                        prng = _rng(seed, g, "melody", st_type, li, line["sung_text"] if st_type != "chorus" else f"hook{li % 4}",
                                    mel_salt, lead_salt)

                        def chords_at(o, _lc=line_chords):
                            return set(_lc[min(len(_lc) - 1, int(o // 4))]["pcs"])

                        pitches = self._line_pitches([o for o, _ in rhythm], line, contour, end_step, ladder, ti,
                                                     chords_at, rap, prng)
                        # hook motif: the 3rd chorus line echoes the 1st when the shape matches
                        if st_type == "chorus" and li % 4 == 2 and sec["lines"][li - 2]["eumbo"] and \
                                [len(f) for f in sec["lines"][li - 2]["eumbo"]] == [len(f) for f in line["eumbo"]]:
                            prev_key = f"{sec['lines'][li - 2]['sung_text']}|{line_bars[(si, li - 2)]}|{transpose}"
                            if prev_key in hook_cache:
                                pitches = list(hook_cache[prev_key][1])
                                pitches[-1] = ladder[max(0, min(len(ladder) - 1, ti + end_step))]
                        if st_type == "chorus":
                            hook_cache[hook_key] = (rhythm, pitches)

                    notes = []
                    for (o, d), p, syl in zip(rhythm, pitches, line["syllables"]):
                        notes.append({"pitch": p, "time": line_start + o, "duration": max(0.12, d * (0.92 if d < 1 else 0.96)),
                                      "velocity": 88 if (o == rhythm[0][0]) else 80, "lyric": syl,
                                      **({"rap": True} if rap else {})})
                    self._ornaments(notes, G, tonal, ladder, st_type, _rng(seed, g, "orn", si, li, mel_salt))
                    if sec_salts.get("mod") == "up":
                        for nn in notes:
                            nn["velocity"] = min(120, nn["velocity"] + 8)
                    elif sec_salts.get("mod") == "down":
                        for nn in notes:
                            nn["velocity"] = max(40, nn["velocity"] - 10)
                    tracks["lead"]["notes"].extend(notes)
                    lead_lines.append((line_start, line_start + nb * 4.0, notes))
                    lines_layout.append({"start_beat": round(line_start, 4), "end_beat": round(line_start + nb * 4.0, 4),
                                         "bars": nb})
                    bar += nb

                if theme_src and si == theme_src[0]:
                    t0 = lead_lines[0][0]
                    for (ls, le, ns) in lead_lines[:2]:
                        for n in ns:
                            theme_notes.append({k: val for k, val in n.items() if k not in ("lyric", "rap")} | {"time": n["time"] - t0})
                self._render_accompaniment(tracks, G, sec, st_type, sec_start_bar, bar - sec_start_bar, chords_all, tonal,
                                           transpose, pattern + sec_salts.get("chords", 0), sec_salts.get("drums", 0),
                                           sec_salts.get("mod"), lead_lines)

            for b in range(sec_start_bar, bar):
                sheet.append({"measure": b + 1, "section": sec["name"],
                              "chord": self._chord_name((tonal["do_pc"] + transpose) % 12,
                                                        (G["progressions"][tonal["mode"]][prog_key])[(b - sec_start_bar) % len(prog)],
                                                        G["seventh"])})
            layout.append({"name": sec["name"], "start_measure": sec_start_bar, "measures": bar - sec_start_bar,
                           "lines": lines_layout})

        # 국악기 theme in intro / interlude / outro
        for si, start_bar, n_bars, transpose in pending_instrumental:
            self._render_theme(tracks["gugak"]["notes"], theme_notes, start_bar * 4.0, n_bars, G, tonal, transpose,
                               sections[si]["type"])

        for t in tracks.values():
            t["notes"] = [n for n in t["notes"] if n["duration"] > 0]
            for n in t["notes"]:
                n["time"] = round(n["time"], 4)
                n["duration"] = round(n["duration"], 4)
            t["notes"].sort(key=lambda n: (n["time"], n["pitch"]))
        self._swing(tracks, G)
        self._add_slides(tracks["lead"]["notes"])

        return {
            "variant_type": g,
            "variant_name": vs.get("label", G["name"]),
            "genre": g,
            "genre_name": G["name"],
            "fit": vs.get("fit"),
            "reason": vs.get("reason", ""),
            "direction": G["direction"],
            "recommended_use": G["recommended_use"],
            "key_name": tonal["key_name"],
            "final_note": tonal["key_name"],
            "mode": tonal["mode"],
            "bpm": bpm,
            "total_measures": bar,
            "final_chorus_modulation": mod_semis,
            "layout": layout,
            "instruments": {k: t["instrument"] for k, t in tracks.items()},
            "tracks": tracks,
            "sheet_chords": sheet,
            "var": var,
        }

    @staticmethod
    def _chord_name(do_pc, degree, seventh):
        root = NOTE_NAMES[(do_pc + MAJOR_STEPS[degree]) % 12]
        minor = degree in (1, 2, 5)
        if degree == 6:
            return root + "m7b5" if seventh else root + "dim"
        if seventh:
            return root + ("m7" if minor else ("7" if degree == 4 else "maj7"))
        return root + ("m" if minor else "")

    # -------------------------------------------------------- accompaniment
    @staticmethod
    def _voicing(chord, low=58, high=72, extra_top=False):
        notes = []
        for pc in chord["pcs"]:
            n = low + ((pc - low) % 12)
            if n > high:
                n -= 12
            notes.append(n)
        notes = sorted(set(notes))
        if extra_top:
            notes.append(notes[0] + 12)
        return notes

    @staticmethod
    def _bass_note(chord, low=36):
        return low + ((chord["root_pc"] - low) % 12)

    def _render_accompaniment(self, tracks, G, sec, st_type, start_bar, n_bars, chords, tonal, transpose,
                              pattern, drum_salt, mod, lead_lines):
        g = [k for k, v in GENRES.items() if v is G][0]
        ch, bs, dr, gg = (tracks[k]["notes"] for k in ("chords", "bass", "drums", "gugak"))
        vel_boost = 8 if mod == "up" else (-12 if mod == "down" else 0)
        is_final = sec.get("final")
        for b in range(n_bars):
            t0 = (start_bar + b) * 4.0
            c = chords[b] if b < len(chords) else chords[-1]
            nxt = chords[b + 1] if b + 1 < len(chords) else c
            voi = self._voicing(c)
            root = self._bass_note(c)
            first, last = b == 0, b == n_bars - 1

            # ---------------- chords
            if g == "ballad_ost":
                if st_type in ("chorus",) or (st_type == "interlude"):
                    ch.append({"pitch": root + 12, "time": t0, "duration": 1.9, "velocity": 60 + vel_boost})
                    ch.append({"pitch": root + 12, "time": t0 + 2, "duration": 1.9, "velocity": 56 + vel_boost})
                    for beat in range(4):
                        for p in self._voicing(c, 60, 74, extra_top=True):
                            ch.append({"pitch": p, "time": t0 + beat, "duration": 0.9, "velocity": (66 if beat in (0, 2) else 56) + vel_boost})
                elif st_type == "pre":
                    for k in range(8):
                        for p in voi:
                            ch.append({"pitch": p, "time": t0 + k * 0.5, "duration": 0.45, "velocity": 50 + k * 2 + vel_boost})
                else:
                    arp = [root + 12, root + 19] + voi + [voi[1]]
                    order = [0, 1, 2, 3, 4, 3, 2, 1] if pattern % 2 == 0 else [0, 2, 1, 3, 2, 4, 3, 1]
                    for k, oi in enumerate(order):
                        p = arp[oi % len(arp)]
                        ch.append({"pitch": p, "time": t0 + k * 0.5, "duration": 0.9 if k < 7 else 0.5, "velocity": 52 + vel_boost})
            elif g == "indie_acoustic":
                gv = self._voicing(c, 52, 67)
                groot = 40 + ((c["root_pc"] - 40) % 12)
                if st_type in ("chorus", "pre", "interlude"):
                    strums = [(0, "d"), (1, "d"), (1.5, "u"), (2.5, "u"), (3, "d"), (3.5, "u")] if pattern % 2 == 0 else \
                             [(0, "d"), (0.75, "u"), (1.5, "d"), (2.5, "d"), (3.25, "u")]
                    for i, (pos, d) in enumerate(strums):
                        nxt_pos = strums[i + 1][0] if i + 1 < len(strums) else 4
                        chord_notes = [groot] + gv if d == "d" else list(reversed(gv))
                        for k, p in enumerate(chord_notes):
                            ch.append({"pitch": p, "time": t0 + pos + k * 0.02, "duration": max(0.2, nxt_pos - pos - 0.05),
                                       "velocity": (72 if d == "d" else 58) + vel_boost})
                else:
                    seq = [groot, gv[1], gv[2], gv[-1], gv[2], gv[1], groot + 7, gv[2]]
                    for k, p in enumerate(seq):
                        ch.append({"pitch": p, "time": t0 + k * 0.5, "duration": 0.9, "velocity": 56 + vel_boost})
            elif g == "kpop_fusion":
                if st_type in ("chorus", "interlude", "bridge", "intro", "outro"):
                    for p in self._voicing(c, 60, 75):
                        ch.append({"pitch": p, "time": t0, "duration": 3.9, "velocity": 44 + vel_boost})
                if st_type in ("chorus", "interlude"):
                    for pos in (0.5, 1.5, 2.5, 3.5):
                        for p in voi:
                            ch.append({"pitch": p + 12, "time": t0 + pos, "duration": 0.22, "velocity": 62 + vel_boost})
                elif st_type in ("verse", "pre"):
                    poss = [0, 0.75, 1.5, 2.5, 3.25] if pattern % 2 == 0 else [0, 0.5, 1.25, 2, 2.75, 3.5]
                    for pos in poss:
                        for p in voi:
                            ch.append({"pitch": p + 12, "time": t0 + pos, "duration": 0.2,
                                       "velocity": (58 if st_type == "verse" else 64) + vel_boost})
            else:  # hiphop_lofi
                lv = self._voicing(c, 57, 72)
                for pos, dur, vel in ((0, 1.4, 58), (2.5, 0.9, 50)) if pattern % 2 == 0 else ((0, 0.9, 58), (1.5, 0.6, 46), (3, 0.9, 52)):
                    for p in lv:
                        ch.append({"pitch": p, "time": t0 + pos, "duration": dur, "velocity": vel + vel_boost})

            # ---------------- bass
            approach = self._bass_note(nxt) + (1 if self._bass_note(nxt) < root else -1) * 2
            if g == "ballad_ost":
                if st_type in ("chorus", "interlude"):
                    bs += [{"pitch": root, "time": t0, "duration": 1.4, "velocity": 84},
                           {"pitch": root, "time": t0 + 1.5, "duration": 0.45, "velocity": 70},
                           {"pitch": root + 7, "time": t0 + 2, "duration": 1.4, "velocity": 76},
                           {"pitch": approach, "time": t0 + 3.5, "duration": 0.45, "velocity": 66}]
                elif st_type == "pre":
                    bs += [{"pitch": root, "time": t0, "duration": 1.9, "velocity": 76}, {"pitch": root, "time": t0 + 2, "duration": 1.9, "velocity": 72}]
                elif st_type != "intro" or b >= n_bars // 2:
                    bs.append({"pitch": root, "time": t0, "duration": 3.9, "velocity": 72})
            elif g == "indie_acoustic":
                if st_type not in ("intro",):
                    bs += [{"pitch": root, "time": t0, "duration": 0.95, "velocity": 78},
                           {"pitch": root, "time": t0 + 1.5, "duration": 0.45, "velocity": 64},
                           {"pitch": root + 7, "time": t0 + 2, "duration": 0.95, "velocity": 72},
                           {"pitch": approach, "time": t0 + 3.5, "duration": 0.45, "velocity": 62}]
            elif g == "kpop_fusion":
                if st_type in ("chorus", "interlude"):
                    for k in range(8):
                        bs.append({"pitch": root + (12 if k % 2 else 0), "time": t0 + k * 0.5, "duration": 0.4, "velocity": 86})
                elif st_type == "bridge":
                    bs.append({"pitch": root, "time": t0, "duration": 3.8, "velocity": 76})
                elif st_type in ("verse", "pre", "outro"):
                    for pos, d in ((0, 0.6), (0.75, 0.4), (1.5, 0.4), (2.5, 0.6), (3.5, 0.4)):
                        bs.append({"pitch": root, "time": t0 + pos, "duration": d, "velocity": 82})
            else:
                if st_type != "intro" or b >= 1:
                    bs += [{"pitch": root, "time": t0, "duration": 1.4, "velocity": 80},
                           {"pitch": root + 7, "time": t0 + 1.75, "duration": 0.5, "velocity": 64},
                           {"pitch": root, "time": t0 + 2.5, "duration": 0.9, "velocity": 72},
                           {"pitch": approach, "time": t0 + 3.5, "duration": 0.45, "velocity": 60}]

            # ---------------- drums (with 장구)
            self._drum_bar(dr, g, st_type, t0, first, last, is_final, pattern + drum_salt, vel_boost, b, n_bars)

        # ---------------- 국악기 answers / doubling during sung sections
        if lead_lines:
            self._render_gugak_answers(gg, g, st_type, lead_lines, tonal, transpose, pattern)

    def _drum_bar(self, dr, g, st, t0, first, last, is_final, pat, vb, b, n_bars):
        def hit(p, pos, vel, dur=0.2):
            dr.append({"pitch": p, "time": t0 + pos, "duration": dur, "velocity": max(20, min(127, vel + vb))})

        def janggu(pos, stroke, vel):
            if stroke == "덩":
                hit(JK, pos, vel)
                hit(JD, pos, int(vel * 0.9))
            elif stroke == "쿵":
                hit(JK, pos, vel)
            elif stroke == "덕":
                hit(JD, pos, vel)
            elif stroke == "기덕":
                hit(JD, pos, int(vel * 0.5), 0.1)
                hit(JD, pos + 0.125, vel)

        if g == "ballad_ost":
            if st == "intro" or (st == "verse" and b < 2 and n_bars <= 8):
                return
            if st == "verse":
                hit(RIM, 1, 44)
                hit(RIM, 3, 44)
                if n_bars > 8 or b >= 2:
                    hit(K, 0, 62)
                    hit(K, 2.5, 50)
                    for k in range(8):
                        hit(HH, k * 0.5, 34 if k % 2 else 42)
            elif st == "pre":
                hit(K, 0, 64)
                hit(K, 2, 58)
                janggu(0, "쿵", 58)
                janggu(2.5, "덕", 54)
                hit(RIM, 1, 46)
                hit(RIM, 3, 46)
                if last:
                    for k in range(4):
                        hit(S, 3 + k * 0.25, 50 + k * 8)
            elif st in ("chorus", "interlude"):
                if first:
                    hit(CR, 0, 82, 1.5)
                hit(K, 0, 86)
                hit(K, 2.5, 64)
                hit(K, 3 if pat % 2 else 2, 72)
                hit(S, 1, 80)
                hit(S, 3, 82)
                for k in range(8):
                    hit(HH, k * 0.5, 50 if k % 2 == 0 else 38)
                if is_final and b % 2 == 1:
                    hit(OH, 3.5, 56)
                if last and st == "chorus":
                    for k in range(4):
                        hit(S, 3 + k * 0.25, 56 + k * 7)
            elif st == "bridge":
                hit(K, 0, 52)
                janggu(0, "덩", 64)
                janggu(1.5, "덕", 56)
                janggu(2, "쿵", 60)
                janggu(3, "덕", 58)
                janggu(3.5, "기덕", 54)
            elif st == "outro":
                if first:
                    hit(CR, 0, 70, 2)
                    hit(K, 0, 70)
            return

        if g == "indie_acoustic":
            if st in ("intro", "interlude", "outro"):
                for k in range(8):
                    hit(SH, k * 0.5, 40 if k % 2 == 0 else 30)
                if st == "outro" and first:
                    hit(K, 0, 60)
                return
            if st == "bridge":
                for pos, s in ((0, "쿵"), (1, "덕"), (1.5, "덕"), (2.5, "쿵"), (3, "덕")):
                    janggu(pos, s, 60)
                for k in range(8):
                    hit(SH, k * 0.5, 34)
                return
            for k in range(8 if st == "verse" else 16):
                step = 0.5 if st == "verse" else 0.25
                hit(SH, k * step, 40 if k % 2 == 0 else 28)
            if st == "verse":
                hit(K, 0, 62)
                hit(K, 2.5, 54)
                hit(RIM, 1, 46)
                hit(RIM, 3, 46)
            else:
                if first and st == "chorus":
                    hit(CR, 0, 74, 1.5)
                hit(K, 0, 78)
                hit(K, 1.5, 62)
                hit(K, 2.5, 70)
                hit(S, 1, 72)
                hit(S, 3, 74)
                for k in range(8):
                    hit(HH, k * 0.5, 42 if k % 2 == 0 else 32)
            return

        if g == "kpop_fusion":
            hemiola = [(0, "덩"), (0.75, "덕"), (1.5, "쿵"), (2.25, "덕"), (3, "쿵"), (3.5, "덕")]
            if st == "intro":
                for pos, s in hemiola:
                    janggu(pos, s, 72)
                if b >= n_bars // 2:
                    for k in range(4):
                        hit(K, k, 84)
                    hit(CL, 1, 70)
                    hit(CL, 3, 72)
                return
            if st == "verse":
                for pos in ((0, 1.75, 2.5) if pat % 2 == 0 else (0, 0.75, 2.5, 3.25)):
                    hit(K, pos, 90)
                hit(CL, 2, 84)
                for k in range(16):
                    hit(HH, k * 0.25, 46 if k % 2 == 0 else 32)
                if b % 2 == 1:
                    for k in range(3):
                        hit(HH, 3.5 + k * (0.5 / 3), 40)
                return
            if st == "pre":
                for k in range(4):
                    hit(K, k, 86)
                janggu(0, "덩", 74)
                janggu(2, "쿵", 66)
                step = 0.25 if last else 0.5
                for k in range(int(4 / step)):
                    hit(S, k * step, 44 + int(k * step * 8))
                return
            if st in ("chorus", "interlude"):
                if first:
                    hit(CR, 0, 90, 1.5)
                for k in range(4):
                    hit(K, k, 96)
                hit(CL, 1, 88)
                hit(CL, 3, 90)
                for k in range(4):
                    hit(OH, k + 0.5, 54)
                for k in range(16):
                    hit(HH, k * 0.25, 30)
                for pos, s in hemiola:
                    janggu(pos, s, 76 if st == "interlude" else 66)
                return
            if st == "bridge":
                hit(K, 0, 86)
                hit(CL, 2, 76)
                for k in range(8):
                    hit(HH, k * 0.5, 36)
                janggu(0, "덩", 62)
                janggu(3.5, "덕", 56)
                return
            if st == "outro":
                if first:
                    for pos, s in hemiola:
                        janggu(pos, s, 76)
                elif last:
                    janggu(0, "덩", 84)
                return

        # hiphop_lofi
        if st == "intro":
            for k in range(8):
                hit(HH, k * 0.5, 30)
            if b >= n_bars // 2:
                hit(K, 0, 70)
            return
        if st == "bridge":
            hit(K, 0, 72)
            hit(S, 3, 58)
            janggu(0, "쿵", 54)
            janggu(2.5, "덕", 52)
            return
        if st == "outro":
            if first:
                hit(K, 0, 72)
                hit(S, 1, 56)
            return
        hit(K, 0, 84)
        hit(K, 1.75, 62)
        hit(K, 2.5, 72)
        hit(S, 1, 60)
        hit(S, 3, 62)
        for k in range(8):
            hit(HH, k * 0.5, 40 if k % 2 == 0 else 28)
        if b % 2 == 1:
            janggu(3.75, "덕", 54)
        if st == "chorus" and b % 4 == 3:
            hit(OH, 3.5, 42)

    def _render_gugak_answers(self, gg, g, st_type, lead_lines, tonal, transpose, pattern):
        ladder, ti = self._ladder(tonal, transpose)
        octave = 12 if g == "ballad_ost" else 0
        if g == "kpop_fusion" and st_type == "chorus":
            # 해금이 훅을 함께 부름 (한 옥타브 위, 범위 안에서)
            for (_, _, notes) in lead_lines:
                up = 12 if max(n["pitch"] for n in notes) + 12 <= 88 else 0
                for n in notes:
                    gg.append({"pitch": n["pitch"] + up, "time": n["time"], "duration": n["duration"], "velocity": 50,
                               **({"ornament": n["ornament"]} if n.get("ornament") else {})})
            return
        if g == "hiphop_lofi" and st_type == "verse":
            # 가야금 루프 (샘플처럼 2마디 반복)
            first_notes = [n for (_, _, ns) in lead_lines for n in ns][:6]
            if not first_notes:
                return
            riff = [ladder[max(0, min(len(ladder) - 1, ladder.index(min(ladder, key=lambda x: abs(x - n["pitch"])))))] for n in first_notes]
            start = lead_lines[0][0]
            end = lead_lines[-1][1]
            t = start
            while t < end - 0.5:
                for k, p in enumerate(riff):
                    pos = t + [0, 0.5, 1.5, 2, 3, 3.5][k % 6] + (4 if k >= 6 else 0)
                    if pos < end:
                        gg.append({"pitch": p, "time": pos, "duration": 0.45, "velocity": 42})
                t += 8
            return
        every = 1 if g in ("indie_acoustic",) or st_type == "chorus" else 2
        for idx, (ls, le, notes) in enumerate(lead_lines):
            if idx % every != (every - 1) or not notes:
                continue
            last = notes[-1]
            win_start = last["time"] + 1.0
            win_end = le - 0.3
            if win_end - win_start < 1.2:
                continue
            tail = [n["pitch"] for n in notes[-3:]]
            # 응답 가락: 마지막 소리를 받아 위에서 내려오며 이어 줌
            top_i = ladder.index(min(ladder, key=lambda x: abs(x - tail[-1]))) + 2
            seq = [ladder[max(0, min(len(ladder) - 1, top_i - k))] for k in range(4)]
            step = 0.5 if g != "ballad_ost" else max(0.5, min(1.0, (win_end - win_start) / 4))
            for k, p in enumerate(seq):
                t = win_start + k * step
                if t >= win_end:
                    break
                dur = step * 0.95 if k < len(seq) - 1 else max(step, win_end - t)
                note = {"pitch": p + octave, "time": t, "duration": dur, "velocity": 58}
                if dur >= 1.2 and g in ("ballad_ost", "kpop_fusion"):
                    note["ornament"] = {"type": "yoseong", "depth": 0.5, "rate": 4.6, "onset": 0.35}
                gg.append(note)
        if g == "ballad_ost" and st_type == "bridge":
            # 대금 대선율: 마디마다 긴 음
            for (ls, le, notes) in lead_lines:
                t = ls
                while t < le - 0.5:
                    near = [n["pitch"] for n in notes if t <= n["time"] < t + 4] or [notes[-1]["pitch"]]
                    tgt = max(near) + 3
                    p = min(ladder, key=lambda x: abs(x - tgt)) + 12
                    gg.append({"pitch": p, "time": t + 0.5, "duration": 3.2, "velocity": 50,
                               "ornament": {"type": "yoseong", "depth": 0.45, "rate": 4.4, "onset": 0.4}})
                    t += 4

    def _render_theme(self, gg, theme_notes, start, n_bars, G, tonal, transpose, st_type):
        if not theme_notes:
            return
        octave = 12 if G["instruments"]["gugak"] in ("daegeum", "haegeum") and max(n["pitch"] for n in theme_notes) + 12 <= 88 else 0
        span = n_bars * 4.0
        for n in theme_notes:
            if n["time"] >= span - 0.25:
                continue
            note = {k: v for k, v in n.items() if k not in ("slide_from",)}
            note["pitch"] = n["pitch"] + octave + transpose
            note["time"] = start + n["time"]
            note["duration"] = min(n["duration"], span - n["time"])
            note["velocity"] = 66
            if note["duration"] >= 1.5:
                note["ornament"] = {"type": "yoseong", "depth": 0.55, "rate": 4.6, "onset": 0.35}
            gg.append(note)
        if st_type == "outro":
            ladder, ti = self._ladder(tonal, transpose)
            gg.append({"pitch": ladder[ti] + octave, "time": start + span - 8.0, "duration": 7.5, "velocity": 60,
                       "ornament": {"type": "yoseong", "depth": 0.5, "rate": 4.2, "onset": 0.3}})

    @staticmethod
    def _swing(tracks, G):
        sw = G.get("swing", 0)
        if not sw:
            return
        for key in ("lead", "chords", "bass", "drums", "gugak"):
            for n in tracks[key]["notes"]:
                frac = n["time"] % 1.0
                shift = sw if abs(frac - 0.5) < 1e-6 else (sw / 2 if abs(frac - 0.25) < 1e-6 or abs(frac - 0.75) < 1e-6 else 0)
                if shift:
                    n["time"] = round(n["time"] + shift, 4)
                    # the note keeps its end point, so swung notes never overlap the next one
                    n["duration"] = round(max(0.08, n["duration"] - shift), 4)

    @staticmethod
    def _add_slides(notes):
        prev = None
        for n in notes:
            if prev is not None:
                gap = n["time"] - (prev["time"] + prev["duration"])
                if gap < 0.1 and 0 < abs(n["pitch"] - prev["pitch"]) <= 5 and not n.get("rap"):
                    n["slide_from"] = prev["pitch"]
            prev = n


def apply_layout(project: Dict[str, Any], version: str) -> Dict[str, Any]:
    ver = project.get("versions", {}).get(version)
    if not ver or "layout" not in ver:
        return project
    project["active_version"] = version
    project["bpm"] = ver["bpm"]
    project["total_measures"] = ver["total_measures"]
    project["key"] = ver.get("key_name", project.get("key", "C"))
    for sec, lay in zip(project["sections"], ver["layout"]):
        sec["start_measure"] = lay["start_measure"]
        sec["measures"] = lay["measures"]
        for line, ll in zip(sec.get("lines", []), lay["lines"]):
            line["start_beat"] = ll["start_beat"]
            line["end_beat"] = ll["end_beat"]
    return project


fusion_composer = FusionComposer()
