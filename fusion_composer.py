"""
LyricFlow AI - Fusion Composer (고전시가 → 현대 음악 재탄생)

Composes a modern song (발라드·OST / 힙합·R&B / K-pop 퓨전 / 인디·어쿠스틱)
from an arranged song lyric (fusion_lyrics.arrange_song), deliberately avoiding
the trot (뽕짝) formula:

  * Topline: full 7-note scale over extended chords (add9, maj7, sus4, slash
    chords); strong beats land on 3rds/5ths/colour tones; 16th-note phrases with
    pickups, syncopation and rests; verses low and speech-like, choruses high
    with held notes; contemporary expression (appoggiaturas, short runs,
    scoops, late light vibrato) instead of 꺾기.
  * Repetition: each line type keeps a rhythm motif, identical chorus lines
    always share their melody, the 3rd hook line echoes the 1st, and the
    chorus' first two lines are the theme (주제 선율) the 국악기 plays in the
    intro, interlude and outro.
  * 국악 colour lives in the instruments: 대금·해금·가야금 themes and
    pentatonic answers, a 가야금 loop in the hip-hop version, 장구 accents and
    fills at section turns (K-pop: build-ups and the interlude drop).
  * One version per genre, ordered by mood fit; `make_variations` turns a
    chosen version into new variants of the same genre.

Deterministic for a given seed: editing a line or regenerating a section only
changes what was asked.
"""

import math
import random
import re
from typing import Any, Dict, List, Optional, Tuple

from fusion_genres import GENRES, MAJOR_STEPS, PENTATONIC, RHYTHM_CELLS, VARIATIONS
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

ROMAN = {"I": 0, "II": 1, "III": 2, "IV": 3, "V": 4, "VI": 5, "VII": 6}
CHORD_RE = re.compile(r"^(VII|VI|IV|V|III|II|I|vii|vi|iv|v|iii|ii|i)(maj7|add9|sus4|sus2|m7|7|9)?(?:/(3|5))?$")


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
        lyric_style: str = "modern",
    ) -> Dict[str, Any]:
        arrangement = arrange_song(poem or song_lyrics or "", rebirth, lyric_style=lyric_style)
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
            "lyric_style": arrangement["lyric_style"],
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
            "scale_type": "diatonic",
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

    # ================================================================ harmony
    @staticmethod
    def parse_chord(spec: str) -> Dict[str, Any]:
        m = CHORD_RE.match(spec.strip())
        if not m:
            raise ValueError(f"Bad chord spec: {spec}")
        roman, ext, inv = m.group(1), m.group(2) or "", m.group(3)
        return {"degree": ROMAN[roman.upper()], "ext": ext, "inversion": inv, "spec": spec}

    def chord(self, do_pc: int, spec: str) -> Dict[str, Any]:
        c = self.parse_chord(spec)
        d = c["degree"]
        third = d + 2
        if c["ext"] == "sus4":
            third = d + 3
        elif c["ext"] == "sus2":
            third = d + 1
        idx = [d, third, d + 4]
        color = []
        if c["ext"] in ("7", "maj7", "m7"):
            color = [d + 6]
        elif c["ext"] == "9":
            color = [d + 6, d + 8]
        elif c["ext"] == "add9":
            color = [d + 8]
        rel = lambda i: MAJOR_STEPS[i % 7] + 12 * (i // 7)
        core_pcs = [(do_pc + rel(i)) % 12 for i in idx]
        color_pcs = [(do_pc + rel(i)) % 12 for i in color]
        bass_i = {"3": third, "5": d + 4}.get(c["inversion"], d)
        root_pc = (do_pc + rel(d)) % 12
        bass_pc = (do_pc + rel(bass_i)) % 12
        minor = d in (1, 2, 5) and c["ext"] not in ("sus4", "sus2")
        name = NOTE_NAMES[root_pc] + ("m" if minor else "") + {"maj7": "maj7", "7": "7", "m7": "7", "9": "9",
                                                                  "add9": "add9", "sus4": "sus4", "sus2": "sus2"}.get(c["ext"], "")
        if d == 6 and not c["ext"]:
            name = NOTE_NAMES[root_pc] + "dim"
        if bass_pc != root_pc:
            name += "/" + NOTE_NAMES[bass_pc]
        return {"root_pc": root_pc, "bass_pc": bass_pc, "core": core_pcs, "color": color_pcs,
                "pcs": core_pcs + color_pcs, "name": name}

    # ============================================================ pitch space
    def _tonal(self, st, G, var) -> Dict[str, Any]:
        vr = VOCAL_RANGES[st["vocal_range"]]
        mode = st["mode"] if G.get("mode_pref", "poem") == "poem" else G["mode_pref"]
        shift = G["key_shift"] + var.get("key_shift", 0)
        if st["key"] != "auto" and st["key"] in NOTE_TO_SEMITONE:
            pc = NOTE_TO_SEMITONE[st["key"]]
            anchor = vr["center"] - 5
            tonic = min((n for n in range(anchor - 6, anchor + 7) if n % 12 == pc), key=lambda n: abs(n - anchor))
        else:
            tonic = vr["center"] - 5 + shift
            while tonic + 15 > vr["max"]:
                tonic -= 1
            while tonic - 3 < vr["min"] - 2:
                tonic += 1
        do_pc = (tonic - (0 if mode == "major" else 9)) % 12
        return {"tonic": tonic, "do_pc": do_pc, "mode": mode, "vr": vr,
                "key_name": NOTE_NAMES[tonic % 12] + ("" if mode == "major" else "m")}

    @staticmethod
    def _ladder(tonal, transpose=0, scale=None) -> Tuple[List[int], int]:
        do_pc = (tonal["do_pc"] + transpose) % 12
        tonic = tonal["tonic"] + transpose
        steps = scale or MAJOR_STEPS
        lad = [n for n in range(tonic - 16, tonic + 28) if (n - do_pc) % 12 in steps]
        return lad, lad.index(tonic)

    # ================================================================ rhythm
    # 랩 벌스용 리듬 셀: 8분음 위주에 16분 잇단을 섞은 플로우
    RAP_CELLS = {
        1: [[0.5]],
        2: [[0.5, 0.5], [0.25, 0.75]],
        3: [[0.25, 0.25, 0.5], [0.5, 0.25, 0.75], [0.25, 0.5, 0.5]],
        4: [[0.25, 0.25, 0.5, 0.5], [0.5, 0.25, 0.25, 0.5], [0.25, 0.25, 0.25, 0.75]],
        5: [[0.25, 0.25, 0.5, 0.25, 0.75], [0.5, 0.25, 0.25, 0.25, 0.75]],
    }

    def _rap(self, G, sec_type) -> bool:
        return bool(G.get("rap_verses")) and sec_type == "verse"

    def _estimate_beats(self, line, G, sec_type) -> float:
        M = G["melody"]
        rap = self._rap(G, sec_type)
        feet = [len(f) for f in line["eumbo"]] or [line["syllable_count"]]
        if rap:
            return 0.42 * sum(feet) + 0.25 * len(feet) + 1.0
        lib = RHYTHM_CELLS[M["cells"]]
        total = max(M["start_choices"].get(sec_type, [0.5]))
        for k in feet:
            cells = lib.get(k)
            total += (sum(sum(c) for c in cells) / len(cells)) if cells else 0.3 * k + 0.5
        total += sum(M["rest_choices"]) / len(M["rest_choices"]) * (len(feet) - 1)
        return total + M["hold"].get(sec_type, 1.5)

    def _line_bars(self, line, G, sec_type) -> int:
        return 2 if self._estimate_beats(line, G, sec_type) <= 10.0 else 4

    def _line_rhythm(self, line, nb, G, sec_type, motif, rng) -> List[Tuple[float, float]]:
        """(onset, duration) per syllable, in beats from the line start.

        Each 음보 gets a rhythm cell (short notes, foot-final syllable longer),
        feet may be separated by short rests, the phrase can start on a pickup
        and the last syllable is held. `motif` keeps the cells so later lines of
        the same section type repeat the rhythm (pop repetition)."""
        M = G["melody"]
        P = nb * 4.0
        rap = self._rap(G, sec_type)
        feet = [len(f) for f in line["eumbo"]] or [line["syllable_count"]]
        hold = 0.5 if rap else M["hold"].get(sec_type, 1.5)
        if "start" not in motif:
            motif["start"] = 0.0 if rap else rng.choice(M["start_choices"].get(sec_type, [0.5]))
        start = motif["start"]
        lib = RHYTHM_CELLS[M["cells"]]
        cells, rests = [], []
        for fi, k in enumerate(feet):
            key = (fi, k)
            if key not in motif.setdefault("cells", {}):
                if rap:
                    motif["cells"][key] = list(rng.choice(self.RAP_CELLS[k])) if k in self.RAP_CELLS \
                        else [0.25] * (k - 1) + [0.5]
                elif k in lib:
                    motif["cells"][key] = list(rng.choice(lib[k]))
                else:
                    motif["cells"][key] = [0.25] * (k - 1) + [0.75]
            cells.append(motif["cells"][key])
            if fi < len(feet) - 1:
                rkey = ("rest", fi)
                if rkey not in motif:
                    motif[rkey] = rng.choice((0.0, 0.25)) if rap else rng.choice(M["rest_choices"])
                rests.append(motif[rkey])
        body = sum(sum(c) for c in cells) + sum(rests)
        avail = P - hold - start
        factor = 1.0
        if body > avail:
            factor = avail / body
        elif body < avail * 0.55 and not rap:
            factor = min(1.5, (avail * 0.75) / body)
        onsets, durs = [], []
        t = start
        for fi, cell in enumerate(cells):
            for j, d in enumerate(cell):
                onsets.append(t)
                durs.append(d * factor)
                t += d * factor
            if fi < len(rests):
                t += rests[fi] * factor
        # quantize to the 16th grid (triplet cells at factor 1 keep their feel)
        q = 0.25
        out_on = []
        for o in onsets:
            qo = round(o / q) * q if abs(factor - 1.0) > 1e-6 or abs((o * 3) - round(o * 3)) > 1e-6 else o
            if out_on and qo <= out_on[-1] + 1e-6:
                qo = out_on[-1] + 0.125
            out_on.append(qo)
        out = []
        for i, o in enumerate(out_on):
            nxt = out_on[i + 1] if i + 1 < len(out_on) else P
            if i == len(out_on) - 1:
                d = P - o - 0.25
                if rap:
                    d = min(d, 1.0)  # 랩 라인 끝은 짧게 끊고 비트에 숨을 준다
            else:
                d = min(nxt - o, max(0.125, durs[i]))
            out.append((o, max(0.1, d)))
        return out

    # ================================================================ melody
    def _contour(self, sec_type, li, n_lines, M, is_final, mod) -> Tuple[List[Tuple[float, float]], float]:
        """Contour in scale steps relative to the tonic, and the line's end target."""
        bump = 1 if mod == "up" else (-1 if mod == "down" else 0)
        vc, cc = M["verse_center"] + bump, M["chorus_center"] + bump
        last = li == n_lines - 1
        part = li % 4
        if sec_type == "verse":
            shapes = {
                0: ([(0, vc - 1), (0.55, vc + 3), (1, vc + 1)], vc + 2),
                1: ([(0, vc + 2), (0.5, vc + 1), (1, vc - 1)], vc - 1),
                2: ([(0, vc), (0.5, vc + 3), (1, vc + 2)], vc + 4),
                3: ([(0, vc + 2), (0.6, vc), (1, 0 if vc >= 2 else vc)], 2),
            }
            pts, end = shapes[part]
            if last:
                end = 2  # 3음(미/도)로 열어 두고 프리코러스로
            return pts, end
        if sec_type == "pre":
            return [(0, vc + 1), (1, vc + 4)], vc + 4
        if sec_type == "bridge":
            return [(0, cc - 1), (0.6, cc + 1), (1, cc)], cc - 1
        # chorus — hook: antecedent leaps up, consequent comes home
        if part in (0, 2):
            pts, end = [(0, cc - 1), (0.2, cc + 2), (1, cc)], cc
        elif part == 1:
            pts, end = [(0, cc + 1), (1, cc - 2)], cc - 2
        else:
            pts, end = [(0, cc + 1), (0.6, cc), (1, 7 if is_final else 4)], (7 if is_final else 4)
        if last and part != 3:
            end = 7 if is_final else 4
        return pts, end

    def _line_melody(self, rhythm, line, sec_type, li, n_lines, is_final, chords, ladder, ti, G, rng, mod):
        M = G["melody"]
        rap = self._rap(G, sec_type)
        pts, end_step = self._contour(sec_type, li, n_lines, M, is_final, mod)

        def target(x):
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                if x0 <= x <= x1:
                    return y0 + (y1 - y0) * ((x - x0) / (x1 - x0) if x1 > x0 else 0)
            return pts[-1][1]

        def chord_at(o):
            return chords[min(len(chords) - 1, max(0, int(o // 4)))]

        def idx_of(step):
            return max(0, min(len(ladder) - 1, ti + int(round(step))))

        n = len(rhythm)
        o0, o1 = rhythm[0][0], rhythm[-1][0]
        span = (o1 - o0) or 1.0
        feet = line["eumbo"] or [line["syllables"]]
        foot_of = [fi for fi, f in enumerate(feet) for _ in f]
        pitches: List[int] = []
        prev_i = None
        for i, (o, d) in enumerate(rhythm):
            x = (o - o0) / span
            if rap:
                # 멜로딕 랩: 펜타토닉 위에서 음보 첫 음은 높게, 안쪽은 오르내리고, 라인 끝은 내려앉는다
                base = M["verse_center"]
                first = i == 0 or foot_of[i] != foot_of[i - 1]
                foot_last = i == n - 1 or foot_of[i + 1] != foot_of[i]
                if i == n - 1:
                    step = base - 2
                elif first:
                    step = base + (2 if foot_of[i] % 2 == 0 else 1)
                elif foot_last:
                    step = base + (-1 if foot_of[i] % 2 else 0)
                else:
                    step = base + (1 if i % 2 else 0)
                idx = idx_of(step)
                for k in (0, -1, 1, -2, 2):
                    j = max(0, min(len(ladder) - 1, idx + k))
                    if (ladder[j] - ladder[ti]) % 12 in (0, 3, 5, 7, 10, 2, 4, 9) and \
                            (ladder[j] - ladder[ti]) % 12 in ((0, 3, 5, 7, 10) if G.get("mode_pref") == "minor" else (0, 2, 4, 7, 9)):
                        idx = j
                        break
                pitches.append(ladder[idx])
                continue
            tgt = target(x)
            if i == n - 1:
                tgt = end_step
            cand = list(range(idx_of(tgt - 2), idx_of(tgt + 2) + 1))
            beat = o % 4
            strong = abs(beat - round(beat)) < 1e-6 and int(round(beat)) % 2 == 0
            strong = strong or d >= 1.0 or i == n - 1 or (abs((o % 1) - 0.75) < 1e-6 and d >= 0.5)
            ch = chord_at(o)
            if strong:
                tones = [c for c in cand if ladder[c] % 12 in ch["pcs"]]
                # prefer 3rd / 5th / colour over the root, like contemporary toplines
                pref = [c for c in tones if ladder[c] % 12 != ch["root_pc"]]
                if i == n - 1:
                    # 프레이즈 끝음: 베이스와 같은 음(슬래시 코드의 3음 베이스)·이끈음은 피해 안정감 있게
                    tonic_pc = ladder[ti] % 12
                    stable = [c for c in tones
                              if ladder[c] % 12 != ch["bass_pc"] and (ladder[c] - tonic_pc) % 12 != 11]
                    pref = [c for c in stable if ladder[c] % 12 != ch["root_pc"]] or stable or pref
                cand = pref or tones or cand
            if prev_i is not None and not strong and rng.random() < M["repeat_prob"] and prev_i in cand:
                choice = prev_i
            else:
                def cost(c):
                    leap = abs(c - prev_i) if prev_i is not None else 0
                    semis = abs(ladder[c] - ladder[prev_i]) if prev_i is not None else 0
                    tritone = 3.0 if semis == 6 else 0.0
                    return abs(c - (ti + tgt)) + (0.9 * max(0, leap - 2)) + tritone + rng.random() * 0.4
                choice = min(cand, key=cost)
            pitches.append(ladder[choice])
            prev_i = choice

        # repeated words keep their tune ("아리랑 아리랑")
        starts, pos = [], 0
        for f in feet:
            starts.append(pos)
            pos += len(f)
        for fi in range(1, len(feet)):
            if feet[fi] == feet[fi - 1] and fi != len(feet) - 1:
                for k in range(len(feet[fi])):
                    pitches[starts[fi] + k] = pitches[starts[fi - 1] + k]
        return pitches

    def _expressive(self, notes, G, ladder, sec_type, is_final, rng):
        """Contemporary vocal expression: appoggiaturas, short runs, scoops, late vibrato."""
        M = G["melody"]
        out = []
        vib = M["vibrato"]
        for i, n in enumerate(notes):
            last = i == len(notes) - 1
            if n.get("rap"):
                out.append(n)
                continue
            d = n["duration"]
            pi = ladder.index(n["pitch"]) if n["pitch"] in ladder else None
            # R&B run into the last note of a line
            prev_p = out[-1]["pitch"] if out else n["pitch"]
            up2_ok = pi is not None and abs(ladder[min(len(ladder) - 1, pi + 2)] - prev_p) <= 5
            if last and up2_ok and d >= 2.0 and sec_type in ("chorus", "bridge") and \
                    rng.random() < M["run_prob"] * (1.6 if is_final else 1.0):
                up2, up1 = ladder[min(len(ladder) - 1, pi + 2)], ladder[min(len(ladder) - 1, pi + 1)]
                out.append({**n, "pitch": up2, "duration": 0.24})
                out.append({**n, "time": n["time"] + 0.25, "pitch": up1, "duration": 0.24, "lyric": "", "melisma": True})
                n = {**n, "time": n["time"] + 0.5, "duration": d - 0.5, "lyric": "", "melisma": True}
                d = n["duration"]
            # appoggiatura: a step above on the beat, resolving down (발라드 감성)
            elif not last and pi is not None and d >= 1.5 and sec_type in ("chorus", "pre") and \
                    rng.random() < M["appoggiatura_prob"]:
                upper = ladder[min(len(ladder) - 1, pi + 1)]
                half = max(0.25, round(d * 0.4 / 0.25) * 0.25)
                out.append({**n, "pitch": upper, "duration": half})
                n = {**n, "time": n["time"] + half, "duration": d - half, "lyric": "", "melisma": True}
                d = n["duration"]
            if d >= vib["min_beats"]:
                n["ornament"] = {"type": "yoseong", "depth": vib["depth"], "rate": vib["rate"], "onset": vib["onset"]}
            elif sec_type == "chorus" and d >= 0.75 and rng.random() < M["scoop_prob"]:
                n["ornament"] = {"type": "scoop", "depth": 1}
            out.append(n)
        return out

    # ======================================================== version build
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
        line_bars = {(si, li): self._line_bars(line, G, sec["type"])
                     for si, sec in enumerate(sections) for li, line in enumerate(sec["lines"])}

        theme_src = next(((si, s) for si, s in enumerate(sections) if s["type"] == "chorus" and s["lines"]), None) \
            or next(((si, s) for si, s in enumerate(sections) if s["lines"]), None)
        theme_lines = theme_src[1]["lines"][:2] if theme_src else []
        theme_bars = max(4, sum(line_bars[(theme_src[0], i)] for i in range(len(theme_lines)))) if theme_src else 4

        final_idx = max((i for i, s in enumerate(sections) if s["type"] == "chorus" and s["lines"]), default=-1)
        mod_semis = G.get("final_chorus_modulation", 0)
        if mod_semis and tonal["tonic"] + 14 + mod_semis > tonal["vr"]["max"] + 1:
            mod_semis = 0

        motifs: Dict[str, Dict[str, Any]] = {}
        hook_cache: Dict[str, List[Dict[str, Any]]] = {}
        theme_notes: List[Dict[str, Any]] = []
        layout, sheet, pending = [], [], []
        occurrence: Dict[str, int] = {}
        bar = 0
        voicing_state = {"prev": None}

        for si, sec in enumerate(sections):
            st_type = sec["type"]
            occurrence[st_type] = occurrence.get(st_type, 0) + 1
            occ = occurrence[st_type]
            transpose = mod_semis if (mod_semis and si >= final_idx >= 0) else 0
            do_pc = (tonal["do_pc"] + transpose) % 12
            ladder, ti = self._ladder(tonal, transpose)
            sec_salts = salts_v.get(sec["name"], {})
            hook_salts = salts_v.get("#hook", {})
            prog_key = st_type if st_type in ("verse", "pre", "chorus", "bridge") else "chorus"
            prog = G["progressions"][tonal["mode"]][prog_key]
            sec_start = bar
            ctx = {"type": st_type, "occ": occ, "final": si == final_idx, "mod": sec_salts.get("mod"),
                   "pattern": pattern + sec_salts.get("chords", 0), "drum_var": sec_salts.get("drums", 0)}
            lines_layout, lead_lines = [], []

            if not sec["lines"]:
                n_bars = theme_bars + (2 if st_type == "outro" else 0)
                chords = [self.chord(do_pc, prog[b % len(prog)]) for b in range(n_bars)]
                if st_type == "outro":
                    chords[-1] = self.chord(do_pc, "Iadd9" if tonal["mode"] == "major" else "vi7")
                pending.append((si, bar, n_bars, transpose))
                self._accompany(tracks, g, ctx, bar, chords, voicing_state, [])
                bar += n_bars
            else:
                all_chords = []
                for li, line in enumerate(sec["lines"]):
                    nb = line_bars[(si, li)]
                    line_start = bar * 4.0
                    chords = [self.chord(do_pc, prog[(bar - sec_start + b) % len(prog)]) for b in range(nb)]
                    all_chords += chords
                    lead_salt = 0 if line.get("locked") else (hook_salts if st_type == "chorus" else sec_salts).get("lead", 0)
                    hook_key = f"{line['sung_text']}|{nb}|{transpose}"
                    if st_type == "chorus" and hook_key in hook_cache:
                        notes = [dict(n, time=n["time"] + line_start) for n in hook_cache[hook_key]]
                    else:
                        mkey = f"{st_type}|{li % 4}|{nb}"
                        motif = motifs.setdefault(mkey, {})
                        rhythm = self._line_rhythm(line, nb, G, st_type, motif,
                                                   _rng(seed, g, "rhythm", mkey, rhy_salt, lead_salt))
                        prng = _rng(seed, g, "melody", st_type, li,
                                    line["sung_text"] if st_type != "chorus" else f"hook{li % 4}", mel_salt, lead_salt)
                        pitches = self._line_melody(rhythm, line, st_type, li, len(sec["lines"]), si == final_idx,
                                                    chords, ladder, ti, G, prng, ctx["mod"])
                        # the 3rd hook line echoes the 1st when the shape matches (motif repetition)
                        if st_type == "chorus" and li % 4 == 2:
                            first = sec["lines"][li - 2]
                            fkey = f"{first['sung_text']}|{line_bars[(si, li - 2)]}|{transpose}"
                            if fkey in hook_cache and [len(f) for f in first["eumbo"]] == [len(f) for f in line["eumbo"]]:
                                src = [n for n in hook_cache[fkey] if n.get("lyric")]
                                pitches = [n["pitch"] for n in src][:len(pitches)] + pitches[len(src):]
                        rap = self._rap(G, st_type)
                        rel = [{"pitch": p, "time": o, "duration": d, "velocity": 88 if i == 0 else 80, "lyric": syl,
                                **({"rap": True} if rap else {})}
                               for i, ((o, d), p, syl) in enumerate(zip(rhythm, pitches, line["syllables"]))]
                        rel = self._expressive(rel, G, ladder, st_type, si == final_idx,
                                               _rng(seed, g, "expr", st_type, li % 4, mel_salt, lead_salt))
                        if st_type == "chorus":
                            hook_cache[hook_key] = rel
                        notes = [dict(n, time=n["time"] + line_start) for n in rel]
                    energy = {"up": 8, "down": -10}.get(ctx["mod"], 0)
                    for n in notes:
                        n["velocity"] = max(40, min(118, n["velocity"] + energy))
                    tracks["lead"]["notes"].extend(notes)
                    lead_lines.append((line_start, line_start + nb * 4.0, notes))
                    lines_layout.append({"start_beat": round(line_start, 4), "end_beat": round(line_start + nb * 4.0, 4), "bars": nb})
                    bar += nb
                if theme_src and si == theme_src[0]:
                    t0 = lead_lines[0][0]
                    for (_, _, ns) in lead_lines[:2]:
                        for n in ns:
                            theme_notes.append({k: val for k, val in n.items() if k not in ("lyric", "rap", "melisma")} | {"time": n["time"] - t0})
                self._accompany(tracks, g, ctx, sec_start, all_chords, voicing_state, lead_lines)
                self._gugak_answers(tracks["gugak"]["notes"], g, ctx, lead_lines, tonal, transpose)

            for b in range(sec_start, bar):
                sheet.append({"measure": b + 1, "section": sec["name"],
                              "chord": self.chord(do_pc, prog[(b - sec_start) % len(prog)])["name"]})
            layout.append({"name": sec["name"], "start_measure": sec_start, "measures": bar - sec_start, "lines": lines_layout})

        for si, start_bar, n_bars, transpose in pending:
            self._render_theme(tracks["gugak"]["notes"], theme_notes, start_bar * 4.0, n_bars, G, tonal, transpose,
                               sections[si]["type"])

        for t in tracks.values():
            t["notes"] = [n for n in t["notes"] if n["duration"] > 0]
            for n in t["notes"]:
                n["time"] = round(n["time"], 4)
                n["duration"] = round(n["duration"], 4)
            t["notes"].sort(key=lambda n: (n["time"], n["pitch"]))
        self._swing(tracks, G)
        self._tidy(tracks, bar * 4.0)
        self._add_slides(tracks["lead"]["notes"])

        return {
            "variant_type": g, "variant_name": vs.get("label", G["name"]), "genre": g, "genre_name": G["name"],
            "fit": vs.get("fit"), "reason": vs.get("reason", ""), "direction": G["direction"],
            "recommended_use": G["recommended_use"], "key_name": tonal["key_name"], "final_note": tonal["key_name"],
            "mode": tonal["mode"], "bpm": bpm, "total_measures": bar, "final_chorus_modulation": mod_semis,
            "layout": layout, "instruments": {k: t["instrument"] for k, t in tracks.items()},
            "tracks": tracks, "sheet_chords": sheet, "var": var,
        }

    # ======================================================== accompaniment
    @staticmethod
    def _voice_lead(pcs, prev, low, high):
        """Close voicing of the pitch classes nearest to the previous voicing."""
        best, best_cost = None, None
        for base in range(low, high - 6):
            notes = []
            for pc in pcs:
                n = base + ((pc - base) % 12)
                notes.append(n)
            notes = sorted(set(notes))
            if notes[-1] > high:
                continue
            cost = abs(sum(notes) / len(notes) - (sum(prev) / len(prev) if prev else (low + high) / 2))
            if best_cost is None or cost < best_cost:
                best, best_cost = notes, cost
        return best or sorted(low + ((pc - low) % 12) for pc in pcs)

    @staticmethod
    def _bass_pitch(pc, low=36):
        return low + ((pc - low) % 12)

    def _accompany(self, tracks, g, ctx, start_bar, chords, vstate, lead_lines):
        ch, bs, dr = tracks["chords"]["notes"], tracks["bass"]["notes"], tracks["drums"]["notes"]
        st, occ, final, pat = ctx["type"], ctx["occ"], ctx["final"], ctx["pattern"]
        energy = {"intro": 0.75, "verse": 0.8 if occ == 1 else 0.88, "pre": 0.9, "chorus": 1.0 if occ == 1 else 1.06,
                  "interlude": 0.95, "bridge": 0.85, "outro": 0.75}.get(st, 0.9)
        if final:
            energy = 1.1
        if ctx["mod"] == "up":
            energy += 0.08
        elif ctx["mod"] == "down":
            energy -= 0.12

        def vel(x):
            return int(max(24, min(120, x * energy)))

        n_bars = len(chords)
        for b, c in enumerate(chords):
            t0 = (start_bar + b) * 4.0
            nxt = chords[b + 1] if b + 1 < n_bars else c
            first, last = b == 0, b == n_bars - 1
            bass = self._bass_pitch(c["bass_pc"])
            nbass = self._bass_pitch(nxt["bass_pc"])
            # passing tone toward the next bass note (step-wise, never root-fifth)
            pass_pc = None
            if abs(nbass - bass) >= 3:
                pass_pc = nbass + (-1 if nbass > bass else 1) * (1 if (nbass - bass) % 2 else 2)

            if g == "ballad_ost":
                voi = self._voice_lead(c["core"] + c["color"][:1], vstate["prev"], 58, 76)
                vstate["prev"] = voi
                lh = bass + 12
                if st in ("intro", "verse", "outro") or (st == "bridge" and b % 2 == 0):
                    ch.append({"pitch": lh, "time": t0, "duration": 3.9, "velocity": vel(56)})
                    seq = [voi[0], voi[1], voi[-1], voi[1], voi[2 % len(voi)], voi[1], voi[-1], voi[1]] if pat % 2 == 0 else \
                          [voi[1], voi[0], voi[2 % len(voi)], voi[-1], voi[2 % len(voi)], voi[0], voi[1], voi[-1]]
                    for k, p in enumerate(seq):
                        ch.append({"pitch": p, "time": t0 + 0.5 * k, "duration": 1.2, "velocity": vel(50 if k % 2 else 56)})
                else:
                    ch.append({"pitch": lh - 12, "time": t0, "duration": 2.4, "velocity": vel(58)})
                    ch.append({"pitch": lh, "time": t0, "duration": 2.4, "velocity": vel(52)})
                    hits = [(0, 1.4, 64), (1.5, 0.9, 52), (2.5, 1.4, 58)] if st != "pre" else [(0, 1.9, 58), (2, 1.9, 56)]
                    for pos, dur, vv in hits:
                        for p in voi + ([voi[0] + 12] if st == "chorus" else []):
                            ch.append({"pitch": p, "time": t0 + pos, "duration": dur, "velocity": vel(vv)})
                if st in ("pre", "chorus", "bridge") or (st == "verse" and occ > 1) or (st == "outro" and first):
                    sv = self._voice_lead(c["core"], None, 55, 70)
                    for p in sv:
                        ch.append({"pitch": p, "time": t0, "duration": 3.95, "velocity": vel(40 if st != "chorus" else 46),
                                   "inst": "strings"})
                    if final:
                        top = max(sv) + 12
                        ch.append({"pitch": top, "time": t0, "duration": 3.95, "velocity": vel(36), "inst": "strings"})
                # bass
                if (st == "verse" and occ > 1) or st in ("pre", "bridge"):
                    bs.append({"pitch": bass, "time": t0, "duration": 3.4 if pass_pc else 3.9, "velocity": vel(72)})
                    if pass_pc:
                        bs.append({"pitch": pass_pc, "time": t0 + 3.5, "duration": 0.45, "velocity": vel(60)})
                elif st in ("chorus", "interlude"):
                    bs.append({"pitch": bass, "time": t0, "duration": 2.4, "velocity": vel(80)})
                    bs.append({"pitch": bass, "time": t0 + 2.5, "duration": 0.95 if pass_pc else 1.45, "velocity": vel(66)})
                    if pass_pc:
                        bs.append({"pitch": pass_pc, "time": t0 + 3.5, "duration": 0.45, "velocity": vel(60)})
                elif st == "outro" and first:
                    bs.append({"pitch": bass, "time": t0, "duration": 3.9, "velocity": vel(64)})

            elif g == "hiphop_lofi":
                voi = self._voice_lead(c["pcs"][1:] if len(c["pcs"]) >= 4 else c["pcs"], vstate["prev"], 57, 74)
                vstate["prev"] = voi
                hits = [(0, 1.4, 56), (2.5, 0.9, 48)] if pat % 2 == 0 else [(0, 0.9, 56), (1.5, 0.5, 44), (2.75, 1.1, 50)]
                if st == "chorus":
                    hits = hits + [(3.5, 0.4, 42)]
                for pos, dur, vv in hits:
                    for p in voi:
                        ch.append({"pitch": p, "time": t0 + pos, "duration": dur, "velocity": vel(vv)})
                if st != "intro" or b >= n_bars // 2:
                    if st == "bridge":
                        bs.append({"pitch": bass, "time": t0, "duration": 3.8, "velocity": vel(84)})
                    else:
                        for pos, dur, vv in ((0, 1.6, 90), (1.75, 0.6, 70), (2.5, 0.9, 82)):
                            bs.append({"pitch": bass, "time": t0 + pos, "duration": dur, "velocity": vel(vv)})

            elif g == "kpop_fusion":
                voi = self._voice_lead(c["core"], vstate["prev"], 60, 76)
                vstate["prev"] = voi
                if st in ("chorus", "interlude", "bridge", "intro", "outro", "pre"):
                    for p in voi:
                        ch.append({"pitch": p, "time": t0, "duration": 3.9, "velocity": vel(40), "inst": "pad"})
                if st in ("chorus", "interlude"):
                    for pos in (0.5, 1.5, 2.5, 3.5):
                        for p in voi:
                            ch.append({"pitch": p + 12, "time": t0 + pos, "duration": 0.2, "velocity": vel(60)})
                elif st in ("verse", "pre"):
                    poss = [0, 0.75, 1.5, 2.5, 3.25] if pat % 2 == 0 else [0.5, 1.25, 2, 2.75, 3.5]
                    for pos in poss:
                        for p in voi:
                            ch.append({"pitch": p + 12, "time": t0 + pos, "duration": 0.2, "velocity": vel(54)})
                if st in ("chorus", "interlude"):
                    for pos, dur in ((0, 0.6), (0.75, 0.5), (1.5, 0.4), (2, 0.6), (2.75, 0.5), (3.5, 0.4)):
                        bs.append({"pitch": bass + (12 if pos in (0.75, 2.75) else 0), "time": t0 + pos, "duration": dur, "velocity": vel(86)})
                elif st in ("verse", "pre"):
                    for pos, dur in ((0, 0.7), (0.75, 0.5), (2.5, 0.7), (3.5, 0.4)):
                        bs.append({"pitch": bass, "time": t0 + pos, "duration": dur, "velocity": vel(82)})
                elif st == "bridge":
                    bs.append({"pitch": bass, "time": t0, "duration": 3.8, "velocity": vel(76)})

            else:  # indie_acoustic
                gv = self._voice_lead(c["core"] + c["color"][:1], vstate["prev"], 52, 69)
                vstate["prev"] = gv
                gbass = 40 + ((c["bass_pc"] - 40) % 12)
                if st in ("chorus", "interlude") or (st == "pre" and last):
                    strums = [(0, "d"), (1, "d"), (1.5, "u"), (2.5, "u"), (3, "d"), (3.5, "u")] if pat % 2 == 0 else \
                             [(0, "d"), (0.75, "u"), (1.5, "d"), (2.5, "d"), (3.25, "u")]
                    for i, (pos, dr_) in enumerate(strums):
                        nxt_pos = strums[i + 1][0] if i + 1 < len(strums) else 4
                        notes = [gbass] + gv if dr_ == "d" else list(reversed(gv))
                        for k, p in enumerate(notes):
                            ch.append({"pitch": p, "time": t0 + pos + k * 0.018, "duration": max(0.2, nxt_pos - pos - 0.05),
                                       "velocity": vel(66 if dr_ == "d" else 52)})
                else:
                    seq = [gbass, gv[0], gv[1], gv[-1], gbass + 12 if gbass + 12 < gv[-1] else gv[1], gv[1], gv[-1], gv[0]]
                    for k, p in enumerate(seq):
                        ch.append({"pitch": p, "time": t0 + 0.5 * k, "duration": 1.2, "velocity": vel(52 if k % 2 else 58)})
                if (st == "verse" and occ > 1) or st in ("chorus", "interlude", "bridge", "pre"):
                    bs.append({"pitch": bass, "time": t0, "duration": 1.4, "velocity": vel(76)})
                    bs.append({"pitch": bass, "time": t0 + 2.5, "duration": 0.9 if pass_pc else 1.4, "velocity": vel(66)})
                    if pass_pc:
                        bs.append({"pitch": pass_pc, "time": t0 + 3.5, "duration": 0.45, "velocity": vel(58)})

            self._drums(dr, g, ctx, t0, b, n_bars, vel)

    def _drums(self, dr, g, ctx, t0, b, n_bars, vel):
        st, occ, final = ctx["type"], ctx["occ"], ctx["final"]
        first, last = b == 0, b == n_bars - 1

        def hit(p, pos, v, dur=0.2):
            dr.append({"pitch": p, "time": t0 + pos, "duration": dur, "velocity": vel(v)})

        def janggu(pos, stroke, v):
            if stroke == "덩":
                hit(JK, pos, v)
                hit(JD, pos, int(v * 0.9))
            elif stroke == "쿵":
                hit(JK, pos, v)
            elif stroke == "덕":
                hit(JD, pos, v)
            elif stroke == "기덕":
                hit(JD, pos, int(v * 0.5), 0.1)
                hit(JD, pos + 0.125, v)
            elif stroke == "더러러":
                for k in range(4):
                    hit(JD, pos + k * 0.125, int(v * (0.9 - 0.1 * k)), 0.1)

        def janggu_fill(v=70):
            # 장구 맺음 가락: 기덕 쿵 더러러러 — 구간이 넘어가는 마지막 마디
            janggu(2, "기덕", v)
            janggu(2.5, "쿵", v)
            janggu(3, "더러러", v)
            janggu(3.5, "덕", v + 6)

        if g == "ballad_ost":
            if st in ("intro",) or (st == "verse" and occ == 1):
                return
            if st == "pre":
                if occ > 1:
                    hit(K, 0, 60)
                    hit(RIM, 2, 48)
                if last:
                    janggu_fill(64)
                return
            if st == "verse":  # 2절: 하프타임
                hit(K, 0, 66)
                hit(K, 2.5, 48)
                hit(RIM, 2, 52)
                for k in range(8):
                    hit(HH, k * 0.5, 36 if k % 2 else 44)
                return
            if st in ("chorus", "interlude"):
                if first:
                    hit(CR, 0, 80, 2)
                if occ == 1 and not final and st == "chorus":   # 첫 후렴: 하프타임
                    hit(K, 0, 82)
                    hit(K, 2.75, 54)
                    hit(S, 2, 78)
                else:
                    hit(K, 0, 86)
                    hit(K, 1.75, 58)
                    hit(K, 2.5, 72)
                    hit(S, 1, 80)
                    hit(S, 3, 82)
                    if b % 2 == 1:
                        hit(OH, 3.5, 48)
                for k in range(8):
                    hit(HH, k * 0.5, 44 if k % 2 == 0 else 34)
                if last and st == "chorus" and not final:
                    for k in range(4):
                        hit(S, 3 + k * 0.25, 52 + k * 8)
                return
            if st == "bridge":
                if first:
                    janggu(0, "덩", 78)
                else:
                    janggu(0, "쿵", 52)
                hit(K, 0, 50)
                if last:
                    janggu_fill(70)
                return
            if st == "outro" and first:
                hit(CR, 0, 64, 2)
            return

        if g == "hiphop_lofi":
            if st == "intro":
                for k in range(8):
                    hit(HH, k * 0.5, 30)
                if b >= n_bars // 2:
                    hit(K, 0, 70)
                return
            if st == "outro":
                if first:
                    hit(K, 0, 70)
                    hit(S, 1, 52)
                return
            if st == "bridge":
                hit(K, 0, 74)
                hit(S, 3, 58)
                if first:
                    janggu(0, "덩", 66)
                return
            hit(K, 0, 86)
            hit(K, 1.75, 62)
            hit(K, 2.5, 74)
            hit(S, 1, 64)
            hit(S, 3, 66)
            for k in range(8):
                hit(HH, k * 0.5, 40 if k % 2 == 0 else 28)
            if b % 4 == 3:
                for k in range(3):
                    hit(HH, 3.5 + k / 6, 34)
                janggu(2.75, "덕", 58)
            if st == "chorus" and b % 2 == 1:
                hit(OH, 3.5, 42)
            return

        if g == "kpop_fusion":
            hemiola = [(0, "덩"), (0.75, "덕"), (1.5, "쿵"), (2.25, "덕"), (3, "쿵"), (3.5, "덕")]
            if st == "intro":
                if b < n_bars // 2:
                    for k in range(16):
                        hit(HH, k * 0.25, 30)
                else:
                    for k in range(4):
                        hit(K, k, 80)
                    hit(CL, 1, 70)
                    hit(CL, 3, 72)
                if last:
                    janggu_fill(76)
                return
            if st == "verse":
                for pos in ((0, 1.75, 2.5) if ctx["drum_var"] % 2 == 0 else (0, 0.75, 2.5, 3.25)):
                    hit(K, pos, 88)
                hit(CL, 1, 80)
                hit(CL, 3, 82)
                for k in range(16):
                    hit(HH, k * 0.25, 44 if k % 2 == 0 else 30)
                if b % 2 == 1:
                    for k in range(3):
                        hit(HH, 3.5 + k / 6, 38)
                return
            if st == "pre":
                for k in range(4):
                    hit(K, k, 84)
                janggu(0, "덩", 72)
                step = 0.25 if last else 0.5
                for k in range(int(4 / step)):
                    hit(S, k * step, 40 + int(k * step * 9))
                if last:
                    janggu_fill(80)
                return
            if st in ("chorus", "interlude"):
                if first:
                    hit(CR, 0, 88, 1.5)
                for k in range(4):
                    hit(K, k, 94)
                hit(CL, 1, 86)
                hit(CL, 3, 88)
                for k in range(4):
                    hit(OH, k + 0.5, 50)
                for k in range(16):
                    hit(HH, k * 0.25, 28)
                if st == "interlude":
                    for pos, s in hemiola:
                        janggu(pos, s, 74)
                return
            if st == "bridge":
                hit(K, 0, 82)
                hit(CL, 2, 74)
                for k in range(8):
                    hit(HH, k * 0.5, 34)
                if last:
                    janggu_fill(78)
                return
            if st == "outro":
                if first:
                    for pos, s in hemiola:
                        janggu(pos, s, 74)
                elif last:
                    janggu(0, "덩", 82)
            return

        # indie_acoustic
        if st in ("intro", "outro"):
            for k in range(8):
                hit(SH, k * 0.5, 34 if k % 2 else 40)
            return
        if st == "bridge":
            if first:
                janggu(0, "덩", 66)
            for k in range(8):
                hit(SH, k * 0.5, 32)
            if last:
                janggu_fill(60)
            return
        for k in range(16):
            hit(SH, k * 0.25, 36 if k % 2 == 0 else 26)
        if st == "verse":
            hit(K, 0, 60)
            hit(K, 2.5, 50)
            hit(RIM, 2, 46)
        else:
            if first and st == "chorus":
                hit(CR, 0, 70, 1.5)
            hit(K, 0, 76)
            hit(K, 1.5, 58)
            hit(K, 2.5, 68)
            hit(S, 1, 66)
            hit(S, 3, 68)

    # ============================================================== 국악기
    def _gugak_answers(self, gg, g, ctx, lead_lines, tonal, transpose):
        """대금·가야금·해금이 보컬의 줄 끝을 받아 5음 가락으로 응답 (연음)."""
        st, occ, final = ctx["type"], ctx["occ"], ctx["final"]
        penta, pti = self._ladder(tonal, transpose, scale=PENTATONIC)
        if g == "kpop_fusion" and st == "chorus":
            # 해금이 훅을 한 옥타브 위에서 함께 (작게)
            for (_, _, notes) in lead_lines:
                up = 12 if max(n["pitch"] for n in notes) + 12 <= 90 else 0
                for n in notes:
                    gg.append({"pitch": n["pitch"] + up, "time": n["time"], "duration": n["duration"], "velocity": 46,
                               **({"ornament": n["ornament"]} if n.get("ornament") else {})})
            return
        if g == "hiphop_lofi" and st in ("verse", "chorus", "pre"):
            # 가야금 루프: 마이너 5음 2마디 리프 (샘플처럼)
            if not lead_lines:
                return
            base = pti + 2
            riff = [(0, 0), (0.5, 2), (1.25, 1), (2, 3), (3, 2), (3.5, 1), (4.75, 0), (5.5, -1), (6, 0)]
            start, end = lead_lines[0][0], lead_lines[-1][1]
            t = start
            while t < end - 0.5:
                for pos, step in riff:
                    if t + pos < end - 0.25:
                        gg.append({"pitch": penta[max(0, min(len(penta) - 1, base + step))], "time": t + pos,
                                   "duration": 0.45, "velocity": 40 if st != "chorus" else 44})
                t += 8
            return
        if g == "ballad_ost" and st == "verse" and occ == 1:
            return
        every = 1 if (g == "indie_acoustic" or (st == "chorus" and (occ > 1 or final))) else 2
        octave = 12 if g == "ballad_ost" else 0
        for idx, (ls, le, notes) in enumerate(lead_lines):
            if idx % every != (every - 1) or not notes:
                continue
            last = notes[-1]
            win_start = last["time"] + 1.0
            win_end = le - 0.25
            if win_end - win_start < 1.2:
                continue
            anchor = min(penta, key=lambda x: abs(x - last["pitch"]))
            ai = penta.index(anchor)
            seq = [penta[max(0, min(len(penta) - 1, ai + 2 - k))] for k in range(4)]
            step = 0.5 if g != "ballad_ost" else max(0.5, min(1.0, (win_end - win_start) / 4))
            for k, p in enumerate(seq):
                t = win_start + k * step
                if t >= win_end:
                    break
                dur = step * 0.95 if k < len(seq) - 1 else max(step, win_end - t)
                note = {"pitch": p + octave, "time": t, "duration": dur, "velocity": 54}
                if dur >= 1.2 and g in ("ballad_ost", "kpop_fusion"):
                    note["ornament"] = {"type": "yoseong", "depth": 0.5, "rate": 4.6, "onset": 0.35}
                gg.append(note)
        if g == "ballad_ost" and st == "bridge":
            for (ls, le, notes) in lead_lines:
                t = ls
                while t < le - 0.5:
                    near = [n["pitch"] for n in notes if t <= n["time"] < t + 4] or [notes[-1]["pitch"]]
                    p = min(penta, key=lambda x: abs(x - (max(near) + 4))) + 12
                    gg.append({"pitch": p, "time": t + 0.5, "duration": 3.2, "velocity": 48,
                               "ornament": {"type": "yoseong", "depth": 0.45, "rate": 4.4, "onset": 0.4}})
                    t += 4

    def _render_theme(self, gg, theme_notes, start, n_bars, G, tonal, transpose, st_type):
        if not theme_notes:
            return
        inst = G["instruments"]["gugak"]
        octave = 12 if inst in ("daegeum", "haegeum") and max(n["pitch"] for n in theme_notes) + 12 <= 90 else 0
        span = n_bars * 4.0
        for n in theme_notes:
            if n["time"] >= span - 0.25:
                continue
            note = {k: v for k, v in n.items() if k not in ("slide_from", "ornament")}
            note["pitch"] = n["pitch"] + octave + transpose
            note["time"] = start + n["time"]
            note["duration"] = min(n["duration"], span - n["time"])
            note["velocity"] = 64
            if note["duration"] >= 1.2:
                note["ornament"] = {"type": "yoseong", "depth": 0.55, "rate": 4.6, "onset": 0.35}
            gg.append(note)
        if st_type == "outro":
            ladder, ti = self._ladder(tonal, transpose)
            gg.append({"pitch": ladder[ti] + octave, "time": start + span - 8.0, "duration": 7.5, "velocity": 58,
                       "ornament": {"type": "yoseong", "depth": 0.5, "rate": 4.2, "onset": 0.3}})

    @staticmethod
    def _swing(tracks, G):
        sw = G.get("swing", 0)
        if not sw:
            return
        for key in ("lead", "chords", "bass", "drums", "gugak"):
            notes = tracks[key]["notes"]
            for i, n in enumerate(notes):
                frac = n["time"] % 1.0
                shift = sw if abs(frac - 0.5) < 1e-6 else (sw / 2 if abs(frac - 0.25) < 1e-6 or abs(frac - 0.75) < 1e-6 else 0)
                if key == "lead" and i + 1 < len(notes) and notes[i + 1]["time"] - (n["time"] + shift) < 0.12:
                    shift = 0  # a quick neighbour follows: keep the vocal note in place
                if shift:
                    n["time"] = round(n["time"] + shift, 4)
                    n["duration"] = round(max(0.08, n["duration"] - shift), 4)

    @staticmethod
    def _tidy(tracks, end_beat):
        """Keep every note inside the song and the vocal strictly monophonic."""
        for t in tracks.values():
            for n in t["notes"]:
                if n["time"] + n["duration"] > end_beat:
                    n["duration"] = round(max(0.05, end_beat - n["time"]), 4)
        lead = tracks["lead"]["notes"]
        for a, b in zip(lead, lead[1:]):
            if a["time"] + a["duration"] > b["time"] - 0.005:
                a["duration"] = round(max(0.05, b["time"] - a["time"] - 0.01), 4)

    @staticmethod
    def _add_slides(notes):
        prev = None
        for n in notes:
            if prev is not None:
                gap = n["time"] - (prev["time"] + prev["duration"])
                if gap < 0.1 and 0 < abs(n["pitch"] - prev["pitch"]) <= 4 and not n.get("rap"):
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
