/**
 * LyricFlow AI - Main Application Controller
 * Handles UI interactions, API communications, version switching,
 * timeline synchronization, partial re-generation, and file export.
 */

class LyricFlowApp {
    constructor() {
        this.audioEngine = new AudioEngine();
        this.pianoRoll = null;
        
        this.currentProject = null;
        this.activeVersion = "A";
        this.activeTrackId = "lead";
        this.selectedSection = null;
        
        this.samples = [];
        this.templates = [];
        this.currentTemplate = null;
        this.customPromptData = null;
        this.editingStructureSections = [];
        this.vocalPresets = { built_in: [], custom: [] };

        // 국악 (traditional) mode
        this.gugakOptions = null;
        this.classicalPoems = [];
        this.poetryPilots = [];
        
        this.init();
    }

    async init() {
        // Initialize PianoRoll
        const canvas = document.getElementById("piano-roll-canvas");
        const container = document.getElementById("piano-roll-container");
        this.pianoRoll = new PianoRoll(canvas, container, this.audioEngine);
        
        // Connect audio engine progress callback
        this.audioEngine.onProgress = (beat) => {
            this.pianoRoll.setPlayhead(beat);
            this.updateTimelinePlayhead(beat);
            this.updateTimeDisplay(beat);
        };
        
        this.audioEngine.onEnded = () => {
            this.updatePlayButton(false);
        };
        
        this.pianoRoll.onSeek = (beat) => {
            this.audioEngine.seek(beat);
            this.updateTimelinePlayhead(beat);
            this.updateTimeDisplay(beat);
        };
        
        this.pianoRoll.onNoteChanged = () => {
            this.audioEngine.setProject(this.currentProject, this.activeVersion);
            this.renderLeadSheet();
        };

        this.bindEvents();
        this.bindGugakEvents();
        this.bindFusionEvents();
        await this.loadTemplatesAndPresets();
        await this.loadVocalPresets();
        await this.loadGugakData();
        await this.loadFusionData();
        this.updateGugakModeUI();

        // Start with a classical poem (재탄생 mode by default; fallback: first pop sample)
        if (this.classicalPoems.length > 0) {
            this.loadClassicalPreset(this.classicalPoems[0].id, { silent: true });
            this.generateComposition();
        } else if (this.samples.length > 0) {
            this.applySample(this.samples[0]);
            this.generateComposition();
        }
    }

    bindEvents() {
        this.bindModals();
        // Transport Controls
        document.getElementById("btn-play").addEventListener("click", () => this.togglePlay());
        document.getElementById("btn-stop").addEventListener("click", () => this.stopPlay());
        document.getElementById("btn-rewind").addEventListener("click", () => {
            this.audioEngine.seek(0);
            this.pianoRoll.setPlayhead(0);
        });

        // Version Switcher (tabs are rendered from the project's versions)
        const versionTabs = document.getElementById("version-tabs");
        if (versionTabs) {
            versionTabs.addEventListener("click", (e) => {
                const tab = e.target.closest(".version-tab");
                if (tab) this.switchVersion(tab.dataset.version);
            });
        }

        // Track Selector
        document.querySelectorAll(".track-tab").forEach(tab => {
            tab.addEventListener("click", (e) => {
                const trkId = e.currentTarget.dataset.track;
                this.switchTrack(trkId);
            });
        });

        // Mixer controls (Mute, Solo, Volume)
        ["vocal", "lead", "chords", "bass", "drums", "gugak"].forEach(tId => {
            const muteBtn = document.getElementById(`mute-${tId}`);
            if (muteBtn) {
                muteBtn.addEventListener("click", () => {
                    muteBtn.classList.toggle("bg-red-600");
                    muteBtn.classList.toggle("text-white");
                    const isMuted = muteBtn.classList.contains("bg-red-600");
                    this.audioEngine.setTrackMute(tId, isMuted);
                });
            }

            const soloBtn = document.getElementById(`solo-${tId}`);
            if (soloBtn) {
                soloBtn.addEventListener("click", () => {
                    soloBtn.classList.toggle("bg-amber-500");
                    soloBtn.classList.toggle("text-black");
                    const isSolo = soloBtn.classList.contains("bg-amber-500");
                    this.audioEngine.setTrackSolo(tId, isSolo);
                });
            }

            const volSlider = document.getElementById(`vol-${tId}`);
            if (volSlider) {
                volSlider.addEventListener("input", (e) => {
                    this.audioEngine.setTrackVolume(tId, parseFloat(e.target.value));
                });
            }
        });

        // Vocal Preset Selector
        const selectVocal = document.getElementById("select-vocal-preset");
        if (selectVocal) {
            selectVocal.addEventListener("change", async () => {
                if (this.currentProject) {
                    this.showToast("선택한 보컬 음색으로 오디오를 렌더링 중...", "info");
                    const vocalOk = await this.renderNeuralVocals();
                    if (vocalOk) this.showToast("보컬 음색이 변경되었습니다.", "success");
                }
            });
        }

        // Vocal Tuner Modal Events
        this.bindVocalTunerEvents();

        // Generate Song Button
        document.getElementById("btn-compose").addEventListener("click", () => this.generateComposition());

        // Partial Re-generation Button
        document.getElementById("btn-regenerate-section").addEventListener("click", () => this.regenerateSection());

        // Quick Prompt Chips
        document.querySelectorAll(".prompt-chip").forEach(chip => {
            chip.addEventListener("click", (e) => {
                const promptText = e.currentTarget.dataset.prompt;
                document.getElementById("input-regenerate-prompt").value = promptText;
            });
        });

        // Ghost Notes Toggle
        const ghostToggle = document.getElementById("toggle-ghost-notes");
        if (ghostToggle) {
            ghostToggle.addEventListener("change", (e) => {
                this.pianoRoll.showGhostTracks = e.target.checked;
                this.pianoRoll.render();
            });
        }

        // BPM Change Dynamic Sync
        const inputBpm = document.getElementById("input-bpm");
        if (inputBpm) {
            inputBpm.addEventListener("change", (e) => {
                const newBpm = Math.max(50, Math.min(220, parseInt(e.target.value, 10) || 92));
                this.audioEngine.bpm = newBpm;
                if (this.currentProject) {
                    this.currentProject.bpm = newBpm;
                }
                if (this.audioEngine.isPlaying) {
                    this.audioEngine.seek(this.audioEngine.currentBeat);
                }
            });
        }

        // Export Actions
        document.getElementById("btn-export-midi").addEventListener("click", () => this.exportMidi());
        const btnWav = document.getElementById("btn-export-wav");
        if (btnWav) btnWav.addEventListener("click", () => this.exportWav(true));
        const btnDemo = document.getElementById("btn-export-wav-demo");
        if (btnDemo) btnDemo.addEventListener("click", () => this.exportWav(true));
        const btnMr = document.getElementById("btn-export-wav-mr");
        if (btnMr) btnMr.addEventListener("click", () => this.exportWav(false));
        document.getElementById("btn-save-project").addEventListener("click", () => this.saveProjectJson());
        
        const loadFileInput = document.getElementById("input-load-project");
        if (loadFileInput) {
            loadFileInput.addEventListener("change", (e) => this.loadProjectJson(e));
        }

        // Visual Mood Cards Selection
        document.querySelectorAll(".mood-card").forEach(card => {
            card.addEventListener("click", (e) => {
                const target = e.currentTarget;
                document.querySelectorAll(".mood-card").forEach(c => {
                    c.classList.remove("border-indigo-500/80", "ring-1", "ring-indigo-500");
                    c.classList.add("border-gray-700");
                });
                target.classList.add("border-indigo-500/80", "ring-1", "ring-indigo-500");
                target.classList.remove("border-gray-700");

                if (target.dataset.genre) document.getElementById("select-genre").value = target.dataset.genre;
                if (this.updateGugakModeUI) this.updateGugakModeUI();
                if (target.dataset.mood) document.getElementById("select-mood").value = target.dataset.mood;
                if (target.dataset.bpm) document.getElementById("input-bpm").value = target.dataset.bpm;
                if (target.dataset.key) document.getElementById("select-key").value = target.dataset.key;
                if (target.dataset.scale) document.getElementById("select-scale").value = target.dataset.scale;
            });
        });

        // Live Syllable Counter
        const lyricsInput = document.getElementById("input-lyrics");
        if (lyricsInput) {
            const updateCount = () => {
                const txt = lyricsInput.value;
                let count = 0;
                for (let i = 0; i < txt.length; i++) {
                    const code = txt.charCodeAt(i);
                    if (code >= 0xAC00 && code <= 0xD7A3) count++;
                }
                const countBadge = document.getElementById("text-syllable-count");
                if (countBadge) countBadge.innerText = `총 ${count}음절`;
            };
            lyricsInput.addEventListener("input", updateCount);
            updateCount();
        }

        // Subpanel Mode Switching (Section Regen vs Line Retune)
        const tabSection = document.getElementById("tab-mode-section");
        const tabLine = document.getElementById("tab-mode-line");
        const panelSection = document.getElementById("panel-mode-section");
        const panelLine = document.getElementById("panel-mode-line");

        if (tabSection && tabLine) {
            tabSection.addEventListener("click", () => {
                tabSection.classList.add("bg-amber-600", "text-white", "font-semibold");
                tabSection.classList.remove("text-gray-400");
                tabLine.classList.remove("bg-amber-600", "text-white", "font-semibold");
                tabLine.classList.add("text-gray-400");
                panelSection.classList.remove("hidden");
                panelLine.classList.add("hidden");
            });

            tabLine.addEventListener("click", () => {
                tabLine.classList.add("bg-amber-600", "text-white", "font-semibold");
                tabLine.classList.remove("text-gray-400");
                tabSection.classList.remove("bg-amber-600", "text-white", "font-semibold");
                tabSection.classList.add("text-gray-400");
                panelLine.classList.remove("hidden");
                panelSection.classList.add("hidden");
                this.updateTuneLineSelect();
            });
        }

        // Single-Line Tune Button
        const btnTuneLine = document.getElementById("btn-tune-line");
        if (btnTuneLine) {
            btnTuneLine.addEventListener("click", () => this.tuneSingleLine());
        }

        const selectTuneLine = document.getElementById("select-tune-line");
        if (selectTuneLine) {
            selectTuneLine.addEventListener("change", (e) => {
                const lineIdx = parseInt(e.target.value, 10);
                if (this.selectedSection && this.selectedSection.lines && this.selectedSection.lines[lineIdx]) {
                    document.getElementById("input-tune-new-text").value = this.selectedSection.lines[lineIdx].text;
                }
            });
        }

        // Structure Template Selector
        const structSelect = document.getElementById("select-structure-template");
        if (structSelect) {
            structSelect.addEventListener("change", (e) => {
                this.applyStructureTemplate(e.target.value);
            });
        }

        // Structure Toolbar Buttons
        const btnOpenTplMgr = document.getElementById("btn-open-template-mgr");
        if (btnOpenTplMgr) btnOpenTplMgr.addEventListener("click", () => this.openTemplateManager());

        const btnEditStruct = document.getElementById("btn-edit-structure");
        if (btnEditStruct) btnEditStruct.addEventListener("click", () => this.openStructureEditor());

        const btnSaveAsTpl = document.getElementById("btn-save-as-template");
        if (btnSaveAsTpl) btnSaveAsTpl.addEventListener("click", () => this.quickSaveCurrentStructureAsTemplate());

        // Free-form Prompt Parser Button
        const btnParsePrompt = document.getElementById("btn-parse-free-prompt");
        if (btnParsePrompt) btnParsePrompt.addEventListener("click", () => this.parseFreePrompt());

        // Poetry Metadata Button in Header
        const btnOpenPoetryMeta = document.getElementById("btn-open-poetry-meta");
        if (btnOpenPoetryMeta) btnOpenPoetryMeta.addEventListener("click", () => this.openPoetryMetadataModal());

        // Poetry Pilot Selector in Left Sidebar
        const selectPilot = document.getElementById("select-poetry-pilot");
        if (selectPilot) {
            selectPilot.addEventListener("change", (e) => {
                const val = e.target.value;
                if (!val) return;
                if (val.startsWith("classical:")) this.loadClassicalPreset(val.slice("classical:".length));
                else this.loadPoetryPilot(val);
            });
        }

        // Legacy Preset Sample Selector (if present)
        const sampleSelect = document.getElementById("select-sample");
        if (sampleSelect) {
            sampleSelect.addEventListener("change", (e) => {
                const sampleId = e.target.value;
                const sample = this.samples.find(s => s.id === sampleId);
                if (sample) this.applySample(sample);
            });
        }

        // BPM slider in header
        const bpmInput = document.getElementById("input-bpm");
        if (bpmInput) {
            bpmInput.addEventListener("change", (e) => {
                const newBpm = parseInt(e.target.value, 10);
                if (this.currentProject) {
                    this.currentProject.bpm = newBpm;
                    this.audioEngine.bpm = newBpm;
                }
            });
        }
    }

    bindFusionEvents() {
        document.getElementById("btn-arrange-song")?.addEventListener("click", () => this.arrangeSong());
        document.getElementById("select-lyric-style")?.addEventListener("change", () => {
            // 스타일을 바꾸면 손대지 않은 가사 구성은 새 스타일로 다시 만든다
            const song = document.getElementById("input-song-lyrics");
            if (!song || !song.value.trim() || !this.songLyricsEdited) {
                this.arrangeSong({ quiet: !(song && song.value.trim()) });
            } else {
                this.songLyricsStale = true;
                document.getElementById("fusion-stale-note")?.classList.remove("hidden");
            }
        });
        document.getElementById("input-song-lyrics")?.addEventListener("input", (e) => {
            if (e.isTrusted) this.songLyricsEdited = true;
        });
        document.getElementById("input-lyrics")?.addEventListener("input", (e) => {
            if (!e.isTrusted) return;
            const song = document.getElementById("input-song-lyrics");
            if (song && song.value.trim()) {
                this.songLyricsStale = true;
                document.getElementById("fusion-stale-note")?.classList.remove("hidden");
            }
        });
        document.getElementById("version-cards")?.addEventListener("click", (e) => {
            const btn = e.target.closest("button[data-act]");
            if (btn) this.onVersionCardAction(btn.dataset.act, btn.dataset.version);
        });
    }

    async loadFusionData() {
        try {
            const res = await fetch("/api/fusion/genres");
            if (res.ok) this.fusionGenres = (await res.json()).genres;
        } catch (err) {
            console.error("Failed to load fusion genres:", err);
        }
        this.renderFusionGenreChecks();
    }

    bindGugakEvents() {
        const lyricsInput = document.getElementById("input-lyrics");
        if (lyricsInput) {
            lyricsInput.addEventListener("input", (e) => {
                if (e.isTrusted) { this.pendingTitle = null; this.presetOverrides = null; }
            });
        }
        const genreSel = document.getElementById("select-genre");
        if (genreSel) genreSel.addEventListener("change", () => this.updateGugakModeUI());
        const btnAnalyze = document.getElementById("btn-analyze-poem");
        if (btnAnalyze) btnAnalyze.addEventListener("click", () => this.analyzePoem());
        const vocalMode = document.getElementById("select-vocal-mode");
        if (vocalMode) {
            vocalMode.addEventListener("change", async () => {
                this.updateVocalModeUI();
                if (this.currentProject) {
                    const ok = await this.renderNeuralVocals();
                    const m = this.vocalMode();
                    if (ok) this.showToast(m === "sing" ? "가사를 부르는 보컬로 전환했습니다." :
                        m === "chang" ? "멜로디 가이드 보컬로 전환했습니다." : "시 낭독 음성을 준비했습니다.", "info");
                }
            });
        }
    }

    async loadTemplatesAndPresets() {
        try {
            // 1. Load Structure Templates
            const tplRes = await fetch("/api/templates");
            if (tplRes.ok) {
                this.templates = await tplRes.json();
                this.renderStructureTemplateSelect();
                if (this.templates.length > 0 && !this.currentTemplate) {
                    this.currentTemplate = this.templates[0];
                    this.renderStructureChips();
                }
            }

            // 2. Load Samples
            const res = await fetch("/api/samples");
            if (res.ok) {
                this.samples = await res.json();
                const select = document.getElementById("select-sample");
                if (select) {
                    select.innerHTML = this.samples.map(s => `<option value="${s.id}">${s.title}</option>`).join("");
                }
            }

            // 3. Load 5 Poetry Pilots
            const pilotRes = await fetch("/api/poetry-pilots");
            if (pilotRes.ok) {
                this.poetryPilots = await pilotRes.json();
                this.renderWorksSelect();
            }
        } catch (err) {
            console.error("Failed to load templates or presets:", err);
        }
    }

    renderStructureTemplateSelect() {
        const select = document.getElementById("select-structure-template");
        if (!select) return;

        const poetryTpls = this.templates.filter(t => t.category === "poetry");
        const generalTpls = this.templates.filter(t => t.category === "general");
        const userTpls = this.templates.filter(t => t.category !== "poetry" && t.category !== "general");

        let html = "";
        if (poetryTpls.length > 0) {
            html += `<optgroup label="📖 한국 시 전용 템플릿 (4종)">` +
                poetryTpls.map(t => `<option value="${t.id}">${t.name}</option>`).join("") +
                `</optgroup>`;
        }
        if (generalTpls.length > 0) {
            html += `<optgroup label="🎵 대중음악 표준 구조">` +
                generalTpls.map(t => `<option value="${t.id}">${t.name}</option>`).join("") +
                `</optgroup>`;
        }
        if (userTpls.length > 0) {
            html += `<optgroup label="⭐ 내가 만든 템플릿">` +
                userTpls.map(t => `<option value="${t.id}">${t.name}</option>`).join("") +
                `</optgroup>`;
        }

        select.innerHTML = html;
        if (this.currentTemplate) {
            select.value = this.currentTemplate.id;
        }
    }

    renderStructureChips() {
        const container = document.getElementById("structure-chips-container");
        if (!container || !this.currentTemplate) return;

        const sections = this.currentTemplate.sections || [];
        container.innerHTML = sections.map(sec => {
            const energy = sec.energy || 5;
            const energyBadge = energy >= 8 ? "bg-red-950/80 text-red-300 border-red-800" :
                                (energy >= 5 ? "bg-amber-950/80 text-amber-300 border-amber-800" :
                                "bg-indigo-950/80 text-indigo-300 border-indigo-800");
            const modeBadge = sec.lyric_mode === "spoken" ? " [낭독]" :
                              (sec.lyric_mode === "instrumental" ? " [연주]" :
                              (sec.lyric_mode === "repeat_core_phrase" ? " [후렴반복]" : ""));
            return `<span class="px-2 py-0.5 rounded border ${energyBadge} font-mono" title="${sec.directive || sec.type}">
                ${sec.name} ${sec.bars}마디${modeBadge} (E${energy})
            </span>`;
        }).join(" ");
    }

    async applyStructureTemplate(templateId) {
        const tpl = this.templates.find(t => t.id === templateId);
        if (!tpl) return;

        this.currentTemplate = tpl;
        this.renderStructureChips();

        const lyricsInput = document.getElementById("input-lyrics");
        if (lyricsInput) {
            const currentLyrics = lyricsInput.value.trim();
            // If empty or user confirms replacement
            if (!currentLyrics) {
                try {
                    const res = await fetch(`/api/templates/${templateId}/placeholder`);
                    if (res.ok) {
                        const data = await res.json();
                        lyricsInput.value = data.placeholder_lyrics;
                        lyricsInput.dispatchEvent(new Event("input"));
                    }
                } catch (e) {
                    console.error(e);
                }
            }
        }

        this.showToast(`[${tpl.name}] 곡 구조가 선택되었습니다.`, "info");
    }

    applySample(sample) {
        document.getElementById("input-lyrics").value = sample.lyrics;
        document.getElementById("select-genre").value = sample.genre;
        if (this.updateGugakModeUI) this.updateGugakModeUI();
        document.getElementById("select-mood").value = sample.mood;
        document.getElementById("input-bpm").value = sample.bpm;
        document.getElementById("select-key").value = sample.key;
        document.getElementById("select-scale").value = sample.scale_type;
        document.getElementById("select-vocal-range").value = sample.vocal_range;
    }

    togglePlay() {
        if (this.audioEngine.isPlaying) {
            this.audioEngine.pause();
            this.updatePlayButton(false);
        } else {
            this.ensureSungVocals();
            this.audioEngine.play();
            this.updatePlayButton(true);
        }
    }

    stopPlay() {
        this.audioEngine.stop();
        this.pianoRoll.setPlayhead(0);
        this.updatePlayButton(false);
        this.updateTimelinePlayhead(0);
        this.updateTimeDisplay(0);
    }

    updatePlayButton(isPlaying) {
        const btn = document.getElementById("btn-play");
        if (isPlaying) {
            btn.innerHTML = `<svg class="w-5 h-5 mr-1" fill="currentColor" viewBox="0 0 24 24"><path d="M6 4h4v16H6V4zm8 0h4v16h-4V4z"/></svg> 일시정지`;
            btn.classList.add("bg-amber-600", "hover:bg-amber-500");
            btn.classList.remove("bg-emerald-600", "hover:bg-emerald-500");
        } else {
            btn.innerHTML = `<svg class="w-5 h-5 mr-1" fill="currentColor" viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg> 재생`;
            btn.classList.remove("bg-amber-600", "hover:bg-amber-500");
            btn.classList.add("bg-emerald-600", "hover:bg-emerald-500");
        }
    }

    updateTimeDisplay(beat) {
        const measure = Math.floor(beat / 4) + 1;
        const beatInMeasure = Math.floor(beat % 4) + 1;
        const timeElem = document.getElementById("display-time");
        if (timeElem) {
            timeElem.innerText = `${measure} : ${beatInMeasure}`;
        }
    }

    switchVersion(ver) {
        if (!this.currentProject || !this.currentProject.versions[ver]) return;
        this.activeVersion = ver;
        this.currentProject.active_version = ver;
        this.highlightVersionTab(ver);

        if (this.currentProject.style === "gugak" || this.currentProject.style === "fusion") {
            // Each version has its own tempo and section lengths
            this.applyVersionLayout(this.currentProject, ver);
            const sel = this.selectedSection ? this.selectedSection.name : null;
            this.selectedSection = this.currentProject.sections.find(s => s.name === sel) || null;
            this.audioEngine.stop();
            this.audioEngine.setProject(this.currentProject, this.activeVersion);
            this.pianoRoll.setProject(this.currentProject, this.activeVersion, this.activeTrackId);
            this.renderTimeline();
            this.renderLeadSheet();
            this.updateProjectLabels();
            if (this.vocalMode() !== "chang") this.renderNeuralVocals();
            return;
        }

        this.audioEngine.setProject(this.currentProject, this.activeVersion);
        this.pianoRoll.setActiveVersion(this.activeVersion);
        this.renderLeadSheet();
    }

    highlightVersionTab(ver) {
        document.querySelectorAll(".version-tab").forEach(tab => {
            if (tab.dataset.version === ver) {
                tab.classList.add("bg-indigo-600", "text-white", "font-semibold");
                tab.classList.remove("bg-gray-800", "text-gray-400");
            } else {
                tab.classList.remove("bg-indigo-600", "text-white", "font-semibold");
                tab.classList.add("bg-gray-800", "text-gray-400");
            }
        });
    }

    switchTrack(trackId) {
        this.activeTrackId = trackId;

        document.querySelectorAll(".track-tab").forEach(tab => {
            if (tab.dataset.track === trackId) {
                tab.classList.add("ring-2", "ring-indigo-400", "font-bold");
            } else {
                tab.classList.remove("ring-2", "ring-indigo-400", "font-bold");
            }
        });

        this.pianoRoll.setActiveTrack(trackId);
    }

    async generateComposition() {
        const btn = document.getElementById("btn-compose");
        const origHtml = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = `<svg class="animate-spin -ml-1 mr-2 h-5 w-5 text-white" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg> AI 작곡 및 편곡 생성 중...`;

        const lyrics = document.getElementById("input-lyrics").value;
        const genre = document.getElementById("select-genre").value;
        const mood = document.getElementById("select-mood").value;
        const bpm = parseInt(document.getElementById("input-bpm").value, 10);
        const key = document.getElementById("select-key").value;
        const scaleType = document.getElementById("select-scale").value;
        const vocalRange = document.getElementById("select-vocal-range").value;

        const isGugak = genre === "gugak";
        const isFusion = genre === "fusion";
        const payload = isFusion ? this.collectFusionPayload(lyrics, key, vocalRange) : isGugak ? {
            lyrics,
            genre: "gugak",
            style: "gugak",
            mood,
            key: key || "auto",
            vocal_range: vocalRange,
            title: this.pendingTitle || null,
            ...this.collectGugakChoices(),
        } : {
            lyrics,
            genre,
            mood,
            bpm,
            key: key === "auto" ? "C" : key,
            scale_type: scaleType,
            vocal_range: vocalRange,
            harmony: this.customPromptData ? this.customPromptData.harmony : null,
            template_sections: this.currentTemplate ? this.currentTemplate.sections : null,
        };

        try {
            const res = await fetch("/api/compose", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || "생성에 실패했습니다.");
            }

            this.currentProject = await res.json();
            this.activeVersion = "A";
            this.selectedSection = null;
            this.highlightVersionTab("A");
            this.updateProjectLabels();

            // Update UI title
            const titleElem = document.getElementById("project-title");
            if (titleElem) titleElem.innerText = this.currentProject.title;

            // Update AudioEngine and PianoRoll
            this.audioEngine.setProject(this.currentProject, this.activeVersion);
            this.pianoRoll.setProject(this.currentProject, this.activeVersion, this.activeTrackId);

            // Render Timeline & Lead Sheet
            this.renderTimeline();
            this.renderLeadSheet();
            this.updateRegenerateSectionSelect();

            // Render Neural Vocals synchronized with accompaniment
            const vocalOk = await this.renderNeuralVocals();

            if (this.currentProject.style === "fusion") {
                const first = this.currentProject.versions.A;
                const n = Object.keys(this.currentProject.versions).length;
                this.showToast(`${n}가지 장르 버전을 만들었어요. 추천 1순위: ${first.genre_name} (${first.fit}%) — 오른쪽 '버전 고르기'에서 들어 보세요.`, "success");
            } else if (this.currentProject.style === "gugak") {
                const form = this.currentProject.poem ? this.currentProject.poem.form_name : "시";
                this.showToast(
                    vocalOk
                        ? `[${form}] 정가풍·민요풍·창작국악 세 가지 버전을 만들었습니다. 재생해 보세요!`
                        : `[${form}] 곡은 만들었지만 시 낭독 음성은 생성되지 않았습니다.`,
                    "success"
                );
            } else {
                this.showToast(
                    vocalOk
                        ? "곡 초안(버전 A, B, C)과 AI 보컬이 성공적으로 생성되었습니다!"
                        : "곡 초안(버전 A, B, C)이 생성되었습니다. (가이드 보컬은 생성되지 않았습니다)",
                    "success"
                );
            }

        } catch (err) {
            console.error(err);
            this.showToast(err.message, "error");
        } finally {
            btn.disabled = false;
            btn.innerHTML = origHtml;
        }
    }

    renderTimeline() {
        const container = document.getElementById("timeline-sections");
        if (!container || !this.currentProject) return;

        container.innerHTML = "";
        const sections = this.currentProject.sections || [];
        const totalMeasures = this.currentProject.total_measures || 16;

        sections.forEach((sec, idx) => {
            const widthPct = (sec.measures / totalMeasures) * 100;
            const secBlock = document.createElement("div");
            secBlock.className = `relative cursor-pointer h-10 flex flex-col justify-center items-center px-2 text-xs font-semibold rounded border transition-all ${
                this.selectedSection && this.selectedSection.name === sec.name
                    ? "border-amber-400 bg-indigo-900/60 ring-2 ring-amber-400 text-white"
                    : "border-gray-700 bg-gray-800/80 text-gray-300 hover:bg-gray-700 hover:text-white"
            }`;
            secBlock.style.width = `${widthPct}%`;

            secBlock.innerHTML = `
                <span class="truncate max-w-full">${this.escapeHtml(sec.name)}</span>
                <span class="text-[10px] text-gray-400 font-mono">${sec.measures}마디</span>
            `;
            secBlock.title = `${sec.name} (${sec.measures}마디)`;
            secBlock.classList.add("overflow-hidden", "min-w-0");

            secBlock.addEventListener("click", () => {
                this.selectSection(sec);
                // Seek to section start
                const startBeat = sec.start_measure * 4;
                this.audioEngine.seek(startBeat);
                this.pianoRoll.setPlayhead(startBeat);
            });

            container.appendChild(secBlock);
        });

        // Set default selected section
        if (sections.length > 0 && !this.selectedSection) {
            this.selectSection(sections[0]);
        }
    }

    selectSection(sec) {
        this.selectedSection = sec;
        this.renderTimeline();

        // Update partial regeneration section display
        const selectElem = document.getElementById("select-regenerate-section");
        if (selectElem) {
            selectElem.value = sec.name;
        }

        const infoElem = document.getElementById("text-selected-section-info");
        if (infoElem) {
            infoElem.innerText = `${sec.name} (마디 ${sec.start_measure + 1} ~ ${sec.start_measure + sec.measures})`;
        }

        this.updateTuneLineSelect();
    }

    updateRegenerateSectionSelect() {
        const selectElem = document.getElementById("select-regenerate-section");
        if (!selectElem || !this.currentProject) return;

        selectElem.innerHTML = this.currentProject.sections.map(s => 
            `<option value="${s.name}">${s.name} (${s.measures}마디)</option>`
        ).join("");

        if (this.selectedSection) {
            selectElem.value = this.selectedSection.name;
        }
    }

    updateTimelinePlayhead(beat) {
        const line = document.getElementById("timeline-playhead-line");
        if (!line || !this.currentProject) return;

        const totalBeats = (this.currentProject.total_measures || 16) * 4;
        const pct = Math.min(100, (beat / totalBeats) * 100);
        line.style.left = `${pct}%`;
    }

    async regenerateSection() {
        if (!this.currentProject) {
            this.showToast("먼저 곡을 생성해 주세요.", "warning");
            return;
        }

        const secSelect = document.getElementById("select-regenerate-section");
        const targetSecName = secSelect ? secSelect.value : (this.selectedSection ? this.selectedSection.name : null);
        if (!targetSecName) return;

        const trackSelect = document.getElementById("select-regenerate-track");
        const targetTrack = (trackSelect && trackSelect.value !== "all") ? trackSelect.value : null;

        const promptInput = document.getElementById("input-regenerate-prompt");
        const modifier = promptInput ? promptInput.value.trim() : "";

        const btn = document.getElementById("btn-regenerate-section");
        const origText = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = `<svg class="animate-spin -ml-1 mr-1 h-4 w-4 text-white inline" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg> 재생성 중...`;

        try {
            const res = await fetch("/api/regenerate", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    project: this.currentProject,
                    section_name: targetSecName,
                    track_target: targetTrack,
                    modifier: modifier,
                })
            });

            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || "부분 재생성에 실패했습니다.");
            }

            this.currentProject = await res.json();
            this.audioEngine.setProject(this.currentProject, this.activeVersion);
            this.pianoRoll.setProject(this.currentProject, this.activeVersion, this.activeTrackId);
            this.renderLeadSheet();
            this.renderTimeline();

            const sec = this.currentProject.sections.find(s => s.name === targetSecName);
            if (sec) {
                this.selectSection(sec);
                // Seek to section start and preview
                const startBeat = sec.start_measure * 4;
                this.audioEngine.seek(startBeat);
                this.pianoRoll.setPlayhead(startBeat);
            }

            // Re-render vocals for updated section
            await this.renderNeuralVocals();

            this.showToast(`[${targetSecName}] 구간이 성공적으로 재생성되었습니다!`, "success");

        } catch (err) {
            console.error(err);
            this.showToast(err.message, "error");
        } finally {
            btn.disabled = false;
            btn.innerHTML = origText;
        }
    }

    updateTuneLineSelect() {
        const selectElem = document.getElementById("select-tune-line");
        const inputElem = document.getElementById("input-tune-new-text");
        if (!selectElem || !this.selectedSection) return;

        const lines = this.selectedSection.lines || [];
        if (lines.length === 0) {
            selectElem.innerHTML = `<option value="0">(가사 줄 없음)</option>`;
            if (inputElem) inputElem.value = "";
            return;
        }

        selectElem.innerHTML = lines.map((l, idx) => 
            `<option value="${idx}">줄 ${idx + 1}: ${l.text.slice(0, 16)}...</option>`
        ).join("");

        if (inputElem && lines[0]) {
            inputElem.value = lines[0].text;
        }
    }

    async tuneSingleLine() {
        if (!this.currentProject || !this.selectedSection) {
            this.showToast("선택된 섹션이 없습니다.", "warning");
            return;
        }

        const selectLine = document.getElementById("select-tune-line");
        const lineIdx = selectLine ? parseInt(selectLine.value, 10) : 0;
        const inputNewText = document.getElementById("input-tune-new-text");
        const newText = inputNewText ? inputNewText.value.trim() : "";

        if (!newText) {
            this.showToast("새로운 가사를 입력해 주세요.", "warning");
            return;
        }

        const btn = document.getElementById("btn-tune-line");
        const origText = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = `<svg class="animate-spin -ml-1 mr-1 h-3.5 w-3.5 text-white inline" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg> 멜로디 보정 중...`;

        try {
            const res = await fetch("/api/update-line", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    project: this.currentProject,
                    section_name: this.selectedSection.name,
                    line_index: lineIdx,
                    new_text: newText,
                })
            });

            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || "멜로디 보정에 실패했습니다.");
            }

            this.currentProject = await res.json();
            // Refresh section reference
            this.selectedSection = this.currentProject.sections.find(s => s.name === this.selectedSection.name) || this.currentProject.sections[0];
            
            this.audioEngine.setProject(this.currentProject, this.activeVersion);
            this.pianoRoll.setProject(this.currentProject, this.activeVersion, this.activeTrackId);
            this.renderLeadSheet();
            this.renderTimeline();
            this.updateTuneLineSelect();

            // Seek to line start to preview
            const totalLines = Math.max(1, this.selectedSection.lines.length);
            const measuresPerLine = Math.max(1.0, this.selectedSection.measures / totalLines);
            const tunedLine = this.selectedSection.lines[lineIdx];
            const lineStartBeat = (tunedLine && tunedLine.start_beat !== undefined)
                ? tunedLine.start_beat
                : (this.selectedSection.start_measure + (lineIdx * measuresPerLine)) * 4;
            this.audioEngine.seek(lineStartBeat);
            this.pianoRoll.setPlayhead(lineStartBeat);

            this.showToast(`[${this.selectedSection.name}] 줄 ${lineIdx + 1}의 멜로디가 가사에 맞춰 자동 보정되었습니다!`, "success");
        } catch (err) {
            console.error(err);
            this.showToast(err.message, "error");
        } finally {
            btn.disabled = false;
            btn.innerHTML = origText;
        }
    }

    renderLeadSheet() {
        const container = document.getElementById("leadsheet-content");
        if (!container || !this.currentProject) return;
        if (this.currentProject.style === "fusion") {
            this.renderFusionLeadSheet(container);
            return;
        }
        if (this.currentProject.style === "gugak") {
            this.renderGugakLeadSheet(container);
            return;
        }

        const ver = this.currentProject.versions[this.activeVersion];
        const sheetChords = (ver && ver.sheet_chords) ? ver.sheet_chords : [];
        const sections = this.currentProject.sections || [];

        let html = "";
        sections.forEach(sec => {
            html += `<div class="mb-5 pb-3 border-b border-gray-800">`;
            html += `<div class="flex items-center justify-between mb-2">`;
            html += `<span class="text-xs font-bold text-indigo-400 uppercase tracking-wider px-2 py-0.5 rounded bg-indigo-950/60 border border-indigo-800">${sec.name}</span>`;
            html += `<span class="text-[11px] text-gray-400 font-mono">${sec.measures}마디</span>`;
            html += `</div>`;

            // Display chords for this section
            const secChords = sheetChords.filter(c => c.section === sec.name);
            if (secChords.length > 0) {
                html += `<div class="flex flex-wrap gap-1 mb-2">`;
                secChords.forEach(c => {
                    html += `<div class="px-2 py-1 rounded bg-gray-800 border border-gray-700 text-xs font-bold text-amber-300 font-mono">
                        <span class="text-[9px] text-gray-500 font-normal mr-1">M${c.measure}</span>${c.chord}
                    </div>`;
                });
                html += `</div>`;
            }

            // Display lyrics
            if (sec.lines && sec.lines.length > 0) {
                html += `<div class="space-y-1 text-sm text-gray-200">`;
                sec.lines.forEach(line => {
                    html += `<div class="leading-relaxed hover:text-white">${line.text}</div>`;
                });
                html += `</div>`;
            } else {
                html += `<div class="text-xs text-gray-500 italic">(연주 구간)</div>`;
            }

            html += `</div>`;
        });

        container.innerHTML = html;
    }

    async exportMidi() {
        if (!this.currentProject) {
            this.showToast("먼저 곡을 생성해 주세요.", "warning");
            return;
        }

        try {
            const res = await fetch("/api/export-midi", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    project: this.currentProject,
                    version: this.activeVersion,
                })
            });

            if (!res.ok) throw new Error("MIDI 다운로드 실패");

            const blob = await res.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = `${this.currentProject.title}_Ver${this.activeVersion}.mid`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);

            this.showToast("표준 MIDI 파일(.mid) 다운로드가 완료되었습니다.", "success");
        } catch (err) {
            console.error(err);
            this.showToast("MIDI 내보내기 중 오류가 발생했습니다.", "error");
        }
    }

    async exportWav() {
        if (!this.currentProject) {
            this.showToast("먼저 곡을 생성해 주세요.", "warning");
            return;
        }

        const btn = document.getElementById(includeVocal ? "btn-export-wav-demo" : "btn-export-wav-mr") || document.getElementById("btn-export-wav");
        const origText = btn ? btn.innerHTML : "";
        if (btn) {
            btn.disabled = true;
            btn.innerHTML = `<svg class="animate-spin -ml-1 mr-1 h-3.5 w-3.5 text-white inline" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg> 렌더링 중...`;
        }

        try {
            const wavBlob = await this.audioEngine.renderWav(includeVocal);
            if (!wavBlob) throw new Error("오디오 렌더링 실패");

            const url = window.URL.createObjectURL(wavBlob);
            const a = document.createElement("a");
            a.href = url;
            const suffix = includeVocal ? "Demo_Vocal" : "MR_Instrumental";
            a.download = `${this.currentProject.title}_Ver${this.activeVersion}_${suffix}.wav`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);

            if (includeVocal) {
                this.showToast("보컬 포함 데모 WAV를 다운로드했습니다. (안내: 가사 전달 검토용 AI 가이드 보컬이며 최종 가창 보컬이 아닙니다.)", "info");
            } else {
                this.showToast("보컬을 제외한 순수 반주(MR) WAV 다운로드가 완료되었습니다!", "success");
            }
        } catch (err) {
            console.error(err);
            this.showToast("오디오 렌더링 중 오류가 발생했습니다.", "error");
        } finally {
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = origText;
            }
        }
    }

    saveProjectJson() {
        if (!this.currentProject) {
            this.showToast("저장할 프로젝트가 없습니다.", "warning");
            return;
        }

        const jsonStr = JSON.stringify(this.currentProject, null, 2);
        const blob = new Blob([jsonStr], { type: "application/json" });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${this.currentProject.title}.lyricflow.json`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);

        this.showToast("프로젝트 JSON 파일이 저장되었습니다.", "success");
    }

    loadProjectJson(event) {
        const file = event.target.files[0];
        if (!file) return;

        const reader = new FileReader();
        reader.onload = (e) => {
            try {
                const project = JSON.parse(e.target.result);
                this.currentProject = project;
                this.activeVersion = project.active_version || "A";

                document.getElementById("project-title").innerText = project.title;
                document.getElementById("input-bpm").value = project.bpm;
                document.getElementById("select-key").value = project.style === "gugak" ? "auto" : project.key;
                document.getElementById("select-genre").value = project.genre;
                if (this.updateGugakModeUI) this.updateGugakModeUI();
                document.getElementById("select-mood").value = project.mood;
                this.selectedSection = null;
                this.highlightVersionTab(this.activeVersion);
                this.updateGugakModeUI();
                this.updateProjectLabels();

                this.audioEngine.setProject(project, this.activeVersion);
                this.pianoRoll.setProject(project, this.activeVersion, this.activeTrackId);
                this.renderTimeline();
                this.renderLeadSheet();
                this.updateRegenerateSectionSelect();

                this.showToast("프로젝트를 성공적으로 불러왔습니다.", "success");
            } catch (err) {
                console.error(err);
                this.showToast("유효하지 않은 프로젝트 파일입니다.", "error");
            }
        };
        reader.readAsText(file);
    }

    bindModals() {
        // Start Mode Buttons
        const btnModeLyrics = document.getElementById("btn-mode-lyrics");
        const btnModeAuto = document.getElementById("btn-mode-auto");
        const btnModeMelody = document.getElementById("btn-mode-melody");

        if (btnModeLyrics) {
            btnModeLyrics.addEventListener("click", () => {
                document.getElementById("input-lyrics").focus();
            });
        }

        if (btnModeAuto) {
            btnModeAuto.addEventListener("click", () => {
                this.openAutoModal();
            });
        }

        if (btnModeMelody) {
            btnModeMelody.addEventListener("click", () => {
                this.showToast("🎵 허밍/오디오 업로드 모드: 샘플 프리셋에서 멜로디를 선택하거나 피아노롤에 직접 노트를 그려보세요!", "info");
            });
        }

        // Auto Modal
        const btnCloseAuto = document.getElementById("btn-close-auto");
        const btnCancelAuto = document.getElementById("btn-cancel-auto");
        const btnRunAutoGen = document.getElementById("btn-run-auto-gen");
        const btnApplyAuto = document.getElementById("btn-apply-auto");

        if (btnCloseAuto) btnCloseAuto.addEventListener("click", () => this.closeAutoModal());
        if (btnCancelAuto) btnCancelAuto.addEventListener("click", () => this.closeAutoModal());
        if (btnRunAutoGen) btnRunAutoGen.addEventListener("click", () => this.runAutoGenerationPreview());
        if (btnApplyAuto) btnApplyAuto.addEventListener("click", () => this.applyAutoGeneration());

        document.querySelectorAll(".kw-preset-chip").forEach(chip => {
            chip.addEventListener("click", (e) => {
                document.getElementById("input-auto-keywords").value = e.currentTarget.dataset.kw;
                this.runAutoGenerationPreview();
            });
        });

        // Smoother Modal
        const btnOpenSmoother = document.getElementById("btn-open-smoother");
        const btnCloseSmoother = document.getElementById("btn-close-smoother");
        const btnCancelSmoother = document.getElementById("btn-smoother-cancel");
        const btnApplySmoother = document.getElementById("btn-smoother-apply");
        const btnResyncSmoother = document.getElementById("btn-smoother-resync");
        const btnRevertSmoother = document.getElementById("btn-smoother-revert");

        if (btnOpenSmoother) btnOpenSmoother.addEventListener("click", () => this.openSmootherModal());
        if (btnCloseSmoother) btnCloseSmoother.addEventListener("click", () => this.closeSmootherModal());
        if (btnCancelSmoother) btnCancelSmoother.addEventListener("click", () => this.closeSmootherModal());
        if (btnApplySmoother) btnApplySmoother.addEventListener("click", () => this.applySmootherProposal(false));
        if (btnResyncSmoother) btnResyncSmoother.addEventListener("click", () => this.applySmootherProposal(true));
        if (btnRevertSmoother) {
            btnRevertSmoother.addEventListener("click", () => {
                if (this.origUnsmoothedLyrics) {
                    document.getElementById("input-lyrics").value = this.origUnsmoothedLyrics;
                    this.closeSmootherModal();
                    this.showToast("원래 가사로 복원되었습니다.", "info");
                }
            });
        }

        // Smoother Tabs
        document.querySelectorAll(".smoother-tab").forEach(tab => {
            tab.addEventListener("click", (e) => {
                const type = e.currentTarget.dataset.type;
                this.activeSmootherType = type;
                document.querySelectorAll(".smoother-tab").forEach(t => {
                    if (t.dataset.type === type) {
                        t.classList.add("bg-indigo-600", "text-white", "font-semibold");
                        t.classList.remove("bg-gray-800", "text-gray-300");
                    } else {
                        t.classList.remove("bg-indigo-600", "text-white", "font-semibold");
                        t.classList.add("bg-gray-800", "text-gray-300");
                    }
                });
                this.renderSmootherLines();
            });
        });

        // Structure Editor Modal
        const btnCloseStruct = document.getElementById("btn-close-struct-editor");
        if (btnCloseStruct) btnCloseStruct.addEventListener("click", () => this.closeStructureEditor());
        const btnAddSec = document.getElementById("btn-struct-add-section");
        if (btnAddSec) btnAddSec.addEventListener("click", () => this.addStructureSection());
        const btnApplyStruct = document.getElementById("btn-struct-apply");
        if (btnApplyStruct) btnApplyStruct.addEventListener("click", () => this.applyStructureToCurrentSong());
        const btnSaveCustom = document.getElementById("btn-struct-save-as-custom");
        if (btnSaveCustom) btnSaveCustom.addEventListener("click", () => this.saveStructureAsCustom());

        // Template Manager Modal
        const btnCloseTplMgr = document.getElementById("btn-close-template-mgr");
        if (btnCloseTplMgr) btnCloseTplMgr.addEventListener("click", () => this.closeTemplateManager());
        const btnCancelTplMgr = document.getElementById("btn-cancel-tpl-mgr");
        if (btnCancelTplMgr) btnCancelTplMgr.addEventListener("click", () => this.closeTemplateManager());
        const btnExportJson = document.getElementById("btn-export-tpl-json");
        if (btnExportJson) btnExportJson.addEventListener("click", () => this.exportTemplatesJson());
        const inputImportJson = document.getElementById("input-import-tpl-json");
        if (inputImportJson) inputImportJson.addEventListener("change", (e) => this.importTemplatesJson(e));

        document.querySelectorAll(".tpl-filter-tab").forEach(tab => {
            tab.addEventListener("click", (e) => {
                const cat = e.currentTarget.dataset.cat;
                document.querySelectorAll(".tpl-filter-tab").forEach(t => {
                    t.className = "tpl-filter-tab px-3 py-1 rounded-md bg-gray-800 text-gray-400 hover:text-white";
                });
                e.currentTarget.className = "tpl-filter-tab px-3 py-1 rounded-md bg-indigo-600 text-white font-semibold";
                this.renderTemplateManagerList(cat);
            });
        });

        // Poetry Metadata Modal
        const btnClosePoetry = document.getElementById("btn-close-poetry-meta");
        if (btnClosePoetry) btnClosePoetry.addEventListener("click", () => this.closePoetryMetadataModal());
        const btnCancelPoetry = document.getElementById("btn-cancel-poetry-meta");
        if (btnCancelPoetry) btnCancelPoetry.addEventListener("click", () => this.closePoetryMetadataModal());

        // Checklist Inputs
        [
            "input-meta-source", "input-meta-death-year", "select-meta-usage-scope",
            "select-meta-permission", "select-meta-published", "select-meta-visibility",
            "chk-meta-full-poem", "input-poem-title", "input-poet-name",
            "input-poem-origin", "input-poem-background", "input-poem-adapted-by"
        ].forEach(id => {
            const el = document.getElementById(id);
            if (el) {
                el.addEventListener("input", () => this.updatePoetryCreditsPreview());
                el.addEventListener("change", () => this.updatePoetryCreditsPreview());
            }
        });

        // YouTube Package Tabs
        document.querySelectorAll(".yt-pkg-tab").forEach(tab => {
            tab.addEventListener("click", (e) => {
                const tabKey = e.currentTarget.dataset.tab;
                this.switchYoutubePackageTab(tabKey);
            });
        });

        // Copy Buttons
        const btnCopyCredit = document.getElementById("btn-copy-youtube-credit");
        if (btnCopyCredit) btnCopyCredit.addEventListener("click", () => this.copyYoutubeCreditsToClipboard());
        const btnCopySubs = document.getElementById("btn-copy-youtube-subtitles");
        if (btnCopySubs) btnCopySubs.addEventListener("click", () => this.copyYoutubeSubtitlesToClipboard());
        const btnCopyShorts = document.getElementById("btn-copy-youtube-shorts");
        if (btnCopyShorts) btnCopyShorts.addEventListener("click", () => this.copyYoutubeShortsToClipboard());
        const btnCopyThumbs = document.getElementById("btn-copy-youtube-thumbnails");
        if (btnCopyThumbs) btnCopyThumbs.addEventListener("click", () => this.copyYoutubeThumbnailsToClipboard());
        const btnCopyComms = document.getElementById("btn-copy-youtube-comments");
        if (btnCopyComms) btnCopyComms.addEventListener("click", () => this.copyYoutubeCommentsToClipboard());

    }

    openAutoModal() {
        const modal = document.getElementById("modal-auto");
        if (modal) modal.classList.remove("hidden");
    }

    closeAutoModal() {
        const modal = document.getElementById("modal-auto");
        if (modal) modal.classList.add("hidden");
    }

    async runAutoGenerationPreview() {
        const input = document.getElementById("input-auto-keywords");
        const promptText = input ? input.value.trim() : "";
        if (!promptText) {
            this.showToast("키워드를 입력해 주세요.", "warning");
            return;
        }

        const btn = document.getElementById("btn-run-auto-gen");
        const origText = btn ? btn.innerHTML : "생성";
        if (btn) {
            btn.disabled = true;
            btn.innerHTML = `<svg class="animate-spin -ml-1 mr-1 h-3.5 w-3.5 text-white inline" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg> 생성 중...`;
        }

        try {
            const res = await fetch("/api/auto-generate", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ keywords: promptText, prompt: promptText })
            });

            if (!res.ok) throw new Error("자동 생성 실패");
            const data = await res.json();
            this.autoPreviewData = data;

            // Render Preview elements (기획안 4.2)
            const genreBadge = document.getElementById("preview-chosen-genre");
            if (genreBadge) {
                genreBadge.innerText = `${data.settings.genre} · ${data.settings.bpm} BPM`;
            }

            // Render 3 title candidates
            const titlesContainer = document.getElementById("preview-titles");
            if (titlesContainer && data.title_candidates) {
                titlesContainer.innerHTML = data.title_candidates.map((t, i) => {
                    const isSelected = (t === data.chosen_title || i === 0);
                    const cls = isSelected 
                        ? "px-2 py-0.5 rounded bg-indigo-900/90 text-amber-300 border border-indigo-600 font-bold cursor-pointer"
                        : "px-2 py-0.5 rounded bg-gray-800 text-gray-300 border border-gray-700 hover:text-white cursor-pointer";
                    return `<span class="title-candidate-chip ${cls}" data-title="${t}">${t}</span>`;
                }).join(" ");

                titlesContainer.querySelectorAll(".title-candidate-chip").forEach(chip => {
                    chip.addEventListener("click", (e) => {
                        this.autoPreviewData.chosen_title = e.currentTarget.dataset.title;
                        titlesContainer.querySelectorAll(".title-candidate-chip").forEach(c => {
                            c.className = "title-candidate-chip px-2 py-0.5 rounded bg-gray-800 text-gray-300 border border-gray-700 hover:text-white cursor-pointer";
                        });
                        e.currentTarget.className = "title-candidate-chip px-2 py-0.5 rounded bg-indigo-900/90 text-amber-300 border border-indigo-600 font-bold cursor-pointer";
                    });
                });
            }

            // Render settings badges
            const moodEl = document.getElementById("preview-mood");
            if (moodEl) moodEl.innerText = data.settings.mood;

            const bpmEl = document.getElementById("preview-bpm");
            if (bpmEl) bpmEl.innerText = `${data.settings.bpm} BPM`;

            const vocalEl = document.getElementById("preview-vocal");
            if (vocalEl) {
                const vText = data.settings.vocal === "female" ? "여성" : (data.settings.vocal === "male" ? "남성" : "연주곡");
                vocalEl.innerText = vText;
            }

            const instEl = document.getElementById("preview-inst");
            if (instEl) {
                instEl.innerText = (data.settings.instruments || []).join(", ") || "-";
            }

            // Render lyrics preview
            const lyricsPre = document.getElementById("preview-lyrics-text");
            if (lyricsPre) {
                lyricsPre.innerText = data.formatted_lyrics || "";
            }

            this.showToast("키워드 기반 곡 초안이 생성되었습니다. '에디터에 적용'을 눌러주세요.", "info");

        } catch (err) {
            console.error(err);
            this.showToast("키워드 자동 생성 중 오류가 발생했습니다.", "error");
        } finally {
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = origText;
            }
        }
    }

    async applyAutoGeneration() {
        if (!this.autoPreviewData) {
            await this.runAutoGenerationPreview();
            if (!this.autoPreviewData) return;
        }

        const data = this.autoPreviewData;
        const lyricsText = data.formatted_lyrics || "";

        // Fill UI fields
        document.getElementById("input-lyrics").value = lyricsText;
        document.getElementById("select-genre").value = data.settings.app_genre_id || data.genre;
        if (this.updateGugakModeUI) this.updateGugakModeUI();
        document.getElementById("select-mood").value = data.settings.app_mood_id || data.mood;
        document.getElementById("input-bpm").value = data.settings.bpm;
        document.getElementById("select-key").value = data.settings.key;
        document.getElementById("select-scale").value = data.settings.scale_type;
        document.getElementById("select-vocal-range").value = data.settings.vocal;

        const projTitleEl = document.getElementById("project-title");
        if (projTitleEl && data.chosen_title) {
            projTitleEl.innerText = data.chosen_title;
        }

        // Trigger live count
        const lyricsInput = document.getElementById("input-lyrics");
        if (lyricsInput) lyricsInput.dispatchEvent(new Event("input"));

        this.closeAutoModal();
        this.showToast(`'${data.chosen_title}' 가사 및 편곡 설정이 에디터에 적용되었습니다!`, "success");

        // Auto-trigger composition
        await this.generateComposition();
    }

    async openSmootherModal() {
        const lyrics = document.getElementById("input-lyrics").value.trim();
        if (!lyrics) {
            this.showToast("먼저 가사를 입력해 주세요.", "warning");
            return;
        }

        this.origUnsmoothedLyrics = lyrics;
        this.activeSmootherType = "original_kept";

        try {
            const res = await fetch("/api/smooth-lyrics", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ lyrics })
            });

            if (!res.ok) throw new Error("가사 다듬기 분석 실패");
            this.smootherData = await res.json();

            const badge = document.getElementById("smoother-issue-badge");
            if (badge) {
                badge.innerText = `총 ${this.smootherData.total_issues}개 개선 포인트 발견`;
                badge.className = this.smootherData.total_issues > 0 ? "text-[11px] text-amber-400 font-bold" : "text-[11px] text-emerald-400 font-bold";
            }

            this.renderSmootherLines();
            document.getElementById("modal-smoother").classList.remove("hidden");
        } catch (err) {
            console.error(err);
            this.showToast("가사 다듬기 분석 중 오류가 발생했습니다.", "error");
        }
    }

    closeSmootherModal() {
        const modal = document.getElementById("modal-smoother");
        if (modal) modal.classList.add("hidden");
    }

    renderSmootherLines() {
        const container = document.getElementById("smoother-lines-list");
        if (!container || !this.smootherData) return;

        const type = this.activeSmootherType || "original_kept";
        let html = "";

        this.smootherData.lines.forEach((lineItem, idx) => {
            if (lineItem.is_tag) {
                html += `<div class="py-1 text-xs font-bold text-indigo-400 border-b border-gray-800 uppercase">${lineItem.text}</div>`;
                return;
            }

            const sug = lineItem.suggestions[type];
            const hasIssue = lineItem.issues && lineItem.issues.length > 0;
            let badgesHtml = "";
            if (hasIssue) {
                badgesHtml = lineItem.issues.map(iss => {
                    const isCrit = iss.includes("과다") || iss.includes("호흡");
                    const cls = isCrit ? "bg-red-900/60 text-red-300 border-red-700/60" : "bg-amber-900/60 text-amber-300 border-amber-700/60";
                    return `<span class="px-1.5 py-0.5 rounded text-[10px] font-bold border ${cls}">${iss}</span>`;
                }).join(" ");
            } else {
                badgesHtml = `<span class="px-1.5 py-0.5 rounded bg-emerald-900/60 text-emerald-300 border border-emerald-700/60 text-[10px]">양호 (${lineItem.syllables}자)</span>`;
            }

            const rationaleText = sug.rationale || sug.reason || "자연스러운 운율에 맞춰 조율했습니다.";
            const origText = lineItem.original || lineItem.text;

            html += `
                <div class="p-2.5 rounded-xl border ${hasIssue ? 'border-amber-500/40 bg-gray-900/90' : 'border-gray-800 bg-gray-950/60'} text-xs flex items-start space-x-3">
                    <input type="checkbox" data-line-idx="${idx}" checked class="smoother-line-check mt-1 rounded bg-gray-800 border-gray-700 text-indigo-600 focus:ring-0">
                    <div class="flex-1 space-y-1">
                        <div class="flex items-center justify-between">
                            <span class="text-gray-400 font-medium">원문: <span class="text-gray-200">${origText}</span></span>
                            <div class="flex items-center space-x-1">${badgesHtml}</div>
                        </div>
                        <div class="flex items-center space-x-2 text-indigo-300 font-semibold bg-indigo-950/50 px-2 py-1 rounded border border-indigo-800/60">
                            <span>제안:</span>
                            <span class="text-white">${sug.text}</span>
                            <span class="text-[10px] text-indigo-400 font-mono">(${sug.syllables}자)</span>
                        </div>
                        <div class="text-[11px] text-gray-400 flex items-center space-x-1">
                            <span class="text-amber-400">💡</span>
                            <span>${rationaleText}</span>
                        </div>
                    </div>
                </div>
            `;
        });

        container.innerHTML = html;
    }

    async applySmootherProposal(resyncMelody = false) {
        if (!this.smootherData) return;
        const type = this.activeSmootherType || "original_kept";

        const checks = document.querySelectorAll(".smoother-line-check");
        const acceptedIndices = new Set();
        checks.forEach(c => {
            if (c.checked) acceptedIndices.add(parseInt(c.dataset.lineIdx, 10));
        });

        let newLines = [];
        this.smootherData.lines.forEach((lineItem, idx) => {
            if (lineItem.is_tag) {
                newLines.push(lineItem.text);
            } else if (acceptedIndices.has(idx)) {
                newLines.push(lineItem.suggestions[type].text);
            } else {
                newLines.push(lineItem.text);
            }
        });

        const newLyrics = newLines.join("\n");
        const lyricsInput = document.getElementById("input-lyrics");
        if (lyricsInput) {
            lyricsInput.value = newLyrics;
            lyricsInput.dispatchEvent(new Event("input"));
        }

        this.closeSmootherModal();

        if (resyncMelody && this.currentProject) {
            try {
                this.showToast("🔄 가사 변경에 맞춰 멜로디 노트를 재싱크하는 중...", "info");
                const res = await fetch("/api/resync-melody", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        project: this.currentProject,
                        new_lyrics: newLyrics,
                        active_version: this.activeVersion
                    })
                });
                if (res.ok) {
                    this.currentProject = await res.json();
                    this.selectedSection = null;
                    this.audioEngine.setProject(this.currentProject, this.activeVersion);
                    this.pianoRoll.setProject(this.currentProject, this.activeVersion, this.activeTrackId);
                    this.renderLeadSheet();
                    this.renderTimeline();
                    this.updateRegenerateSectionSelect();
                    const vocalOk = await this.renderNeuralVocals();
                    this.showToast(
                        vocalOk
                            ? "✨ 가사가 적용되고 멜로디 노트 및 보컬이 새 음절에 재싱크되었습니다!"
                            : "✨ 가사가 적용되고 멜로디 노트가 새 음절에 재싱크되었습니다. (보컬은 갱신되지 않았습니다)",
                        "success"
                    );
                    return;
                }
            } catch (err) {
                console.error("Resync failed:", err);
            }
        }

        this.showToast("✨ 매끄럽게 다듬어진 가사가 성공적으로 적용되었습니다!", "success");
    }

    // ------------------------------------------------------------------------
    // Structure Editor Methods (곡 구조 편집 모달)
    // ------------------------------------------------------------------------
    openStructureEditor() {
        const modal = document.getElementById("modal-structure-editor");
        if (!modal) return;

        // Initialize editing sections from current template or default
        if (this.currentTemplate && this.currentTemplate.sections) {
            this.editingStructureSections = JSON.parse(JSON.stringify(this.currentTemplate.sections));
        } else {
            this.editingStructureSections = [
                { id: "sec_1", name: "Intro", type: "Intro", bars: 4, energy: 1, lyric_mode: "instrumental", directive: "" },
                { id: "sec_2", name: "Verse 1", type: "Verse", bars: 8, energy: 3, lyric_mode: "preserve", directive: "" },
                { id: "sec_3", name: "Chorus", type: "Chorus", bars: 8, energy: 8, lyric_mode: "repeat_core_phrase", directive: "" },
                { id: "sec_4", name: "Outro", type: "Outro", bars: 4, energy: 2, lyric_mode: "instrumental", directive: "" }
            ];
        }

        this.renderStructureEditorRows();
        modal.classList.remove("hidden");
    }

    closeStructureEditor() {
        const modal = document.getElementById("modal-structure-editor");
        if (modal) modal.classList.add("hidden");
    }

    renderStructureEditorRows() {
        const container = document.getElementById("struct-editor-section-list");
        if (!container) return;

        container.innerHTML = this.editingStructureSections.map((sec, idx) => `
            <div class="p-2.5 rounded-xl border border-gray-800 bg-gray-900/80 flex flex-col md:flex-row md:items-center justify-between gap-2 text-xs">
                <div class="flex items-center space-x-2">
                    <span class="text-gray-500 font-mono text-[10px] w-4">${idx + 1}</span>
                    <div class="flex flex-col space-y-0.5">
                        <button onclick="app.moveStructureSection(${idx}, -1)" class="text-gray-400 hover:text-white text-[9px] leading-none">▲</button>
                        <button onclick="app.moveStructureSection(${idx}, 1)" class="text-gray-400 hover:text-white text-[9px] leading-none">▼</button>
                    </div>
                    <input type="text" value="${sec.name}" onchange="app.updateSectionField(${idx}, 'name', this.value)" class="w-24 bg-studio-950 border border-gray-700 rounded px-2 py-1 text-white font-bold">
                    <select onchange="app.updateSectionField(${idx}, 'type', this.value)" class="bg-studio-950 border border-gray-700 rounded px-1.5 py-1 text-indigo-300">
                        ${["Intro", "Verse", "PreChorus", "Chorus", "Bridge", "Interlude", "FinalChorus", "SpokenIntro", "SpokenOutro", "Outro"].map(t =>
                            `<option value="${t}" ${sec.type === t ? 'selected' : ''}>${t}</option>`
                        ).join("")}
                    </select>
                </div>

                <div class="flex items-center space-x-2 flex-wrap">
                    <div class="flex items-center space-x-1">
                        <span class="text-gray-400 text-[10px]">마디:</span>
                        <select onchange="app.updateSectionField(${idx}, 'bars', parseInt(this.value, 10))" class="bg-studio-950 border border-gray-700 rounded px-1.5 py-1 text-amber-300 font-mono">
                            ${[4, 8, 12, 16].map(b => `<option value="${b}" ${sec.bars === b ? 'selected' : ''}>${b}마디</option>`).join("")}
                        </select>
                    </div>

                    <div class="flex items-center space-x-1">
                        <span class="text-gray-400 text-[10px]">에너지:</span>
                        <input type="range" min="1" max="10" value="${sec.energy || 5}" oninput="app.updateSectionField(${idx}, 'energy', parseInt(this.value, 10)); this.nextElementSibling.innerText = this.value;" class="w-16 accent-indigo-500">
                        <span class="text-[10px] font-mono text-indigo-300 w-3">${sec.energy || 5}</span>
                    </div>

                    <div class="flex items-center space-x-1">
                        <span class="text-gray-400 text-[10px]">가사모드:</span>
                        <select onchange="app.updateSectionField(${idx}, 'lyric_mode', this.value)" class="bg-studio-950 border border-gray-700 rounded px-1.5 py-1 text-emerald-300">
                            <option value="preserve" ${sec.lyric_mode === 'preserve' ? 'selected' : ''}>원문 보존</option>
                            <option value="repeat_core_phrase" ${sec.lyric_mode === 'repeat_core_phrase' ? 'selected' : ''}>후렴 반복</option>
                            <option value="spoken" ${sec.lyric_mode === 'spoken' ? 'selected' : ''}>낭독/해설</option>
                            <option value="general" ${sec.lyric_mode === 'general' ? 'selected' : ''}>일반 가창</option>
                            <option value="instrumental" ${sec.lyric_mode === 'instrumental' ? 'selected' : ''}>연주 (보컬無)</option>
                        </select>
                    </div>

                    <button onclick="app.removeStructureSection(${idx})" class="p-1 rounded text-red-400 hover:text-red-300 hover:bg-red-950/50" title="삭제">✕</button>
                </div>
            </div>
        `).join("");
    }

    updateSectionField(idx, field, val) {
        if (this.editingStructureSections[idx]) {
            this.editingStructureSections[idx][field] = val;
        }
    }

    addStructureSection() {
        const count = this.editingStructureSections.length + 1;
        this.editingStructureSections.push({
            id: `sec_${Date.now()}`,
            name: `Verse ${count}`,
            type: "Verse",
            bars: 8,
            energy: 5,
            lyric_mode: "general",
            directive: ""
        });
        this.renderStructureEditorRows();
    }

    removeStructureSection(idx) {
        if (this.editingStructureSections.length <= 1) {
            this.showToast("최소 1개 이상의 섹션이 필요합니다.", "warning");
            return;
        }
        this.editingStructureSections.splice(idx, 1);
        this.renderStructureEditorRows();
    }

    moveStructureSection(idx, direction) {
        const target = idx + direction;
        if (target < 0 || target >= this.editingStructureSections.length) return;
        const temp = this.editingStructureSections[idx];
        this.editingStructureSections[idx] = this.editingStructureSections[target];
        this.editingStructureSections[target] = temp;
        this.renderStructureEditorRows();
    }

    async applyStructureToCurrentSong() {
        if (!this.currentTemplate) {
            this.currentTemplate = {
                id: "custom_current",
                name: "사용자 편집 구조",
                category: "user",
                sections: []
            };
        }
        this.currentTemplate.sections = JSON.parse(JSON.stringify(this.editingStructureSections));
        this.renderStructureChips();
        this.closeStructureEditor();

        // If lyrics input is empty, scaffold structure tags
        const lyricsInput = document.getElementById("input-lyrics");
        if (lyricsInput && !lyricsInput.value.trim()) {
            const scaffold = this.currentTemplate.sections.map(s => `[${s.name}]\n${s.lyric_mode === 'instrumental' ? '(연주)' : (s.lyric_mode === 'spoken' ? '(시 낭독)' : '가사를 입력하세요')}`).join("\n\n");
            lyricsInput.value = scaffold;
            lyricsInput.dispatchEvent(new Event("input"));
        }

        this.showToast("곡 구조가 현재 작업에 성공적으로 적용되었습니다!", "success");
    }

    async saveStructureAsCustom() {
        const name = prompt("저장할 템플릿의 이름을 입력하세요:", `${this.currentTemplate ? this.currentTemplate.name : '곡 구조'} (커스텀)`);
        if (!name || !name.trim()) return;

        try {
            const res = await fetch("/api/templates", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    name: name.trim(),
                    category: "user",
                    description: "사용자가 편집하여 저장한 곡 구조 템플릿",
                    sections: this.editingStructureSections
                })
            });

            if (!res.ok) throw new Error("템플릿 저장 실패");
            const newTpl = await res.json();
            await this.loadTemplatesAndPresets();
            this.applyStructureTemplate(newTpl.id);
            this.closeStructureEditor();
            this.showToast(`'${newTpl.name}' 템플릿이 성공적으로 저장되었습니다!`, "success");
        } catch (err) {
            console.error(err);
            this.showToast("템플릿 저장 중 오류가 발생했습니다.", "error");
        }
    }

    async quickSaveCurrentStructureAsTemplate() {
        if (!this.currentProject && !this.currentTemplate) {
            this.showToast("먼저 곡 구조를 선택하거나 생성해 주세요.", "warning");
            return;
        }
        this.openStructureEditor();
    }

    // ------------------------------------------------------------------------
    // Template Manager Methods (템플릿 보관함)
    // ------------------------------------------------------------------------
    openTemplateManager() {
        const modal = document.getElementById("modal-template-manager");
        if (!modal) return;
        this.renderTemplateManagerList("all");
        modal.classList.remove("hidden");
    }

    closeTemplateManager() {
        const modal = document.getElementById("modal-template-manager");
        if (modal) modal.classList.add("hidden");
    }

    renderTemplateManagerList(filterCat = "all") {
        const container = document.getElementById("template-manager-list");
        if (!container) return;

        let filtered = this.templates;
        if (filterCat === "poetry") filtered = this.templates.filter(t => t.category === "poetry");
        else if (filterCat === "general") filtered = this.templates.filter(t => t.category === "general");
        else if (filterCat === "user") filtered = this.templates.filter(t => t.category !== "poetry" && t.category !== "general");

        if (filtered.length === 0) {
            container.innerHTML = `<div class="p-6 text-center text-gray-500 text-xs">등록된 템플릿이 없습니다.</div>`;
            return;
        }

        container.innerHTML = filtered.map(t => {
            const catBadge = t.category === "poetry" ? "bg-indigo-950 text-indigo-300 border-indigo-800" :
                             (t.category === "general" ? "bg-purple-950 text-purple-300 border-purple-800" :
                             "bg-emerald-950 text-emerald-300 border-emerald-800");
            const catLabel = t.category === "poetry" ? "시 전용" :
                             (t.category === "general" ? "대중음악" : "사용자");

            const chips = (t.sections || []).map(s => 
                `<span class="px-1.5 py-0.5 rounded bg-gray-900 text-gray-400 font-mono text-[9px]">${s.name} (${s.bars}m)</span>`
            ).join(" ");

            return `
                <div class="p-3 rounded-xl border border-gray-800 bg-gray-900/90 hover:border-gray-700 transition space-y-1.5 text-xs">
                    <div class="flex items-center justify-between">
                        <div class="flex items-center space-x-2">
                            <span class="font-bold text-white">${t.name}</span>
                            <span class="px-1.5 py-0.5 rounded border text-[9px] font-semibold ${catBadge}">${catLabel}</span>
                        </div>
                        <div class="flex items-center space-x-1">
                            <button onclick="app.selectAndCloseTemplate('${t.id}')" class="px-2.5 py-1 rounded bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-[10px]">불러오기</button>
                            <button onclick="app.duplicateTemplate('${t.id}')" class="px-2 py-1 rounded bg-gray-800 hover:bg-gray-700 text-gray-300 text-[10px]">복제</button>
                            ${!t.is_builtin ? `<button onclick="app.deleteTemplate('${t.id}')" class="px-2 py-1 rounded bg-red-950 hover:bg-red-900 text-red-300 text-[10px]">삭제</button>` : ''}
                        </div>
                    </div>
                    <p class="text-[11px] text-gray-400">${t.description || ''}</p>
                    <div class="flex flex-wrap gap-1 pt-1">${chips}</div>
                </div>
            `;
        }).join("");
    }

    async selectAndCloseTemplate(tplId) {
        await this.applyStructureTemplate(tplId);
        this.closeTemplateManager();
    }

    async duplicateTemplate(tplId) {
        try {
            const res = await fetch(`/api/templates/${tplId}/duplicate`, { method: "POST" });
            if (!res.ok) throw new Error("복제 실패");
            await this.loadTemplatesAndPresets();
            this.renderTemplateManagerList("user");
            this.showToast("템플릿이 성공적으로 복제되었습니다.", "success");
        } catch (err) {
            console.error(err);
            this.showToast("템플릿 복제 실패", "error");
        }
    }

    async deleteTemplate(tplId) {
        if (!confirm("정말 이 템플릿을 삭제하시겠습니까?")) return;
        try {
            const res = await fetch(`/api/templates/${tplId}`, { method: "DELETE" });
            if (!res.ok) throw new Error("삭제 실패");
            await this.loadTemplatesAndPresets();
            this.renderTemplateManagerList("all");
            this.showToast("템플릿이 삭제되었습니다.", "info");
        } catch (err) {
            console.error(err);
            this.showToast("템플릿 삭제 실패", "error");
        }
    }

    exportTemplatesJson() {
        const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(this.templates, null, 2));
        const downloadAnchor = document.createElement("a");
        downloadAnchor.setAttribute("href", dataStr);
        downloadAnchor.setAttribute("download", "lyricflow_templates.json");
        document.body.appendChild(downloadAnchor);
        downloadAnchor.click();
        downloadAnchor.remove();
        this.showToast("템플릿 JSON 파일이 다운로드되었습니다.", "success");
    }

    async importTemplatesJson(e) {
        const file = e.target.files[0];
        if (!file) return;

        const reader = new FileReader();
        reader.onload = async (event) => {
            try {
                const imported = JSON.parse(event.target.result);
                const items = Array.isArray(imported) ? imported : [imported];
                let count = 0;
                for (const item of items) {
                    if (item.name && item.sections) {
                        delete item.id;
                        delete item.is_builtin;
                        item.category = "user";
                        await fetch("/api/templates", {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify(item)
                        });
                        count++;
                    }
                }
                await this.loadTemplatesAndPresets();
                this.renderTemplateManagerList("user");
                this.showToast(`${count}개의 템플릿을 성공적으로 가져왔습니다!`, "success");
            } catch (err) {
                console.error(err);
                this.showToast("유효하지 않은 템플릿 JSON 파일입니다.", "error");
            }
        };
        reader.readAsText(file);
    }

    // ------------------------------------------------------------------------
    // Free-form Scene & Emotion Prompt Parser (자유 프롬프트 분석기)
    // ------------------------------------------------------------------------
    async parseFreePrompt() {
        const promptInput = document.getElementById("input-free-prompt");
        const negInput = document.getElementById("input-negative-prompt");
        const promptText = promptInput ? promptInput.value.trim() : "";
        const negText = negInput ? negInput.value.trim() : "";

        if (!promptText) {
            this.showToast("분위기 또는 장면을 자유롭게 입력해 주세요.", "warning");
            return;
        }

        const btn = document.getElementById("btn-parse-free-prompt");
        const origText = btn ? btn.innerHTML : "분석 & 적용";
        if (btn) {
            btn.disabled = true;
            btn.innerHTML = `<svg class="animate-spin -ml-1 mr-1 h-3 w-3 text-white inline" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg> 분석 중...`;
        }

        try {
            const res = await fetch("/api/parse-free-prompt", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    prompt: promptText,
                    negative_prompt: negText
                })
            });

            if (!res.ok) throw new Error("프롬프트 분석 실패");
            const data = await res.json();
            this.customPromptData = data;

            // Apply suggested values into UI
            document.getElementById("select-genre").value = data.suggested_genre;
            if (this.updateGugakModeUI) this.updateGugakModeUI();
            document.getElementById("input-bpm").value = data.suggested_bpm;
            document.getElementById("select-key").value = data.suggested_key;
            document.getElementById("select-scale").value = data.suggested_scale;

            // Render Preview Box
            const previewBox = document.getElementById("prompt-analysis-preview");
            if (previewBox) {
                previewBox.classList.remove("hidden");
                const summaryEl = document.getElementById("preview-analysis-summary");
                if (summaryEl) summaryEl.innerText = `${data.suggested_genre} (${data.suggested_key} ${data.suggested_scale})`;
                const bpmEl = document.getElementById("preview-analysis-bpm");
                if (bpmEl) bpmEl.innerText = `${data.suggested_bpm} BPM`;

                const tagsEl = document.getElementById("preview-analysis-tags");
                if (tagsEl) {
                    const tagList = [
                        ...data.scene.map(s => `📍${s}`),
                        ...data.emotion.map(e => `💖${e}`),
                        ...data.harmony.map(h => `🎹${h}`),
                        `⚡에너지 ${data.energy}/10`
                    ];
                    tagsEl.innerHTML = tagList.map(t => 
                        `<span class="px-1.5 py-0.5 rounded bg-indigo-950 text-indigo-300 border border-indigo-800/80">${t}</span>`
                    ).join(" ");
                }
            }

            this.showToast("감성 프롬프트가 분석되어 장르·BPM·화성 설정에 적용되었습니다!", "success");

        } catch (err) {
            console.error(err);
            this.showToast("프롬프트 분석 중 오류가 발생했습니다.", "error");
        } finally {
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = origText;
            }
        }
    }

    // ------------------------------------------------------------------------
    // Poetry Pilot Loader & Metadata/Checklist Methods
    // ------------------------------------------------------------------------
    loadPoetryPilot(pilotId) {
        if (!this.poetryPilots) return;
        const pilot = this.poetryPilots.find(p => p.id === pilotId);
        if (!pilot) return;

        // 1. Set Lyrics
        const lyricsInput = document.getElementById("input-lyrics");
        if (lyricsInput) {
            lyricsInput.value = pilot.lyrics;
            lyricsInput.dispatchEvent(new Event("input"));
        }

        // 2. Set Metadata inputs
        const setVal = (id, val) => {
            const el = document.getElementById(id);
            if (el) el.value = val;
        };
        setVal("input-poem-title", pilot.poem_title);
        setVal("input-poet-name", pilot.poet);
        setVal("input-poem-origin", `${pilot.year}년 <${pilot.anthology}>`);
        setVal("input-poem-background", pilot.background);
        setVal("input-meta-source", pilot.source_info);
        setVal("input-meta-death-year", pilot.poet_death_year);
        setVal("select-meta-usage-scope", pilot.usage_scope);
        setVal("select-meta-permission", pilot.permission_status);
        setVal("select-meta-published", pilot.is_published_edition ? "yes" : "no");
        setVal("select-meta-visibility", pilot.youtube_visibility);

        // 3. Set Prompt inputs
        setVal("input-free-prompt", pilot.prompt);
        setVal("input-negative-prompt", pilot.negative_prompt);

        // 4. Set Musical Parameters
        this.presetOverrides = null;
        this.currentPresetId = null;
        this.pendingTitle = pilot.poem_title;
        if (this.isFusionMode()) {
            setTimeout(() => this.arrangeSong({ quiet: true }), 0);
        } else if (!this.isGugakMode()) {
            setVal("select-genre", pilot.recommended_genre);
            setVal("input-bpm", pilot.recommended_bpm);
            setVal("select-key", pilot.recommended_key);
            setVal("select-scale", pilot.recommended_scale);
        } else {
            setVal("select-gugak-form", "auto");
            this.analyzePoem({ quiet: true });
        }
        if (this.updateGugakModeUI) this.updateGugakModeUI();

        // 5. Apply recommended template
        const structSelect = document.getElementById("select-structure-template");
        if (structSelect && pilot.recommended_template) {
            structSelect.value = pilot.recommended_template;
            this.applyStructureTemplate(pilot.recommended_template);
        }

        // 6. Update Project title in header
        const projectTitle = document.getElementById("project-title");
        if (projectTitle) projectTitle.innerText = `${pilot.poem_title} (${pilot.poet})`;

        this.updatePoetryCreditsPreview();
        this.showToast(`[${pilot.poet} - <${pilot.poem_title}>] 파일럿 시 데이터가 로드되었습니다! (권리 상태 및 곡 구조 셋업 완료)`, "success");
    }

    openPoetryMetadataModal() {
        const modal = document.getElementById("modal-poetry-metadata");
        if (!modal) return;
        this.updatePoetryCreditsPreview();
        modal.classList.remove("hidden");
    }

    closePoetryMetadataModal() {
        const modal = document.getElementById("modal-poetry-metadata");
        if (modal) modal.classList.add("hidden");
    }

    switchYoutubePackageTab(tabKey) {
        document.querySelectorAll(".yt-pkg-tab").forEach(t => {
            if (t.dataset.tab === tabKey) {
                t.className = "yt-pkg-tab px-2.5 py-1 rounded bg-indigo-600 text-white font-semibold text-[11px]";
            } else {
                t.className = "yt-pkg-tab px-2.5 py-1 rounded bg-gray-800 text-gray-300 hover:text-white text-[11px]";
            }
        });

        document.querySelectorAll(".yt-pkg-panel").forEach(panel => {
            panel.classList.add("hidden");
        });
        const target = document.getElementById(`yt-panel-${tabKey}`);
        if (target) target.classList.remove("hidden");
    }

    async updatePoetryCreditsPreview() {
        const poemTitle = document.getElementById("input-poem-title")?.value || "무제";
        const poet = document.getElementById("input-poet-name")?.value || "미상";
        const origin = document.getElementById("input-poem-origin")?.value || "";
        const background = document.getElementById("input-poem-background")?.value || "";
        const adaptedBy = document.getElementById("input-poem-adapted-by")?.value || "LyricFlow AI Creator";
        const songTitle = document.getElementById("project-title")?.innerText || poemTitle;

        const sourceInfo = document.getElementById("input-meta-source")?.value || "";
        const deathYear = document.getElementById("input-meta-death-year")?.value;
        const usageScope = document.getElementById("select-meta-usage-scope")?.value || "full";
        const permissionStatus = document.getElementById("select-meta-permission")?.value || "unverified";
        const isPublished = document.getElementById("select-meta-published")?.value === "yes";
        const visibility = document.getElementById("select-meta-visibility")?.value || "public";
        const includeFullPoem = document.getElementById("chk-meta-full-poem")?.checked || false;
        const fullLyrics = document.getElementById("input-lyrics")?.value || "";

        const bpm = parseInt(document.getElementById("input-bpm")?.value, 10) || 80;
        const genre = document.getElementById("select-genre")?.value || "acoustic_pop";
        const key = document.getElementById("select-key")?.value || "C";
        const scale = document.getElementById("select-scale")?.value || "major";
        const templateName = this.currentTemplate ? this.currentTemplate.name : "시 원문 낭독형";
        const sections = (this.currentProject && this.currentProject.sections) ? this.currentProject.sections : (this.currentTemplate ? this.currentTemplate.sections : []);

        try {
            const res = await fetch("/api/poetry-metadata", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    poem_title: poemTitle,
                    poet: poet,
                    year: origin,
                    anthology: origin,
                    background: background,
                    adapted_by: adaptedBy,
                    song_title: songTitle,
                    source_info: sourceInfo,
                    poet_death_year: deathYear ? parseInt(deathYear, 10) : null,
                    usage_scope: usageScope,
                    permission_status: permissionStatus,
                    is_published_edition: isPublished,
                    youtube_visibility: visibility,
                    include_full_poem: includeFullPoem,
                    full_poem_text: fullLyrics,
                    music_info: {
                        bpm: bpm,
                        genre: genre,
                        key: key,
                        scale: scale,
                        template: templateName,
                        sections: sections
                    }
                })
            });

            if (res.ok) {
                const data = await res.json();
                this.latestPoetryMeta = data;

                // 1. Update Rights Badge
                const badgeEl = document.getElementById("badge-rights-status");
                const badgeTextEl = document.getElementById("badge-rights-text");
                const guidanceEl = document.getElementById("text-rights-guidance");
                const fullPoemLabel = document.getElementById("label-full-poem-status");

                if (badgeEl && badgeTextEl) {
                    badgeTextEl.innerText = data.rights_badge_text;
                    if (data.rights_badge_color === "green") {
                        badgeEl.className = "px-2.5 py-1 rounded-lg text-xs font-bold flex items-center space-x-1.5 bg-emerald-950 text-emerald-300 border border-emerald-700";
                    } else if (data.rights_badge_color === "yellow") {
                        badgeEl.className = "px-2.5 py-1 rounded-lg text-xs font-bold flex items-center space-x-1.5 bg-amber-950 text-amber-300 border border-amber-700";
                    } else {
                        badgeEl.className = "px-2.5 py-1 rounded-lg text-xs font-bold flex items-center space-x-1.5 bg-rose-950 text-rose-300 border border-rose-700";
                    }
                }
                if (guidanceEl) guidanceEl.innerText = data.rights_message;

                if (fullPoemLabel) {
                    if (data.can_include_full_poem) {
                        fullPoemLabel.innerText = "권리 확인 완료 상태로 포함 권장";
                        fullPoemLabel.className = "text-[10px] text-emerald-400";
                    } else {
                        fullPoemLabel.innerText = "권리 확인 필요 - 전문 공개 주의";
                        fullPoemLabel.className = "text-[10px] text-amber-400 font-semibold";
                    }
                }

                // 2. Panel 1: Description
                const descBox = document.getElementById("output-youtube-credit");
                if (descBox) descBox.value = data.youtube_description;

                // 3. Panel 2: Subtitles
                const subBox = document.getElementById("output-youtube-subtitles");
                if (subBox) subBox.value = data.subtitles_timeline;

                // 4. Panel 3: Shorts
                if (data.shorts_clip) {
                    const s = data.shorts_clip;
                    const rEl = document.getElementById("text-shorts-range");
                    if (rEl) rEl.innerText = s.recommended_range;
                    const pEl = document.getElementById("text-shorts-phrase");
                    if (pEl) pEl.innerText = s.core_phrase;
                    const cEl = document.getElementById("text-shorts-concept");
                    if (cEl) cEl.innerText = s.video_concept;
                    const capEl = document.getElementById("text-shorts-caption");
                    if (capEl) capEl.innerText = s.caption;
                }

                // 5. Panel 4: Thumbnails
                const thumbList = document.getElementById("list-thumbnail-titles");
                if (thumbList && data.thumbnail_titles) {
                    const labels = ["서정형 (Literary)", "대중형 (Catchy)", "질문형 (Intriguing)"];
                    thumbList.innerHTML = data.thumbnail_titles.map((t, idx) => `
                        <div class="p-2.5 rounded-lg bg-studio-900 border border-gray-800 flex items-center justify-between">
                            <div>
                                <span class="text-[10px] px-1.5 py-0.5 rounded bg-indigo-950 text-indigo-300 border border-indigo-800 font-semibold mr-1.5">${labels[idx] || '카피 ' + (idx + 1)}</span>
                                <span class="text-xs text-white font-medium">${t}</span>
                            </div>
                            <button onclick="navigator.clipboard.writeText('${t.replace(/'/g, "\\'")}'); window.app.showToast('문구가 복사되었습니다!', 'success')" class="px-2 py-0.5 rounded bg-gray-800 hover:bg-gray-700 text-[10px] text-gray-300 hover:text-white transition">복사</button>
                        </div>
                    `).join("");
                }

                // 6. Panel 5: Comments & Hashtags
                const commentBox = document.getElementById("output-pinned-comment");
                if (commentBox) commentBox.value = data.pinned_comment;

                const hashContainer = document.getElementById("container-hashtags");
                if (hashContainer && data.hashtags) {
                    hashContainer.innerHTML = data.hashtags.map(h => 
                        `<span class="px-2 py-0.5 rounded bg-gray-800 text-indigo-300 text-[11px] font-mono border border-gray-700">${h}</span>`
                    ).join(" ");
                }
            }
        } catch (e) {
            console.error(e);
        }
    }

    copyTextHelper(text, successMsg) {
        if (!text) return;
        navigator.clipboard.writeText(text).then(() => {
            this.showToast(successMsg, "success");
        }).catch(() => {
            this.showToast("클립보드 복사 완료", "success");
        });
    }

    copyYoutubeCreditsToClipboard() {
        const outBox = document.getElementById("output-youtube-credit");
        if (outBox && outBox.value) this.copyTextHelper(outBox.value, "유튜브 설명란 텍스트가 복사되었습니다!");
    }

    copyYoutubeSubtitlesToClipboard() {
        const outBox = document.getElementById("output-youtube-subtitles");
        if (outBox && outBox.value) this.copyTextHelper(outBox.value, "16:9 시 자막 타임라인이 복사되었습니다!");
    }

    copyYoutubeShortsToClipboard() {
        const text = document.getElementById("text-shorts-caption")?.innerText || "";
        this.copyTextHelper(text, "Shorts 캡션 텍스트가 복사되었습니다!");
    }

    copyYoutubeThumbnailsToClipboard() {
        if (this.latestPoetryMeta && this.latestPoetryMeta.thumbnail_titles) {
            const allTitles = this.latestPoetryMeta.thumbnail_titles.join("\n");
            this.copyTextHelper(allTitles, "썸네일 문구 3종이 복사되었습니다!");
        }
    }

    copyYoutubeCommentsToClipboard() {
        const comment = document.getElementById("output-pinned-comment")?.value || "";
        const tags = this.latestPoetryMeta?.hashtags ? "\n\n" + this.latestPoetryMeta.hashtags.join(" ") : "";
        this.copyTextHelper(comment + tags, "고정 댓글 및 해시태그가 복사되었습니다!");
    }

    // ------------------------------------------------------------------------
    // Vocal Presets & Custom Timbre Tuner Methods
    // ------------------------------------------------------------------------
    async loadVocalPresets() {
        try {
            const res = await fetch("/api/vocal-presets");
            if (res.ok) {
                this.vocalPresets = await res.json();
                this.renderVocalPresetSelect();
                this.renderCustomPresetsList();
            }
        } catch (err) {
            console.error("Failed to load vocal presets:", err);
        }
    }

    renderVocalPresetSelect() {
        const select = document.getElementById("select-vocal-preset");
        if (!select) return;

        const currentVal = select.value || "preset_sunhi";
        select.innerHTML = "";

        const builtInGroup = document.createElement("optgroup");
        builtInGroup.label = "기본 AI 가이드 보컬 (Built-in)";
        (this.vocalPresets.built_in || []).forEach(p => {
            const opt = document.createElement("option");
            opt.value = p.id;
            opt.innerText = `${p.name} (${p.description})`;
            builtInGroup.appendChild(opt);
        });
        select.appendChild(builtInGroup);

        if (this.vocalPresets.custom && this.vocalPresets.custom.length > 0) {
            const customGroup = document.createElement("optgroup");
            customGroup.label = "나만의 보컬 스타일 프리셋 (Custom)";
            this.vocalPresets.custom.forEach(p => {
                const opt = document.createElement("option");
                opt.value = p.id;
                opt.innerText = `⭐ ${p.name} (${p.description || '커스텀 스타일'})`;
                customGroup.appendChild(opt);
            });
            select.appendChild(customGroup);
        }

        // Restore selected value if available
        if (select.querySelector(`option[value="${currentVal}"]`)) {
            select.value = currentVal;
        } else if (select.options.length > 0) {
            select.selectedIndex = 0;
        }
    }

    renderCustomPresetsList() {
        const listContainer = document.getElementById("tuner-custom-list");
        if (!listContainer) return;

        const customs = this.vocalPresets.custom || [];
        if (customs.length === 0) {
            listContainer.innerHTML = `
                <div class="text-[11px] text-gray-500 italic p-2 bg-studio-950 rounded border border-gray-800 text-center">
                    등록된 보컬 스타일 프리셋이 없습니다. 위에서 나만의 보컬 스타일을 설정해보세요!
                </div>
            `;
            return;
        }

        listContainer.innerHTML = customs.map(p => `
            <div class="p-2 rounded-lg bg-studio-950 border border-gray-800 flex items-center justify-between text-xs">
                <div class="flex items-center space-x-2">
                    <span class="text-pink-400 font-bold text-xs">⭐ ${p.name}</span>
                    <span class="text-[10px] text-gray-400">${p.description || ''}</span>
                    <span class="text-[9px] px-1.5 py-0.5 rounded bg-gray-800 text-purple-300 font-mono">
                        ${p.pitch_hz >= 0 ? '+' : ''}${p.pitch_hz}Hz / ${p.rate_pct >= 0 ? '+' : ''}${p.rate_pct}%
                    </span>
                </div>
                <div class="flex items-center space-x-1.5">
                    <button onclick="window.app.applyCustomVocalPreset('${p.id}')" class="px-2 py-1 rounded bg-purple-900/60 hover:bg-purple-800 text-purple-200 text-[10px] font-semibold border border-purple-700 transition">
                        적용
                    </button>
                    <button onclick="window.app.deleteCustomVocalPreset('${p.id}')" class="px-2 py-1 rounded bg-gray-800 hover:bg-red-900/60 text-gray-400 hover:text-red-300 text-[10px] font-semibold transition" title="삭제">
                        🗑️
                    </button>
                </div>
            </div>
        `).join("");
    }

    bindVocalTunerEvents() {
        const modal = document.getElementById("modal-vocal-tuner");
        const btnOpen = document.getElementById("btn-open-vocal-tuner");
        const btnClose = document.getElementById("btn-close-vocal-tuner");
        const btnCloseFooter = document.getElementById("btn-close-vocal-tuner-footer");

        if (btnOpen && modal) {
            btnOpen.addEventListener("click", () => {
                modal.classList.remove("hidden");
            });
        }

        const closeModal = () => {
            if (modal) modal.classList.add("hidden");
        };

        if (btnClose) btnClose.addEventListener("click", closeModal);
        if (btnCloseFooter) btnCloseFooter.addEventListener("click", closeModal);

        // Pitch slider update
        const pitchSlider = document.getElementById("tuner-pitch");
        const pitchVal = document.getElementById("tuner-pitch-val");
        if (pitchSlider && pitchVal) {
            pitchSlider.addEventListener("input", (e) => {
                const val = parseInt(e.target.value, 10);
                pitchVal.innerText = `${val >= 0 ? '+' : ''}${val}Hz`;
            });
        }

        // Rate slider update
        const rateSlider = document.getElementById("tuner-rate");
        const rateVal = document.getElementById("tuner-rate-val");
        if (rateSlider && rateVal) {
            rateSlider.addEventListener("input", (e) => {
                const val = parseInt(e.target.value, 10);
                rateVal.innerText = `${val >= 0 ? '+' : ''}${val}%`;
            });
        }

        // Radio group styling
        const radioGroup = document.getElementById("tuner-base-voice-group");
        if (radioGroup) {
            radioGroup.querySelectorAll("label").forEach(lbl => {
                lbl.addEventListener("click", () => {
                    radioGroup.querySelectorAll("label").forEach(l => {
                        l.classList.remove("border-purple-500", "bg-purple-950/30");
                        l.classList.add("border-gray-700", "bg-studio-950");
                    });
                    lbl.classList.add("border-purple-500", "bg-purple-950/30");
                    lbl.classList.remove("border-gray-700", "bg-studio-950");
                });
            });
        }

        // Preview Audition Button
        const btnPreview = document.getElementById("btn-preview-vocal-tuner");
        if (btnPreview) {
            btnPreview.addEventListener("click", () => this.previewVocalTimbre());
        }

        // Save Custom Preset Button
        const btnSavePreset = document.getElementById("btn-save-vocal-preset");
        if (btnSavePreset) {
            btnSavePreset.addEventListener("click", () => this.saveCustomVocalPreset());
        }
    }

    async previewVocalTimbre() {
        const voiceRadio = document.querySelector('input[name="tuner-base-voice"]:checked');
        const voice = voiceRadio ? voiceRadio.value : "ko-KR-SunHiNeural";
        const pitchHz = parseInt(document.getElementById("tuner-pitch")?.value || "0", 10);
        const ratePct = parseInt(document.getElementById("tuner-rate")?.value || "0", 10);
        const sampleText = document.getElementById("tuner-sample-text")?.value || "별을 노래하는 마음으로 모든 죽어가는 것을 사랑해야지";

        const btn = document.getElementById("btn-preview-vocal-tuner");
        const icon = document.getElementById("tuner-preview-icon");
        const label = document.getElementById("tuner-preview-label");
        if (btn) btn.disabled = true;
        if (icon) icon.innerText = "⏳";
        if (label) label.innerText = "합성 중...";

        try {
            const res = await fetch("/api/render-vocal-preview", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    voice: voice,
                    pitch_hz: pitchHz,
                    rate_pct: ratePct,
                    text: sampleText
                })
            });

            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || "미리듣기 생성 실패");
            }

            const data = await res.json();
            if (data.audio_base64) {
                const audio = new Audio("data:audio/mp3;base64," + data.audio_base64);
                audio.play();
                this.showToast("🔊 가이드 보컬 음성을 재생합니다.", "info");
            }
        } catch (err) {
            console.error(err);
            this.showToast("보컬 미리듣기 중 오류: " + err.message, "error");
        } finally {
            if (btn) btn.disabled = false;
            if (icon) icon.innerText = "🔊";
            if (label) label.innerText = "음색 미리듣기";
        }
    }

    async saveCustomVocalPreset() {
        const nameInput = document.getElementById("tuner-preset-name");
        const descInput = document.getElementById("tuner-preset-desc");
        const name = nameInput?.value.trim();
        const desc = descInput?.value.trim() || "";

        if (!name) {
            this.showToast("스타일 프리셋 이름을 입력해 주세요.", "warning");
            nameInput?.focus();
            return;
        }

        const voiceRadio = document.querySelector('input[name="tuner-base-voice"]:checked');
        const voice = voiceRadio ? voiceRadio.value : "ko-KR-SunHiNeural";
        const pitchHz = parseInt(document.getElementById("tuner-pitch")?.value || "0", 10);
        const ratePct = parseInt(document.getElementById("tuner-rate")?.value || "0", 10);

        try {
            const res = await fetch("/api/vocal-presets", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    name: name,
                    description: desc,
                    voice: voice,
                    pitch_hz: pitchHz,
                    rate_pct: ratePct
                })
            });

            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || "프리셋 저장 실패");
            }

            const savedPreset = await res.json();
            await this.loadVocalPresets();

            // Auto select this new preset in left sidebar
            const sel = document.getElementById("select-vocal-preset");
            if (sel) sel.value = savedPreset.id;

            if (nameInput) nameInput.value = "";
            if (descInput) descInput.value = "";

            this.showToast(`'${savedPreset.name}' 보컬 스타일 프리셋이 저장되었습니다!`, "success");

            if (this.currentProject) {
                await this.renderNeuralVocals();
            }
        } catch (err) {
            console.error(err);
            this.showToast("프리셋 저장 실패: " + err.message, "error");
        }
    }

    async applyCustomVocalPreset(presetId) {
        const preset = (this.vocalPresets.custom || []).find(p => p.id === presetId);
        if (!preset) return;

        // Set radio
        const radio = document.querySelector(`input[name="tuner-base-voice"][value="${preset.voice}"]`);
        if (radio) {
            radio.checked = true;
            radio.closest("label")?.click();
        }

        // Set pitch
        const pitchSlider = document.getElementById("tuner-pitch");
        const pitchVal = document.getElementById("tuner-pitch-val");
        if (pitchSlider) {
            pitchSlider.value = preset.pitch_hz;
            if (pitchVal) pitchVal.innerText = `${preset.pitch_hz >= 0 ? '+' : ''}${preset.pitch_hz}Hz`;
        }

        // Set rate
        const rateSlider = document.getElementById("tuner-rate");
        const rateVal = document.getElementById("tuner-rate-val");
        if (rateSlider) {
            rateSlider.value = preset.rate_pct;
            if (rateVal) rateVal.innerText = `${preset.rate_pct >= 0 ? '+' : ''}${preset.rate_pct}%`;
        }

        // Select in sidebar
        const sel = document.getElementById("select-vocal-preset");
        if (sel) {
            sel.value = preset.id;
            if (this.currentProject) {
                await this.renderNeuralVocals();
            }
        }

        this.showToast(`'${preset.name}' 보컬 스타일이 적용되었습니다.`, "success");
    }

    async deleteCustomVocalPreset(presetId) {
        if (!confirm("이 보컬 스타일 프리셋을 삭제하시겠습니까?")) return;

        try {
            const res = await fetch(`/api/vocal-presets/${presetId}`, { method: "DELETE" });
            if (!res.ok) throw new Error("삭제 실패");
            await this.loadVocalPresets();
            this.showToast("보컬 스타일 프리셋이 삭제되었습니다.", "info");
        } catch (err) {
            console.error(err);
            this.showToast("프리셋 삭제 실패: " + err.message, "error");
        }
    }

    /**
     * Renders guide vocals for the current project.
     * Returns true only when every section with lyrics was synthesized;
     * failures are surfaced to the user via a warning toast.
     */
    async renderNeuralVocals() {
        if (!this.currentProject) return false;
        if (this.vocalMode() === "sing") return this.renderSungVocals();
        this.setSingStatus("");
        if (this.vocalMode() === "chang") {
            // 창 가이드는 브라우저에서 가락을 따라 바로 합성되므로 TTS가 필요 없음
            await this.audioEngine.setVocalClips([]);
            return true;
        }
        const sel = document.getElementById("select-vocal-preset");
        const presetId = sel?.value || "preset_sunhi";

        try {
            const res = await fetch("/api/render-vocal", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    project: this.currentProject,
                    preset_id: presetId
                })
            });

            if (!res.ok) {
                let detail = `HTTP ${res.status}`;
                try {
                    const err = await res.json();
                    if (err.detail) detail = err.detail;
                } catch (_) { /* non-JSON error body */ }
                this.showToast("가이드 보컬 생성 실패: " + detail, "warning");
                return false;
            }

            const data = await res.json();
            if (data.clips) {
                await this.audioEngine.setVocalClips(data.clips);
            }
            if (data.partial && data.errors?.length) {
                const failed = data.errors.map(e => e.section_name).join(", ");
                this.showToast(`일부 섹션의 보컬 생성 실패: ${failed}`, "warning");
                return false;
            }
            return true;
        } catch (err) {
            console.warn("Failed to render neural vocals:", err);
            this.showToast("가이드 보컬 생성 중 오류: " + err.message, "warning");
            return false;
        }
    }

    // ==================================================================
    // 가사 노래 보컬 (TTS 음절을 멜로디에 맞춰 부르게 함)
    // ==================================================================
    setSingStatus(text, kind = "info") {
        const el = document.getElementById("sing-status");
        if (!el) return;
        el.textContent = text || "";
        el.classList.toggle("hidden", !text);
        el.className = el.className.replace(/text-(gray|emerald|amber|rose)-\d+/g, "").trim() + " " +
            ({ busy: "text-amber-300", ok: "text-emerald-300", error: "text-rose-300" }[kind] || "text-gray-400");
    }

    /** 재생 직전: 가사 보컬 모드인데 멜로디가 바뀌어 보컬이 안 맞으면 다시 만든다 (그동안은 가이드 보컬). */
    ensureSungVocals() {
        if (!this.currentProject || this.vocalMode() !== "sing") return;
        if (this.audioEngine.leadSungActive()) return;
        this.renderSungVocals();
    }

    async renderSungVocals() {
        const proj = this.currentProject;
        const version = this.activeVersion;
        if (!proj || !proj.versions || !proj.versions[version]) return false;
        const engine = this.audioEngine;
        const signature = engine.leadSignature(proj, version);
        this.sungCache = this.sungCache || new Map();
        const presetId = document.getElementById("select-vocal-preset")?.value || "";
        const cacheKey = `${signature}|${presetId}`;
        if (this.sungAppliedKey === cacheKey && engine.leadSungActive()) return true;
        const apply = async (clips) => {
            const wasPlaying = engine.isPlaying;
            this.sungAppliedKey = cacheKey;
            await engine.setVocalClips(clips, signature);
            if (wasPlaying && engine.ctx) engine.startVocalPlayback(engine.currentBeat, engine.ctx.currentTime);
        };
        if (this.sungCache.has(cacheKey)) {
            await apply(this.sungCache.get(cacheKey));
            this.setSingStatus("🎤 가사 보컬 준비 완료", "ok");
            return true;
        }
        if (this.singingKey === cacheKey) return this.singingPromise;
        this.singingKey = cacheKey;
        this.setSingStatus("🎤 가사 보컬을 만드는 중… (처음엔 30초쯤 걸릴 수 있어요. 그동안은 멜로디 가이드로 들려드려요)", "busy");
        this.singingPromise = (async () => {
            try {
                const res = await fetch("/api/sing", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ project: proj, version, preset_id: presetId || null }),
                });
                if (!res.ok) {
                    let detail = `HTTP ${res.status}`;
                    try { const err = await res.json(); if (err.detail) detail = err.detail; } catch (_) { /* non-JSON */ }
                    this.setSingStatus("가사 보컬을 만들지 못해 멜로디 가이드로 들려드려요.", "error");
                    this.showToast("가사 보컬 생성 실패: " + detail, "warning");
                    return false;
                }
                const data = await res.json();
                this.sungCache.set(cacheKey, data.clips);
                // 기다리는 동안 다른 버전으로 바꾸거나 멜로디를 고쳤으면 이 결과는 쓰지 않음
                if (this.currentProject !== proj || this.activeVersion !== version ||
                    engine.leadSignature(this.currentProject, this.activeVersion) !== signature) return false;
                await apply(data.clips);
                const missing = (data.failed_units || []).length;
                this.setSingStatus(`🎤 가사 보컬 준비 완료 · ${data.engine === "edge" ? "신경망 음성" : "오프라인 음성"}` +
                    (missing ? ` (일부 ${missing}줄은 소리를 못 만들어 앞 음절로 대신함)` : ""), "ok");
                return true;
            } catch (err) {
                this.setSingStatus("가사 보컬을 만들지 못해 멜로디 가이드로 들려드려요.", "error");
                this.showToast("가사 보컬 생성 중 오류: " + err.message, "warning");
                return false;
            } finally {
                if (this.singingKey === cacheKey) this.singingKey = null;
            }
        })();
        return this.singingPromise;
    }

    // ==================================================================
    // 국악 (traditional Korean) mode
    // ==================================================================
    escapeHtml(text) {
        return String(text ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    }

    isGugakMode() {
        const g = document.getElementById("select-genre");
        return g && g.value === "gugak";
    }

    isFusionMode() {
        const g = document.getElementById("select-genre");
        return g && g.value === "fusion";
    }

    vocalMode() {
        const sel = document.getElementById("select-vocal-mode");
        const mode = sel ? sel.value : "chang";
        // 가락을 따라 부르는 가이드 보컬은 국악·재탄생 프로젝트용 (팝 모드는 기존 TTS 보컬)
        if (this.currentProject && !["gugak", "fusion"].includes(this.currentProject.style) && ["chang", "sing"].includes(mode)) return "recite";
        return mode;
    }

    async loadGugakData() {
        try {
            const [optRes, poemRes] = await Promise.all([fetch("/api/gugak/options"), fetch("/api/classical-poems")]);
            if (optRes.ok) this.gugakOptions = await optRes.json();
            if (poemRes.ok) this.classicalPoems = await poemRes.json();
        } catch (err) {
            console.error("Failed to load gugak data:", err);
        }
        const opt = this.gugakOptions;
        if (opt) {
            const fill = (id, items, label) => {
                const el = document.getElementById(id);
                if (!el) return;
                const first = el.querySelector("option");
                el.innerHTML = "";
                if (first) el.appendChild(first);
                items.forEach(it => {
                    const o = document.createElement("option");
                    o.value = it.id;
                    o.textContent = label(it);
                    el.appendChild(o);
                });
            };
            fill("select-gugak-form", opt.forms, f => f.name);
            fill("select-gugak-jangdan", opt.jangdan, j => `${j.name} (${j.family})`);
            fill("select-gugak-tori", opt.tori, t => `${t.name} — ${t.region.split(" (")[0]}`);
        }
        this.renderWorksSelect();
    }

    renderWorksSelect() {
        const sel = document.getElementById("select-poetry-pilot");
        if (!sel) return;
        sel.innerHTML = "";
        const head = document.createElement("option");
        head.value = "";
        head.textContent = "-- 시조·고려가요·가사·민요·근대시 선택 --";
        sel.appendChild(head);
        const groups = {};
        (this.classicalPoems || []).forEach(p => { (groups[p.category] = groups[p.category] || []).push(p); });
        ["시조", "고려가요", "가사", "민요"].forEach(cat => {
            if (!groups[cat]) return;
            const og = document.createElement("optgroup");
            og.label = `고전 시가 · ${cat}`;
            groups[cat].forEach(p => {
                const o = document.createElement("option");
                o.value = `classical:${p.id}`;
                o.textContent = `${p.poet} — ${p.poem_title}`;
                og.appendChild(o);
            });
            sel.appendChild(og);
        });
        if (this.poetryPilots && this.poetryPilots.length) {
            const og = document.createElement("optgroup");
            og.label = "근대시 (저작권 검토 예시)";
            this.poetryPilots.forEach(p => {
                const o = document.createElement("option");
                o.value = p.id;
                o.textContent = `${p.poet} — ${p.poem_title}`;
                og.appendChild(o);
            });
            sel.appendChild(og);
        }
    }

    updateGugakModeUI() {
        const gugak = this.isGugakMode();
        const fusion = this.isFusionMode();
        const special = gugak || fusion;
        const toggle = (id, show) => { const el = document.getElementById(id); if (el) el.classList.toggle("hidden", !show); };
        toggle("gugak-panel", gugak);
        toggle("fusion-panel", fusion);
        toggle("mood-cards-block", !special);
        toggle("template-block", !special);
        toggle("scale-field", !special);
        const keyLabel = document.getElementById("label-key");
        if (keyLabel) keyLabel.textContent = gugak ? "종지음" : (fusion ? "키" : "조성");
        const keySel = document.getElementById("select-key");
        if (keySel && !special && keySel.value === "auto") keySel.value = "C";
        const label = document.getElementById("btn-compose-label");
        if (label) label.textContent = fusion ? "장르별 버전 만들기" : (gugak ? "국악 곡 만들기 (정가·민요·창작)" : "AI 전곡 초안 생성 (A/B/C)");
        this.updateVocalModeUI();
    }

    updateVocalModeUI() {
        const presetSel = document.getElementById("select-vocal-preset");
        const modeSel = document.getElementById("select-vocal-mode");
        const special = this.isGugakMode() || this.isFusionMode();
        if (modeSel) modeSel.classList.toggle("hidden", !special);
        if (presetSel) presetSel.classList.toggle("hidden", special && modeSel && modeSel.value === "chang");
        const status = document.getElementById("sing-status");
        if (status) status.classList.toggle("hidden", !special || !modeSel || modeSel.value !== "sing" || !status.textContent);
    }

    collectGugakChoices() {
        const val = id => { const el = document.getElementById(id); return el ? el.value : ""; };
        const out = {};
        const form = val("select-gugak-form");
        if (form && form !== "auto") out.form = form;
        const jd = val("select-gugak-jangdan");
        const tori = val("select-gugak-tori");
        const tempo = parseFloat(val("input-gugak-tempo"));
        out.jangdan = {};
        out.tori = {};
        if (jd && jd !== "auto") out.jangdan.B = jd;
        if (tori && tori !== "auto") { out.tori.B = tori; out.tori.C = tori; }
        if (this.presetOverrides) {
            Object.entries(this.presetOverrides.jangdan || {}).forEach(([v, id]) => { if (!(v in out.jangdan)) out.jangdan[v] = id; });
            Object.entries(this.presetOverrides.tori || {}).forEach(([v, id]) => { if (!(v in out.tori)) out.tori[v] = id; });
        }
        if (!isNaN(tempo) && tempo > 0) out.tempo = { B: tempo };
        return out;
    }

    loadClassicalPreset(presetId, opts = {}) {
        const p = (this.classicalPoems || []).find(x => x.id === presetId);
        if (!p) return;
        const setVal = (id, v) => { const el = document.getElementById(id); if (el && v !== undefined && v !== null) el.value = v; };
        this.currentPresetId = p.id;
        if (!this.isFusionMode()) setVal("select-genre", "gugak");
        setVal("select-mood", p.recommended_mood || "emotional");
        setVal("select-key", "auto");
        setVal("select-gugak-form", p.form || "auto");
        setVal("select-gugak-jangdan", (p.jangdan && p.jangdan.B) || "auto");
        setVal("select-gugak-tori", (p.tori && p.tori.B) || "auto");
        setVal("input-gugak-tempo", "");
        this.presetOverrides = { jangdan: p.jangdan || {}, tori: p.tori || {} };
        const lyricsInput = document.getElementById("input-lyrics");
        if (lyricsInput) {
            lyricsInput.value = p.lyrics;
            lyricsInput.dispatchEvent(new Event("input"));
        }
        // Rights / credits panel
        setVal("input-poem-title", p.poem_title);
        setVal("input-poet-name", p.poet);
        setVal("input-poem-origin", `${p.year} ${p.anthology}`);
        setVal("input-poem-background", p.background);
        setVal("input-meta-source", p.source_info);
        setVal("input-meta-death-year", p.poet_death_year ?? "");
        setVal("select-meta-usage-scope", p.usage_scope);
        setVal("select-meta-permission", p.permission_status);
        setVal("select-meta-published", p.is_published_edition ? "yes" : "no");
        setVal("select-meta-visibility", p.youtube_visibility);
        this.pendingTitle = p.poem_title;
        const projectTitle = document.getElementById("project-title");
        if (projectTitle) projectTitle.innerText = `${p.poem_title} (${p.poet})`;
        this.updateGugakModeUI();
        if (typeof this.updatePoetryCreditsPreview === "function") this.updatePoetryCreditsPreview();
        if (this.isFusionMode()) {
            this.arrangeSong({ quiet: true });
            if (!opts.silent) this.showToast(`${p.poet} 「${p.poem_title}」을(를) 불러와 가사를 구성했어요. '장르별 버전 만들기'를 누르세요.`, "success");
            return;
        }
        this.analyzePoem({ quiet: true });
        if (!opts.silent) this.showToast(`${p.poet} 「${p.poem_title}」을(를) 불러왔습니다. '국악 곡 만들기'를 누르세요.`, "success");
    }

    async analyzePoem(opts = {}) {
        const lyrics = document.getElementById("input-lyrics")?.value || "";
        const box = document.getElementById("gugak-analysis");
        if (!box || !lyrics.trim()) return;
        const form = document.getElementById("select-gugak-form")?.value || "auto";
        try {
            const res = await fetch("/api/analyze-poem", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ lyrics, form }),
            });
            if (!res.ok) throw new Error("분석 실패");
            this.renderPoemAnalysis(await res.json());
        } catch (err) {
            if (!opts.quiet) this.showToast("형식 분석 중 오류: " + err.message, "error");
        }
    }

    renderPoemAnalysis(a) {
        const box = document.getElementById("gugak-analysis");
        if (!box || !a) return;
        const esc = t => this.escapeHtml(t);
        let html = `<div class="flex items-center justify-between"><span class="font-bold text-amber-200">${esc(a.form_name)}</span>`;
        html += `<span class="text-[10px] text-gray-500">${a.total_syllables}음절</span></div>`;
        html += `<div class="text-[10px] text-gray-400">${esc(a.form_description)}</div>`;
        (a.checks || []).forEach(c => {
            html += `<div class="text-[10px] ${c.ok ? "text-emerald-400" : "text-amber-400"}">${c.ok ? "✓" : "!"} ${esc(c.message)}</div>`;
        });
        (a.sections || []).forEach(sec => {
            if (!sec.lines.length) return;
            html += `<div class="pt-1 text-[10px] font-bold text-indigo-300">${esc(sec.name)}</div>`;
            sec.lines.forEach(l => {
                const tag = l.label ? `<span class="mr-1 px-1 rounded bg-amber-900/60 text-amber-200">${esc(l.label)}</span>` : "";
                const feet = l.eumbo_text.map(f => `<span class="px-1 rounded bg-gray-800 border border-gray-700">${esc(f)}<sub class="text-gray-500">${f.length}</sub></span>`).join(" ");
                html += `<div class="text-[10px] leading-relaxed text-gray-200">${tag}${feet}</div>`;
            });
        });
        box.innerHTML = html;
        box.classList.remove("hidden");
    }

    applyVersionLayout(project, ver) {
        const v = project.versions && project.versions[ver];
        if (!v || !v.layout) return project;
        project.active_version = ver;
        project.bpm = v.bpm;
        project.total_measures = v.total_measures;
        project.key = v.final_note || project.key;
        project.sections.forEach((sec, i) => {
            const lay = v.layout[i];
            if (!lay) return;
            sec.start_measure = lay.start_measure;
            sec.measures = lay.measures;
            (sec.lines || []).forEach((line, j) => {
                const ll = lay.lines[j];
                if (ll) { line.start_beat = ll.start_beat; line.end_beat = ll.end_beat; }
            });
        });
        const bpmInput = document.getElementById("input-bpm");
        if (bpmInput) bpmInput.value = Math.round(project.bpm);
        return project;
    }

    updateProjectLabels() {
        const proj = this.currentProject;
        if (!proj) return;
        const defaults = {
            tracks: { lead: "가이드 멜로디", chords: "코드 피아노", bass: "베이스", drums: "드럼", gugak: "국악기" },
            mixer: { lead: "가이드", chords: "건반", bass: "베이스", drums: "드럼", gugak: "국악기" },
        };
        const named = proj.style === "gugak" || proj.style === "fusion";
        const ver = proj.versions[this.activeVersion] || {};
        ["lead", "chords", "bass", "drums", "gugak"].forEach(t => {
            const name = named && ver.tracks && ver.tracks[t] ? ver.tracks[t].name : null;
            const tab = document.getElementById(`track-label-${t}`);
            if (tab) tab.textContent = name || defaults.tracks[t];
            const mix = document.getElementById(`mixer-label-${t}`);
            if (mix) { mix.textContent = name ? name.split(" (")[0] : defaults.mixer[t]; mix.title = name || ""; }
        });
        const hasGugakTrack = !!(ver.tracks && ver.tracks.gugak);
        document.querySelectorAll('.track-tab[data-track="gugak"]').forEach(el => el.classList.toggle("hidden", !hasGugakTrack));
        const row = document.getElementById("mixer-row-gugak");
        if (row) row.classList.toggle("hidden", !hasGugakTrack);
        if (!hasGugakTrack && this.activeTrackId === "gugak") this.switchTrack("lead");
        const vocalLabel = document.getElementById("mixer-label-vocal");
        if (vocalLabel) vocalLabel.textContent = named ? "🎤 낭독" : "🎤 보컬";
        this.renderVersionTabs();
        this.renderVersionPicker();
        const bpmInput = document.getElementById("input-bpm");
        if (bpmInput && proj.bpm) bpmInput.value = Math.round(proj.bpm);
    }

    versionSubLabel(v, data) {
        const proj = this.currentProject;
        if (proj.style === "fusion") return (data.variant_name || data.genre_name || "").split(" · ").slice(-1)[0];
        if (proj.style === "gugak") return (data.variant_name || "").split(" (")[0];
        return { A: "원문 중심", B: "현대 팝 해석", C: "공간적 서정" }[v] || data.variant_name || "";
    }

    renderVersionTabs() {
        const box = document.getElementById("version-tabs");
        const proj = this.currentProject;
        if (!box || !proj) return;
        box.innerHTML = "";
        Object.entries(proj.versions).forEach(([v, data]) => {
            const btn = document.createElement("button");
            btn.dataset.version = v;
            btn.className = "version-tab px-2.5 py-0.5 rounded-md transition flex flex-col items-center";
            const top = document.createElement("span");
            top.className = "font-bold";
            top.textContent = `Ver ${v}`;
            const sub = document.createElement("span");
            sub.id = `version-sub-${v}`;
            sub.className = "text-[9px] opacity-80 max-w-[5.5rem] truncate";
            sub.textContent = this.versionSubLabel(v, data);
            btn.appendChild(top);
            btn.appendChild(sub);
            btn.title = proj.style === "gugak"
                ? `${data.variant_name}: ${data.jangdan_name} · ${data.tori_name} · ${data.bak_bpm}박/분\n${data.direction}`
                : `${data.variant_name || ""}${data.direction ? "\n" + data.direction : ""}`;
            box.appendChild(btn);
        });
        this.highlightVersionTab(this.activeVersion);
    }

    renderVersionPicker() {
        const panel = document.getElementById("version-picker");
        const cards = document.getElementById("version-cards");
        const proj = this.currentProject;
        if (!panel || !cards) return;
        if (!proj || proj.style !== "fusion") { panel.classList.add("hidden"); return; }
        panel.classList.remove("hidden");
        const round = proj.fusion_settings ? proj.fusion_settings.variation_round : 0;
        const roundEl = document.getElementById("version-picker-round");
        if (roundEl) roundEl.textContent = round ? `변주 ${round}회차` : "장르별 추천 순";
        const esc = t => this.escapeHtml(t);
        cards.innerHTML = Object.entries(proj.versions).map(([v, d], i) => {
            const active = v === this.activeVersion;
            const fit = d.fit || 0;
            const badge = !round && i === 0 ? `<span class="ml-1 px-1 rounded bg-emerald-600 text-white text-[9px]">추천</span>` : "";
            return `<div class="p-2 rounded-lg border ${active ? "border-emerald-500 bg-emerald-950/40" : "border-gray-800 bg-gray-900/60"}">
                <div class="flex items-center justify-between">
                    <span class="text-[11px] font-bold text-white">${v}. ${esc(d.variant_name || d.genre_name)}${badge}</span>
                    <span class="text-[10px] text-gray-400 font-mono">${esc(d.key_name || "")} · ${Math.round(d.bpm)}</span>
                </div>
                ${round ? "" : `<div class="mt-1 h-1 rounded bg-gray-800"><div class="h-1 rounded bg-emerald-500" style="width:${fit}%"></div></div>`}
                <div class="mt-1 text-[10px] text-gray-400 leading-snug">${esc(d.reason || d.direction || "")}${round ? "" : ` <span class="text-emerald-400">${fit}%</span>`}</div>
                <div class="mt-1.5 flex gap-1">
                    <button data-act="listen" data-version="${v}" class="flex-1 px-1.5 py-0.5 rounded bg-gray-800 hover:bg-gray-700 text-[10px] text-gray-200">▶ 후렴 듣기</button>
                    <button data-act="choose" data-version="${v}" class="flex-1 px-1.5 py-0.5 rounded ${active ? "bg-emerald-700 text-white" : "bg-gray-800 hover:bg-gray-700 text-gray-200"} text-[10px]">${active ? "✓ 선택됨" : "선택"}</button>
                    <button data-act="vary" data-version="${v}" class="flex-1 px-1.5 py-0.5 rounded bg-indigo-800 hover:bg-indigo-700 text-[10px] text-white">변주 3개</button>
                </div>
            </div>`;
        }).join("");
    }

    async onVersionCardAction(act, v) {
        if (!this.currentProject || !this.currentProject.versions[v]) return;
        if (act === "choose") {
            this.switchVersion(v);
        } else if (act === "listen") {
            this.switchVersion(v);
            const chorus = this.currentProject.sections.find(s => /chorus|훅|후렴/i.test(s.name));
            this.audioEngine.stop();
            const beat = chorus ? chorus.start_measure * 4 : 0;
            this.audioEngine.seek(beat);
            this.pianoRoll.setPlayhead(beat);
            this.ensureSungVocals();
            this.audioEngine.play(beat);
            this.updatePlayButton(true);
        } else if (act === "vary") {
            await this.makeVariations(v);
        }
    }

    async makeVariations(v) {
        const name = this.currentProject.versions[v].variant_name;
        this.audioEngine.stop();
        this.showToast(`'${name}'을(를) 바탕으로 변주를 만드는 중...`, "info");
        try {
            const res = await fetch("/api/fusion/variations", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ project: this.currentProject, version: v }),
            });
            if (!res.ok) throw new Error((await res.json()).detail || `HTTP ${res.status}`);
            this.currentProject = await res.json();
            this.activeVersion = "A";
            this.selectedSection = null;
            this.audioEngine.setProject(this.currentProject, "A");
            this.pianoRoll.setProject(this.currentProject, "A", this.activeTrackId);
            this.renderTimeline();
            this.renderLeadSheet();
            this.updateRegenerateSectionSelect();
            this.updateProjectLabels();
            this.showToast("A는 고른 버전 그대로, B·C·D는 새 훅 선율·리듬·키를 바꾼 변주예요. 들어 보고 또 골라 보세요.", "success");
        } catch (err) {
            this.showToast("변주 생성 실패: " + err.message, "error");
        }
    }

    collectFusionPayload(poem, key, vocalRange) {
        const songBox = document.getElementById("input-song-lyrics");
        let song = songBox ? songBox.value : "";
        if (this.songLyricsStale && !this.songLyricsEdited) song = "";
        const genres = [...document.querySelectorAll("#fusion-genre-checks input:checked")].map(el => el.value);
        return {
            genre: "fusion",
            style: "fusion",
            poem,
            song_lyrics: song.trim() ? song : null,
            preset_id: this.currentPresetId || null,
            key: key || "auto",
            vocal_range: vocalRange,
            title: this.pendingTitle || null,
            genres: genres.length ? genres : null,
            lyric_style: this.currentLyricStyle(),
        };
    }

    currentLyricStyle() {
        return document.getElementById("select-lyric-style")?.value || "modern";
    }

    renderFusionGenreChecks(order) {
        const box = document.getElementById("fusion-genre-checks");
        if (!box || !this.fusionGenres) return;
        const checked = new Set([...box.querySelectorAll("input:checked")].map(el => el.value));
        const first = box.children.length === 0;
        const ids = order && order.length ? order : this.fusionGenres.map(g => g.id);
        box.innerHTML = "";
        ids.forEach(id => {
            const g = this.fusionGenres.find(x => x.id === id);
            if (!g) return;
            const label = document.createElement("label");
            label.className = "flex items-center gap-1.5 px-1.5 py-1 rounded bg-gray-900 border border-gray-800 cursor-pointer";
            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.value = g.id;
            cb.checked = first || checked.has(g.id);
            cb.className = "accent-emerald-500";
            const span = document.createElement("span");
            span.textContent = g.name;
            label.appendChild(cb);
            label.appendChild(span);
            box.appendChild(label);
        });
    }

    async arrangeSong(opts = {}) {
        const poem = document.getElementById("input-lyrics")?.value || "";
        if (!poem.trim()) {
            if (!opts.quiet) this.showToast("먼저 시를 입력하거나 작품을 불러오세요.", "error");
            return;
        }
        try {
            const res = await fetch("/api/fusion/arrange", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ poem, preset_id: this.currentPresetId || null, lyric_style: this.currentLyricStyle() }),
            });
            if (!res.ok) throw new Error((await res.json()).detail || `HTTP ${res.status}`);
            const data = await res.json();
            const box = document.getElementById("input-song-lyrics");
            if (box) box.value = data.song_lyrics;
            this.songLyricsStale = false;
            this.songLyricsEdited = false;
            document.getElementById("fusion-stale-note")?.classList.add("hidden");
            this.renderFusionMood(data);
            this.renderFusionGenreChecks(data.mood.genres.map(g => g.genre));
            const wantModern = this.currentLyricStyle() === "modern";
            document.getElementById("fusion-style-note")?.classList.toggle("hidden", !(wantModern && !data.modern_available));
            if (!opts.quiet) {
                this.showToast(data.lyric_style === "modern"
                    ? "요즘 노랫말로 개사한 가사를 구성했어요. 원문은 브리지에서 인용돼요. 자유롭게 고친 뒤 '장르별 버전 만들기'를 누르세요."
                    : data.has_preset_rewrite
                        ? "원문 + 현대어 훅으로 가사를 구성했어요. 자유롭게 고친 뒤 '장르별 버전 만들기'를 누르세요."
                        : "원문의 핵심 구절로 훅을 만들었어요. 현대어 가사를 직접 써 넣으면 더 좋아요.", "success");
            }
        } catch (err) {
            if (!opts.quiet) this.showToast("가사 구성 중 오류: " + err.message, "error");
        }
    }

    renderFusionMood(data) {
        const box = document.getElementById("fusion-mood");
        if (!box || !data || !data.mood) return;
        const esc = t => this.escapeHtml(t);
        const names = Object.fromEntries((this.fusionGenres || []).map(g => [g.id, g.name]));
        let html = `<div class="text-[10px] text-gray-400">${esc(data.form_name)} · 시의 정서</div><div class="flex flex-wrap gap-1">`;
        data.mood.themes.slice(0, 4).forEach(t => {
            html += `<span class="px-1.5 py-0.5 rounded bg-emerald-950 border border-emerald-800 text-[10px] text-emerald-200">${esc(t.name)} ${Math.round(t.share * 100)}%</span>`;
        });
        html += `</div><div class="text-[10px] text-gray-400 pt-1">어울리는 장르</div>`;
        data.mood.genres.forEach(g => {
            html += `<div class="flex items-center gap-1.5 text-[10px]"><span class="w-20 text-gray-200 truncate">${esc(names[g.genre] || g.genre)}</span>
                <div class="flex-1 h-1 rounded bg-gray-800"><div class="h-1 rounded bg-emerald-500" style="width:${g.fit}%"></div></div>
                <span class="w-7 text-right text-gray-400">${g.fit}</span></div>`;
        });
        box.innerHTML = html;
        box.classList.remove("hidden");
    }

    renderFusionLeadSheet(container) {
        const proj = this.currentProject;
        const ver = proj.versions[this.activeVersion] || {};
        const esc = t => this.escapeHtml(t);
        const originStyle = {
            original: ["원문", "bg-amber-900/60 text-amber-200"],
            modern: ["현대어", "bg-sky-900/60 text-sky-200"],
            hook: ["훅", "bg-emerald-900/60 text-emerald-200"],
        };
        let html = `<div class="mb-4 p-2.5 rounded-lg bg-emerald-950/30 border border-emerald-800/40 text-xs space-y-1">`;
        html += `<div class="font-bold text-emerald-200">${esc(ver.variant_name || ver.genre_name || "")}</div>`;
        html += `<div class="text-gray-300">키 ${esc(ver.key_name)} · ${Math.round(ver.bpm)} BPM${ver.final_chorus_modulation ? ` · 마지막 후렴 +${ver.final_chorus_modulation}키` : ""}</div>`;
        html += `<div class="text-[11px] text-gray-400">${esc(ver.direction || "")}</div></div>`;
        const chordsBySection = {};
        (ver.sheet_chords || []).forEach(c => { (chordsBySection[c.section] = chordsBySection[c.section] || []).push(c.chord); });
        (proj.sections || []).forEach(sec => {
            html += `<div class="mb-4 pb-3 border-b border-gray-800">`;
            html += `<div class="flex items-center justify-between mb-1.5"><span class="text-xs font-bold text-indigo-400 px-2 py-0.5 rounded bg-indigo-950/60 border border-indigo-800">${esc(sec.name)}</span>`;
            html += `<span class="text-[11px] text-gray-500 font-mono">${sec.measures}마디</span></div>`;
            const chords = chordsBySection[sec.name] || [];
            if (chords.length) {
                html += `<div class="mb-1.5 flex flex-wrap gap-1">` + chords.map(c => `<span class="px-1 rounded bg-gray-800 text-[10px] font-mono text-purple-300">${esc(c)}</span>`).join("") + `</div>`;
            }
            if (sec.lines && sec.lines.length) {
                sec.lines.forEach(line => {
                    const [label, cls] = originStyle[line.origin] || originStyle.original;
                    html += `<div class="text-sm text-gray-200 leading-relaxed"><span class="mr-1.5 text-[10px] px-1 rounded ${cls}">${label}</span>${esc(line.text)}</div>`;
                });
            } else {
                html += `<div class="text-xs text-gray-500 italic">${sec.type === "outro" ? "아웃트로 — 국악기가 주제 선율로 마무리" : "연주 — 국악기가 훅 선율(주제)을 들려줌"}</div>`;
            }
            html += `</div>`;
        });
        container.innerHTML = html;
    }

    renderGugakLeadSheet(container) {
        const proj = this.currentProject;
        const ver = proj.versions[this.activeVersion] || {};
        const esc = t => this.escapeHtml(t);
        let html = `<div class="mb-4 p-2.5 rounded-lg bg-amber-950/30 border border-amber-800/40 text-xs space-y-1">`;
        html += `<div class="font-bold text-amber-200">${esc(ver.variant_name || "")}</div>`;
        html += `<div class="text-gray-300">${esc(proj.poem ? proj.poem.form_name : "")} · ${esc(ver.jangdan_name)} · ${esc(ver.tori_name)} · 종지음 ${esc(ver.final_note)} · ${ver.bak_bpm}박/분</div>`;
        html += `<div class="text-[11px] text-gray-400">${esc(ver.direction || "")}</div>`;
        html += `</div>`;
        (proj.sections || []).forEach(sec => {
            html += `<div class="mb-4 pb-3 border-b border-gray-800">`;
            html += `<div class="flex items-center justify-between mb-1.5">`;
            html += `<span class="text-xs font-bold text-indigo-400 px-2 py-0.5 rounded bg-indigo-950/60 border border-indigo-800">${esc(sec.name)}</span>`;
            html += `<span class="text-[11px] text-gray-500 font-mono">${sec.measures}마디</span></div>`;
            if (sec.lines && sec.lines.length) {
                sec.lines.forEach(line => {
                    const label = line.label ? `<span class="mr-1.5 text-[10px] px-1 rounded bg-amber-900/60 text-amber-200">${esc(line.label)}</span>` : "";
                    const feet = (line.eumbo_text || [line.text]).map(esc).join(` <span class="text-gray-600">/</span> `);
                    html += `<div class="text-sm text-gray-200 leading-relaxed">${label}${feet}</div>`;
                });
            } else {
                html += `<div class="text-xs text-gray-500 italic">${sec.type === "Intro" ? "전주 (악기 다스름)" : "마무리 (장단 맺음)"}</div>`;
            }
            html += `</div>`;
        });
        const checks = proj.poem && proj.poem.checks ? proj.poem.checks : [];
        if (checks.length) {
            html += `<div class="text-[11px] space-y-0.5">` + checks.map(c => `<div class="${c.ok ? "text-emerald-400" : "text-amber-400"}">${c.ok ? "✓" : "!"} ${esc(c.message)}</div>`).join("") + `</div>`;
        }
        container.innerHTML = html;
    }

    showToast(message, type = "info") {
        const toast = document.createElement("div");
        const bgColor = type === "success" ? "bg-emerald-600" :
                        type === "error" ? "bg-red-600" :
                        type === "warning" ? "bg-amber-600" : "bg-indigo-600";
        toast.className = `fixed bottom-5 right-5 px-4 py-3 rounded-lg shadow-xl text-white text-sm font-medium z-50 flex items-center transition-all duration-300 transform translate-y-3 ${bgColor}`;
        // textContent (not innerHTML): messages contain titles like "<서시>" and
        // server error text, which must be shown literally rather than parsed as HTML.
        const span = document.createElement("span");
        span.textContent = message;
        toast.appendChild(span);
        document.body.appendChild(toast);

        requestAnimationFrame(() => {
            toast.classList.remove("translate-y-3");
        });

        setTimeout(() => {
            toast.classList.add("opacity-0", "translate-y-3");
            setTimeout(() => toast.remove(), 300);
        }, 3200);
    }
}

// Bootstrap application on DOMContentLoaded
window.addEventListener("DOMContentLoaded", () => {
    window.app = new LyricFlowApp();
});
