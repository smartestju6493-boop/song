"""
Unit tests for SongCanvas AI core engine
"""

import unittest
from music_theory import analyze_lyrics_structure, resolve_chord_notes
from composer import SongComposer
from midi_export import MidiFileBuilder

class TestSongCanvasCore(unittest.TestCase):
    def setUp(self):
        self.sample_lyrics = """[Verse 1]
새벽 세 시 잠들지 못한 밤
작은 창가에 비친 달빛

[Chorus]
우리의 노래가 여기에 머물고
잊혀지지 않는 멜로디가 되어"""

    def test_lyrics_analyzer(self):
        result = analyze_lyrics_structure(self.sample_lyrics)
        self.assertEqual(len(result["sections"]), 2)
        self.assertEqual(result["sections"][0]["name"], "Verse 1")
        self.assertEqual(result["sections"][1]["name"], "Chorus")
        self.assertGreater(result["total_measures"], 0)
        # Check syllables
        first_line_syl = result["sections"][0]["lines"][0]["syllables"]
        self.assertTrue(len(first_line_syl) > 5)

    def test_composer_pipeline(self):
        composer = SongComposer()
        song = composer.compose_song(
            lyrics=self.sample_lyrics,
            genre="acoustic_pop",
            mood="emotional",
            key="C",
            bpm=90,
            vocal_range="female"
        )
        self.assertIn("versions", song)
        self.assertIn("A", song["versions"])
        self.assertIn("B", song["versions"])
        self.assertIn("C", song["versions"])
        
        ver_a = song["versions"]["A"]
        self.assertIn("lead", ver_a["tracks"])
        self.assertIn("chords", ver_a["tracks"])
        self.assertIn("bass", ver_a["tracks"])
        self.assertIn("drums", ver_a["tracks"])
        
        self.assertGreater(len(ver_a["tracks"]["lead"]["notes"]), 0)
        self.assertGreater(len(ver_a["tracks"]["chords"]["notes"]), 0)
        self.assertGreater(len(ver_a["tracks"]["bass"]["notes"]), 0)
        self.assertGreater(len(ver_a["tracks"]["drums"]["notes"]), 0)

    def test_regenerate_section(self):
        composer = SongComposer()
        song = composer.compose_song(
            lyrics=self.sample_lyrics,
            genre="acoustic_pop",
            bpm=90,
        )
        orig_notes_count = len(song["versions"]["A"]["tracks"]["lead"]["notes"])
        
        # Regenerate Chorus with energetic modifier
        updated = composer.regenerate_section(
            song,
            section_name="Chorus",
            track_target="lead",
            modifier="더 고조되게 에너지 넘치게"
        )
        self.assertIn("versions", updated)
        # Check notes still exist
        new_count = len(updated["versions"]["A"]["tracks"]["lead"]["notes"])
        self.assertGreater(new_count, 0)

    def test_midi_export(self):
        composer = SongComposer()
        song = composer.compose_song(
            lyrics=self.sample_lyrics,
            genre="city_pop",
            bpm=115,
        )
        builder = MidiFileBuilder()
        midi_bytes = builder.build_midi_file(song, version_key="A")
        self.assertTrue(midi_bytes.startswith(b'MThd'))
        self.assertIn(b'MTrk', midi_bytes)
        self.assertGreater(len(midi_bytes), 100)

if __name__ == "__main__":
    unittest.main()
