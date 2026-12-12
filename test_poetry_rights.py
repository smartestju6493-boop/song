import unittest
from fastapi.testclient import TestClient
from main import app, evaluate_rights_risk
from composer import compose_song

class TestRightsRiskEvaluation(unittest.TestCase):
    def test_permission_held(self):
        result = evaluate_rights_risk(
            poet_death_year=1996,
            permission_status='permission_held',
            usage_scope='full',
            is_published_edition=True,
            youtube_visibility='public'
        )
        self.assertEqual(result['status'], 'verified')
        self.assertEqual(result['badge_color'], 'green')
        self.assertTrue(result['can_include_full_poem'])

    def test_public_domain_by_year(self):
        result = evaluate_rights_risk(
            poet_death_year=1945,
            permission_status='verified_pd',
            usage_scope='full',
            is_published_edition=False,
            youtube_visibility='public'
        )
        self.assertEqual(result['status'], 'verified')
        self.assertEqual(result['badge_color'], 'green')
        self.assertTrue(result['can_include_full_poem'])

    def test_public_domain_with_published_edition(self):
        result = evaluate_rights_risk(
            poet_death_year=1945,
            permission_status='verified_pd',
            usage_scope='full',
            is_published_edition=True,
            youtube_visibility='public'
        )
        self.assertEqual(result['status'], 'needs_check')
        self.assertEqual(result['badge_color'], 'yellow')
        self.assertTrue(result['can_include_full_poem'])

    def test_protected_author_public_full_is_high_risk(self):
        result = evaluate_rights_risk(
            poet_death_year=1996,
            permission_status='unverified',
            usage_scope='full',
            is_published_edition=True,
            youtube_visibility='public'
        )
        self.assertEqual(result['status'], 'high_risk')
        self.assertEqual(result['badge_color'], 'red')
        self.assertFalse(result['can_include_full_poem'])

    def test_protected_author_private_draft_needs_check(self):
        result = evaluate_rights_risk(
            poet_death_year=1996,
            permission_status='unverified',
            usage_scope='full',
            is_published_edition=False,
            youtube_visibility='private_draft'
        )
        self.assertEqual(result['status'], 'needs_check')
        self.assertEqual(result['badge_color'], 'yellow')
        self.assertFalse(result['can_include_full_poem'])


    # --- Protection-term boundaries and self-declaration override ---------

    def _eval(self, death_year, current_year, permission_status='unverified'):
        return evaluate_rights_risk(
            poet_death_year=death_year,
            permission_status=permission_status,
            usage_scope='full',
            is_published_edition=False,
            youtube_visibility='public',
            current_year=current_year,
        )

    def test_term_expires_on_jan_1_of_death_year_plus_71(self):
        # Died 1963: protected through 2033-12-31, public domain from 2034-01-01.
        self.assertEqual(self._eval(1963, 2033)['status'], 'high_risk')
        self.assertEqual(self._eval(1963, 2034)['status'], 'verified')

    def test_died_1962_or_earlier_stays_public_domain(self):
        # Already expired under the former 50-year term before the 2013 extension.
        self.assertEqual(self._eval(1962, 2012)['status'], 'verified')

    def test_verified_pd_claim_cannot_override_protected_death_year(self):
        result = self._eval(1996, 2026, permission_status='verified_pd')
        self.assertEqual(result['status'], 'high_risk')
        self.assertFalse(result['can_include_full_poem'])
        self.assertTrue(result['pd_claim_overridden'])
        self.assertIn('2067년 1월 1일', result['message'])

    def test_verified_pd_claim_trusted_when_death_year_unknown(self):
        result = self._eval(None, 2026, permission_status='verified_pd')
        self.assertEqual(result['status'], 'verified')

    def test_current_year_defaults_to_today(self):
        from datetime import datetime
        explicit = self._eval(1990, datetime.now().year)
        implicit = evaluate_rights_risk(
            poet_death_year=1990, permission_status='unverified', usage_scope='full',
            is_published_edition=False, youtube_visibility='public',
        )
        self.assertEqual(explicit['status'], implicit['status'])


class TestPoetryPilotsEndpoint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_get_5_poetry_pilots(self):
        res = self.client.get('/api/poetry-pilots')
        self.assertEqual(res.status_code, 200)
        pilots = res.json()
        self.assertEqual(len(pilots), 5)

        pilot_ids = [p['id'] for p in pilots]
        self.assertIn('pilot_seosi', pilot_ids)
        self.assertIn('pilot_azaleas', pilot_ids)
        self.assertIn('pilot_wilderness', pilot_ids)
        self.assertIn('pilot_homesickness', pilot_ids)
        self.assertIn('pilot_natasha', pilot_ids)

        for p in pilots:
            self.assertIn('poem_title', p)
            self.assertIn('poet', p)
            self.assertIn('poet_death_year', p)
            self.assertIn('lyrics', p)
            self.assertIn('prompt', p)
            self.assertIn('recommended_template', p)


class TestPoetryMetadataAndYoutubePackage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_verified_pd_package_includes_full_poem(self):
        payload = {
            'poem_title': '서시',
            'poet': '윤동주',
            'year': '1941',
            'poet_death_year': 1945,
            'anthology': '하늘과 바람과 별과 시',
            'background': '일제강점기 청년 윤동주의 순결한 성찰',
            'source_info': '국립중앙도서관 만료저작물',
            'usage_scope': 'full',
            'permission_status': 'verified_pd',
            'is_published_edition': False,
            'youtube_visibility': 'public',
            'include_full_poem': True,
            'full_poem_text': '죽는 날까지 하늘을 우러러\n한 점 부끄럼이 없기를',
            'music_info': {
                'bpm': 78,
                'genre': 'acoustic_pop',
                'key': 'G',
                'scale': 'major',
                'sections': [
                    {'name': 'Intro', 'measures': 4, 'lines': []},
                    {'name': 'Verse 1', 'measures': 8, 'lines': [{'text': '죽는 날까지 하늘을 우러러'}]}
                ]
            }
        }
        res = self.client.post('/api/poetry-metadata', json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        self.assertEqual(data['rights_status'], 'verified')
        self.assertEqual(data['rights_badge_color'], 'green')
        self.assertTrue(data['can_include_full_poem'])
        self.assertIn('[시 원문 전문]', data['youtube_description'])
        self.assertIn('죽는 날까지 하늘을 우러러', data['youtube_description'])
        self.assertIn('보컬: AI 가이드 보컬 활용', data['youtube_description'])
        self.assertIn('subtitles_timeline', data)
        self.assertIn('[Intro]', data['subtitles_timeline'])
        self.assertIn('shorts_clip', data)
        self.assertEqual(len(data['thumbnail_titles']), 3)
        self.assertIn('pinned_comment', data)
        self.assertEqual(len(data['hashtags']), 10)

    def test_high_risk_package_withholds_full_poem(self):
        payload = {
            'poem_title': '나와 나타샤와 흰 당나귀',
            'poet': '백석',
            'year': '1938',
            'poet_death_year': 1996,
            'anthology': '여성 3권 3호',
            'source_info': '현대 출판본',
            'usage_scope': 'full',
            'permission_status': 'unverified',
            'is_published_edition': True,
            'youtube_visibility': 'public',
            'include_full_poem': True,
            'full_poem_text': '가난한 내가 아름다운 나타샤를 사랑해서',
        }
        res = self.client.post('/api/poetry-metadata', json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        self.assertEqual(data['rights_status'], 'high_risk')
        self.assertEqual(data['rights_badge_color'], 'red')
        self.assertFalse(data['can_include_full_poem'])
        self.assertNotIn('가난한 내가 아름다운 나타샤를 사랑해서', data['youtube_description'])
        self.assertIn('저작권 확인 미완료 상태로 본 설명란에는 원문 전문을 싣지 않습니다.', data['youtube_description'])


class TestMelodyLyricsResync(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_resync_melody_endpoint(self):
        initial_lyrics = '[Verse 1]\n하늘을 본다\n[Chorus]\n별을 노래해'
        project = compose_song(
            lyrics=initial_lyrics,
            genre='acoustic_pop',
            bpm=80,
            key='C'
        )
        lead_notes_before = project['versions']['A']['tracks']['lead']['notes']
        self.assertGreater(len(lead_notes_before), 0)

        new_lyrics = '[Verse 1]\n죽는 날까지 하늘을 우러러 한 점 부끄럼이 없기를 잎새에 이는 바람에도\n[Chorus]\n별을 노래하는 마음으로 모든 죽어가는 것들을 사랑해야지'
        resync_payload = {
            'project': project,
            'new_lyrics': new_lyrics,
            'active_version': 'A'
        }
        res = self.client.post('/api/resync-melody', json=resync_payload)
        self.assertEqual(res.status_code, 200)
        resynced_project = res.json()

        lead_notes_after = resynced_project['versions']['A']['tracks']['lead']['notes']
        self.assertGreater(len(lead_notes_after), 0)
        self.assertNotEqual(len(lead_notes_before), len(lead_notes_after))


class TestPoetryVersionVariants(unittest.TestCase):
    def test_version_abc_poetry_adaptation_metadata(self):
        project = compose_song(
            lyrics='[Verse 1]\n달이 밝은 밤\n[Chorus]\n그리운 마음',
            genre='ballad',
            bpm=80
        )
        versions = project['versions']
        self.assertIn('A', versions)
        self.assertIn('B', versions)
        self.assertIn('C', versions)

        self.assertEqual(versions['A']['variant_name'], '원문 중심')
        self.assertEqual(versions['B']['variant_name'], '현대 팝 해석')
        self.assertEqual(versions['C']['variant_name'], '공간적 서정')

if __name__ == '__main__':
    unittest.main()