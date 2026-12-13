"""
LyricFlow AI - Traditional Korean Composer (국악 작곡 엔진)

Sets classical / traditional Korean poems to music the way Korean vocal
music is organised:

  1. The poem is split into 음보 (poetry_form.analyze_poem).
  2. Each version picks a 장단 and a 토리/선법 (traditional_theory).
  3. 음보 are laid onto 장단 cycles (e.g. 세마치: 1 음보 per cycle,
     가곡 16박: one 시조 장 per cycle) and syllables get 소박-based rhythms
     with the last syllable of each 음보 held long.
  4. The melody moves within the tori's ascending/descending tones, cadences
     on the 종지음, and carries 시김새 (요성 vibrato, 퇴성 falling bends,
     앞꾸밈음) as note metadata the browser synth renders.
  5. Accompaniment is heterophonic (가야금 짚기, 대금 연음, 해금 따라가기)
     over janggu strokes — no Western chord progression.

Three versions are produced: A 정가풍, B 민요풍, C 창작국악.
Everything is deterministic for a given seed, so editing one line or
regenerating one section leaves the rest of the song unchanged.
"""

import math
import random
from typing import Any, Dict, List, Optional, Tuple

from music_theory import NOTE_NAMES, NOTE_TO_SEMITONE
from poetry_form import analyze_poem, split_eumbo, syllables_of, clean_sung_text, LOCK_RE
from traditional_theory import (
    FORM_JANGDAN,
    JANGDAN,
    MOOD_TORI,
    ORNAMENT_ONLY_TONES,
    SOLFEGE_PC,
    STROKE_PITCH,
    TORI,
    VARIANTS,
    editor_bpm,
    jangdan_bak_starts,
    jangdan_total_units,
    jangdan_unit_beats,
    jangdan_units,
)

VOCAL_RANGES = {
    "female": {"center": 67, "min": 60, "max": 81},
    "male": {"center": 55, "min": 47, "max": 67},
    "neutral": {"center": 62, "min": 53, "max": 74},
}

STROPHIC_FORMS = {"sijo", "saseol_sijo", "goryeo_gayo", "minyo"}


def _rng(*parts: Any) -> random.Random:
    return random.Random("|".join(str(p) for p in parts))


class TraditionalComposer:
    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def compose(
        self,
        lyrics: str,
        mood: str = "emotional",
        form: Optional[str] = None,
        jangdan: Optional[Dict[str, str]] = None,
        tori: Optional[Dict[str, str]] = None,
        tempo: Optional[Dict[str, float]] = None,
        key: str = "auto",
        vocal_range: str = "female",
        seed: Optional[int] = None,
        title: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        jangdan / tori / tempo: optional per-version overrides, e.g.
        {"B": "semachi"}. A plain string applies to version B (the main
        folk-style version) only.
        """
        analysis = analyze_poem(lyrics, form_override=form)
        settings = {
            "form": analysis["form"],
            "form_override": form,
            "mood": mood if mood in MOOD_TORI else "emotional",
            "jangdan": self._as_version_map(jangdan),
            "tori": self._as_version_map(tori),
            "tempo": self._as_version_map(tempo),
            "key": key or "auto",
            "vocal_range": vocal_range if vocal_range in VOCAL_RANGES else "female",
            "seed": seed if seed is not None else random.randint(1000, 999999),
            "salts": {},
            "non_strophic_sections": [],
        }
        sections = self._project_sections(analysis["sections"])
        project = {
            "style": "gugak",
            "title": title or self._title_from(analysis),
            "genre": "gugak",
            "mood": settings["mood"],
            "scale_type": "gugak",
            "vocal_range": settings["vocal_range"],
            "lyrics": lyrics,
            "poem": {k: analysis[k] for k in ("form", "form_name", "form_description", "checks", "notes", "total_syllables")},
            "gugak_settings": settings,
            "sections": sections,
            "vocal_meta": {
                "vocal_mode": "guide_chang",
                "vocal_preset_id": "preset_sunhi",
                "lyrics_revision": 1,
                "melody_revision": 1,
                "render_revision": 1,
                "requires_rerender": False,
            },
            "versions": {},
            "active_version": "A",
        }
        for v in ("A", "B", "C"):
            project["versions"][v] = self._compose_version(project, v)
        return apply_version_layout(project, "A")

    def recompose(self, project: Dict[str, Any], versions: Optional[List[str]] = None) -> Dict[str, Any]:
        """Re-renders versions from project['sections'] + gugak_settings (after edits)."""
        active = project.get("active_version", "A")
        for v in versions or ["A", "B", "C"]:
            project["versions"][v] = self._compose_version(project, v)
        return apply_version_layout(project, active)

    def regenerate_section(
        self,
        project: Dict[str, Any],
        section_name: str,
        track_target: Optional[str] = None,
        modifier: Optional[str] = None,
    ) -> Dict[str, Any]:
        """New melody/accompaniment for one section of the active version; locked lines keep their tune."""
        v = project.get("active_version", "A")
        settings = project["gugak_settings"]
        names = [s["name"] for s in project["sections"]]
        target = next((n for n in names if n.lower() == (section_name or "").lower()), None)
        if target is None:
            return project
        salts = settings.setdefault("salts", {}).setdefault(v, {}).setdefault(target, {})
        tracks = [track_target] if track_target in ("lead", "chords", "bass", "drums") else ["lead", "chords", "bass", "drums"]
        for t in tracks:
            salts[t] = salts.get(t, 0) + random.randint(1, 10_000)
        mod = (modifier or "").lower()
        if any(w in mod for w in ("고조", "에너지", "강하", "빌드업", "신나", "높", "energy", "up")):
            salts["mod"] = "up"
        elif any(w in mod for w in ("차분", "담백", "부드럽", "잔잔", "낮", "slow", "calm", "down")):
            salts["mod"] = "down"
        else:
            salts.pop("mod", None)
        if "lead" in tracks and target not in settings["non_strophic_sections"]:
            settings["non_strophic_sections"].append(target)
        project["versions"][v] = self._compose_version(project, v)
        self._bump(project, melody=True)
        return apply_version_layout(project, v)

    def update_line(self, project: Dict[str, Any], section_name: str, line_index: int, new_text: str) -> Dict[str, Any]:
        sec = next((s for s in project["sections"] if s["name"].lower() == (section_name or "").lower()), None)
        if not sec or not sec.get("lines"):
            return project
        idx = max(0, min(len(sec["lines"]) - 1, int(line_index)))
        old = sec["lines"][idx]
        if old.get("locked") or LOCK_RE.search(old.get("text", "")):
            return project
        form = project["gugak_settings"]["form"]
        target = 4 if form in ("sijo", "gasa") else None
        is_jong = form in ("sijo", "saseol_sijo") and len(sec["lines"]) == 3 and idx == 2
        feet = split_eumbo(new_text, target=target, keep_first=is_jong)
        syl = [c for f in feet for c in f]
        sec["lines"][idx] = {
            **old,
            "text": new_text,
            "sung_text": clean_sung_text(new_text),
            "syllables": syl,
            "syllable_count": len(syl),
            "eumbo": feet,
            "eumbo_text": ["".join(f) for f in feet],
        }
        project["lyrics"] = sections_to_text(project["sections"])
        self._bump(project, lyrics=True, melody=True)
        return self.recompose(project)

    def resync(self, project: Dict[str, Any], new_lyrics: Optional[str] = None) -> Dict[str, Any]:
        if new_lyrics:
            settings = project["gugak_settings"]
            analysis = analyze_poem(new_lyrics, form_override=settings.get("form_override"))
            settings["form"] = analysis["form"]
            project["lyrics"] = new_lyrics
            project["poem"] = {k: analysis[k] for k in ("form", "form_name", "form_description", "checks", "notes", "total_syllables")}
            project["sections"] = self._project_sections(analysis["sections"])
        self._bump(project, lyrics=True, melody=True)
        return self.recompose(project)

    # ------------------------------------------------------------------
    # Setup helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _as_version_map(value: Any) -> Dict[str, Any]:
        if not value:
            return {}
        if isinstance(value, dict):
            return {k: v for k, v in value.items() if k in ("A", "B", "C") and v not in (None, "", "auto")}
        return {"B": value}

    @staticmethod
    def _title_from(analysis: Dict[str, Any]) -> str:
        for sec in analysis["sections"]:
            for line in sec["lines"]:
                if line["sung_text"]:
                    return line["sung_text"][:18]
        return "LyricFlow 국악"

    @staticmethod
    def _project_sections(poem_sections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        secs = []
        for s in poem_sections:
            sec = dict(s)
            # Lines that are only stage directions, e.g. "(피아노 솔로 도입부)", are not sung
            sec["lines"] = [l for l in s["lines"] if l.get("syllables")]
            if not sec["lines"]:
                sec["mode"] = "instrumental"
                if sec["type"] not in ("Intro", "Interlude", "Outro"):
                    sec["type"] = "Interlude"
            sec["lyric_mode"] = "spoken" if sec.get("mode") == "spoken" else ("instrumental" if not sec["lines"] else "general")
            secs.append(sec)
        intro = {"name": "전주", "type": "Intro", "mode": "instrumental", "refrain": False, "lines": [], "lyric_mode": "instrumental"}
        outro = {"name": "마무리", "type": "Outro", "mode": "instrumental", "refrain": False, "lines": [], "lyric_mode": "instrumental"}
        # The poem may bring its own instrumental intro/outro section
        if not (secs and not secs[0]["lines"] and secs[0]["type"] == "Intro"):
            secs = [intro] + secs
        if not (secs and not secs[-1]["lines"] and secs[-1]["type"] == "Outro"):
            secs = secs + [outro]
        return secs

    @staticmethod
    def _bump(project: Dict[str, Any], lyrics: bool = False, melody: bool = False) -> None:
        meta = project.setdefault("vocal_meta", {})
        if lyrics:
            meta["lyrics_revision"] = meta.get("lyrics_revision", 1) + 1
        if melody:
            meta["melody_revision"] = meta.get("melody_revision", 1) + 1
        meta["requires_rerender"] = True

    def _resolve(self, project: Dict[str, Any], v: str) -> Dict[str, Any]:
        st = project["gugak_settings"]
        form = st["form"]
        jd_id = st["jangdan"].get(v) or FORM_JANGDAN.get(form, FORM_JANGDAN["free_verse"])[v]
        if jd_id not in JANGDAN:
            jd_id = FORM_JANGDAN["free_verse"][v]
        tori_id = st["tori"].get(v) or MOOD_TORI[st["mood"]][v]
        if tori_id not in TORI:
            tori_id = MOOD_TORI["emotional"][v]
        jd = JANGDAN[jd_id]
        tempo_bak = st["tempo"].get(v)
        try:
            tempo_bak = float(tempo_bak) if tempo_bak else None
        except (TypeError, ValueError):
            tempo_bak = None
        if not tempo_bak:
            tempo_bak = jd["tempo"][2] * (1.08 if v == "C" else 1.0)
        tempo_bak = max(jd["tempo"][0] * 0.6, min(jd["tempo"][1] * 1.4, tempo_bak))
        return {"jd_id": jd_id, "jd": jd, "tori_id": tori_id, "tori": TORI[tori_id], "tempo_bak": round(tempo_bak, 1)}

    # ------------------------------------------------------------------
    # Pitch system
    # ------------------------------------------------------------------
    def _pitch_system(self, tori_id: str, key: str, vocal_range: str) -> Dict[str, Any]:
        tori = TORI[tori_id]
        vr = VOCAL_RANGES.get(vocal_range, VOCAL_RANGES["female"])
        final_rel = SOLFEGE_PC[tori["final"]]
        if key and key != "auto" and key in NOTE_TO_SEMITONE:
            final_pc = NOTE_TO_SEMITONE[key]
            anchor = vr["center"] + (2 if tori["plagal"] else -2)
            final_midi = min(
                (n for n in range(anchor - 12, anchor + 13) if n % 12 == final_pc),
                key=lambda n: abs(n - anchor),
            )
        else:
            final_midi = vr["center"] + (2 if tori["plagal"] else -2)
        do_pc = (final_midi - final_rel) % 12

        skip = ORNAMENT_ONLY_TONES.get(tori_id, set())
        up_pcs = {(do_pc + SOLFEGE_PC[t]) % 12 for t in tori["up"] if t not in skip}
        down_pcs = {(do_pc + SOLFEGE_PC[t]) % 12 for t in tori["down"] if t not in skip}
        low = max(vr["min"] - 2, final_midi - (7 if tori["plagal"] else 5))
        high = min(vr["max"], final_midi + (10 if tori["plagal"] else 12))
        ladder = [n for n in range(low, high + 1) if n % 12 in (up_pcs | down_pcs)]

        sec_rel = SOLFEGE_PC[tori["secondary"]]
        secondary = final_midi + ((sec_rel - final_rel) % 12)
        name_of = {}
        for n in range(low - 12, high + 13):
            rel = (n - do_pc) % 12
            name_of[n] = next((t for t, pc in SOLFEGE_PC.items() if pc == rel), None)
        cores = sorted({final_midi, secondary, final_midi + 12, secondary - 12} & set(ladder))
        return {
            "final": final_midi,
            "secondary": secondary if secondary in ladder else final_midi,
            "ladder": ladder,
            "up_pcs": up_pcs,
            "down_pcs": down_pcs,
            "cores": cores or [final_midi],
            "do_pc": do_pc,
            "name_of": name_of,
            "key_name": NOTE_NAMES[final_midi % 12],
            "plagal": tori["plagal"],
        }

    # ------------------------------------------------------------------
    # Version composition
    # ------------------------------------------------------------------
    def _compose_version(self, project: Dict[str, Any], v: str) -> Dict[str, Any]:
        st = project["gugak_settings"]
        r = self._resolve(project, v)
        jd, tori = r["jd"], r["tori"]
        ps = self._pitch_system(r["tori_id"], st["key"], st["vocal_range"])
        bpm = editor_bpm(jd, r["tempo_bak"])
        unit_beats = jangdan_unit_beats(jd)
        cycle_beats = jd["measures"] * 4.0
        bak_units = jangdan_units(jd)
        variant = VARIANTS[v]
        style = variant["id"]
        sec_per_beat = 60.0 / bpm

        tracks = {
            t: {"name": variant["track_names"][t], "instrument": variant["instruments"][t],
                "color": c, "notes": []}
            for t, c in (("lead", "#10B981"), ("chords", "#C084FC"), ("bass", "#38BDF8"), ("drums", "#F59E0B"))
        }

        layout = []
        sheet = []
        tune_cache: Dict[str, List[List[int]]] = {}
        cur_beat = 0.0
        prev_pitch = ps["final"]
        sung_sections = [s for s in project["sections"] if s.get("lines")]
        last_sung_name = sung_sections[-1]["name"] if sung_sections else None

        for s_idx, sec in enumerate(project["sections"]):
            salts = st.get("salts", {}).get(v, {}).get(sec["name"], {})
            sec_start = cur_beat
            lines_layout = []
            sec_cycles = 0

            if not sec.get("lines"):
                # 전주·마무리: short cycles x2, very long cycles (가곡 16박·진양) only half a cycle
                n_cycles = 2 if jd["measures"] == 1 else (0.5 if jd["measures"] >= 4 else 1)
                kind = "outro" if sec["type"] == "Outro" else "intro"
                self._render_instrumental(tracks, kind, sec_start, n_cycles, jd, ps, style, unit_beats, sec_per_beat,
                                          _rng(st["seed"], v, sec["name"], salts.get("chords", 0)))
                sec_cycles = n_cycles
            else:
                for l_idx, line in enumerate(sec["lines"]):
                    feet = line.get("eumbo") or []
                    line_start = cur_beat + sec_cycles * cycle_beats
                    m = len(feet)
                    cycles = max(1, math.ceil(m / jd["eumbo"])) if m else 1
                    line_end = line_start + cycles * cycle_beats
                    lines_layout.append({"start_beat": round(line_start, 4), "end_beat": round(line_end, 4), "cycles": cycles})
                    for c in range(cycles):
                        sheet.append({
                            "measure": int(round((line_start + c * cycle_beats) / 4.0)) + 1,
                            "section": sec["name"],
                            "chord": f"{jd['name']} {c + 1}/{cycles}" if cycles > 1 else jd["name"],
                        })
                    if m == 0 or sec.get("lyric_mode") == "spoken":
                        sec_cycles += cycles
                        continue

                    # ---- slots: one per 음보, leftovers lengthen the last 음보
                    slots_total = cycles * jd["eumbo"]
                    slot_counts = [1] * m
                    slot_counts[-1] += slots_total - m
                    units_per_slot = jangdan_total_units(jd) // jd["eumbo"]
                    slot_baks = self._slot_baks(bak_units, jd["eumbo"])

                    # ---- tune (pitches per 음보), strophic reuse
                    role = self._line_role(project["poem"]["form"], sec, l_idx, sec["name"] == last_sung_name)
                    locked = bool(line.get("locked"))
                    # Locked lines ignore regeneration (salt / non-strophic) so they never change
                    tune_key = self._tune_key(st, sec, l_idx, line, ignore_regen=locked)
                    rng = _rng(st["seed"], v, tune_key, 0 if locked else salts.get("lead", 0))
                    syl_counts = [len(f) for f in feet]
                    if tune_key in tune_cache and (locked or not salts.get("lead")):
                        tune = self._refit_tune(tune_cache[tune_key], syl_counts, ps, rng, role)
                    else:
                        tune = self._make_tune(syl_counts, role, ps, rng, prev_pitch, salts.get("mod"), style)
                        tune_cache.setdefault(tune_key, tune)

                    # ---- rhythm + notes
                    slot_cursor = 0
                    line_notes = []
                    for f_idx, foot in enumerate(feet):
                        n_slots = slot_counts[f_idx]
                        baks = slot_baks * n_slots
                        foot_start = line_start + slot_cursor * units_per_slot * unit_beats
                        rhythm = self._rhythm(len(foot), baks, style, _rng(st["seed"], v, "rhythm", l_idx, f_idx, len(foot)))
                        for s_i, (off_u, dur_u) in enumerate(rhythm):
                            t = foot_start + off_u * unit_beats
                            d = dur_u * unit_beats
                            last_of_line = f_idx == m - 1 and s_i == len(rhythm) - 1
                            line_notes.append({
                                "pitch": tune[f_idx][s_i],
                                "time": t,
                                "duration": d * (0.9 if last_of_line else 0.97),
                                "velocity": 92 if s_i == 0 else (86 if s_i == len(rhythm) - 1 else 80),
                                "lyric": foot[s_i],
                                "_foot": f_idx,
                            })
                        slot_cursor += n_slots
                    if style == "jeongga":
                        line_notes = self._melisma(line_notes, ps, sec_per_beat, rng)
                    self._apply_sigimsae(line_notes, ps, tori, r["tori_id"], sec_per_beat, style)
                    # ---- accompaniment for this line
                    acc_rng = _rng(st["seed"], v, sec["name"], l_idx, salts.get("chords", 0), salts.get("bass", 0))
                    self._render_accompaniment(tracks, line_notes, line_start, line_end, jd, ps, style,
                                               unit_beats, sec_per_beat, acc_rng)
                    for n in line_notes:
                        n.pop("_foot", None)
                        n["velocity"] = max(30, min(120, n["velocity"] + {"jeongga": -8, "minyo": 0, "changjak": 4}[style]))
                    tracks["lead"]["notes"].extend(line_notes)
                    prev_pitch = line_notes[-1]["pitch"] if line_notes else prev_pitch
                    sec_cycles += cycles

            # ---- janggu for the whole section
            sec_end = sec_start + sec_cycles * cycle_beats
            self._render_janggu(tracks["drums"]["notes"], sec_start, sec_cycles, jd, style, sec,
                                _rng(st["seed"], v, sec["name"], "janggu", salts.get("drums", 0)))
            layout.append({
                "name": sec["name"],
                "start_measure": int(round(sec_start / 4.0)),
                "measures": int(round(sec_cycles * cycle_beats / 4.0)),
                "lines": lines_layout,
            })
            cur_beat = sec_end

        for t in tracks.values():
            t["notes"].sort(key=lambda n: (n["time"], n["pitch"]))
            for n in t["notes"]:
                n["time"] = round(n["time"], 4)
                n["duration"] = round(max(0.05, n["duration"]), 4)
        self._add_slides(tracks["lead"]["notes"])

        return {
            "variant_type": variant["id"],
            "variant_name": variant["name"],
            "direction": variant["direction"],
            "recommended_use": variant["recommended_use"],
            "jangdan": r["jd_id"],
            "jangdan_name": jd["name"],
            "jangdan_family": jd["family"],
            "tori": r["tori_id"],
            "tori_name": tori["name"],
            "final_note": ps["key_name"],
            "bak_bpm": r["tempo_bak"],
            "bpm": bpm,
            "total_measures": int(round(cur_beat / 4.0)),
            "layout": layout,
            "instruments": variant["instruments"],
            "tracks": tracks,
            "sheet_chords": sheet,
        }

    # ------------------------------------------------------------------
    # Structure helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _slot_baks(bak_units: List[int], eumbo_per_cycle: int) -> List[int]:
        per = len(bak_units) // eumbo_per_cycle
        if per >= 1 and len(bak_units) % eumbo_per_cycle == 0:
            return bak_units[:per]
        # 엇모리 etc.: whole cycle per 음보
        return list(bak_units)

    @staticmethod
    def _line_role(form: str, sec: Dict[str, Any], l_idx: int, is_last_section: bool) -> Dict[str, Any]:
        n = len(sec["lines"])
        last = l_idx == n - 1
        label = sec["lines"][l_idx].get("label", "")
        role = {"cadence": "final" if last else ("secondary" if l_idx % 2 == 0 else "final"),
                "peak_at": 0.4, "high_start": False, "label": label, "song_end": last and is_last_section}
        if form in ("sijo", "saseol_sijo") and n == 3:
            role["cadence"] = ("secondary", "final", "final")[l_idx]
            if l_idx == 2:
                role["high_start"] = True   # 종장 첫 음보를 높게 내지름
                role["peak_at"] = 0.0
        if sec["lines"][l_idx].get("refrain"):
            role["cadence"] = "final"
        return role

    @staticmethod
    def _tune_key(st: Dict[str, Any], sec: Dict[str, Any], l_idx: int, line: Dict[str, Any],
                  ignore_regen: bool = False) -> str:
        form = st["form"]
        if not ignore_regen and sec["name"] in st.get("non_strophic_sections", []):
            return f"{sec['name']}#{l_idx}"
        if form in STROPHIC_FORMS:
            return f"strophe#{l_idx}"
        if form == "gasa":
            return f"gasa#{l_idx % 2}"
        if line.get("refrain"):
            return f"refrain#{line.get('sung_text', '')}"
        return f"{sec['name']}#{l_idx}"

    # ------------------------------------------------------------------
    # Melody
    # ------------------------------------------------------------------
    def _allowed(self, ps: Dict[str, Any], prev: int, cand: int) -> bool:
        if cand == prev:
            return True
        return (cand % 12) in (ps["up_pcs"] if cand > prev else ps["down_pcs"])

    def _step(self, ps: Dict[str, Any], cur: int, target: int, rng: random.Random) -> int:
        ladder = ps["ladder"]
        if cur not in ladder:
            cur = min(ladder, key=lambda n: abs(n - cur))
        i = ladder.index(cur)
        if target > cur:
            direction = 1
        elif target < cur:
            direction = -1
        else:
            direction = rng.choice((-1, 0, 0, 1))
        stride = 2 if (abs(target - cur) > 5 and rng.random() < 0.35) else 1
        if rng.random() < 0.18:
            direction = -direction  # 잔가락: 이웃음으로 살짝 돌아감
            stride = 1
        j = max(0, min(len(ladder) - 1, i + direction * stride))
        cand = ladder[j]
        tries = 0
        while not self._allowed(ps, cur, cand) and tries < 3:
            j = max(0, min(len(ladder) - 1, j + direction))
            cand = ladder[j]
            tries += 1
        return cand if self._allowed(ps, cur, cand) else cur

    def _snap_core(self, ps: Dict[str, Any], pitch: int, prefer: Optional[int] = None) -> int:
        if prefer is not None:
            return prefer
        near = [c for c in ps["cores"] if abs(c - pitch) <= 4]
        return min(near, key=lambda c: abs(c - pitch)) if near else pitch

    def _make_tune(self, syl_counts: List[int], role: Dict[str, Any], ps: Dict[str, Any],
                   rng: random.Random, prev_pitch: int, mod: Optional[str], style: str) -> List[List[int]]:
        ladder = ps["ladder"]
        final, secondary = ps["final"], ps["secondary"]
        top = ladder[-1]
        base_peak = 7 if ps["plagal"] else 9
        if style == "jeongga":
            base_peak -= 2
        peak = min(top, final + base_peak + rng.choice((0, 2, 3)))
        if mod == "up":
            peak = min(top, peak + 3)
        elif mod == "down":
            peak = max(secondary, peak - 4)
        peak = min(ladder, key=lambda n: abs(n - peak))
        cadence = final if role["cadence"] == "final" else secondary
        if role.get("song_end"):
            cadence = final
        start = peak if role["high_start"] else min(ladder, key=lambda n: abs(n - (prev_pitch + rng.choice((-2, 0, 2)))))

        m = len(syl_counts)
        tune: List[List[int]] = []
        cur = start
        for f, k in enumerate(syl_counts):
            t = f / (m - 1) if m > 1 else 1.0
            pa = role["peak_at"]
            if t <= pa and pa > 0:
                tgt = start + (peak - start) * (t / pa)
            else:
                span = 1.0 - pa if pa < 1.0 else 1.0
                tgt = peak + (cadence - peak) * ((t - pa) / span)
            tgt = int(round(tgt))
            foot = []
            for s in range(k):
                if f == 0 and s == 0:
                    nxt = cur
                else:
                    nxt = self._step(ps, cur, tgt, rng)
                foot.append(nxt)
                cur = nxt
            # 음보 끝은 버팀음(종지음·중간음)에 기대어 안정
            if f == m - 1:
                foot[-1] = cadence
            elif k > 1 and rng.random() < 0.6:
                foot[-1] = self._snap_core(ps, foot[-1])
            cur = foot[-1]
            tune.append(foot)
        return tune

    def _refit_tune(self, base: List[List[int]], syl_counts: List[int], ps: Dict[str, Any],
                    rng: random.Random, role: Dict[str, Any]) -> List[List[int]]:
        """Reuse a stanza tune (유절형식) for a line with different syllable counts."""
        out: List[List[int]] = []
        for f, k in enumerate(syl_counts):
            src = base[min(f, len(base) - 1)]
            if k <= 0:
                out.append([])
                continue
            if len(src) == k:
                out.append(list(src))
            elif k == 1:
                out.append([src[-1]])
            else:
                idx = [round(i * (len(src) - 1) / (k - 1)) for i in range(k)]
                out.append([src[i] for i in idx])
        if out and out[-1]:
            # the reused tune keeps this line's own cadence (종지음 / 버팀음)
            cadence = ps["final"] if (role["cadence"] == "final" or role.get("song_end")) else ps["secondary"]
            out[-1][-1] = cadence
        return out

    def _rhythm(self, n: int, baks: List[int], style: str, rng: random.Random) -> List[Tuple[float, float]]:
        """(offset_units, dur_units) for n syllables over a slot made of 박 lengths."""
        if n <= 0:
            return []
        total = float(sum(baks))
        B = len(baks)
        if n == 1:
            return [(0.0, total)]

        if style == "jeongga" and n <= B:
            # 정가: 음절마다 박을 길게 나누고 끝 음절을 가장 길게
            share = [B // n] * n
            rem = B - sum(share)
            share[-1] += rem
            out, acc = [], 0
            for sh in share:
                length = sum(baks[acc:acc + sh])
                out.append((float(sum(baks[:acc])), float(length)))
                acc += sh
            return out

        head = baks[:-1] if B > 1 else []
        k = n - 1
        if head and k <= sum(head):
            counts = [0] * len(head)
            for i in range(k):
                counts[(i * len(head)) // k if k else 0] += 1
            out: List[Tuple[float, float]] = []
            pos = 0.0
            for L, c in zip(head, counts):
                if c == 0:
                    if out:
                        o, d = out[-1]
                        out[-1] = (o, d + L)
                    pos += L
                    continue
                for cell in self._cell(L, c, rng):
                    out.append((pos, cell))
                    pos += cell
            out.append((pos, total - pos))
            return out

        # Dense 음보 (사설): spread evenly on half-units, final syllable keeps >= 1 unit
        step = max(0.5, math.floor((total - 1.0) / k * 2) / 2)
        out = [(i * step, step) for i in range(k)]
        last_start = k * step
        out.append((last_start, max(0.5, total - last_start)))
        return out

    @staticmethod
    def _cell(L: int, c: int, rng: random.Random) -> List[float]:
        if c == 1:
            return [float(L)]
        if L == 3 and c == 2:
            return [2.0, 1.0] if rng.random() < 0.8 else [1.0, 2.0]
        if L == 3 and c == 3:
            return [1.0, 1.0, 1.0]
        if L == 2 and c == 2:
            return [1.0, 1.0]
        if L == 2 and c == 3:
            return [1.0, 0.5, 0.5]
        return [L / c] * c

    def _melisma(self, notes: List[Dict[str, Any]], ps: Dict[str, Any], sec_per_beat: float,
                 rng: random.Random) -> List[Dict[str, Any]]:
        """정가풍: 긴 음을 본음-윗이웃음-본음으로 굴려 늘임 (가사는 첫 음에만)."""
        out = []
        ladder = ps["ladder"]
        for n in notes:
            secs = n["duration"] * sec_per_beat
            if secs < 2.2 or n["pitch"] not in ladder:
                out.append(n)
                continue
            i = ladder.index(n["pitch"])
            upper = ladder[min(len(ladder) - 1, i + 1)]
            if not self._allowed(ps, n["pitch"], upper):
                upper = n["pitch"]
            d = n["duration"]
            a, b = 0.55, 0.15
            out.append({**n, "duration": d * a})
            out.append({**n, "time": n["time"] + d * a, "duration": d * b, "lyric": "", "melisma": True,
                        "pitch": upper, "velocity": n["velocity"] - 10})
            out.append({**n, "time": n["time"] + d * (a + b), "duration": d * (1 - a - b), "lyric": "",
                        "melisma": True, "velocity": n["velocity"] - 6})
        return out

    def _apply_sigimsae(self, notes: List[Dict[str, Any]], ps: Dict[str, Any], tori: Dict[str, Any],
                        tori_id: str, sec_per_beat: float, style: str) -> None:
        rate = {"jeongga": 3.6, "minyo": 5.0, "changjak": 5.4}[style]
        for i, n in enumerate(notes):
            name = ps["name_of"].get(n["pitch"])
            secs = n["duration"] * sec_per_beat
            nxt = notes[i + 1] if i + 1 < len(notes) else None
            is_line_end = nxt is None
            for rule in tori["ornaments"]:
                if rule["on"] not in ("*", name):
                    continue
                t = rule["type"]
                if t == "yoseong" and secs >= rule.get("min_sec", 0.6) and not n.get("ornament"):
                    if rule["on"] == "*" and n["pitch"] == ps["final"] and is_line_end:
                        continue  # 종지음은 평으로 맺음
                    n["ornament"] = {"type": "yoseong", "depth": round(0.3 + 0.7 * rule.get("strength", 0.6), 2),
                                     "rate": rate, "onset": 0.3}
                elif t == "toeseong":
                    drop = (SOLFEGE_PC[rule["on"]] - SOLFEGE_PC[rule["to"]]) % 12
                    if rule.get("phrase_end_only") and not is_line_end:
                        continue
                    if rule.get("descending_only") and not (nxt and nxt["pitch"] < n["pitch"]):
                        continue
                    if not rule.get("phrase_end_only") and not rule.get("descending_only") and not (nxt and nxt["pitch"] < n["pitch"]):
                        continue
                    n["ornament"] = {"type": "toeseong", "depth": drop, "at": 0.55}
                elif t == "grace_above" and secs >= rule.get("min_sec", 0.5) and not n.get("ornament"):
                    rise = (SOLFEGE_PC[rule["from"]] - SOLFEGE_PC[rule["on"]]) % 12
                    n["ornament"] = {"type": "grace_above", "depth": rise}
            # 정가 끝맺음: 줄 끝 긴 음이 종지음이 아니면 살짝 밀어 올렸다 내림
            if style == "jeongga" and is_line_end and not n.get("ornament") and n["pitch"] != ps["final"] and secs > 1.2:
                n["ornament"] = {"type": "chuseong", "depth": 1}

    @staticmethod
    def _add_slides(notes: List[Dict[str, Any]]) -> None:
        prev = None
        for n in notes:
            if prev is not None:
                gap = n["time"] - (prev["time"] + prev["duration"])
                if gap < 0.08 and 0 < abs(n["pitch"] - prev["pitch"]) <= 7:
                    n["slide_from"] = prev["pitch"]
            prev = n

    # ------------------------------------------------------------------
    # Accompaniment
    # ------------------------------------------------------------------
    def _render_accompaniment(self, tracks, line_notes, line_start, line_end, jd, ps, style,
                              unit_beats, sec_per_beat, rng) -> None:
        if not line_notes:
            return
        gay = tracks["chords"]["notes"]
        mel = tracks["bass"]["notes"]
        lead_main = [n for n in line_notes if not n.get("melisma")]

        if style == "jeongga":
            # 가야금: 음보 첫 음을 한 옥타브 아래로 짚고, 긴 끝음 동안 두 음 가락
            for n in lead_main:
                if n["velocity"] >= 90 or n is lead_main[0]:
                    gay.append({"pitch": n["pitch"] - 12, "time": n["time"], "duration": max(0.5, n["duration"]),
                                "velocity": 62})
            last = line_notes[-1]
            fill_t = last["time"] + last["duration"] * 0.5
            if line_end - fill_t > 1.0:
                gay.append({"pitch": ps["final"] - 12, "time": fill_t, "duration": 1.0, "velocity": 55})
                gay.append({"pitch": ps["secondary"] - 12, "time": fill_t + 0.5, "duration": 1.0, "velocity": 50})
            # 대금 연음: 소리를 1소박 늦게 따라가며 음보 단위로 길게, 줄 끝에서는 받아서 이음
            self._heterophony(mel, lead_main, unit_beats, ps, octave=12 if ps["final"] < 60 else 0,
                              velocity=58, merge=True)
            tail = [n for n in lead_main if n.get("lyric")][-3:]
            echo_start = last["time"] + max(unit_beats * 3, last["duration"] * 0.6)
            span = line_end - echo_start
            if span > 1.0 and tail:
                step = span / len(tail)
                for i, n in enumerate(tail):
                    mel.append({"pitch": n["pitch"] + (12 if ps["final"] < 60 else 0), "time": echo_start + i * step,
                                "duration": step * 0.95, "velocity": 64,
                                **({"ornament": {"type": "yoseong", "depth": 0.5, "rate": 3.8, "onset": 0.4}} if i == len(tail) - 1 else {})})
            return

        if style == "minyo":
            # 가야금: 박마다 소리 가락의 뼈대음을 짚음 (3소박이면 긴-짧은 리듬)
            bak_starts = jangdan_bak_starts(jd)
            cycle_beats = jd["measures"] * 4.0
            t0 = line_start
            while t0 < line_end - 1e-6:
                for b_i, bs in enumerate(bak_starts):
                    t = t0 + bs * unit_beats
                    if t >= line_end:
                        break
                    sounding = self._sounding(line_notes, t) or line_notes[-1]["pitch"]
                    L = jangdan_units(jd)[b_i]
                    gay.append({"pitch": sounding - 12, "time": t, "duration": unit_beats * L * 0.9,
                                "velocity": 78 if b_i == 0 else 68})
                    if L == 3 and rng.random() < 0.6:
                        nb = self._neighbor(ps, sounding - 12, rng)
                        gay.append({"pitch": nb, "time": t + 2 * unit_beats, "duration": unit_beats * 0.9, "velocity": 60})
                t0 += cycle_beats
            # 해금: 소리를 반 소박 늦게 따라가며 가락을 함께 (헤테로포니)
            self._heterophony(mel, lead_main, unit_beats * 0.5, ps, octave=0 if ps["final"] >= 60 else 12,
                              velocity=60, merge=False)
            return

        # changjak (퓨전): 드론 패드 (종지음 + 버팀음) + 가야금 아르페지오
        mel.append({"pitch": ps["final"] - 24, "time": line_start, "duration": line_end - line_start, "velocity": 56})
        mel.append({"pitch": ps["secondary"] - 12, "time": line_start, "duration": line_end - line_start, "velocity": 46})
        tones = sorted({ps["final"] - 12, ps["secondary"] - 12, ps["final"], ps["secondary"]})
        t = line_start
        i = 0
        while t < line_end - 1e-6:
            sounding = self._sounding(line_notes, t)
            pool = tones + ([sounding - 12] if sounding else [])
            p = pool[i % len(pool)] if i % 4 else (sounding - 12 if sounding else tones[0])
            gay.append({"pitch": p, "time": t, "duration": unit_beats * 1.6, "velocity": 70 if i % 3 == 0 else 58})
            t += unit_beats
            i += 1

    def _render_instrumental(self, tracks, kind, start, n_cycles, jd, ps, style, unit_beats, sec_per_beat, rng) -> None:
        cycle_beats = jd["measures"] * 4.0
        end = start + n_cycles * cycle_beats
        gay = tracks["chords"]["notes"]
        mel = tracks["bass"]["notes"]
        if kind == "intro":
            # 다스름: 종지음과 버팀음을 오가며 선법을 들려줌
            figure = [ps["final"], ps["secondary"], ps["final"] + 12 if ps["final"] + 12 in ps["ladder"] else ps["secondary"],
                      ps["secondary"], ps["final"]]
            step = (end - start) / len(figure)
            for i, p in enumerate(figure):
                gay.append({"pitch": p - 12, "time": start + i * step, "duration": step * 0.95, "velocity": 66})
            if style == "changjak":
                mel.append({"pitch": ps["final"] - 24, "time": start, "duration": end - start, "velocity": 58})
                mel.append({"pitch": ps["secondary"] - 12, "time": start, "duration": end - start, "velocity": 50})
            else:
                octave = 12 if ps["final"] < 60 else 0
                mel.append({"pitch": ps["secondary"] + octave, "time": start + step, "duration": step * 2,
                            "velocity": 60, "ornament": {"type": "yoseong", "depth": 0.6, "rate": 4.0, "onset": 0.3}})
                mel.append({"pitch": ps["final"] + octave, "time": start + step * 3, "duration": step * 2,
                            "velocity": 62, "ornament": {"type": "yoseong", "depth": 0.6, "rate": 4.0, "onset": 0.3}})
        else:
            # 맺음: 종지음을 함께 길게 끌며 마침
            span = end - start
            gay.append({"pitch": ps["final"] - 12, "time": start, "duration": span * 0.9, "velocity": 70})
            gay.append({"pitch": ps["final"] - 24, "time": start, "duration": span * 0.9, "velocity": 60})
            octave = 12 if ps["final"] < 60 else 0
            if style == "changjak":
                mel.append({"pitch": ps["final"] - 24, "time": start, "duration": end - start, "velocity": 55})
            else:
                mel.append({"pitch": ps["final"] + octave, "time": start, "duration": span * 0.95, "velocity": 60,
                            "ornament": {"type": "yoseong", "depth": 0.5, "rate": 3.6, "onset": 0.4}})

    def _heterophony(self, out, lead, delay, ps, octave, velocity, merge) -> None:
        if not lead:
            return
        groups = []
        for n in lead:
            if merge and groups and groups[-1]["_foot"] == n.get("_foot"):
                g = groups[-1]
                g["duration"] = (n["time"] + n["duration"]) - g["time"]
            else:
                groups.append({"pitch": n["pitch"], "time": n["time"], "duration": n["duration"], "_foot": n.get("_foot")})
        for g in groups:
            out.append({"pitch": g["pitch"] + octave, "time": g["time"] + delay,
                        "duration": max(0.2, g["duration"] - delay * 0.5), "velocity": velocity,
                        **({"ornament": {"type": "yoseong", "depth": 0.45, "rate": 4.2, "onset": 0.35}} if g["duration"] > 2 else {})})

    @staticmethod
    def _sounding(notes, t):
        for n in notes:
            if n["time"] <= t + 1e-6 < n["time"] + n["duration"] + 1e-6:
                return n["pitch"]
        before = [n for n in notes if n["time"] <= t]
        return before[-1]["pitch"] if before else None

    @staticmethod
    def _neighbor(ps, pitch, rng):
        ladder = [p - 12 for p in ps["ladder"]] + ps["ladder"]
        ladder = sorted(set(ladder))
        if pitch not in ladder:
            return pitch
        i = ladder.index(pitch)
        j = max(0, min(len(ladder) - 1, i + rng.choice((-1, 1))))
        return ladder[j]

    def _render_janggu(self, out, sec_start, n_cycles, jd, style, sec, rng) -> None:
        unit = jangdan_unit_beats(jd)
        bak_starts = jangdan_bak_starts(jd)
        cycle_beats = jd["measures"] * 4.0
        scale = {"jeongga": 0.72, "minyo": 1.0, "changjak": 1.05}[style]
        is_outro = sec.get("type") == "Outro"
        sec_end = sec_start + n_cycles * cycle_beats
        for c in range(int(math.ceil(n_cycles))):
            base = sec_start + c * cycle_beats
            strokes = jd["strokes"]
            if is_outro:
                strokes = [s for s in strokes if s[0] == 1 and s[1] == 0]  # 맺는 덩 한 번
            for bak, sub, stroke, accent in strokes:
                t = base + (bak_starts[bak - 1] + sub) * unit
                if t >= sec_end - 1e-6:
                    continue
                vel = int((110 if accent else 88) * scale)
                self._stroke(out, stroke, t, vel, unit)
                if style == "changjak" and stroke == "덩":
                    out.append({"pitch": STROKE_PITCH["북"], "time": t, "duration": unit, "velocity": min(120, vel + 8)})
            # 장단 변주: 섹션 마지막 장단 끝에 굴림을 더해 맺음
            if not is_outro and c == int(math.ceil(n_cycles)) - 1 and style != "jeongga" and rng.random() < 0.8:
                t = min(base + cycle_beats, sec_end) - unit
                self._stroke(out, "더러러", t, int(84 * scale), unit)

    @staticmethod
    def _stroke(out, stroke, t, vel, unit) -> None:
        dur = max(0.1, unit * 0.9)
        if stroke == "덩":
            out.append({"pitch": STROKE_PITCH["쿵"], "time": t, "duration": dur, "velocity": vel})
            out.append({"pitch": STROKE_PITCH["덕"], "time": t, "duration": dur, "velocity": int(vel * 0.9)})
        elif stroke == "쿵":
            out.append({"pitch": STROKE_PITCH["쿵"], "time": t, "duration": dur, "velocity": vel})
        elif stroke == "덕":
            out.append({"pitch": STROKE_PITCH["덕"], "time": t, "duration": dur, "velocity": vel})
        elif stroke == "기덕":
            out.append({"pitch": STROKE_PITCH["덕"], "time": t, "duration": unit * 0.4, "velocity": int(vel * 0.5)})
            out.append({"pitch": STROKE_PITCH["덕"], "time": t + unit * 0.5, "duration": unit * 0.45, "velocity": vel})
        elif stroke == "더러러":
            for k in range(4):
                out.append({"pitch": STROKE_PITCH["덕"], "time": t + k * unit / 4, "duration": unit / 4,
                            "velocity": int(vel * (0.85 - 0.1 * k))})


def apply_version_layout(project: Dict[str, Any], version: str) -> Dict[str, Any]:
    """Copies a version's tempo and section timing into the project-level fields the editor uses."""
    ver = project.get("versions", {}).get(version)
    if not ver or "layout" not in ver:
        return project
    project["active_version"] = version
    project["bpm"] = ver["bpm"]
    project["total_measures"] = ver["total_measures"]
    project["key"] = ver.get("final_note", project.get("key", "C"))
    for sec, lay in zip(project["sections"], ver["layout"]):
        sec["start_measure"] = lay["start_measure"]
        sec["measures"] = lay["measures"]
        for line, ll in zip(sec.get("lines", []), lay["lines"]):
            line["start_beat"] = ll["start_beat"]
            line["end_beat"] = ll["end_beat"]
    return project


def sections_to_text(sections: List[Dict[str, Any]]) -> str:
    parts = []
    for s in sections:
        if not s.get("lines"):
            continue
        parts.append(f"[{s['name']}]\n" + "\n".join(l["text"] for l in s["lines"]))
    return "\n\n".join(parts)


traditional_composer = TraditionalComposer()
