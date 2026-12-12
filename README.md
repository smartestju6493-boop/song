# LyricFlow AI (1차 MVP)

> **"사용자가 작성한 가사와 원하는 분위기를 바탕으로 노래 초안을 만들고, 가사·멜로디·편곡을 사용자가 부분적으로 수정할 수 있게 하는 음악 제작 서비스"**

브라우저에서 동작하는 로컬 작곡 스튜디오입니다. 가사(또는 키워드)를 넣으면 멜로디·코드·베이스·드럼 4트랙 곡 초안을 만들고, 피아노롤에서 직접 다듬은 뒤 MIDI/WAV로 내보낼 수 있습니다.

> ℹ️ **현재 엔진은 규칙 기반입니다.** 작곡·가사 다듬기·키워드 생성은 음악 이론 사전, 템플릿, 무작위 조합으로 동작하며 머신러닝 모델이나 외부 LLM을 호출하지 않습니다. 인터넷 없이도 작곡 기능은 모두 쓸 수 있습니다(가이드 보컬과 화면 스타일은 예외, 아래 [알려진 제약](#-알려진-제약) 참고).

---

## 🎹 핵심 기능

### 1. 가사 기반 곡 초안 생성
- 한국어 가사의 줄 길이, 음절 수, 섹션 구조를 분석해 멜로디·코드·반주를 자동 구성
- 분위기(새벽 감성, 청량한, 몽환적, 웅장한, 긴장감), 장르(어쿠스틱, 시티팝, 발라드, 로파이, 신스웨이브), BPM, 보컬 음역대 반영
- **Version A (표준)**, **Version B (에너지 & 빌드업)**, **Version C (서정적 어쿠스틱)** 3가지 편곡 초안을 동시에 만들어 바로 비교

### 2. 가사 매끄럽게 다듬기 (Lyric Smoother)
- 노래하기 어색한 긴 줄(14음절 이상), 호흡이 부족한 구간, 겹받침 발음 충돌을 자동 감지
- 3가지 개선안과 변경 이유 제공: **원문 유지형**, **리듬 우선형**(8~10음절), **표현 강화형**
- 줄별 선택 적용, 추천안 일괄 적용, 언제든 원문 복원

### 3. 키워드 / 자유 프롬프트 기반 자동 생성
- 가사 없이 *"여름밤 드라이브, 청량한 신스팝, 110 BPM, 여성 보컬"* 같은 키워드만으로 제목 후보 3개, 가사 초안, 장르·분위기 자동 설정
- 장면·감정을 문장으로 쓰는 **자유 프롬프트**와 **제외 프롬프트**(예: "강한 드럼 제외") 지원

### 4. 곡 구조 템플릿
- 기본 템플릿 6종: 시 원문 낭독형, 시 후렴 재해석형, 시 한 편 완결형, 낭독과 음악 결합형, 대중가요 표준, 정통 발라드 빌드업
- 사용자 템플릿 생성·수정·복제·삭제(기본 템플릿은 삭제 불가), 현재 곡 구조를 템플릿으로 저장

### 5. 한국 시 노래화 + 권리 체크
- 시 파일럿 프리셋 5편(윤동주 「서시」, 김소월 「진달래꽃」, 이육사 「광야」, 정지용 「향수」, 백석 「나와 나타샤와 흰 당나귀」)
- `[LOCK]` 표시한 줄은 가사 다듬기·재생성 때 바뀌지 않도록 고정
- **저작권 위험 배지**(초록/노랑/빨강): 시인 사망 연도, 이용 허락 여부, 공개 범위, 현대 출판본 여부로 판단
  - 보호기간 = 사망한 다음 해 1월 1일부터 70년(만료일: 사망연도 + 71년 1월 1일)
  - 1962년 이전 사망 작가는 2013년 보호기간 연장 전에 이미 만료되어 퍼블릭 도메인
  - 사망 연도상 보호기간이 남아 있으면 '퍼블릭 도메인 확인' 표시를 해도 반영하지 않음
  - ⚠️ 참고용 체크리스트일 뿐 법률 자문이 아닙니다. 공개 전에는 원문 출처와 권리관계를 직접 확인하세요.
- 유튜브 설명란·고정 댓글·해시태그·크레딧 자동 생성

### 6. 구간/마디/트랙 단위 부분 수정
- **섹션/트랙 단위 재생성**: "후렴만 더 고조되게", "2절은 차분하게", "드럼만 그루비하게"
- **가사 한 줄 교체 시 멜로디 자동 보정**: 화음과 반주는 그대로 두고 그 줄의 멜로디 음표만 다시 맞춤
- **인터랙티브 피아노롤**: HTML5 Canvas 에디터에서 음정, 길이, 위치, 벨로시티를 마우스로 수정
- **고스트 트랙**: 멜로디 편집 중 코드·베이스 음표를 반투명하게 겹쳐 보여 줌

### 7. 가이드 보컬 (TTS)
- 보컬 프리셋 5종 + 사용자 프리셋(음높이·속도 조절). 실존 인물·유명인 이름을 흉내 낸 프리셋 이름은 거부
- 각 섹션 가사를 [edge-tts](https://github.com/rany2/edge-tts)로 읽어 섹션 시작 위치에 배치
- 생성에 실패하면 화면에 경고가 뜹니다(전체 실패 시 HTTP 502, 일부 실패 시 실패한 섹션 목록 표시)

### 8. 믹서 & 내보내기
- 가이드 멜로디, 코드 피아노, 베이스, 드럼(808 킷) 실시간 연주와 트랙별 볼륨/뮤트/솔로
- **표준 MIDI (.mid)**: Logic, Ableton, Cubase, FL Studio 등에서 바로 여는 멀티트랙 MIDI
- **마스터 WAV (.wav)**: 브라우저 OfflineAudioContext로 16-bit PCM 렌더링
- **프로젝트 저장/불러오기 (.json)** 및 코드 리드시트

---

## 🚀 빠른 시작

### Windows
`run.bat`을 더블클릭합니다. Python을 자동으로 찾고(PYTHON 환경변수 → miniconda/anaconda → PATH의 python → py 런처), 필요한 패키지가 없으면 설치한 뒤 브라우저를 엽니다.

### 직접 실행 (모든 OS)
```bash
pip install -r requirements.txt
python main.py
```
브라우저에서 `http://127.0.0.1:8000`에 접속합니다.

### 테스트
```bash
pip install -r requirements-dev.txt
pytest
```
- 테스트는 `conftest.py`가 만든 임시 복사본을 쓰므로 실제 `templates.json` / `vocal_presets.json`을 건드리지 않습니다. (`python -m unittest`로 돌리면 이 격리가 적용되지 않으니 `pytest`를 쓰세요.)
- TTS는 모의 객체로 대체되어 오프라인에서도 통과합니다. 실제 edge-tts 연결까지 확인하려면 `LYRICFLOW_LIVE_TTS=1 pytest`.

### 환경변수 (선택)
| 변수 | 설명 |
|---|---|
| `LYRICFLOW_TEMPLATES_FILE` | 템플릿 저장 파일 경로 (기본: `templates.json`) |
| `LYRICFLOW_VOCAL_PRESETS_FILE` | 보컬 프리셋 저장 파일 경로 (기본: `vocal_presets.json`) |
| `LYRICFLOW_CORS_ORIGINS` | 추가로 허용할 CORS 출처, 쉼표로 구분 (기본: `127.0.0.1:8000`, `localhost:8000`만 허용) |
| `PYTHON` | `run.bat`이 사용할 python.exe 경로 |

---

## ⚠️ 알려진 제약
- **가이드 보컬은 노래가 아니라 낭독입니다.** 멜로디 음정이나 리듬을 따라가지 않고, 섹션 시작 지점에 읽기 음성을 놓는 수준입니다.
- **edge-tts는 인터넷 연결이 필요하고, Microsoft Edge 읽어주기 기능의 비공식 엔드포인트를 사용합니다.** 개인 시연·초안용으로는 괜찮지만, 서비스로 공개하거나 상업적으로 쓰려면 Azure Speech 같은 정식 TTS/SVS로 바꾸는 것을 권장합니다.
- 화면 스타일은 Tailwind CDN(`cdn.tailwindcss.com`)으로 불러오므로 오프라인에서는 레이아웃이 깨집니다.
- 템플릿·보컬 프리셋은 로컬 JSON 파일에 저장되는 단일 사용자 구조입니다.

---

## 🛠️ 기술 구성

- **백엔드**: Python 3.13 + FastAPI + Uvicorn
  - `main.py`: API 서버, 시 파일럿 데이터, 저작권 위험 판정
  - `composer.py`: 4트랙 다중 시안 생성, 부분 재생성, 가사-멜로디 재동기화
  - `music_theory.py`: 12음계, 장단조 스케일, 장르별 화성 진행, 가사 구조 분석
  - `lyric_smoother.py`: 음절 균형 진단과 3가지 유형 추천
  - `auto_generator.py`: 키워드 파서와 가사/곡 설정 자동 생성
  - `prompt_semantic_mapper.py`: 자유 프롬프트·제외 프롬프트를 음악 파라미터로 변환
  - `template_manager.py`: 곡 구조 템플릿 저장소 (`templates.json`)
  - `vocal_manager.py`: 보컬 프리셋 저장소 (`vocal_presets.json`)와 edge-tts 합성
  - `midi_export.py`: 순수 파이썬 Standard MIDI File (SMF Type 1) 인코더
- **프론트엔드**: Single Page Application (HTML5 Canvas, Tailwind CSS)
  - `static/audio_engine.js`: Web Audio API 4채널 신디사이저 & 오프라인 WAV 렌더러
  - `static/piano_roll.js`: Canvas 기반 인터랙티브 피아노롤
  - `static/app.js`: 앱 상태 관리, 모달, A/B/C 버전 전환

### 주요 API
| 메서드 | 경로 | 설명 |
|---|---|---|
| POST | `/api/compose` | 가사로 A/B/C 곡 초안 생성 |
| POST | `/api/regenerate` | 섹션·트랙 단위 재생성 |
| POST | `/api/update-line` / `/api/resync-melody` | 가사 수정 후 멜로디 재동기화 |
| POST | `/api/smooth-lyrics` | 가사 다듬기 추천 |
| POST | `/api/auto-generate` / `/api/parse-free-prompt` | 키워드·자유 프롬프트 생성 |
| GET/POST/PUT/DELETE | `/api/templates[...]` | 곡 구조 템플릿 관리 |
| GET | `/api/poetry-pilots` | 시 파일럿 프리셋 |
| POST | `/api/poetry-metadata` | 권리 배지 + 유튜브 게시 패키지 |
| GET/POST/DELETE | `/api/vocal-presets[...]` | 보컬 프리셋 관리 |
| POST | `/api/render-vocal-preview` / `/api/render-vocal` | 가이드 보컬 합성 |
| POST | `/api/export-midi` | MIDI 내보내기 |
