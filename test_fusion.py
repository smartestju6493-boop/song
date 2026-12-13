"""
Tests for the modern rebirth (요즘 음악 재탄생) mode:
lyrics arrangement, mood → genre ranking, fusion composition, variations,
editing, API and MIDI.
"""

import io
import struct
import unittest

from fastapi.testclient import TestClient

from classical_poems import get_preset, preset_summaries
from fusion_composer import FusionComposer, apply_layout, parse_song_lyrics, section_type_of
from fusion_genres import GENRES, PENTATONIC
from fusion_lyrics import arrange_song
from main import app
from midi_export import MidiFileBuilder
from music_theory import NOTE_TO_SEMITONE
from poem_mood import analyze_mood


def lead_notes_in(ver, start, end):
    return [n for n in ver["tracks"]["lead"]["notes"] if start <= n["time"] < end]


class TestArrangement(unittest.TestCase):
    def test_preset_arrangement_mixes_original_modern_and_hook(self):
        p = get_preset("sijo_cheongsanri")
        a = arrange_song(p["lyrics"], p["rebirth"])
        names = [s["name"] for s in a["sections"]]
        self.assertEqual(names[0], "Intro")
        self.assertIn("Verse 1 · 원문", names)
        self.assertIn("Verse 2 · 현대어", names)
        self.assertIn("Chorus · 훅", names)
        self.assertIn("Final Chorus · 훅", names)
        self.assertEqual(names[-1], "Outro")
        verse1 = next(s for s in a["sections"] if s["name"] == "Verse 1 · 원문")
        self.assertEqual(verse1["lines"], ["청산리 벽계수야 수이 감을 자랑 마라", "일도창해하면 다시 오기 어려우니"])
        pre = next(s for s in a["sections"] if s["name"] == "Pre-Chorus · 원문")
        self.assertEqual(pre["lines"], ["명월이 만공산하니 쉬어 간들 어떠리"])  # 시조 종장
        chorus = next(s for s in a["sections"] if s["name"] == "Chorus · 훅")
        self.assertEqual(chorus["lines"], p["rebirth"]["hook"])
        self.assertTrue(a["has_preset_rewrite"])

    def test_every_preset_has_a_rewrite(self):
        for p in preset_summaries():
            with self.subTest(preset=p["id"]):
                self.assertIn("rebirth", p)
                a = arrange_song(p["lyrics"], p["rebirth"])
                self.assertIn("[Chorus · 훅]", a["song_lyrics"])

    def test_auto_hook_from_key_line_without_preset(self):
        a = arrange_song(get_preset("sijo_dongjitdal")["lyrics"])
        chorus = next(s for s in a["sections"] if s["name"] == "Chorus · 훅")
        self.assertEqual(chorus["lines"][0], "굽이굽이 펴리라")
        self.assertIn("어론 님 오신 날 밤이거든", chorus["lines"])
        self.assertFalse(a["has_preset_rewrite"])

    def test_stage_directions_are_not_sung(self):
        a = arrange_song("[Intro]\n(피아노 솔로)\n\n[Verse]\n바람이 불어오는 곳\n그곳으로 가네")
        all_lines = [l for s in a["sections"] for l in s["lines"]]
        self.assertNotIn("(피아노 솔로)", all_lines)


class TestMood(unittest.TestCase):
    def test_genre_ranking_follows_the_poem(self):
        def top(pid):
            p = get_preset(pid)
            return arrange_song(p["lyrics"], p["rebirth"])["mood"]["genres"][0]["genre"]

        self.assertEqual(top("goryeo_gasiri"), "ballad_ost")      # 이별
        self.assertEqual(top("sijo_dansimga"), "kpop_fusion")     # 절개·의지
        self.assertEqual(top("minyo_arirang"), "kpop_fusion")     # 흥
        self.assertEqual(top("sijo_cheongsanri"), "indie_acoustic")  # 자연·풍류

    def test_mode_from_themes(self):
        self.assertEqual(analyze_mood("눈물 이별 님 보내 서러운")["mode"], "minor")
        self.assertEqual(analyze_mood("청산 명월 바람 꽃 춤 흥")["mode"], "major")


class TestFusionComposer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fc = FusionComposer()
        cls.projects = {p["id"]: cls.fc.compose(p["lyrics"], rebirth=p["rebirth"], seed=99) for p in preset_summaries()}

    def test_four_genre_versions_best_fit_first(self):
        for pid, proj in self.projects.items():
            with self.subTest(preset=pid):
                genres = [proj["versions"][v]["genre"] for v in "ABCD"]
                self.assertEqual(sorted(genres), sorted(GENRES))
                self.assertEqual(genres[0], proj["mood_analysis"]["genres"][0]["genre"])
                fits = [proj["versions"][v]["fit"] for v in "ABCD"]
                self.assertEqual(fits, sorted(fits, reverse=True))

    def test_every_syllable_sung_once_without_overlap(self):
        for pid, proj in self.projects.items():
            expected = "".join("".join(l["syllables"]) for s in proj["sections"] for l in s["lines"])
            for v, ver in proj["versions"].items():
                with self.subTest(preset=pid, version=v):
                    lead = ver["tracks"]["lead"]["notes"]
                    self.assertEqual("".join(n["lyric"] for n in lead), expected)
                    for a, b in zip(lead, lead[1:]):
                        self.assertLessEqual(a["time"] + a["duration"], b["time"] + 1e-3)

    def test_melody_is_pentatonic(self):
        for pid, proj in self.projects.items():
            for v, ver in proj["versions"].items():
                tonic_pc = NOTE_TO_SEMITONE[ver["key_name"].rstrip("m")]
                do_pc = (tonic_pc - (0 if ver["mode"] == "major" else 9)) % 12
                mod = ver["final_chorus_modulation"]
                with self.subTest(preset=pid, version=v):
                    for n in ver["tracks"]["lead"]["notes"]:
                        self.assertTrue((n["pitch"] - do_pc) % 12 in PENTATONIC or
                                        (mod and (n["pitch"] - do_pc - mod) % 12 in PENTATONIC))

    def test_hook_repeats_identically(self):
        for pid, proj in self.projects.items():
            for v, ver in proj["versions"].items():
                if ver["final_chorus_modulation"]:
                    continue
                seen = {}
                for sec, lay in zip(proj["sections"], ver["layout"]):
                    if section_type_of(sec["name"]) != "chorus":
                        continue
                    for line, ll in zip(sec["lines"], lay["lines"]):
                        tune = [(round(n["time"] - ll["start_beat"], 3), n["pitch"])
                                for n in lead_notes_in(ver, ll["start_beat"], ll["end_beat"])]
                        with self.subTest(preset=pid, version=v, line=line["sung_text"]):
                            if line["sung_text"] in seen:
                                self.assertEqual(seen[line["sung_text"]], tune)
                            seen.setdefault(line["sung_text"], tune)

    def test_gugak_instrument_states_the_theme_in_the_intro(self):
        proj = self.projects["goryeo_gasiri"]
        for v, ver in proj["versions"].items():
            lay = {l["name"]: l for l in ver["layout"]}
            intro = lay["Intro"]
            chorus = lay["Chorus · 훅"]
            intro_notes = sorted((round(n["time"] - intro["start_measure"] * 4, 3), n["pitch"] % 12)
                                 for n in ver["tracks"]["gugak"]["notes"]
                                 if intro["start_measure"] * 4 <= n["time"] < (intro["start_measure"] + intro["measures"]) * 4)
            first_two = chorus["lines"][:2]
            hook = sorted((round(n["time"] - first_two[0]["start_beat"], 3), n["pitch"] % 12)
                          for n in lead_notes_in(ver, first_two[0]["start_beat"], first_two[-1]["end_beat"]))
            with self.subTest(version=v, genre=ver["genre"]):
                self.assertTrue(intro_notes)
                self.assertEqual(intro_notes[:len(hook)][:6], hook[:6])

    def test_genre_signatures(self):
        proj = self.projects["sijo_dansimga"]
        by_genre = {ver["genre"]: ver for ver in proj["versions"].values()}
        self.assertEqual(by_genre["ballad_ost"]["tracks"]["gugak"]["instrument"], "daegeum")
        self.assertEqual(by_genre["kpop_fusion"]["tracks"]["gugak"]["instrument"], "haegeum")
        # 장구 strokes (41/37) layered in the K-pop beat
        drums = {n["pitch"] for n in by_genre["kpop_fusion"]["tracks"]["drums"]["notes"]}
        self.assertTrue({41, 37, 36, 39} <= drums)
        # lo-fi: rap verse (dense 16ths) + swing
        self.assertTrue(any(n.get("rap") for n in by_genre["hiphop_lofi"]["tracks"]["lead"]["notes"]))
        offbeats = [n["time"] % 1 for n in by_genre["hiphop_lofi"]["tracks"]["drums"]["notes"]]
        self.assertTrue(any(abs(x - 0.58) < 1e-6 for x in offbeats))
        # ballad: final chorus key change
        self.assertGreater(by_genre["ballad_ost"]["final_chorus_modulation"], 0)

    def test_kkeokgi_and_yoseong_present(self):
        proj = self.projects["goryeo_gasiri"]  # minor mood
        kinds = {(n.get("ornament") or {}).get("type") for ver in proj["versions"].values()
                 for n in ver["tracks"]["lead"]["notes"]}
        self.assertIn("yoseong", kinds)
        self.assertIn("toeseong", kinds)

    def test_deterministic(self):
        p = get_preset("sijo_hoegoga")
        a = self.fc.compose(p["lyrics"], rebirth=p["rebirth"], seed=5)
        b = self.fc.compose(p["lyrics"], rebirth=p["rebirth"], seed=5)
        self.assertEqual(a["versions"], b["versions"])

    def test_variations_keep_choice_and_vary(self):
        p = get_preset("goryeo_gasiri")
        proj = self.fc.compose(p["lyrics"], rebirth=p["rebirth"], seed=8)
        chosen = proj["versions"]["C"]
        chosen_lead = [(n["time"], n["pitch"]) for n in chosen["tracks"]["lead"]["notes"]]
        var = self.fc.make_variations(proj, "C")
        self.assertEqual(set(var["versions"]), {"A", "B", "C", "D"})
        self.assertTrue(all(v["genre"] == chosen["genre"] for v in var["versions"].values()))
        self.assertEqual([(n["time"], n["pitch"]) for n in var["versions"]["A"]["tracks"]["lead"]["notes"]], chosen_lead)
        self.assertNotEqual([n["pitch"] for n in var["versions"]["B"]["tracks"]["lead"]["notes"]],
                            [p for _, p in chosen_lead])
        self.assertGreater(var["versions"]["C"]["bpm"], chosen["bpm"])
        self.assertNotEqual(var["versions"]["D"]["key_name"], chosen["key_name"])
        self.assertEqual(var["fusion_settings"]["variation_round"], 1)

    def test_regenerate_chorus_changes_all_choruses_only(self):
        p = get_preset("sijo_cheongsanri")
        proj = self.fc.compose(p["lyrics"], rebirth=p["rebirth"], seed=12)
        ver = proj["versions"]["A"]
        lay = {l["name"]: l for l in ver["layout"]}

        def tune(prj, name):
            l = {x["name"]: x for x in prj["versions"]["A"]["layout"]}[name]
            return [n["pitch"] for n in lead_notes_in(prj["versions"]["A"], l["start_measure"] * 4,
                                                      (l["start_measure"] + l["measures"]) * 4)]

        verse_before, chorus_before = tune(proj, "Verse 1 · 원문"), tune(proj, "Chorus · 훅")
        proj = self.fc.regenerate_section(proj, "Chorus 2 · 훅", "lead", "")
        self.assertEqual(tune(proj, "Verse 1 · 원문"), verse_before)
        self.assertNotEqual(tune(proj, "Chorus · 훅"), chorus_before)
        self.assertEqual(tune(proj, "Chorus · 훅"), tune(proj, "Chorus 2 · 훅"))

    def test_update_line(self):
        p = get_preset("sijo_cheongsanri")
        proj = self.fc.compose(p["lyrics"], rebirth=p["rebirth"], seed=3)
        proj = self.fc.update_line(proj, "Verse 2 · 현대어", 0, "푸른 산 맑은 물아 그렇게 서두르지 마")
        sec = next(s for s in proj["sections"] if s["name"] == "Verse 2 · 현대어")
        self.assertEqual(sec["lines"][0]["text"], "푸른 산 맑은 물아 그렇게 서두르지 마")
        self.assertIn("그렇게 서두르지 마", proj["lyrics"])
        sung = "".join(n["lyric"] for n in proj["versions"]["A"]["tracks"]["lead"]["notes"])
        self.assertIn("그렇게서두르지마", sung)

    def test_user_edited_song_lyrics_are_used(self):
        song = "[Verse 1 · 원문]\n청산리 벽계수야\n\n[Chorus · 훅]\n쉬어 가요 쉬어 가요\n쉬어 가요 쉬어 가요"
        proj = self.fc.compose(get_preset("sijo_cheongsanri")["lyrics"], song_lyrics=song, seed=1)
        self.assertEqual([s["name"] for s in proj["sections"]], ["Verse 1 · 원문", "Chorus · 훅"])
        self.assertEqual(parse_song_lyrics(song)[1]["lines"][0]["origin"], "hook")


class TestFusionApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_genres_and_arrange(self):
        g = self.client.get("/api/fusion/genres").json()
        self.assertEqual(len(g["genres"]), 4)
        p = get_preset("minyo_arirang")
        a = self.client.post("/api/fusion/arrange", json={"poem": p["lyrics"], "preset_id": p["id"]}).json()
        self.assertTrue(a["has_preset_rewrite"])
        edited = self.client.post("/api/fusion/arrange", json={"poem": p["lyrics"] + "\n새 줄", "preset_id": p["id"]}).json()
        self.assertFalse(edited["has_preset_rewrite"])  # poem changed → no stale preset hook
        self.assertEqual(self.client.post("/api/fusion/arrange", json={"poem": " "}).status_code, 400)

    def test_compose_variation_edit_export_flow(self):
        p = get_preset("sijo_dansimga")
        res = self.client.post("/api/compose", json={"genre": "fusion", "poem": p["lyrics"], "preset_id": p["id"],
                                                     "genres": ["ballad_ost", "kpop_fusion"], "seed": 2})
        self.assertEqual(res.status_code, 200)
        proj = res.json()
        self.assertEqual(proj["style"], "fusion")
        self.assertEqual([proj["versions"][v]["genre"] for v in proj["versions"]], ["kpop_fusion", "ballad_ost"])

        proj = self.client.post("/api/apply-version", json={"project": proj, "version": "B"}).json()
        self.assertEqual(proj["bpm"], GENRES["ballad_ost"]["bpm"])

        var = self.client.post("/api/fusion/variations", json={"project": proj, "version": "B"})
        self.assertEqual(var.status_code, 200)
        proj = var.json()
        self.assertEqual(len(proj["versions"]), 4)

        regen = self.client.post("/api/regenerate", json={"project": proj, "section_name": "Bridge · 원문",
                                                          "track_target": "gugak", "modifier": "차분하게"})
        self.assertEqual(regen.status_code, 200)
        upd = self.client.post("/api/update-line", json={"project": regen.json(), "section_name": "Chorus · 훅",
                                                         "line_index": 3, "new_text": "끝까지 지켜 낼 이 마음"})
        self.assertEqual(upd.status_code, 200)

        midi = self.client.post("/api/export-midi", json={"project": upd.json(), "version": "A"})
        self.assertEqual(midi.status_code, 200)
        self.assertEqual(midi.content[:4], b"MThd")
        self.assertEqual(struct.unpack(">H", midi.content[10:12])[0], 6)  # tempo track + 5 instrument tracks

        bad = self.client.post("/api/fusion/variations", json={"project": upd.json(), "version": "Z"})
        self.assertEqual(bad.status_code, 400)

    def test_plain_lyrics_are_arranged_automatically(self):
        res = self.client.post("/api/compose", json={"genre": "fusion", "lyrics": "바람이 불어오는 곳\n그곳으로 가네"})
        self.assertEqual(res.status_code, 200)
        names = [s["name"] for s in res.json()["sections"]]
        self.assertIn("Chorus · 훅", names)


if __name__ == "__main__":
    unittest.main()
