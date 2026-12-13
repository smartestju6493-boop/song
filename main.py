"""
LyricFlow AI - FastAPI Web Server & API Service
Serves the web application and handles lyrics analysis, composition,
section re-generation, and MIDI export.
"""

import os
import base64
from datetime import datetime
from typing import Optional, Dict, Any
from fastapi import FastAPI, HTTPException, Body, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from music_theory import analyze_lyrics_structure
from composer import SongComposer
from midi_export import MidiFileBuilder
from lyric_smoother import LyricSmoother
from auto_generator import KeywordAutoGenerator
from template_manager import template_manager
from prompt_semantic_mapper import prompt_mapper
from vocal_manager import vocal_manager
from poetry_form import analyze_poem
from traditional_composer import traditional_composer, apply_version_layout
from fusion_composer import fusion_composer, has_tags
from fusion_lyrics import arrange_song, LYRIC_STYLES
import singing_voice
from fusion_genres import GENRES as FUSION_GENRES, VARIATIONS as FUSION_VARIATIONS
from traditional_theory import options_payload
from classical_poems import preset_summaries, get_preset

app = FastAPI(title="LyricFlow AI", version="1.0.0")

# CORS: the UI is served from this same server, so only local origins are allowed.
# A wildcard here would let any website open in the browser call this local API
# (e.g. delete templates/presets). Extra origins: LYRICFLOW_CORS_ORIGINS="https://a,https://b"
_default_origins = [
    "http://127.0.0.1:8000",
    "http://localhost:8000",
]
_extra_origins = [o.strip() for o in os.environ.get("LYRICFLOW_CORS_ORIGINS", "").split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_default_origins + _extra_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

composer = SongComposer()
midi_builder = MidiFileBuilder()
smoother = LyricSmoother()
auto_gen = KeywordAutoGenerator()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

# Mount static files
if not os.path.exists(STATIC_DIR):
    os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/")
async def get_index():
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "LyricFlow AI is starting up. static/index.html is being prepared."}

@app.post("/api/analyze-lyrics")
async def api_analyze_lyrics(payload: Dict[str, Any] = Body(...)):
    lyrics = payload.get("lyrics", "")
    if not lyrics.strip():
        raise HTTPException(status_code=400, detail="Lyrics text cannot be empty.")
    result = analyze_lyrics_structure(lyrics)
    return result

@app.post("/api/smooth-lyrics")
async def api_smooth_lyrics(payload: Dict[str, Any] = Body(...)):
    lyrics = payload.get("lyrics", "")
    section = payload.get("section", "all")
    if not lyrics.strip():
        raise HTTPException(status_code=400, detail="Lyrics text cannot be empty.")
    result = smoother.smooth_lyrics(lyrics, target_section=section)
    return result

@app.post("/api/auto-generate")
async def api_auto_generate(payload: Dict[str, Any] = Body(...)):
    # Support both "keywords" (per spec 3.2) and "prompt"
    prompt = payload.get("keywords") or payload.get("prompt", "")
    if not prompt.strip():
        raise HTTPException(status_code=400, detail="Keywords text cannot be empty.")
    result = auto_gen.generate_from_keywords(prompt)
    return result

def _is_gugak(project_or_payload: Optional[Dict[str, Any]]) -> bool:
    if not project_or_payload:
        return False
    return project_or_payload.get("style") == "gugak" or project_or_payload.get("genre") == "gugak"


# ---------------------------------------------------------------------------
# 국악 (traditional Korean) mode: options, poem analysis, classical presets
# ---------------------------------------------------------------------------
@app.get("/api/gugak/options")
async def api_gugak_options():
    """장단·토리·형식·버전 정의 (UI 선택지)."""
    return options_payload()


@app.get("/api/classical-poems")
async def api_classical_poems():
    """고전 시가 프리셋 (시조·고려가요·가사·민요)."""
    return preset_summaries()


@app.get("/api/classical-poems/{preset_id}")
async def api_classical_poem(preset_id: str):
    preset = get_preset(preset_id)
    if not preset:
        raise HTTPException(status_code=404, detail="Preset not found.")
    return preset


@app.post("/api/analyze-poem")
async def api_analyze_poem(payload: Dict[str, Any] = Body(...)):
    """시가 형식(시조·가사·고려가요·민요·자유시)과 장·음보 분석."""
    lyrics = payload.get("lyrics", "")
    if not lyrics.strip():
        raise HTTPException(status_code=400, detail="Lyrics text cannot be empty.")
    form = payload.get("form") or None
    if form == "auto":
        form = None
    return analyze_poem(lyrics, form_override=form)


def _is_fusion(project_or_payload: Optional[Dict[str, Any]]) -> bool:
    if not project_or_payload:
        return False
    return project_or_payload.get("style") == "fusion" or project_or_payload.get("genre") == "fusion"


def _rebirth_for(preset_id: Optional[str], poem: str) -> Optional[Dict[str, Any]]:
    """Hand-written hook/paraphrase of a preset, used only while the poem is still that preset's text."""
    if not preset_id:
        return None
    preset = get_preset(preset_id)
    if not preset or not preset.get("rebirth"):
        return None
    norm = lambda t: "".join((t or "").split())
    return preset["rebirth"] if norm(preset["lyrics"]) == norm(poem) else None


@app.get("/api/fusion/genres")
async def api_fusion_genres():
    """현대 재탄생 장르 목록과 변주 종류."""
    return {
        "genres": [{"id": k, "name": g["name"], "bpm": g["bpm"], "direction": g["direction"],
                    "recommended_use": g["recommended_use"], "track_names": g["track_names"]}
                   for k, g in FUSION_GENRES.items()],
        "variations": FUSION_VARIATIONS,
    }


@app.post("/api/fusion/arrange")
async def api_fusion_arrange(payload: Dict[str, Any] = Body(...)):
    """시 → 현대 노래 가사 구성 (현대어 개사 또는 원문 살리기) 과 정서 분석."""
    poem = payload.get("poem", "")
    if not poem.strip():
        raise HTTPException(status_code=400, detail="Poem text cannot be empty.")
    form = payload.get("form")
    rebirth = _rebirth_for(payload.get("preset_id"), poem)
    return arrange_song(poem, rebirth, None if form in (None, "", "auto") else form,
                        lyric_style=_lyric_style(payload))


@app.post("/api/fusion/variations")
async def api_fusion_variations(payload: Dict[str, Any] = Body(...)):
    """고른 버전을 남기고 같은 장르의 변주(새 훅·리듬·키)를 만듭니다."""
    project = payload.get("project")
    version = payload.get("version", "A")
    if not _is_fusion(project) or version not in project.get("versions", {}):
        raise HTTPException(status_code=400, detail="Invalid fusion project or version.")
    try:
        return fusion_composer.make_variations(project, version)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Variation failed: {str(e)}")


def _lyric_style(payload: Dict[str, Any]) -> str:
    style = payload.get("lyric_style") or "modern"
    return style if style in LYRIC_STYLES else "modern"


def _compose_fusion(payload: Dict[str, Any]) -> Dict[str, Any]:
    poem = payload.get("poem") or ""
    song_lyrics = payload.get("song_lyrics") or ""
    lyrics = payload.get("lyrics") or ""
    if not poem and lyrics:
        if has_tags(lyrics):
            song_lyrics = song_lyrics or lyrics
        else:
            poem = lyrics
    if not poem.strip() and not song_lyrics.strip():
        raise HTTPException(status_code=400, detail="Poem text cannot be empty.")
    seed = payload.get("seed")
    try:
        seed = int(seed) if seed not in (None, "") else None
    except (TypeError, ValueError):
        seed = None
    genres = payload.get("genres")
    return fusion_composer.compose(
        poem=poem,
        song_lyrics=song_lyrics or None,
        rebirth=_rebirth_for(payload.get("preset_id"), poem),
        key=payload.get("key") or "auto",
        vocal_range=payload.get("vocal_range", "female"),
        seed=seed,
        title=payload.get("title"),
        genres=genres if isinstance(genres, list) and genres else None,
        preset_id=payload.get("preset_id"),
        lyric_style=_lyric_style(payload),
    )


def _compose_gugak(payload: Dict[str, Any]) -> Dict[str, Any]:
    lyrics = payload.get("lyrics", "")
    if not lyrics.strip():
        lyrics = "청산리 벽계수야 수이 감을 자랑 마라\n일도창해하면 다시 오기 어려우니\n명월이 만공산하니 쉬어 간들 어떠리"
    form = payload.get("form")
    seed = payload.get("seed")
    try:
        seed = int(seed) if seed not in (None, "") else None
    except (TypeError, ValueError):
        seed = None
    return traditional_composer.compose(
        lyrics=lyrics,
        mood=payload.get("mood", "emotional"),
        form=None if form in (None, "", "auto") else form,
        jangdan=payload.get("jangdan"),
        tori=payload.get("tori"),
        tempo=payload.get("tempo"),
        key=payload.get("key") or "auto",
        vocal_range=payload.get("vocal_range", "female"),
        seed=seed,
        title=payload.get("title"),
    )


@app.post("/api/compose")
async def api_compose(payload: Dict[str, Any] = Body(...)):
    if _is_fusion(payload):
        try:
            return _compose_fusion(payload)
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Composition failed: {str(e)}")
    if _is_gugak(payload):
        try:
            return _compose_gugak(payload)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Composition failed: {str(e)}")
    lyrics = payload.get("lyrics", "")
    genre = payload.get("genre", "acoustic_pop")
    mood = payload.get("mood", "emotional")
    key = payload.get("key", "C")
    scale_type = payload.get("scale_type", "major")
    bpm = int(payload.get("bpm", 95))
    vocal_range = payload.get("vocal_range", "female")
    
    if not lyrics.strip():
        lyrics = "[Verse 1]\n새벽 세 시 잠들지 못한 방\n창문 너머로 비치는 별빛 하나\n\n[Chorus]\n우리 함께 나누었던 그 멜로디\n시간이 흘러도 여기 머무네"
        
    harmony = payload.get("harmony")
    template_sections = payload.get("template_sections")

    try:
        project = composer.compose_song(
            lyrics=lyrics,
            genre=genre,
            mood=mood,
            key=key,
            scale_type=scale_type,
            bpm=bpm,
            vocal_range=vocal_range,
            harmony=harmony,
            template_sections=template_sections,
        )
        return project
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Composition failed: {str(e)}")

@app.post("/api/regenerate")
async def api_regenerate(payload: Dict[str, Any] = Body(...)):
    project = payload.get("project")
    section_name = payload.get("section_name", "")
    track_target = payload.get("track_target") # e.g. "lead", "drums", or None
    modifier = payload.get("modifier", "")
    
    if not project or not section_name:
        raise HTTPException(status_code=400, detail="Missing project data or section name.")
        
    if _is_fusion(project):
        try:
            return fusion_composer.regenerate_section(project, section_name, track_target, modifier)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Section regeneration failed: {str(e)}")
    if _is_gugak(project):
        try:
            return traditional_composer.regenerate_section(project, section_name, track_target, modifier)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Section regeneration failed: {str(e)}")

    try:
        updated = composer.regenerate_section(
            project_data=project,
            section_name=section_name,
            track_target=track_target,
            modifier=modifier
        )
        return updated
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Section regeneration failed: {str(e)}")

@app.post("/api/update-line")
async def api_update_line(payload: Dict[str, Any] = Body(...)):
    project = payload.get("project")
    section_name = payload.get("section_name", "")
    line_index = int(payload.get("line_index", 0))
    new_text = payload.get("new_text", "")
    
    if not project or not section_name or not new_text.strip():
        raise HTTPException(status_code=400, detail="Missing project, section name, or new text.")
        
    if _is_fusion(project):
        try:
            return fusion_composer.update_line(project, section_name, line_index, new_text)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Line update failed: {str(e)}")
    if _is_gugak(project):
        try:
            return traditional_composer.update_line(project, section_name, line_index, new_text)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Line update failed: {str(e)}")

    try:
        updated = composer.update_single_line_lyrics(
            project_data=project,
            section_name=section_name,
            line_index=line_index,
            new_text=new_text,
        )
        return updated
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Line update failed: {str(e)}")

import urllib.parse

@app.post("/api/apply-version")
async def api_apply_version(payload: Dict[str, Any] = Body(...)):
    """국악 프로젝트: 버전 전환 시 해당 버전의 장단 빠르기·구간 길이를 적용."""
    project = payload.get("project")
    version = payload.get("version", "A")
    if not project or version not in project.get("versions", {}):
        raise HTTPException(status_code=400, detail="Invalid project or version.")
    return apply_version_layout(project, version)


@app.post("/api/export-midi")
async def api_export_midi(payload: Dict[str, Any] = Body(...)):
    project = payload.get("project")
    version_key = payload.get("version", "A")
    if not project:
        raise HTTPException(status_code=400, detail="Project data required.")
        
    try:
        midi_bytes = midi_builder.build_midi_file(project, version_key=version_key)
        raw_title = project.get('title', 'lyricflow')
        # Clean title for filename
        clean_title = "".join(c for c in raw_title if c.isalnum() or c in (" ", "_", "-")).strip() or "lyricflow"
        filename = f"{clean_title}_{version_key}.mid"
        encoded_filename = urllib.parse.quote(filename)
        
        return Response(
            content=midi_bytes,
            media_type="audio/midi",
            headers={"Content-Disposition": f"attachment; filename=\"lyricflow_{version_key}.mid\"; filename*=UTF-8''{encoded_filename}"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"MIDI export failed: {str(e)}")

@app.get("/api/samples")
async def api_samples():
    """Provides preset lyric samples for instant testing."""
    samples = [
        {
            "id": "acoustic_farewell",
            "title": "새벽 세 시의 기억 (어쿠스틱 팝)",
            "genre": "acoustic_pop",
            "mood": "emotional",
            "bpm": 92,
            "key": "C",
            "scale_type": "major",
            "vocal_range": "female",
            "lyrics": """[Intro]
(어쿠스틱 기타 인트로)

[Verse 1]
새벽 세 시 잠들지 못한 방
작은 창가에 비친 달빛 하나
너의 흔적을 천천히 정리해 보며
조용히 마음을 가다듬어

[Chorus]
우리가 나눈 그 계절의 노래
여전히 내 귓가에 맴돌고 있어
잊으려 애를 써도 선명해지는
너의 그 따뜻했던 미소처럼

[Outro]
바람이 불어오면 괜찮아질까
안녕 나의 소중했던 날들"""
        },
        {
            "id": "city_pop_drive",
            "title": "네온 드라이브 (시티팝)",
            "genre": "city_pop",
            "mood": "bright",
            "bpm": 116,
            "key": "F",
            "scale_type": "major",
            "vocal_range": "female",
            "lyrics": """[Intro]
(그루비한 베이스와 드럼)

[Verse 1]
도심을 가로지르는 불빛들
흘러나오는 FM 라디오 리듬
선선한 바람이 스쳐 지나갈 때
어디론가 멀리 떠나고 싶어

[Chorus]
눈부신 네온사인 반짝이는 밤
우리 둘만의 속도로 달려가
밤하늘 물들이는 은빛 물결 속
끝나지 않을 드라이브"""
        },
        {
            "id": "lofi_sunset",
            "title": "노을빛 서랍 (로파이 칠)",
            "genre": "lofi",
            "mood": "dreamy",
            "bpm": 80,
            "key": "G",
            "scale_type": "major",
            "vocal_range": "neutral",
            "lyrics": """[Verse 1]
오래된 서랍 속에서 꺼낸 사진
바래진 색깔만큼 희미해진 날들
커피 한 잔 식어가는 테이블 위
시계 소리만 고요히 울려

[Chorus]
흩어지는 노을 속에 담긴 추억
조용히 흘러가는 구름처럼
그때의 우리 모습 그대로
마음 한 켠에 간직할게"""
        },
        {
            "id": "synthwave_night",
            "title": "미드나잇 러너 (신스웨이브)",
            "genre": "synthwave",
            "mood": "tense",
            "bpm": 124,
            "key": "A",
            "scale_type": "minor",
            "vocal_range": "male",
            "lyrics": """[Verse 1]
어둠이 짙게 깔린 텅 빈 도로
헤드라이트 빛만 길을 밝혀
뒤돌아볼 시간은 이제 없어
심장은 비트에 맞춰 뛰어

[Chorus]
질주하는 이 밤의 미드나잇
붉게 타오르는 지평선 너머로
더 빠르게 한계를 넘어서
영원히 멈추지 않아"""
        }
    ]
    return samples

# ---------------------------------------------------------------------------
# Template Management APIs
# ---------------------------------------------------------------------------
@app.get("/api/templates")
async def api_get_templates(category: Optional[str] = None):
    return template_manager.list_templates(category=category)

@app.post("/api/templates")
async def api_create_template(payload: Dict[str, Any] = Body(...)):
    if not payload.get("name"):
        raise HTTPException(status_code=400, detail="Template name is required.")
    return template_manager.create_template(payload)

@app.get("/api/templates/{template_id}")
async def api_get_template(template_id: str):
    tpl = template_manager.get_template(template_id)
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found.")
    return tpl

@app.put("/api/templates/{template_id}")
async def api_update_template(template_id: str, payload: Dict[str, Any] = Body(...)):
    updated = template_manager.update_template(template_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="Template not found or cannot be updated.")
    return updated

@app.delete("/api/templates/{template_id}")
async def api_delete_template(template_id: str):
    success = template_manager.delete_template(template_id)
    if not success:
        raise HTTPException(status_code=400, detail="Cannot delete built-in template or template not found.")
    return {"status": "success", "deleted_id": template_id}

@app.post("/api/templates/{template_id}/duplicate")
async def api_duplicate_template(template_id: str, payload: Dict[str, Any] = Body(default={})):
    dup = template_manager.duplicate_template(template_id, new_name=payload.get("name"))
    if not dup:
        raise HTTPException(status_code=404, detail="Original template not found.")
    return dup

@app.get("/api/templates/{template_id}/placeholder")
async def api_template_placeholder(template_id: str):
    tpl = template_manager.get_template(template_id)
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found.")
    return {
        "template_id": template_id,
        "name": tpl["name"],
        "placeholder_lyrics": template_manager.generate_lyrics_placeholder(tpl)
    }

# ---------------------------------------------------------------------------
# Free-form Scene & Emotion Prompt Semantic Parsing API
# ---------------------------------------------------------------------------
@app.post("/api/parse-free-prompt")
async def api_parse_free_prompt(payload: Dict[str, Any] = Body(...)):
    prompt_text = payload.get("prompt", "").strip()
    if not prompt_text:
        raise HTTPException(status_code=400, detail="Prompt text cannot be empty.")
    negative_prompt = payload.get("negative_prompt")
    overrides = payload.get("overrides")
    result = prompt_mapper.map_prompt_to_music(
        prompt_text=prompt_text,
        negative_prompt=negative_prompt,
        overrides=overrides
    )
    return result

# ---------------------------------------------------------------------------
# 5 Classic Korean Poetry Pilot Presets
# ---------------------------------------------------------------------------
POETRY_PILOTS = [
    {
        "id": "pilot_seosi",
        "poem_title": "서시",
        "poet": "윤동주",
        "year": "1941",
        "poet_death_year": 1945,
        "anthology": "하늘과 바람과 별과 시 (1948)",
        "background": "일제강점기 청년 윤동주의 순결한 성찰과 부끄러움의 미학을 담은 대표작",
        "source_info": "국립중앙도서관 한국고전적종합목록 / 공유마당 만료저작물",
        "usage_scope": "full",
        "permission_status": "verified_pd",
        "is_published_edition": False,
        "youtube_visibility": "public",
        "recommended_template": "poetry_recitation",
        "recommended_genre": "acoustic_pop",
        "recommended_bpm": 78,
        "recommended_key": "G",
        "recommended_scale": "major",
        "prompt": "새벽 밤하늘의 차가운 바람과 맑은 별빛, 부끄럼 없는 순결한 마음을 노래하는 담백한 어쿠스틱 피아노와 첼로",
        "negative_prompt": "강한 드럼 제외, EDM 제외, 랩 제외",
        "lyrics": """[Intro]
(피아노 솔로 도입부)

[Verse 1]
[LOCK] 죽는 날까지 하늘을 우러러
[LOCK] 한 점 부끄럼이 없기를
잎새에 이는 바람에도
나는 괴로워했다

[Interlude]
(은은한 첼로 선율)

[Verse 2]
[LOCK] 별을 노래하는 마음으로
[LOCK] 모든 죽어가는 것을 사랑해야지
그리고 나한테 주어진 길을
걸어가야겠다

[Outro]
[LOCK] 오늘 밤에도 별이 바람에 스치운다"""
    },
    {
        "id": "pilot_azaleas",
        "poem_title": "진달래꽃",
        "poet": "김소월",
        "year": "1922",
        "poet_death_year": 1934,
        "anthology": "진달래꽃 (1925, 개벽사)",
        "background": "한국 전통 민요조의 7·5조 율격과 전통적 한(恨)의 정서를 절제된 어조로 승화한 대표 서정시",
        "source_info": "개벽사 원본 시집 / 한국문학연구소 공공데이터",
        "usage_scope": "full",
        "permission_status": "verified_pd",
        "is_published_edition": False,
        "youtube_visibility": "public",
        "recommended_template": "poetry_refrain",
        "recommended_genre": "ballad",
        "recommended_bpm": 82,
        "recommended_key": "F",
        "recommended_scale": "minor",
        "prompt": "영변 약산의 붉은 진달래꽃, 떠나는 임을 향한 애절하지만 눈물 삼키는 슬픔, 서정적인 어쿠스틱 발라드",
        "negative_prompt": "헤비메탈 제외, 빠른 비트 없음",
        "lyrics": """[Intro]
(아련한 어쿠스틱 기타 전주)

[Verse 1]
[LOCK] 나 보기가 역겨워 가실 때에는
[LOCK] 말없이 고이 보내 드리우리다

[Pre-Chorus]
영변에 약산 진달래꽃
아름 따다 가실 길에 뿌리우리다

[Chorus]
[LOCK] 가시는 걸음 걸음 놓인 그 꽃을
[LOCK] 사뿐히 즈려밟고 가시옵소서

[Verse 2]
나 보기가 역겨워 가실 때에는

[Chorus]
[LOCK] 죽어도 아니 눈물 흘리우리다
사뿐히 즈려밟고 가시옵소서

[Outro]
(진달래 꽃잎이 흩날리는 여운)"""
    },
    {
        "id": "pilot_wilderness",
        "poem_title": "광야",
        "poet": "이육사",
        "year": "1944",
        "poet_death_year": 1944,
        "anthology": "육사시집 (1946, 자유신문사)",
        "background": "민족의 수난기 속에서 조국 광복을 향한 결연한 신념과 초인의 도래를 기다리는 남성적 저항시",
        "source_info": "자유신문사 유고 시집 / 독립기념관 소장본",
        "usage_scope": "full",
        "permission_status": "verified_pd",
        "is_published_edition": False,
        "youtube_visibility": "public",
        "recommended_template": "poetry_narrative",
        "recommended_genre": "acoustic_pop",
        "recommended_bpm": 102,
        "recommended_key": "D",
        "recommended_scale": "major",
        "prompt": "끝없는 광야와 눈 덮인 만주 벌판, 매화 향기 홀로 아득한 결연하고 웅장한 모던 록 발라드",
        "negative_prompt": "가벼운 댄스 제외, 기계음 배제",
        "lyrics": """[Part 1]
[LOCK] 까마득한 날에
[LOCK] 하늘이 처음 열리고
어디 닭 우는 소리 들렸으랴

[Part 2]
모든 산맥들이
바다를 연모해 휘달릴 때도
[LOCK] 차마 이곳을 범하던 못하였으리라

[Part 3]
끊임없는 광음을
부지런한 계절이 피어선 지고
큰 강물이 비로소 길을 열었다

[Part 4]
[LOCK] 지금 눈 내리고
[LOCK] 매화 향기 홀로 아득하니
내 여기 가난한 노래의 씨를 뿌려라

[Outro]
[LOCK] 다시 천고의 뒤에 백마 타고 오는 초인이 있어
[LOCK] 이 광야에서 목놓아 부르게 하리라"""
    },
    {
        "id": "pilot_homesickness",
        "poem_title": "향수",
        "poet": "정지용",
        "year": "1927",
        "poet_death_year": 1950,
        "anthology": "조선지광 65호 (1927)",
        "background": "고향 옥천의 정경을 공감각적 심상과 토속적 언어로 섬세하게 포착한 한국 현대시의 정점",
        "source_info": "조선지광 영인본 / 정지용문학관 소장 자료",
        "usage_scope": "full",
        "permission_status": "verified_pd",
        "is_published_edition": False,
        "youtube_visibility": "public",
        "recommended_template": "poetry_spoken_music",
        "recommended_genre": "acoustic_pop",
        "recommended_bpm": 86,
        "recommended_key": "C",
        "recommended_scale": "major",
        "prompt": "실개천이 휘돌아 나가는 고향 마을의 따뜻한 흙냄새, 아련한 유년의 추억을 읊조리는 포크 어쿠스틱",
        "negative_prompt": "차갑거나 기계적인 사운드 제외",
        "lyrics": """[Spoken Intro]
(따뜻한 기타 아르페지오 위 낭독)
넓은 벌 동쪽 끝으로 옛이야기 지줄대는 실개천이 휘돌아 나가고
얼룩백이 황소가 해설피 금빛 게으른 울음을 우는 곳

[Verse 1]
질화로에 재가 식어지면
비인 밭에 밤바람 소리 말을 달리고
엷은 졸음에 겨운 늙으신 아버지가
짚베개를 돋아 고이시는 곳

[Chorus]
[LOCK] 그곳이 차마 꿈엔들 잊힐리야
[LOCK] 그곳이 차마 꿈엔들 잊힐리야

[Verse 2]
흙에서 자란 내 마음
파란 하늘빛이 그리워
함부로 쏜 화살을 찾으려
풀섶 이슬에 함초롬 휘적시던 곳

[Spoken Outro]
하늘에는 성근 별
알 수도 없는 모래성으로 발을 옮기고
서리 까마귀 우지짖고 지나가는 초라한 지붕
흐릿한 불빛에 돌아앉아 도란도란거리는 곳"""
    },
    {
        "id": "pilot_natasha",
        "poem_title": "나와 나타샤와 흰 당나귀",
        "poet": "백석",
        "year": "1938",
        "poet_death_year": 1996,
        "anthology": "여성 3권 3호 (1938)",
        "background": "북방의 눈 내리는 밤을 배경으로 순수한 사랑과 고결한 삶에 대한 지향을 노래한 백석의 대표 명작 (사후 70년 미경과 - 권리 체크리스트 검토용)",
        "source_info": "여성(女性) 1938년 3월호 / 통일부 남북문학교류자료",
        "usage_scope": "full",
        "permission_status": "unverified",
        "is_published_edition": True,
        "youtube_visibility": "private_draft",
        "recommended_template": "poetry_recitation",
        "recommended_genre": "lofi",
        "recommended_bpm": 76,
        "recommended_key": "G",
        "recommended_scale": "major",
        "prompt": "눈이 푹푹 나리는 겨울밤, 소주를 마시며 나타샤를 생각하는 쓸쓸하고 몽환적인 로파이 앰비언트 피아노",
        "negative_prompt": "시끄러운 신스 제외, 강한 비트 제외",
        "lyrics": """[Intro]
(차분한 겨울 바람과 로파이 피아노)

[Verse 1]
[LOCK] 가난한 내가
[LOCK] 아름다운 나타샤를 사랑해서
[LOCK] 오늘 밤은 푹푹 눈이 나린다

[Interlude]
(은은한 패드 사운드)

[Verse 2]
[LOCK] 나타샤를 사랑은 하고
[LOCK] 눈은 푹푹 날리고
나는 혼자 쓸쓸히 앉아 소주를 마신다
소주를 마시며 생각한다

[Outro]
[LOCK] 눈은 푹푹 나리고
[LOCK] 나는 나타샤를 생각하고
[LOCK] 나타샤가 아니 올 리 없다"""
    }
]

@app.get("/api/poetry-pilots")
async def api_get_poetry_pilots():
    """Returns the 5 classic Korean poetry pilot datasets."""
    return POETRY_PILOTS

def evaluate_rights_risk(
    poet_death_year: Optional[int],
    permission_status: str,
    usage_scope: str,
    is_published_edition: bool,
    youtube_visibility: str,
    current_year: Optional[int] = None
) -> Dict[str, Any]:
    """
    Evaluates copyright risk status according to checklist rules.
    Outputs status (verified, needs_check, high_risk), badge text/color, and actionable guidance.

    Korean copyright term: protected for 70 years counted from January 1 of the
    year after the author's death (i.e. expires on Jan 1 of death_year + 71).
    Authors who died in 1962 or earlier had already passed the former 50-year
    term before the 2013 extension took effect, so their works stay public domain.
    """
    if current_year is None:
        current_year = datetime.now().year

    if permission_status == "permission_held":
        return {
            "status": "verified",
            "badge_color": "green",
            "badge_text": "초록색 권리 검토 완료",
            "message": "이용 허락을 보유하고 있어 크레딧 명시 후 공개 작업 진행이 가능합니다.",
            "can_include_full_poem": True,
        }

    is_pd_by_year = False
    is_protected_by_year = False
    if poet_death_year:
        if poet_death_year <= 1962 or current_year >= poet_death_year + 71:
            is_pd_by_year = True
        else:
            is_protected_by_year = True

    # A "verified_pd" self-declaration cannot override a death year that is
    # clearly still inside the protection term.
    pd_claim_overridden = permission_status == "verified_pd" and is_protected_by_year
    claims_pd = permission_status == "verified_pd" and not is_protected_by_year

    if claims_pd or is_pd_by_year:
        if is_published_edition:
            return {
                "status": "needs_check",
                "badge_color": "yellow",
                "badge_text": "노란색 권리자·출처 확인 필요",
                "message": "시 원작은 저작권 만료(퍼블릭 도메인)이나, 현대 출판본의 교정·편저권이 남아있을 수 있으므로 최초 원문 서지 출처를 확인하세요.",
                "can_include_full_poem": True,
            }
        return {
            "status": "verified",
            "badge_color": "green",
            "badge_text": "초록색 권리 검토 완료",
            "message": "저작재산권 보호기간 만료(퍼블릭 도메인)가 확인되었습니다. 크레딧 생성 및 공개 작업을 진행하실 수 있습니다.",
            "can_include_full_poem": True,
        }

    if is_protected_by_year:
        if youtube_visibility in ("public", "scheduled") and usage_scope == "full":
            result = {
                "status": "high_risk",
                "badge_color": "red",
                "badge_text": "빨간색 허락 또는 보호기간 검토 필요",
                "message": f"시인 사망 후 70년이 경과하지 않아 저작재산권 보호기간 내({poet_death_year}년 사망, 보호만료: {poet_death_year + 71}년 1월 1일)입니다. 유족/권리자의 공식 이용 허락 없이 전문 공개 게시 시 저작권 침해 분쟁 위험이 매우 높습니다.",
                "can_include_full_poem": False,
            }
        elif youtube_visibility == "private_draft":
            result = {
                "status": "needs_check",
                "badge_color": "yellow",
                "badge_text": "노란색 권리자·출처 확인 필요",
                "message": "비공개 창작 초안 상태입니다. 외부 공개(유튜브 등) 전 반드시 저작재산권자(유족/재단)의 허락을 취득해야 합니다.",
                "can_include_full_poem": False,
            }
        else:
            result = {
                "status": "high_risk",
                "badge_color": "red",
                "badge_text": "빨간색 허락 또는 보호기간 검토 필요",
                "message": "보호기간 내 저작물에 해당하므로 정식 라이선스 또는 이용 허락 여부를 우선 확인하세요.",
                "can_include_full_poem": False,
            }
        if pd_claim_overridden:
            result["message"] += (
                f" (참고: '퍼블릭 도메인 확인'으로 표시되었지만, {poet_death_year}년 사망 기준으로 "
                f"{poet_death_year + 71}년 1월 1일까지 보호기간이므로 해당 표시는 반영하지 않았습니다.)"
            )
        result["pd_claim_overridden"] = pd_claim_overridden
        return result

    if youtube_visibility == "private_draft" or usage_scope == "excerpt":
        return {
            "status": "needs_check",
            "badge_color": "yellow",
            "badge_text": "노란색 권리자·출처 확인 필요",
            "message": "원작자의 사망 연도 및 이용 허락 상태가 아직 확인되지 않았습니다. 공개 전 서지 정보와 권리 관계를 확인하세요.",
            "can_include_full_poem": False,
        }

    return {
        "status": "high_risk",
        "badge_color": "red",
        "badge_text": "빨간색 허락 또는 보호기간 검토 필요",
        "message": "출처 및 이용 허락이 미확인된 상태에서 공개 게시를 시도하고 있습니다. 공개 전 권리 검토가 필수입니다.",
        "can_include_full_poem": False,
    }

# ---------------------------------------------------------------------------
# Poetry Song Metadata & YouTube Publication Package Generator API
# ---------------------------------------------------------------------------
@app.post("/api/poetry-metadata")
async def api_poetry_metadata(payload: Dict[str, Any] = Body(...)):
    poem_title = payload.get("poem_title", "무제").strip()
    poet = payload.get("poet", "미상").strip()
    year = str(payload.get("year", "")).strip()
    anthology = payload.get("anthology", "").strip()
    background = payload.get("background", "").strip()
    adapted_by = payload.get("adapted_by", "LyricFlow AI Creator").strip()
    song_title = payload.get("song_title", poem_title).strip()
    
    # Checklist fields
    source_info = payload.get("source_info", "").strip()
    raw_death_year = payload.get("poet_death_year")
    try:
        poet_death_year = int(raw_death_year) if raw_death_year not in (None, "", "null") else None
    except (ValueError, TypeError):
        poet_death_year = None
    usage_scope = payload.get("usage_scope", "full") # full, excerpt, adaptation
    permission_status = payload.get("permission_status", "unverified") # unverified, permission_held, verified_pd
    is_published_edition = bool(payload.get("is_published_edition", False))
    youtube_visibility = payload.get("youtube_visibility", "public") # private_draft, scheduled, public
    include_full_poem = bool(payload.get("include_full_poem", False))
    full_poem_text = payload.get("full_poem_text", "").strip()
    
    # Music info
    music_info = payload.get("music_info", {})
    bpm = int(music_info.get("bpm", 80))
    genre = music_info.get("genre", "acoustic_pop")
    key = music_info.get("key", "C")
    scale = music_info.get("scale", "major")
    template_name = music_info.get("template", "시 원문 낭독형")
    sections = music_info.get("sections", [])
    
    # 1. Evaluate Rights Risk
    risk_eval = evaluate_rights_risk(
        poet_death_year=poet_death_year,
        permission_status=permission_status,
        usage_scope=usage_scope,
        is_published_edition=is_published_edition,
        youtube_visibility=youtube_visibility,
    )
    
    # 2. YouTube Description
    desc_lines = [
        f"🎵 [음원 제목] {song_title}",
        f"📖 [원작 시] {poet} - <{poem_title}>",
    ]
    if year or anthology:
        origin_str = f"{year + '년 발표' if year else ''} {f'<{anthology}> 수록' if anthology else ''}".strip()
        desc_lines.append(f"📅 [작품 출처] {origin_str}")
    if source_info:
        desc_lines.append(f"🏛️ [원문 서지 출처] {source_info}")
        
    desc_lines.append(f"\n[저작권 및 권리 상태 고지]")
    desc_lines.append(f"- 권리 상태: {risk_eval['badge_text']}")
    desc_lines.append(f"- 검토 안내: {risk_eval['message']}")
    
    if background:
        desc_lines.append(f"\n[시 해설 및 배경]\n{background}")
        
    # Include full poem ONLY if rights are verified and user requested
    if include_full_poem and risk_eval["can_include_full_poem"] and full_poem_text:
        desc_lines.append(f"\n[시 원문 전문]\n{full_poem_text}")
    elif include_full_poem and not risk_eval["can_include_full_poem"]:
        desc_lines.append("\n[시 원문 안내] 저작권 확인 미완료 상태로 본 설명란에는 원문 전문을 싣지 않습니다.")
        
    desc_lines.extend([
        f"\n[음악 제작 및 각색 크레딧]",
        f"- 작사: {poet} (원작 시 기반)",
        f"- 각색 및 현대화: {adapted_by}",
        f"- 보컬: AI 가이드 보컬 활용 (LyricFlow AI Guide Vocal)",
        f"- AI 편곡 및 프로덕션: LyricFlow AI Studio",
        f"- 음악 사양: {genre} ({bpm} BPM, {key} {scale}) / 템플릿: {template_name}",
        f"\n원작 시의 정서를 바탕으로 새로운 멜로디와 편곡을 구성한 창작 데모 음원입니다.",
    ])
    
    # Section Timestamps in description
    if sections:
        desc_lines.append("\n[타임스탬프 (곡 구간)]")
        sec_sec = 0.0
        sec_dur = (60.0 / bpm) * 4.0
        for s in sections:
            m = int(sec_sec // 60)
            sec_remain = int(sec_sec % 60)
            desc_lines.append(f"{m:02d}:{sec_remain:02d} [{s.get('name', 'Section')}]")
            sec_sec += s.get("measures", 8) * sec_dur
            
    formatted_description = "\n".join(desc_lines)
    
    # 3. 16:9 Subtitle Timeline Script
    subtitles_timeline = []
    curr_time = 0.0
    sec_dur = (60.0 / bpm) * 4.0
    if sections:
        for s in sections:
            m_bars = s.get("measures", 8)
            s_name = s.get("name", "Section")
            m_start = int(curr_time // 60)
            s_start = int(curr_time % 60)
            subtitles_timeline.append(f"{m_start:02d}:{s_start:02d} [{s_name}]")
            for line in s.get("lines", []):
                clean_text = line.get("text", "").replace("[LOCK]", "").replace("🔒", "").strip()
                if clean_text:
                    subtitles_timeline.append(f"  {clean_text}")
            curr_time += m_bars * sec_dur
    else:
        subtitles_timeline = [
            "00:00 [Intro] (피아노 전주)",
            f"00:12 [Verse 1] {poem_title}의 첫 구절",
            "00:36 [Chorus] 핵심 시구의 멜로디 훅",
            "01:10 [Outro] 여운과 페이드아웃"
        ]

    # 4. 9:16 Shorts Clip Highlight
    core_phrase = f"{poet}의 <{poem_title}> 핵심 구절"
    if full_poem_text:
        lines = [l.strip() for l in full_poem_text.splitlines() if l.strip() and not l.startswith("[") and not l.startswith("(")]
        if lines:
            core_phrase = " / ".join(lines[:2])
            
    shorts_clip = {
        "recommended_range": "00:24 ~ 00:52 (28초 권장 구간)",
        "core_phrase": core_phrase,
        "video_concept": "9:16 세로 영상 / 몽환적 밤하늘 텍스처 / 감성 서체 가사 자막",
        "caption": f"새벽에 가만히 읊조리는 {poet}의 <{poem_title}> 🌙 #Shorts #시스타그램 #감성음악 #{poet} #{poem_title}",
    }
    
    # 5. 3 Thumbnail Titles
    thumbnail_titles = [
        f"[{poem_title}] 별을 노래하는 마음으로 ({poet} 시 노래화)",
        f"새벽에 혼자 듣는 {poet}의 {poem_title}... 가슴을 울리는 선율",
        f"\"{core_phrase[:16]}...\" {poet} 시인이 남긴 마지막 고백"
    ]
    
    # 6. Pinned Comment & Hashtags
    pinned_comment = (
        f"🎵 {poet} 시인의 <{poem_title}>를 현대적인 감성의 음악으로 재해석한 창작 음원입니다.\n"
        f"여러분의 마음에 가장 깊게 닿은 시의 한 줄은 무엇이었나요? 댓글로 편하게 감상을 나눠주세요. 🌙✨"
    )
    hashtags = [f"#{poem_title}", f"#{poet}", "#시노래", "#한국현대시", "#인디음악", "#어쿠스틱", "#새벽감성", "#시낭송", "#LyricFlowAI", "#감성플레이리스트"]
    
    return {
        "song_title": song_title,
        "poem_title": poem_title,
        "poet": poet,
        "year": year,
        "anthology": anthology,
        "background": background,
        "adapted_by": adapted_by,
        "rights_status": risk_eval["status"],
        "rights_badge_color": risk_eval["badge_color"],
        "rights_badge_text": risk_eval["badge_text"],
        "rights_message": risk_eval["message"],
        "can_include_full_poem": risk_eval["can_include_full_poem"],
        "youtube_description": formatted_description,
        "subtitles_timeline": "\n".join(subtitles_timeline),
        "shorts_clip": shorts_clip,
        "thumbnail_titles": thumbnail_titles,
        "pinned_comment": pinned_comment,
        "hashtags": hashtags,
    }

# ---------------------------------------------------------------------------
# Melody-Lyrics Resynchronization API
# ---------------------------------------------------------------------------
@app.post("/api/resync-melody")
async def api_resync_melody(payload: Dict[str, Any] = Body(...)):
    """
    Resynchronizes vocal lead melody notes to modified lyrics syllables across sections.
    """
    project = payload.get("project")
    if not project or "versions" not in project:
        raise HTTPException(status_code=400, detail="Invalid project data for resync.")
    new_lyrics = payload.get("new_lyrics")
    active_version = payload.get("active_version", project.get("active_version", "A"))
    
    if _is_fusion(project):
        if active_version in project.get("versions", {}):
            project["active_version"] = active_version
        return fusion_composer.resync(project, new_lyrics)
    if _is_gugak(project):
        if active_version in project.get("versions", {}):
            project["active_version"] = active_version
        return traditional_composer.resync(project, new_lyrics)

    resynced = composer.resync_melody_to_lyrics(
        project_data=project,
        new_lyrics=new_lyrics,
        active_version=active_version
    )
    return resynced

# ---------------------------------------------------------------------------
# AI Vocal Presets & Singing Synthesis API
# ---------------------------------------------------------------------------
@app.get("/api/vocal-presets")
async def api_get_vocal_presets():
    """Returns all available built-in and user-custom vocal presets."""
    return vocal_manager.get_presets_dict()

@app.post("/api/vocal-presets")
async def api_save_vocal_preset(payload: Dict[str, Any] = Body(...)):
    """Saves or updates a custom vocal timbre preset."""
    if not payload.get("name"):
        raise HTTPException(status_code=400, detail="프리셋 이름을 입력해 주세요.")
    try:
        saved = vocal_manager.save_custom_preset(payload)
        saved["status"] = "success"
        saved["success"] = True
        return saved
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/api/vocal-presets/{preset_id}")
async def api_delete_vocal_preset(preset_id: str):
    """Deletes a custom vocal timbre preset."""
    success = vocal_manager.delete_custom_preset(preset_id)
    if not success:
        raise HTTPException(status_code=400, detail="Cannot delete built-in preset or preset not found.")
    return {"status": "success", "success": True, "deleted_id": preset_id}

@app.post("/api/render-vocal-preview")
async def api_render_vocal_preview(payload: Dict[str, Any] = Body(...)):
    """Synthesizes a short preview phrase with the given vocal timbre settings."""
    text = payload.get("text", "별을 노래하는 마음으로").strip()
    voice_id = payload.get("voice_id") or payload.get("voice", "ko-KR-SunHiNeural")
    pitch_offset = int(payload.get("pitch_offset", payload.get("pitch_hz", 0)))
    rate_offset = int(payload.get("rate_offset", payload.get("rate_pct", 0)))

    try:
        audio_bytes = await vocal_manager.synthesize_audio(
            text=text,
            voice_id=voice_id,
            pitch_offset=pitch_offset,
            rate_offset=rate_offset
        )
        b64_audio = base64.b64encode(audio_bytes).decode("utf-8")
        return {"status": "success", "success": True, "audio_base64": b64_audio}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Vocal synthesis error: {str(e)}")

@app.post("/api/render-vocal")
async def api_render_vocal(payload: Dict[str, Any] = Body(...)):
    """Synthesizes synchronized section-based vocal audio clips for a project."""
    project = payload.get("project")
    if not project or "sections" not in project:
        raise HTTPException(status_code=400, detail="Invalid project data for vocal rendering.")

    preset_id = payload.get("preset_id", "preset_sunhi")
    custom_preset = payload.get("custom_preset")

    if custom_preset:
        preset = custom_preset
    else:
        preset = vocal_manager.get_preset(preset_id)
        if not preset:
            presets = vocal_manager.get_all_presets()
            preset = presets[0] if presets else {
                "id": "preset_sunhi",
                "voice_id": "ko-KR-SunHiNeural",
                "pitch_offset": 0,
                "rate_offset": 0
            }

    try:
        result = await vocal_manager.render_vocal_for_project(project, preset)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Vocal rendering failed: {str(e)}")

    clips = result["clips"]
    errors = result["errors"]

    # Every section with lyrics failed (typically no internet / TTS service unreachable).
    if errors and not clips:
        first_error = errors[0]["error"]
        raise HTTPException(
            status_code=502,
            detail=(
                f"보컬 음성을 생성하지 못했습니다 ({len(errors)}개 섹션 실패). "
                f"edge-tts는 인터넷 연결이 필요합니다. 원인: {first_error}"
            ),
        )

    return {
        "status": "partial" if errors else "success",
        "success": True,
        "partial": bool(errors),
        "preset_id": preset.get("id"),
        "preset_name": preset.get("name"),
        "clips": clips,
        "errors": errors,
    }

@app.get("/api/sing/status")
async def api_sing_status():
    """가사 노래 보컬을 쓸 수 있는지 (필요한 패키지·오프라인 음성 설정)."""
    ok, msg = singing_voice.available()
    return {"available": ok, "message": msg,
            "engine_preference": os.environ.get("LYRICFLOW_SING_TTS", "auto"),
            "offline_model": bool(os.environ.get("LYRICFLOW_SING_TTS_MODEL"))}


@app.post("/api/sing")
async def api_sing(payload: Dict[str, Any] = Body(...)):
    """리드 멜로디에 맞춰 가사를 '부르는' 보컬 클립을 만듭니다 (TTS 음절 + WORLD 음높이·박자 맞춤)."""
    project = payload.get("project")
    version = payload.get("version") or (project or {}).get("active_version") or "A"
    if not project or version not in (project.get("versions") or {}):
        raise HTTPException(status_code=400, detail="Invalid project or version for singing.")
    ok, msg = singing_voice.available()
    if not ok:
        raise HTTPException(status_code=503, detail=msg)
    preset = vocal_manager.get_preset(payload.get("preset_id") or "") if payload.get("preset_id") else None
    if preset and preset.get("voice_id"):
        voice = preset["voice_id"]
    else:
        voice = "ko-KR-InJoonNeural" if project.get("vocal_range") == "male" else "ko-KR-SunHiNeural"
    try:
        result = await singing_voice.sing(project, version, voice=voice)
    except singing_voice.SingingUnavailable as e:
        raise HTTPException(status_code=502, detail=f"가사 보컬을 만들지 못했습니다. {e} (edge-tts는 인터넷이 필요합니다)")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    result["preset_id"] = (preset or {}).get("id")
    return result


if __name__ == "__main__":
    print("Starting LyricFlow AI Server on http://127.0.0.1:8000 ...")
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
