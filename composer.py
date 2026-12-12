"""
SongCanvas AI - Composer Engine
Generates multi-track compositions (Lead/Vocal, Chords, Bass, Drums)
based on Korean lyrics, genre, mood, tempo, and key.
Supports multi-version generation (A/B/C) and selective section/track re-generation.
"""

import random
from typing import List, Dict, Any, Optional
from music_theory import (
    NOTE_NAMES,
    NOTE_TO_SEMITONE,
    SCALE_INTERVALS,
    GENRE_PROGRESSIONS,
    get_scale_notes,
    resolve_chord_notes,
    analyze_lyrics_structure,
    midi_to_note_name,
)

class SongComposer:
    def __init__(self):
        pass

    def compose_song(
        self,
        lyrics: str,
        genre: str = "acoustic_pop",
        mood: str = "emotional",
        key: str = "C",
        scale_type: str = "major",
        bpm: int = 95,
        vocal_range: str = "female", # "female" (C4~A5), "male" (A2~F4), "neutral" (F3~D5)
        seed: Optional[int] = None,
        harmony: Optional[List[str]] = None,
        template_sections: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Main composition pipeline. Generates 3 full-arrangement versions (A, B, C).
        Supports section bars, energy, lyric_mode alignment from templates and tension harmony.
        """
        lyrics_data = analyze_lyrics_structure(lyrics)
        sections = lyrics_data["sections"]

        # Merge template section attributes (bars, energy, lyric_mode, directive) if provided
        if template_sections:
            total_m = 0
            for idx, sec in enumerate(sections):
                # Match by index or section type
                t_sec = template_sections[idx] if idx < len(template_sections) else None
                if t_sec:
                    sec["measures"] = int(t_sec.get("bars", t_sec.get("measures", sec["measures"])))
                    sec["energy"] = int(t_sec.get("energy", 5))
                    sec["lyric_mode"] = t_sec.get("lyric_mode", "general")
                    sec["directive"] = t_sec.get("directive", "")
                sec["start_measure"] = total_m
                total_m += sec["measures"]
            lyrics_data["total_measures"] = total_m
        
        # Generate 3 distinct versions:
        # Ver A: 원문 중심 (text_focused) - 적은 편곡, 담백한 멜로디, 시구 전달 우선 (문학성·낭독성 강조)
        # Ver B: 현대 팝 해석 (pop_adaptation) - 강한 훅, 반복 후렴, 리듬감 강화 (유튜브 대중성·짧은 클립)
        # Ver C: 공간적 서정 (ambient_lyric) - 피아노·패드·리버브 중심, 느린 전개 (감상 영상·시각화 콘텐츠)
        version_a = self._generate_single_arrangement(
            sections, genre, mood, key, scale_type, bpm, vocal_range,
            variant_type="text_focused", seed=(seed or random.randint(1000, 9999)),
            harmony=harmony
        )
        version_a["variant_name"] = "원문 중심"
        version_a["direction"] = "적은 편곡, 담백한 멜로디, 시구 전달 우선 (문학성·낭독성 강조)"
        version_a["recommended_use"] = "문학성·낭독성 강조, 시 낭송 음원"

        version_b = self._generate_single_arrangement(
            sections, genre, mood, key, scale_type, bpm, vocal_range,
            variant_type="pop_adaptation", seed=(seed or random.randint(1000, 9999)) + 1,
            harmony=harmony
        )
        version_b["variant_name"] = "현대 팝 해석"
        version_b["direction"] = "강한 훅, 반복 후렴, 리듬감 강화 (유튜브 대중성·짧은 클립)"
        version_b["recommended_use"] = "유튜브 대중성, 숏폼 클립, 캐치한 멜로디"

        version_c = self._generate_single_arrangement(
            sections, genre, mood, key, scale_type, bpm, vocal_range,
            variant_type="ambient_lyric", seed=(seed or random.randint(1000, 9999)) + 2,
            harmony=harmony
        )
        version_c["variant_name"] = "공간적 서정"
        version_c["direction"] = "피아노·패드·리버브 중심, 느린 전개 (감상 영상·시각화 콘텐츠)"
        version_c["recommended_use"] = "감상 영상, 힐링·명상 BGM, 시각화 콘텐츠"

        
        return {
            "title": self._generate_title(lyrics_data, mood, genre),
            "bpm": bpm,
            "key": key,
            "scale_type": scale_type,
            "genre": genre,
            "mood": mood,
            "vocal_range": vocal_range,
            "sections": sections,
            "total_measures": lyrics_data["total_measures"],
            "vocal_meta": {
                "vocal_mode": "guide_tts",
                "vocal_preset_id": "preset_sunhi",
                "lyrics_revision": 1,
                "melody_revision": 1,
                "render_revision": 1,
                "requires_rerender": False,
            },
            "versions": {
                "A": version_a,
                "B": version_b,
                "C": version_c,
            },
            "active_version": "A",
        }

    def _generate_title(self, lyrics_data: Dict[str, Any], mood: str, genre: str) -> str:
        """Heuristically picks or creates a musical title from the lyrics or mood."""
        # Find first line of Chorus or Verse
        first_line = ""
        for sec in lyrics_data.get("sections", []):
            if sec.get("lines"):
                first_line = sec["lines"][0]["text"].strip()
                if sec["type"] == "Chorus":
                    break
        if first_line:
            clean_first = first_line[:18]
            return clean_first
        mood_titles = {
            "emotional": "새벽의 조각",
            "bright": "푸른 햇살 아래서",
            "dreamy": "어렴풋한 기억",
            "grand": "우리가 머문 자리",
            "tense": "숨겨진 이야기",
        }
        return mood_titles.get(mood, "SongCanvas AI Demo")

    def _generate_single_arrangement(
        self,
        sections: List[Dict[str, Any]],
        genre: str,
        mood: str,
        key: str,
        scale_type: str,
        bpm: int,
        vocal_range: str,
        variant_type: str = "standard",
        seed: int = 42,
        harmony: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Generates 4 tracks for all sections with a specific musical flavor."""
        rng = random.Random(seed)
        
        # Vocal octave boundaries
        if vocal_range == "female":
            vocal_center = 67 # G4
            vocal_min, vocal_max = 60, 81 # C4 ~ A5
        elif vocal_range == "male":
            vocal_center = 57 # A3
            vocal_min, vocal_max = 48, 69 # C3 ~ A4
        else:
            vocal_center = 62 # D4
            vocal_min, vocal_max = 53, 74 # F3 ~ D5
            
        if variant_type in ("pop_adaptation", "energetic"):
            vocal_center += 2
            
        genre_rules = GENRE_PROGRESSIONS.get(genre, GENRE_PROGRESSIONS["acoustic_pop"])
        
        tracks = {
            "lead": {"name": "Guide Vocal / Melody", "color": "#10B981", "notes": []},
            "chords": {"name": "Keys / Chords", "color": "#8B5CF6", "notes": []},
            "bass": {"name": "Bass", "color": "#3B82F6", "notes": []},
            "drums": {"name": "Drums", "color": "#F59E0B", "notes": []},
        }
        
        sheet_chords = []
        
        for sec in sections:
            sec_type_raw = sec["type"].lower()
            if sec_type_raw in genre_rules:
                mapped_sec = sec_type_raw
            elif sec_type_raw in ("intro", "outro", "verse", "interlude", "spokenintro", "spokenoutro"):
                mapped_sec = "verse"
            elif sec_type_raw in ("prechorus", "bridge"):
                mapped_sec = "bridge" if "bridge" in genre_rules else "verse"
            else:
                mapped_sec = "chorus"
            progression_pattern = genre_rules.get(mapped_sec, genre_rules["verse"])
            
            start_beat = sec["start_measure"] * 4.0
            measures = sec["measures"]
            lines = sec.get("lines", [])
            sec_energy = sec.get("energy", 5)
            
            # 1. Generate Chords & Bass per measure
            sec_chord_info = []
            for m in range(measures):
                deg, c_type = progression_pattern[m % len(progression_pattern)]
                
                # Apply tension harmony if specified
                if harmony:
                    if "add9" in harmony and c_type == "maj" and rng.random() > 0.4:
                        c_type = "add9"
                    elif "maj7" in harmony and c_type == "maj" and rng.random() > 0.4:
                        c_type = "maj7"
                    elif "sus4" in harmony and (m % 4 == 3) and rng.random() > 0.4:
                        c_type = "sus4"

                # Variant flavor
                if variant_type in ("pop_adaptation", "energetic") and c_type == "maj" and rng.random() > 0.6:
                    c_type = "maj7"
                elif variant_type in ("ambient_lyric", "laidback") and c_type == "min" and rng.random() > 0.5:
                    c_type = "min7"
                    
                chord_name, chord_notes = resolve_chord_notes(key, scale_type, deg, c_type, octave=4)
                bass_name, bass_notes = resolve_chord_notes(key, scale_type, deg, c_type, octave=2)
                bass_root = bass_notes[0]
                
                measure_start_beat = start_beat + m * 4.0
                sec_chord_info.append({
                    "measure": sec["start_measure"] + m,
                    "beat": measure_start_beat,
                    "chord_name": chord_name,
                    "chord_notes": chord_notes,
                    "bass_root": bass_root,
                })
                sheet_chords.append({
                    "measure": sec["start_measure"] + m + 1,
                    "section": sec["name"],
                    "chord": chord_name
                })
                
                # Render Chords track notes
                self._render_measure_chords(
                    tracks["chords"]["notes"], chord_notes, measure_start_beat,
                    genre, variant_type, rng
                )
                
                # Render Bass track notes
                self._render_measure_bass(
                    tracks["bass"]["notes"], bass_root, chord_notes, measure_start_beat,
                    genre, variant_type, rng
                )
                
                # Render Drums track notes
                self._render_measure_drums(
                    tracks["drums"]["notes"], measure_start_beat,
                    sec["type"], genre, variant_type, m, measures, rng
                )
                
            # 2. Render Vocal / Melody track based on lyrics
            self._render_section_melody(
                tracks["lead"]["notes"], sec, sec_chord_info,
                key, scale_type, vocal_center, vocal_min, vocal_max,
                variant_type, rng
            )
            
        return {
            "variant_type": variant_type,
            "tracks": tracks,
            "sheet_chords": sheet_chords,
        }

    def _render_measure_chords(
        self,
        notes_list: List[Dict[str, Any]],
        chord_notes: List[int],
        start_beat: float,
        genre: str,
        variant_type: str,
        rng: random.Random,
    ):
        velocity = 62 if variant_type in ("ambient_lyric", "laidback") else (70 if variant_type in ("text_focused", "standard") else 80)
        
        if genre in ("acoustic_pop", "ballad"):
            # Arpeggio or gentle quarter note comping
            if variant_type in ("ambient_lyric", "laidback") or genre == "ballad":
                # Arpeggio across 4 beats
                arp_pattern = [0, 1, 2, 1] if len(chord_notes) >= 3 else [0, 1, 0, 1]
                for b_idx, note_idx in enumerate(arp_pattern):
                    notes_list.append({
                        "pitch": chord_notes[note_idx % len(chord_notes)],
                        "time": start_beat + b_idx,
                        "duration": 0.9,
                        "velocity": velocity - (5 if b_idx % 2 == 1 else 0),
                    })
            else:
                # 4-beat gentle chord strokes with slight syncopation
                for beat in [0.0, 1.0, 2.0, 3.0]:
                    for p in chord_notes:
                        notes_list.append({
                            "pitch": p,
                            "time": start_beat + beat,
                            "duration": 0.85,
                            "velocity": velocity,
                        })
        elif genre == "city_pop":
            # Syncopated funk/jazz comping (e.g. beat 0, 1.5, 2.5, 3.5)
            comp_beats = [0.0, 1.5, 2.5, 3.25]
            for beat in comp_beats:
                for p in chord_notes:
                    notes_list.append({
                        "pitch": p,
                        "time": start_beat + beat,
                        "duration": 0.45,
                        "velocity": velocity + rng.randint(-5, 5),
                    })
        elif genre == "lofi":
            # Laid-back sustained chords on beat 0 and 2.5
            for p in chord_notes:
                notes_list.append({
                    "pitch": p,
                    "time": start_beat,
                    "duration": 1.9,
                    "velocity": velocity - 10,
                })
                notes_list.append({
                    "pitch": p,
                    "time": start_beat + 2.0,
                    "duration": 1.8,
                    "velocity": velocity - 12,
                })
        else: # synthwave / other
            # 8th-note driving synth chords
            for i in range(8):
                beat = i * 0.5
                for p in chord_notes:
                    notes_list.append({
                        "pitch": p,
                        "time": start_beat + beat,
                        "duration": 0.4,
                        "velocity": velocity + (10 if i % 2 == 0 else -10),
                    })

    def _render_measure_bass(
        self,
        notes_list: List[Dict[str, Any]],
        bass_root: int,
        chord_notes: List[int],
        start_beat: float,
        genre: str,
        variant_type: str,
        rng: random.Random,
    ):
        """Bassline rhythm and note choices."""
        velocity = 85
        fifth = bass_root + 7
        octave_up = bass_root + 12
        
        if genre in ("acoustic_pop", "ballad"):
            # Root on 1, fifth or root on 3
            notes_list.append({"pitch": bass_root, "time": start_beat, "duration": 1.8, "velocity": velocity})
            notes_list.append({"pitch": fifth if rng.random() > 0.4 else bass_root, "time": start_beat + 2.0, "duration": 1.8, "velocity": velocity - 5})
        elif genre == "city_pop":
            # Slap/groovy bass line: root, octave, syncopated 16ths
            pattern = [(0.0, bass_root, 0.75), (1.0, octave_up, 0.4), (1.75, fifth, 0.4), (2.0, bass_root, 0.75), (3.0, bass_root, 0.5), (3.75, bass_root + 2, 0.25)]
            for b_off, pitch, dur in pattern:
                notes_list.append({"pitch": pitch, "time": start_beat + b_off, "duration": dur, "velocity": velocity})
        elif genre == "lofi":
            # Deep relaxed sub bass
            notes_list.append({"pitch": bass_root, "time": start_beat, "duration": 2.5, "velocity": velocity})
            notes_list.append({"pitch": fifth, "time": start_beat + 3.0, "duration": 0.9, "velocity": velocity - 10})
        else: # synthwave
            # 16th or 8th driving bass
            for i in range(8):
                b_off = i * 0.5
                pitch = bass_root if i < 6 else (octave_up if i == 6 else fifth)
                notes_list.append({"pitch": pitch, "time": start_beat + b_off, "duration": 0.38, "velocity": velocity})

    def _render_measure_drums(
        self,
        notes_list: List[Dict[str, Any]],
        start_beat: float,
        sec_type: str,
        genre: str,
        variant_type: str,
        measure_idx: int,
        total_sec_measures: int,
        rng: random.Random,
    ):
        """
        Drums (MIDI standard):
        Kick: 36, Snare: 38, Closed Hat: 42, Open Hat: 46, Crash: 49
        """
        if sec_type == "Intro" and measure_idx < 2:
            return # Sparse or no drums in early intro
            
        # Crash on first beat of Chorus or start of section
        if (measure_idx == 0 and sec_type in ("Chorus", "Bridge")) or (sec_type == "Intro" and measure_idx == 2):
            notes_list.append({"pitch": 49, "time": start_beat, "duration": 1.5, "velocity": 95})

        is_last_bar = (measure_idx == total_sec_measures - 1)
        
        # Standard Drum patterns
        # 1. Hi-Hats: 8th notes or 16th notes
        hat_div = 8 if (genre == "lofi" or variant_type in ("ambient_lyric", "laidback", "text_focused", "standard")) else (16 if variant_type in ("pop_adaptation", "energetic") else 8)
        step = 4.0 / hat_div
        for h in range(hat_div):
            h_time = start_beat + h * step
            # Open hat right before snare or end of measure
            pitch = 46 if (h == hat_div - 1 and rng.random() > 0.4) else 42
            h_vel = 70 if h % 2 == 0 else 50
            notes_list.append({"pitch": pitch, "time": h_time, "duration": 0.2, "velocity": h_vel})

        # 2. Kick & Snare
        if variant_type in ("text_focused", "standard") and sec_type not in ("Chorus", "FinalChorus"):
            # Text-focused recitation: Keep drums very minimal to ensure lyrical clarity
            if measure_idx % 2 == 1:
                notes_list.append({"pitch": 37, "time": start_beat + 2.0, "duration": 0.2, "velocity": 60}) # gentle rim
        elif variant_type in ("ambient_lyric", "laidback") and sec_type not in ("Chorus", "FinalChorus"):
            # Ambient lyric: Soft pulse, no heavy beats
            pass
        elif genre == "city_pop" or variant_type in ("pop_adaptation", "energetic"):
            # Four-on-the-floor kick with punchy snare on 2 and 4
            for k in [0.0, 1.0, 2.0, 3.0]:
                notes_list.append({"pitch": 36, "time": start_beat + k, "duration": 0.3, "velocity": 95})
            notes_list.append({"pitch": 38, "time": start_beat + 1.0, "duration": 0.3, "velocity": 90})
            notes_list.append({"pitch": 38, "time": start_beat + 3.0, "duration": 0.3, "velocity": 92})
        elif genre == "lofi":
            # Boom-bap lazy beat
            notes_list.append({"pitch": 36, "time": start_beat, "duration": 0.4, "velocity": 90})
            if rng.random() > 0.3:
                notes_list.append({"pitch": 36, "time": start_beat + 2.5, "duration": 0.4, "velocity": 85})
            notes_list.append({"pitch": 38, "time": start_beat + 1.0, "duration": 0.4, "velocity": 85})
            notes_list.append({"pitch": 38, "time": start_beat + 3.0, "duration": 0.4, "velocity": 85})
        else:
            # Pop / Ballad: Kick on 1 and 2.5 or 3, Snare on 2 and 4
            notes_list.append({"pitch": 36, "time": start_beat, "duration": 0.4, "velocity": 90})
            notes_list.append({"pitch": 36, "time": start_beat + 2.5, "duration": 0.4, "velocity": 85})
            notes_list.append({"pitch": 38, "time": start_beat + 1.0, "duration": 0.4, "velocity": 88})
            notes_list.append({"pitch": 38, "time": start_beat + 3.0, "duration": 0.4, "velocity": 90})
            
        # Fill on last bar of section
        if is_last_bar:
            # Add extra snare rolls on beat 3.5, 3.75
            notes_list.append({"pitch": 38, "time": start_beat + 3.25, "duration": 0.2, "velocity": 80})
            notes_list.append({"pitch": 38, "time": start_beat + 3.5, "duration": 0.2, "velocity": 90})
            notes_list.append({"pitch": 38, "time": start_beat + 3.75, "duration": 0.2, "velocity": 95})

    def _render_section_melody(
        self,
        notes_list: List[Dict[str, Any]],
        sec: Dict[str, Any],
        chord_info: List[Dict[str, Any]],
        key: str,
        scale_type: str,
        vocal_center: int,
        vocal_min: int,
        vocal_max: int,
        variant_type: str,
        rng: random.Random,
    ):
        """
        Maps Korean lyric syllables to a catchy, musically coherent melody line.
        Ensures notes land on harmonic chord tones on downbeats and passing scale notes.
        """
        lines = sec.get("lines", [])
        if not lines or sec.get("lyric_mode") == "instrumental":
            return

        is_spoken = sec.get("lyric_mode") == "spoken" or "spoken" in sec.get("type", "").lower()
            
        scale_notes = get_scale_notes(key, scale_type, octave=3) + get_scale_notes(key, scale_type, octave=4) + get_scale_notes(key, scale_type, octave=5)
        # Filter within vocal range
        valid_scale = [n for n in scale_notes if vocal_min <= n <= vocal_max]
        if not valid_scale:
            valid_scale = [vocal_center]
            
        measures = sec["measures"]
        start_measure = sec["start_measure"]
        
        # Section pitch bias based on dramatic structure
        sec_t = sec.get("type", "")
        if sec_t == "FinalChorus":
            section_pitch_bias = 4
        elif sec_t == "Chorus":
            section_pitch_bias = 3
        elif sec_t in ("Bridge", "PreChorus"):
            section_pitch_bias = 2
        elif is_spoken:
            section_pitch_bias = -2
        else:
            section_pitch_bias = 0
            
        measures_per_line = max(1.0, float(measures) / max(1, len(lines)))
        
        for line_idx, line in enumerate(lines):
            syllables = line.get("syllables", [])
            if not syllables:
                continue
                
            line_start_measure = start_measure + (line_idx * measures_per_line)
            line_start_beat = line_start_measure * 4.0
            line_duration_beats = measures_per_line * 4.0
            
            num_syl = len(syllables)
            # Distribute syllables musically across the duration
            # Leave a breathing rest at the end of the line (e.g. 0.5 to 1.0 beat)
            effective_duration = max(2.0, line_duration_beats - 0.75)
            
            # Step rhythm
            step = min(1.0, effective_duration / max(1, num_syl))
            
            prev_pitch = vocal_center + section_pitch_bias
            
            for s_idx, syl in enumerate(syllables):
                note_time = line_start_beat + (s_idx * step)
                
                # Find current chord
                active_chord = None
                for ci in chord_info:
                    if ci["beat"] <= note_time < ci["beat"] + 4.0:
                        active_chord = ci
                        break
                if not active_chord and chord_info:
                    active_chord = chord_info[-1]
                    
                chord_pitches = active_chord["chord_notes"] if active_chord else [vocal_center]
                # Adjust chord pitches to target octave
                chord_tones_in_range = []
                for cp in chord_pitches:
                    for oct_shift in [-12, 0, 12]:
                        p = cp + oct_shift
                        if vocal_min <= p <= vocal_max:
                            chord_tones_in_range.append(p)
                if not chord_tones_in_range:
                    chord_tones_in_range = valid_scale
                    
                # Downbeat or important syllables land on chord tones
                is_downbeat = (s_idx == 0 or s_idx == num_syl - 1 or (s_idx % 2 == 0))
                
                if is_downbeat and rng.random() > 0.25:
                    # Choose closest chord tone
                    best_pitch = min(chord_tones_in_range, key=lambda x: abs(x - prev_pitch))
                else:
                    # Choose a stepwise scale note nearby
                    candidates = [n for n in valid_scale if abs(n - prev_pitch) <= 5]
                    best_pitch = rng.choice(candidates) if candidates else prev_pitch
                    
                # Note duration: last syllable in phrase holds longer
                if s_idx == num_syl - 1:
                    duration = max(1.0, min(2.5, line_duration_beats - (s_idx * step) - 0.25))
                else:
                    duration = step * 0.85
                    
                velocity = 88 if is_downbeat else 76
                if variant_type in ("pop_adaptation", "energetic"):
                    velocity += 8
                elif variant_type in ("ambient_lyric", "laidback"):
                    velocity -= 8
                    
                notes_list.append({
                    "pitch": best_pitch,
                    "time": round(note_time, 2),
                    "duration": round(duration, 2),
                    "velocity": max(30, min(120, velocity)),
                    "lyric": syl,
                })
                prev_pitch = best_pitch

    def regenerate_section(
        self,
        project_data: Dict[str, Any],
        section_name: str,
        track_target: Optional[str] = None, # None means all tracks in section
        modifier: Optional[str] = None, # "energy_up", "calm", "syncopated", "higher_vocal", or prompt
    ) -> Dict[str, Any]:
        """
        Regenerates only the specified section (and optional single track)
        while preserving all other sections and tracks seamlessly.
        """
        active_ver = project_data.get("active_version", "A")
        ver_data = project_data["versions"][active_ver]
        sections = project_data.get("sections", [])
        
        target_sec = None
        for s in sections:
            if s["name"].lower() == section_name.lower():
                target_sec = s
                break
        if not target_sec:
            # Fallback to first section
            target_sec = sections[0] if sections else None
            
        if not target_sec:
            return project_data
            
        sec_start_beat = target_sec["start_measure"] * 4.0
        sec_end_beat = sec_start_beat + (target_sec["measures"] * 4.0)
        
        # Determine variant & parameters according to modifier
        mod_lower = (modifier or "").lower()
        if any(w in mod_lower for w in ["고조", "에너지", "강하", "빌드업", "신나", "fast", "energy", "up"]):
            variant = "energetic"
            vocal_mod = +3
        elif any(w in mod_lower for w in ["차분", "담백", "부드럽", "잔잔", "slow", "calm", "down"]):
            variant = "laidback"
            vocal_mod = -2
        else:
            variant = "standard"
            vocal_mod = 0
            
        genre = project_data.get("genre", "acoustic_pop")
        mood = project_data.get("mood", "emotional")
        key = project_data.get("key", "C")
        scale_type = project_data.get("scale_type", "major")
        bpm = project_data.get("bpm", 95)
        vocal_range = project_data.get("vocal_range", "female")
        
        # Generate fresh replacement section
        fresh = self._generate_single_arrangement(
            [target_sec], genre, mood, key, scale_type, bpm, vocal_range,
            variant_type=variant, seed=random.randint(10000, 99999)
        )
        
        # Check for locked lines in lead melody
        locked_ranges = []
        total_lines = len(target_sec.get("lines", []))
        measures_per_line = max(1.0, float(target_sec["measures"]) / max(1, total_lines)) if total_lines > 0 else float(target_sec["measures"])
        if total_lines > 0:
            for l_idx, line in enumerate(target_sec.get("lines", [])):
                txt = line.get("text", "")
                if "[LOCK]" in txt or "🔒" in txt:
                    l_start = (target_sec["start_measure"] + (l_idx * measures_per_line)) * 4.0
                    l_end = l_start + (measures_per_line * 4.0)
                    locked_ranges.append((l_start, l_end))

        tracks_to_replace = [track_target] if (track_target and track_target in ver_data["tracks"]) else list(ver_data["tracks"].keys())
        
        for t_key in tracks_to_replace:
            existing_notes = ver_data["tracks"][t_key]["notes"]
            if t_key == "lead" and locked_ranges:
                # Keep notes outside section OR inside locked line ranges
                kept_notes = [
                    n for n in existing_notes
                    if (n["time"] < sec_start_beat or n["time"] >= sec_end_beat)
                    or any(lr[0] <= n["time"] < lr[1] for lr in locked_ranges)
                ]
                new_notes = [
                    n for n in fresh["tracks"][t_key]["notes"]
                    if not any(lr[0] <= n["time"] < lr[1] for lr in locked_ranges)
                ]
            else:
                # Filter out notes that fall strictly in [sec_start_beat, sec_end_beat)
                kept_notes = [
                    n for n in existing_notes
                    if n["time"] < sec_start_beat or n["time"] >= sec_end_beat
                ]
                # Get new notes from fresh arrangement
                new_notes = fresh["tracks"][t_key]["notes"]
            
            # If vocal_mod applied, shift lead melody
            if t_key == "lead" and vocal_mod != 0:
                for nn in new_notes:
                    nn["pitch"] = max(40, min(90, nn["pitch"] + vocal_mod))
                    
            combined = kept_notes + new_notes
            combined.sort(key=lambda x: x["time"])
            ver_data["tracks"][t_key]["notes"] = combined
            
        if "vocal_meta" in project_data:
            project_data["vocal_meta"]["melody_revision"] = project_data["vocal_meta"].get("melody_revision", 1) + 1
            project_data["vocal_meta"]["requires_rerender"] = True

        return project_data

    def update_single_line_lyrics(
        self,
        project_data: Dict[str, Any],
        section_name: str,
        line_index: int,
        new_text: str,
    ) -> Dict[str, Any]:
        """
        Replaces a single lyric line and automatically adjusts the melody notes
        for that specific phrase while preserving all chords, bass, and drums.
        """
        active_ver = project_data.get("active_version", "A")
        ver_data = project_data["versions"][active_ver]
        sections = project_data.get("sections", [])
        
        target_sec = None
        for s in sections:
            if s["name"].lower() == section_name.lower():
                target_sec = s
                break
        if not target_sec or not target_sec.get("lines"):
            return project_data
            
        line_idx = max(0, min(len(target_sec["lines"]) - 1, line_index))
        existing_line = target_sec["lines"][line_idx]
        existing_text = existing_line.get("text", "")
        # Protect locked lines (containing [LOCK] or 🔒) from single-line accidental retuning
        if "[LOCK]" in existing_text or "🔒" in existing_text:
            return project_data
        from music_theory import is_korean_char
        words = new_text.strip().split()
        syllables = []
        for w in words:
            for c in w:
                if is_korean_char(c) or c.isalnum():
                    syllables.append(c)
        if not syllables:
            syllables = list(new_text.replace(" ", ""))
            
        target_sec["lines"][line_idx] = {
            "text": new_text,
            "syllables": syllables,
            "syllable_count": len(syllables),
        }
        
        measures = target_sec["measures"]
        start_measure = target_sec["start_measure"]
        total_lines = len(target_sec["lines"])
        measures_per_line = max(1.0, float(measures) / max(1, total_lines))
        
        line_start_beat = (start_measure + (line_idx * measures_per_line)) * 4.0
        line_end_beat = line_start_beat + (measures_per_line * 4.0)
        
        lead_notes = ver_data["tracks"]["lead"]["notes"]
        kept_notes = [n for n in lead_notes if n["time"] < line_start_beat or n["time"] >= line_end_beat]
        
        key = project_data.get("key", "C")
        scale_type = project_data.get("scale_type", "major")
        
        num_syl = len(syllables)
        eff_dur = max(2.0, (measures_per_line * 4.0) - 0.75)
        step = min(1.0, eff_dur / max(1, num_syl))
        vocal_center = 67 if project_data.get("vocal_range") == "female" else 57
        
        new_line_notes = []
        prev_pitch = vocal_center
        scale_notes = get_scale_notes(key, scale_type, octave=4)
        
        for s_idx, syl in enumerate(syllables):
            note_time = line_start_beat + (s_idx * step)
            duration = max(0.8, (measures_per_line * 4.0) - (s_idx * step) - 0.25) if s_idx == num_syl - 1 else (step * 0.85)
            
            pitch_candidates = [n for n in scale_notes if abs(n - prev_pitch) <= 4]
            best_pitch = random.choice(pitch_candidates) if pitch_candidates else prev_pitch
            
            new_line_notes.append({
                "pitch": best_pitch,
                "time": round(note_time, 2),
                "duration": round(duration, 2),
                "velocity": 85,
                "lyric": syl,
            })
            prev_pitch = best_pitch
            
        combined = kept_notes + new_line_notes
        combined.sort(key=lambda x: x["time"])
        ver_data["tracks"]["lead"]["notes"] = combined
        
        if "vocal_meta" in project_data:
            project_data["vocal_meta"]["lyrics_revision"] = project_data["vocal_meta"].get("lyrics_revision", 1) + 1
            project_data["vocal_meta"]["requires_rerender"] = True

        return project_data

    def resync_melody_to_lyrics(
        self,
        project_data: Dict[str, Any],
        new_lyrics: Optional[str] = None,
        active_version: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Resynchronizes vocal/lead melody notes to updated lyrics syllables across sections.
        Maintains tonal centers and chord harmony while re-spacing durations and note timings.
        """
        if new_lyrics:
            lyrics_data = analyze_lyrics_structure(new_lyrics)
            project_data["lyrics"] = new_lyrics
            if "sections" in project_data:
                for idx, sec in enumerate(lyrics_data["sections"]):
                    if idx < len(project_data["sections"]):
                        old_sec = project_data["sections"][idx]
                        sec["measures"] = old_sec.get("measures", sec["measures"])
                        sec["energy"] = old_sec.get("energy", 5)
                        sec["lyric_mode"] = old_sec.get("lyric_mode", "general")
            project_data["sections"] = lyrics_data["sections"]
            project_data["total_measures"] = lyrics_data["total_measures"]

        versions_to_sync = [active_version] if active_version and active_version in project_data.get("versions", {}) else list(project_data.get("versions", {}).keys())
        
        for v_key in versions_to_sync:
            ver = project_data["versions"][v_key]
            key = project_data.get("key", "C")
            scale_type = project_data.get("scale_type", "major")
            vocal_range = project_data.get("vocal_range", "female")
            variant_type = ver.get("variant_type", "text_focused")
            
            if vocal_range == "female":
                vocal_center = 67
                vocal_min, vocal_max = 60, 81
            elif vocal_range == "male":
                vocal_center = 57
                vocal_min, vocal_max = 48, 69
            else:
                vocal_center = 62
                vocal_min, vocal_max = 53, 74
                
            if variant_type in ("pop_adaptation", "energetic"):
                vocal_center += 2

            lead_notes = []
            rng = random.Random(42 + ord(v_key[0]))
            
            chord_info = []
            sheet_chords = ver.get("sheet_chords", [])
            for sc in sheet_chords:
                m_num = sc["measure"] - 1
                chord_info.append({
                    "measure": m_num,
                    "beat": m_num * 4.0,
                    "chord_name": sc["chord"],
                    "chord_notes": [vocal_center],
                })

            for sec in project_data["sections"]:
                sec_chord_info = [ci for ci in chord_info if sec["start_measure"] <= ci["measure"] < sec["start_measure"] + sec["measures"]]
                self._render_section_melody(
                    lead_notes, sec, sec_chord_info,
                    key, scale_type, vocal_center, vocal_min, vocal_max,
                    variant_type, rng
                )
            ver["tracks"]["lead"]["notes"] = lead_notes
            
        if "vocal_meta" in project_data:
            project_data["vocal_meta"]["lyrics_revision"] = project_data["vocal_meta"].get("lyrics_revision", 1) + 1
            project_data["vocal_meta"]["melody_revision"] = project_data["vocal_meta"].get("melody_revision", 1) + 1
            project_data["vocal_meta"]["requires_rerender"] = True

        return project_data


# Singleton instance and helper functions
composer = SongComposer()

def compose_song(*args, **kwargs):
    return composer.compose_song(*args, **kwargs)

def resync_melody_to_lyrics(*args, **kwargs):
    return composer.resync_melody_to_lyrics(*args, **kwargs)


