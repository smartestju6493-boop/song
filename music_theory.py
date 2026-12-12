"""
SongCanvas AI - Music Theory & Lyrics Analysis Engine
Provides scales, chords, genre progressions, and syllable analysis for Korean lyrics.
"""

import re
from typing import List, Dict, Any, Tuple

# Note names and MIDI numbers
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
NOTE_TO_SEMITONE = {name: i for i, name in enumerate(NOTE_NAMES)}
# Flat aliases
NOTE_TO_SEMITONE.update({"Db": 1, "Eb": 3, "Gb": 6, "Ab": 8, "Bb": 10})

SCALE_INTERVALS = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "pentatonic_major": [0, 2, 4, 7, 9],
    "pentatonic_minor": [0, 3, 5, 7, 10],
}

CHORD_FORMULAS = {
    "maj": [0, 4, 7],
    "min": [0, 3, 7],
    "maj7": [0, 4, 7, 11],
    "min7": [0, 3, 7, 10],
    "7": [0, 4, 7, 10],
    "sus4": [0, 5, 7],
    "add9": [0, 4, 7, 14],
    "dim": [0, 3, 6],
}

# Progressions mapped to scale degrees (0-indexed where 0 is root I)
GENRE_PROGRESSIONS = {
    "acoustic_pop": {
        "verse": [
            ("I", "maj"), ("V", "maj"), ("vi", "min"), ("IV", "maj"),
            ("I", "maj"), ("V", "maj"), ("IV", "maj"), ("I", "maj"),
        ],
        "chorus": [
            ("IV", "maj"), ("V", "maj"), ("iii", "min"), ("vi", "min"),
            ("ii", "min"), ("V", "maj"), ("I", "maj"), ("I", "maj"),
        ],
        "bridge": [
            ("vi", "min"), ("IV", "maj"), ("I", "maj"), ("V", "maj"),
            ("ii", "min"), ("iii", "min"), ("IV", "maj"), ("V", "maj"),
        ],
    },
    "city_pop": {
        "verse": [
            ("ii", "min7"), ("V", "7"), ("I", "maj7"), ("vi", "min7"),
            ("ii", "min7"), ("V", "7"), ("iii", "min7"), ("VI", "7"),
        ],
        "chorus": [
            ("IV", "maj7"), ("V", "7"), ("iii", "min7"), ("vi", "min7"),
            ("ii", "min7"), ("V", "7"), ("I", "maj7"), ("I", "7"),
        ],
        "bridge": [
            ("ii", "min7"), ("iii", "min7"), ("IV", "maj7"), ("V", "7"),
            ("vi", "min7"), ("ii", "min7"), ("V", "7"), ("I", "maj7"),
        ],
    },
    "ballad": {
        "verse": [
            ("I", "maj"), ("V", "maj"), ("vi", "min"), ("iii", "min"),
            ("IV", "maj"), ("I", "maj"), ("ii", "min"), ("V", "maj"),
        ],
        "chorus": [
            ("vi", "min"), ("IV", "maj"), ("I", "maj"), ("V", "maj"),
            ("vi", "min"), ("IV", "maj"), ("ii", "min"), ("V", "maj"),
        ],
        "bridge": [
            ("IV", "maj"), ("V", "maj"), ("vi", "min"), ("I", "maj"),
            ("ii", "min"), ("IV", "maj"), ("V", "sus4"), ("V", "maj"),
        ],
    },
    "lofi": {
        "verse": [
            ("ii", "min7"), ("V", "7"), ("I", "maj7"), ("VI", "7"),
            ("ii", "min7"), ("V", "7"), ("I", "maj7"), ("I", "maj7"),
        ],
        "chorus": [
            ("IV", "maj7"), ("iii", "min7"), ("ii", "min7"), ("I", "maj7"),
            ("IV", "maj7"), ("V", "7"), ("vi", "min7"), ("I", "maj7"),
        ],
        "bridge": [
            ("vi", "min7"), ("ii", "min7"), ("V", "7"), ("I", "maj7"),
            ("IV", "maj7"), ("iii", "min7"), ("ii", "min7"), ("V", "7"),
        ],
    },
    "synthwave": {
        "verse": [
            ("i", "min"), ("VI", "maj"), ("III", "maj"), ("VII", "maj"),
            ("i", "min"), ("VI", "maj"), ("iv", "min"), ("v", "min"),
        ],
        "chorus": [
            ("VI", "maj"), ("VII", "maj"), ("i", "min"), ("III", "maj"),
            ("VI", "maj"), ("VII", "maj"), ("i", "min"), ("i", "min"),
        ],
        "bridge": [
            ("iv", "min"), ("v", "min"), ("i", "min"), ("VI", "maj"),
            ("iv", "min"), ("VI", "maj"), ("VII", "maj"), ("i", "min"),
        ],
    },
}

DEGREE_MAP_MAJOR = {
    "I": 0, "ii": 2, "iii": 4, "IV": 5, "V": 7, "vi": 9, "vii": 11,
    "VI": 9, "III": 4, "iv": 5, "v": 7, "i": 0
}
DEGREE_MAP_MINOR = {
    "i": 0, "ii": 2, "III": 3, "iv": 5, "v": 7, "VI": 8, "VII": 10,
    "I": 0, "IV": 5, "V": 7, "vi": 8
}

def note_name_to_midi(name: str, octave: int = 4) -> int:
    """Convert note name (e.g. 'C', 'F#') and octave into MIDI number (C4 = 60)."""
    base = NOTE_TO_SEMITONE.get(name, 0)
    return 12 * (octave + 1) + base

def midi_to_note_name(midi_num: int) -> str:
    """Convert MIDI number to name with octave, e.g. 60 -> 'C4'."""
    octave = (midi_num // 12) - 1
    note = NOTE_NAMES[midi_num % 12]
    return f"{note}{octave}"

def get_scale_notes(key: str = "C", scale_type: str = "major", octave: int = 4) -> List[int]:
    """Return MIDI numbers for 2 octaves of the given scale."""
    root_semitone = NOTE_TO_SEMITONE.get(key, 0)
    intervals = SCALE_INTERVALS.get(scale_type, SCALE_INTERVALS["major"])
    notes = []
    for oct_offset in [0, 1]:
        base = 12 * (octave + oct_offset + 1) + root_semitone
        for interval in intervals:
            notes.append(base + interval)
    return notes

def resolve_chord_notes(root_key: str, scale_type: str, degree: str, chord_type: str, octave: int = 4) -> Tuple[str, List[int]]:
    """
    Resolve roman numeral degree to chord name (e.g. 'Am7') and MIDI note list.
    """
    deg_map = DEGREE_MAP_MINOR if scale_type == "minor" else DEGREE_MAP_MAJOR
    semitone_offset = deg_map.get(degree, 0)
    root_base = NOTE_TO_SEMITONE.get(root_key, 0)
    chord_root_semitone = (root_base + semitone_offset) % 12
    chord_root_name = NOTE_NAMES[chord_root_semitone]
    
    formula = CHORD_FORMULAS.get(chord_type, CHORD_FORMULAS["maj"])
    root_midi = 12 * (octave + 1) + chord_root_semitone
    notes = [root_midi + f for f in formula]
    
    # Display name, e.g. 'Cmaj', 'Am7'
    display_suffix = chord_type if chord_type not in ("maj", "min") else ("" if chord_type == "maj" else "m")
    chord_name = f"{chord_root_name}{display_suffix}"
    return chord_name, notes

# ---------------------------------------------------------------------------
# Korean Lyrics & Syllable Analyzer
# ---------------------------------------------------------------------------

def is_korean_char(ch: str) -> bool:
    """Check if character is a Hangul syllable."""
    return 0xAC00 <= ord(ch) <= 0xD7A3

def analyze_lyrics_structure(lyrics_text: str) -> Dict[str, Any]:
    """
    Parses lyrics into structured sections with lines and syllable counts.
    Detects tags like [Intro], [Verse], [Chorus], [Bridge], [Outro] or creates default sections.
    """
    lines = lyrics_text.strip().splitlines()
    sections = []
    current_section = None
    
    section_tag_pattern = re.compile(r"^\[(.*?)\]$|^\((.*?)\)$")
    
    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
            
        tag_match = section_tag_pattern.match(line)
        if tag_match:
            tag_name = (tag_match.group(1) or tag_match.group(2)).strip()
            # Normalize tag name
            tag_lower = tag_name.lower()
            if "spoken" in tag_lower or "낭독" in tag_lower:
                sec_type = "SpokenIntro" if "intro" in tag_lower or "전주" in tag_lower or "도입" in tag_lower else "SpokenOutro"
            elif "intro" in tag_lower:
                sec_type = "Intro"
            elif "interlude" in tag_lower or "간주" in tag_lower:
                sec_type = "Interlude"
            elif "pre" in tag_lower:
                sec_type = "PreChorus"
            elif "final" in tag_lower or "마지막" in tag_lower:
                sec_type = "FinalChorus"
            elif "chorus" in tag_lower or "후렴" in tag_lower or "싸비" in tag_lower:
                sec_type = "Chorus"
            elif "bridge" in tag_lower or "브릿지" in tag_lower:
                sec_type = "Bridge"
            elif "outro" in tag_lower or "아웃트로" in tag_lower:
                sec_type = "Outro"
            else:
                sec_type = "Verse"
                
            current_section = {
                "name": tag_name,
                "type": sec_type,
                "lines": [],
            }
            sections.append(current_section)
        else:
            if current_section is None:
                current_section = {
                    "name": "Verse 1",
                    "type": "Verse",
                    "lines": [],
                }
                sections.append(current_section)
                
            # Count syllables and extract words
            words = [w for w in re.split(r"\s+", line) if w]
            syllables = []
            for w in words:
                word_syllables = []
                for c in w:
                    if is_korean_char(c) or c.isalnum():
                        word_syllables.append(c)
                if word_syllables:
                    syllables.extend(word_syllables)
            
            current_section["lines"].append({
                "text": line,
                "syllables": syllables if syllables else list(line.replace(" ", "")),
                "syllable_count": len(syllables) if syllables else max(1, len(line.replace(" ", ""))),
            })
            
    # If no sections were parsed (e.g. empty or plain lines without sections)
    if not sections:
        sections = [
            {"name": "Verse 1", "type": "Verse", "lines": [{"text": "라라라 라라라", "syllables": ["라","라","라","라","라","라"], "syllable_count": 6}]},
            {"name": "Chorus", "type": "Chorus", "lines": [{"text": "너를 기억하는 밤", "syllables": ["너","를","기","억","하","는","밤"], "syllable_count": 7}]}
        ]
        
    # Ensure minimum standard structure if only 1 section exists
    if len(sections) == 1 and sections[0]["type"] == "Verse":
        lines_count = len(sections[0]["lines"])
        if lines_count >= 4:
            v_lines = sections[0]["lines"][:lines_count // 2]
            c_lines = sections[0]["lines"][lines_count // 2:]
            sections = [
                {"name": "Verse 1", "type": "Verse", "lines": v_lines},
                {"name": "Chorus", "type": "Chorus", "lines": c_lines},
            ]
            
    total_measures = 0
    for sec in sections:
        line_cnt = len(sec["lines"])
        if sec["type"] in ("Intro", "Outro", "Interlude", "PreChorus", "Bridge", "SpokenOutro"):
            measures = 4
        elif sec["type"] in ("SpokenIntro",):
            measures = 8
        elif line_cnt <= 2:
            measures = 4
        elif line_cnt <= 4:
            measures = 8
        else:
            measures = ((line_cnt + 1) // 2) * 2
            measures = max(4, min(16, measures))
        sec["measures"] = measures
        sec["start_measure"] = total_measures
        total_measures += measures
        
    return {
        "sections": sections,
        "total_measures": total_measures,
        "total_lines": sum(len(s["lines"]) for s in sections),
    }
