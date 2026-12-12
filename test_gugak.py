"""
Tests for the 국악 (traditional Korean) mode:
poetic form analysis, 장단/토리 composition, 시김새, editing, API and MIDI.
"""

import struct
import unittest

from fastapi.testclient import TestClient

from classical_poems import CLASSICAL_POEMS, get_preset
from main import app
from midi_export import MidiFileBuilder
from poetry_form import analyze_poem, split_eumbo
from traditional_composer import TraditionalComposer, apply_version_layout
from traditional_theory import JANGDAN, SOLFEGE_PC, STROKE_PITCH, TORI, ORNAMENT_ONLY_TONES, jangdan_unit_beats, jangdan_bak_starts


def feet_text(text, **kw):
    return ["".join(f) for f in split_eumbo(text, **kw)]


class TestPoetryForm(unittest.TestCase):
    def test_every_preset_form_is_detected(self):
        for p in CLASSICAL_POEMS:
            with self.subTest(preset=p["id"]):
                self.assertEqual(analyze_poem(p["lyrics"])["form"], p["form"])

    def test_sijo_meter_checks_pass_for_all_sijo_presets(self):
        for p in CLASSICAL_POEMS:
            if p["form"] != "sijo":
                continue
            with self.subTest(preset=p["id"]):
                a = analyze_poem(p["lyrics"])
                self.assertTrue(all(c["ok"] for c in a["checks"]), a["checks"])
                labels = [l["label"] for l in a["sections"][0]["lines"]]
                self.assertEqual(labels, ["초장", "중장", "종장"])

    def test_eumbo_split_bound_nouns_and_determiners(self):
        self.assertEqual(feet_text("이 몸이 죽고 죽어 일백 번 고쳐 죽어", target=4),
                         ["이몸이", "죽고죽어", "일백번", "고쳐죽어"])
        self.assertEqual(feet_text("산천은 의구하되 인걸은 간 데 없다", target=4),
                         ["산천은", "의구하되", "인걸은", "간데없다"])

    def test_jongjang_keeps_three_syllable_first_foot(self):
        self.assertEqual(feet_text("어론 님 오신 날 밤이거든 굽이굽이 펴리라", target=4, keep_first=True),
                         ["어론님", "오신날밤이거든", "굽이굽이", "펴리라"])

    def test_refrains_detected(self):
        a = analyze_poem(get_preset("goryeo_cheongsan")["lyrics"])
        refrain_lines = [l["sung_text"] for s in a["sections"] for l in s["lines"] if l["refrain"]]
        self.assertEqual(len(refrain_lines), 2)
        self.assertTrue(all(t.startswith("얄리얄리") for t in refrain_lines))

    def test_hanja_gloss_is_not_sung(self):
        a = analyze_poem("위 증즐가 대평성대(大平盛代)\n가시리 가시리잇고 나는")
        self.assertEqual("".join(a["sections"][0]["lines"][0]["syllables"]), "위증즐가대평성대")

    def test_strophic_stanzas_share_foot_count(self):
        a = analyze_poem(get_preset("minyo_arirang")["lyrics"])
        counts = {tuple(len(l["eumbo"]) for l in s["lines"]) for s in a["sections"]}
        self.assertEqual(counts, {(3, 3)})


class TestTraditionalComposer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tc = TraditionalComposer()
        cls.projects = {
            p["id"]: cls.tc.compose(p["lyrics"], mood=p["recommended_mood"], jangdan=p.get("jangdan"),
                                    tori=p.get("tori"), seed=1234)
            for p in CLASSICAL_POEMS
        }

    def test_every_syllable_is_sung_once_in_order(self):
        for pid, proj in self.projects.items():
            expected = "".join("".join(l["syllables"]) for s in proj["sections"] for l in s["lines"])
            for v in "ABC":
                with self.subTest(preset=pid, version=v):
                    lead = proj["versions"][v]["tracks"]["lead"]["notes"]
                    self.assertEqual("".join(n["lyric"] for n in lead if n.get("lyric")), expected)

    def test_notes_do_not_overlap_or_run_past_the_end(self):
        for pid, proj in self.projects.items():
            for v in "ABC":
                ver = proj["versions"][v]
                end = ver["total_measures"] * 4
                lead = ver["tracks"]["lead"]["notes"]
                with self.subTest(preset=pid, version=v):
                    for a, b in zip(lead, lead[1:]):
                        self.assertLessEqual(a["time"] + a["duration"], b["time"] + 1e-3)
                    for t in ver["tracks"].values():
                        for n in t["notes"]:
                            self.assertLessEqual(n["time"] + n["duration"], end + 1e-3)

    def test_melody_stays_in_the_tori(self):
        for pid, proj in self.projects.items():
            for v in "ABC":
                ver = proj["versions"][v]
                tori = TORI[ver["tori"]]
                final_pc = [n for n in ver["tracks"]["lead"]["notes"]][-1]["pitch"] % 12
                do_pc = (final_pc - SOLFEGE_PC[tori["final"]]) % 12
                skip = ORNAMENT_ONLY_TONES.get(ver["tori"], set())
                allowed = {(do_pc + SOLFEGE_PC[t]) % 12 for t in tori["up"] + tori["down"] if t not in skip}
                with self.subTest(preset=pid, version=v, tori=ver["tori"]):
                    used = {n["pitch"] % 12 for n in ver["tracks"]["lead"]["notes"]}
                    self.assertTrue(used <= allowed, f"{used - allowed} outside {tori['name']}")

    def test_song_ends_on_the_final_tone(self):
        for pid, proj in self.projects.items():
            for v in "ABC":
                ver = proj["versions"][v]
                tori = TORI[ver["tori"]]
                last = [n for n in ver["tracks"]["lead"]["notes"] if not n.get("melisma")][-1]
                with self.subTest(preset=pid, version=v):
                    # the last note's pitch class is the 종지음 (by construction final_note names it)
                    self.assertEqual(ver["final_note"], ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"][last["pitch"] % 12])

    def test_three_versions_use_distinct_styles(self):
        proj = self.projects["sijo_dansimga"]
        self.assertEqual(proj["versions"]["A"]["jangdan"], "gagok16")
        self.assertEqual(proj["versions"]["B"]["jangdan"], "jungmori")
        self.assertEqual(proj["versions"]["C"]["jangdan"], "gutgeori")
        self.assertEqual(proj["versions"]["A"]["tracks"]["bass"]["instrument"], "daegeum")
        self.assertEqual(proj["versions"]["B"]["tracks"]["bass"]["instrument"], "haegeum")
        self.assertEqual(proj["versions"]["C"]["tracks"]["bass"]["instrument"], "drone_pad")
        self.assertTrue(any(n.get("melisma") for n in proj["versions"]["A"]["tracks"]["lead"]["notes"]))

    def test_preset_overrides_apply(self):
        proj = self.projects["minyo_jindo"]
        self.assertEqual(proj["versions"]["B"]["jangdan"], "semachi")
        self.assertEqual(proj["versions"]["B"]["tori"], "yukjabaegi")

    def test_yukjabaegi_sigimsae(self):
        lead = self.projects["minyo_jindo"]["versions"]["B"]["tracks"]["lead"]["notes"]
        kinds = {(n.get("ornament") or {}).get("type") for n in lead}
        self.assertIn("yoseong", kinds)      # 미를 떠는 소리
        self.assertIn("toeseong", kinds)     # 도→시 꺾는 소리
        for n in lead:
            o = n.get("ornament") or {}
            if o.get("type") == "toeseong":
                self.assertEqual(o["depth"], 1)  # 도에서 시로 반음 꺾음

    def test_janggu_follows_semachi_pattern(self):
        proj = apply_version_layout(self.projects["minyo_arirang"], "B")
        ver = proj["versions"]["B"]
        jd = JANGDAN["semachi"]
        unit = jangdan_unit_beats(jd)
        starts = jangdan_bak_starts(jd)
        sec = next(s for s in ver["layout"] if s["name"] == "받는소리")
        t0 = sec["start_measure"] * 4.0
        first_cycle = sorted((round(n["time"] - t0, 3), n["pitch"]) for n in ver["tracks"]["drums"]["notes"]
                             if t0 - 1e-6 <= n["time"] < t0 + 4.0 - 1e-6)
        # 덩 ○ ○ | 덩 ○ 덕 | 쿵 덕 ○
        expected = []
        for bak, sub, stroke, _ in jd["strokes"]:
            t = round((starts[bak - 1] + sub) * unit, 3)
            if stroke == "덩":
                expected += [(t, STROKE_PITCH["덕"]), (t, STROKE_PITCH["쿵"])]
            else:
                expected.append((t, STROKE_PITCH[stroke]))
        self.assertEqual(first_cycle, sorted(expected))

    def test_strophic_refrains_share_melody(self):
        ver = self.projects["minyo_arirang"]["versions"]["B"]
        notes = ver["tracks"]["lead"]["notes"]
        layout = {s["name"]: s for s in ver["layout"]}

        def pitches(name):
            s = layout[name]
            a, b = s["start_measure"] * 4, (s["start_measure"] + s["measures"]) * 4
            return [n["pitch"] for n in notes if a <= n["time"] < b]

        self.assertEqual(pitches("받는소리"), pitches("받는소리 (2)"))
        self.assertEqual(pitches("받는소리"), pitches("받는소리 (3)"))

    def test_deterministic_for_same_seed(self):
        lyr = get_preset("sijo_hoegoga")["lyrics"]
        a = self.tc.compose(lyr, seed=77)
        b = self.tc.compose(lyr, seed=77)
        self.assertEqual(a["versions"], b["versions"])

    def test_locked_line_survives_regeneration(self):
        lyr = "[LOCK] 청산리 벽계수야 수이 감을 자랑 마라\n일도창해하면 다시 오기 어려우니\n명월이 만공산하니 쉬어 간들 어떠리"
        proj = self.tc.compose(lyr, mood="dreamy", seed=9)
        for v in "ABC":
            proj["active_version"] = v
            line = proj["versions"][v]["layout"][1]["lines"][0]

            def locked(p):
                return [(n["time"], n["pitch"]) for n in p["versions"][v]["tracks"]["lead"]["notes"]
                        if line["start_beat"] <= n["time"] < line["end_beat"]]

            before = locked(proj)
            proj = self.tc.regenerate_section(proj, "시조", "lead", "")
            self.assertEqual(before, locked(proj))

    def test_update_line_keeps_other_lines(self):
        proj = self.tc.compose(get_preset("sijo_dansimga")["lyrics"], seed=5)
        first_line_before = [n["pitch"] for n in proj["versions"]["B"]["tracks"]["lead"]["notes"]][:12]
        proj = self.tc.update_line(proj, "시조", 2, "임 향한 일편단심이야 변할 줄이 있으랴")
        self.assertEqual(proj["sections"][1]["lines"][2]["text"], "임 향한 일편단심이야 변할 줄이 있으랴")
        self.assertIn("변할 줄이", proj["lyrics"])
        self.assertEqual([n["pitch"] for n in proj["versions"]["B"]["tracks"]["lead"]["notes"]][:12], first_line_before)

    def test_apply_version_layout_changes_tempo_and_lengths(self):
        proj = self.tc.compose(get_preset("sijo_cheongsanri")["lyrics"], seed=3)
        a = apply_version_layout(proj, "A")
        bpm_a, measures_a = a["bpm"], a["sections"][1]["measures"]
        b = apply_version_layout(proj, "B")
        self.assertNotEqual(bpm_a, b["bpm"])
        self.assertNotEqual(measures_a, b["sections"][1]["measures"])
        self.assertEqual(b["active_version"], "B")


class TestGugakApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_options_and_presets(self):
        opts = self.client.get("/api/gugak/options").json()
        self.assertEqual(len(opts["jangdan"]), len(JANGDAN))
        self.assertEqual(len(opts["tori"]), len(TORI))
        presets = self.client.get("/api/classical-poems").json()
        self.assertEqual(len(presets), len(CLASSICAL_POEMS))
        self.assertTrue(all(p["permission_status"] == "verified_pd" for p in presets))
        self.assertEqual(self.client.get("/api/classical-poems/nope").status_code, 404)

    def test_analyze_poem(self):
        res = self.client.post("/api/analyze-poem", json={"lyrics": get_preset("gasa_gwandong")["lyrics"]})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["form"], "gasa")
        self.assertEqual(self.client.post("/api/analyze-poem", json={"lyrics": " "}).status_code, 400)

    def test_compose_edit_and_export_flow(self):
        lyr = get_preset("goryeo_gasiri")["lyrics"]
        res = self.client.post("/api/compose", json={"lyrics": lyr, "genre": "gugak", "mood": "emotional",
                                                     "jangdan": {"B": "gutgeori"}, "tempo": {"B": 60}, "seed": 3})
        self.assertEqual(res.status_code, 200)
        proj = res.json()
        self.assertEqual(proj["style"], "gugak")
        self.assertEqual(proj["versions"]["B"]["jangdan"], "gutgeori")
        self.assertEqual(proj["versions"]["B"]["bak_bpm"], 60)

        proj = self.client.post("/api/apply-version", json={"project": proj, "version": "B"}).json()
        self.assertEqual(proj["active_version"], "B")

        regen = self.client.post("/api/regenerate", json={"project": proj, "section_name": "2연",
                                                          "track_target": "drums", "modifier": ""})
        self.assertEqual(regen.status_code, 200)

        upd = self.client.post("/api/update-line", json={"project": regen.json(), "section_name": "1연",
                                                         "line_index": 0, "new_text": "가시리 가시리잇고 님아"})
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["sections"][1]["lines"][0]["text"], "가시리 가시리잇고 님아")

        rs = self.client.post("/api/resync-melody", json={"project": upd.json(), "new_lyrics": get_preset("sijo_dansimga")["lyrics"],
                                                          "active_version": "B"})
        self.assertEqual(rs.status_code, 200)
        self.assertEqual(rs.json()["poem"]["form"], "sijo")

        midi = self.client.post("/api/export-midi", json={"project": rs.json(), "version": "B"})
        self.assertEqual(midi.status_code, 200)
        self.assertEqual(midi.content[:4], b"MThd")


class TestMidiKoreanTitle(unittest.TestCase):
    def test_title_meta_length_counts_utf8_bytes(self):
        proj = TraditionalComposer().compose(get_preset("sijo_cheongsanri")["lyrics"], seed=1, title="청산리 벽계수야")
        data = MidiFileBuilder().build_midi_file(proj, "A")
        # first track chunk after the 14-byte header: MTrk + length, then delta 0, FF 03 len text
        self.assertEqual(data[14:18], b"MTrk")
        body = data[22:]
        self.assertEqual(body[0:3], b"\x00\xff\x03")
        length = body[3]
        self.assertEqual(body[4:4 + length].decode("utf-8"), "청산리 벽계수야")
        # tempo meta follows immediately (proves the length field was right)
        self.assertEqual(body[4 + length:4 + length + 3], b"\x00\xff\x51")
        self.assertEqual(struct.unpack(">I", b"\x00" + body[4 + length + 4:4 + length + 7])[0], int(60_000_000 / 36))


if __name__ == "__main__":
    unittest.main()
