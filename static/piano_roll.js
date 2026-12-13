/**
 * LyricFlow AI - Interactive Canvas Piano Roll Editor
 * Features:
 * - Multi-track note visualization with ghost tracks
 * - Note editing: add, delete, pitch shift, time move, duration stretch
 * - Snap to 16th / 8th notes
 * - Lyric syllable display on melody notes
 * - Synchronized animated playhead
 * - Interactive piano keyboard with instant preview
 */

class PianoRoll {
    constructor(canvas, container, audioEngine) {
        this.canvas = canvas;
        this.container = container;
        this.ctx = canvas.getContext("2d");
        this.audioEngine = audioEngine;

        // Viewport metrics
        this.minPitch = 36; // C2
        this.maxPitch = 84; // C6
        this.numKeys = this.maxPitch - this.minPitch + 1;
        
        this.keyWidth = 54;
        this.rulerHeight = 44;
        this.rowHeight = 18;
        this.pixelsPerBeat = 40;
        
        this.scrollX = 0;
        this.scrollY = 0;
        
        this.snapDiv = 4; // 1/4 of a beat = 1/16th note
        this.currentPlayheadBeat = 0;
        
        // State
        this.project = null;
        this.activeVersion = "A";
        this.activeTrackId = "lead";
        this.selectedNote = null;
        this.hoveredNote = null;
        this.showGhostTracks = true;
        
        // Mouse drag state
        this.isDragging = false;
        this.dragMode = null; // 'move', 'resize', 'pan'
        this.dragStartX = 0;
        this.dragStartY = 0;
        this.dragOrigNote = null;
        
        this.onNoteChanged = null;
        this.onSeek = null;
        
        this.initCanvasSize();
        this.attachEvents();
        this.render();

        // Responsive canvas resizing
        window.addEventListener("resize", () => {
            this.initCanvasSize();
            this.render();
        });
        if (window.ResizeObserver && this.container) {
            this.resizeObserver = new ResizeObserver(() => {
                this.initCanvasSize();
                this.render();
            });
            this.resizeObserver.observe(this.container);
        }
    }

    initCanvasSize() {
        const dpr = window.devicePixelRatio || 1;
        const rect = this.container.getBoundingClientRect();
        this.width = rect.width || 800;
        this.height = rect.height || 500;
        
        this.canvas.width = this.width * dpr;
        this.canvas.height = this.height * dpr;
        this.canvas.style.width = `${this.width}px`;
        this.canvas.style.height = `${this.height}px`;
        this.ctx.scale(dpr, dpr);
    }

    setProject(project, activeVersion = "A", activeTrackId = "lead") {
        this.project = project;
        this.activeVersion = activeVersion;
        this.activeTrackId = activeTrackId;
        this.selectedNote = null;
        
        // Auto-center vertically on notes
        this.centerOnTrack();
        this.render();
    }

    setActiveTrack(trackId) {
        this.activeTrackId = trackId;
        this.selectedNote = null;
        this.centerOnTrack();
        this.render();
    }

    setActiveVersion(versionKey) {
        this.activeVersion = versionKey;
        this.selectedNote = null;
        this.render();
    }

    centerOnTrack() {
        const notes = this.getActiveTrackNotes();
        if (notes && notes.length > 0) {
            const avgPitch = notes.reduce((sum, n) => sum + n.pitch, 0) / notes.length;
            const targetY = (this.maxPitch - avgPitch) * this.rowHeight;
            this.scrollY = Math.max(0, targetY - (this.height - this.rulerHeight) / 2);
        } else {
            // Default center around C4 (60)
            this.scrollY = (this.maxPitch - 60) * this.rowHeight - (this.height - this.rulerHeight) / 2;
        }
    }

    getActiveTrackNotes() {
        if (!this.project || !this.project.versions) return [];
        const ver = this.project.versions[this.activeVersion];
        if (!ver || !ver.tracks || !ver.tracks[this.activeTrackId]) return [];
        return ver.tracks[this.activeTrackId].notes || [];
    }

    setPlayhead(beat) {
        this.currentPlayheadBeat = beat;
        
        // Auto-follow playhead if playing off screen
        const playheadX = this.keyWidth + (beat * this.pixelsPerBeat) - this.scrollX;
        if (playheadX > this.width - 80) {
            this.scrollX += 160;
        } else if (playheadX < this.keyWidth && beat > 0) {
            this.scrollX = Math.max(0, (beat * this.pixelsPerBeat) - 80);
        }
        
        this.render();
    }

    isBlackKey(pitch) {
        const semitone = pitch % 12;
        return [1, 3, 6, 8, 10].includes(semitone);
    }

    pitchToNoteName(pitch) {
        const names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
        const octave = Math.floor(pitch / 12) - 1;
        return `${names[pitch % 12]}${octave}`;
    }

    pitchToY(pitch) {
        return this.rulerHeight + (this.maxPitch - pitch) * this.rowHeight - this.scrollY;
    }

    yToPitch(y) {
        const rawPitch = this.maxPitch - Math.floor((y - this.rulerHeight + this.scrollY) / this.rowHeight);
        return Math.max(this.minPitch, Math.min(this.maxPitch, rawPitch));
    }

    beatToX(beat) {
        return this.keyWidth + (beat * this.pixelsPerBeat) - this.scrollX;
    }

    xToBeat(x) {
        return Math.max(0, (x - this.keyWidth + this.scrollX) / this.pixelsPerBeat);
    }

    snapBeat(beat) {
        return Math.round(beat * this.snapDiv) / this.snapDiv;
    }

    render() {
        const ctx = this.ctx;
        const width = this.width;
        const height = this.height;

        ctx.clearRect(0, 0, width, height);

        // 1. Grid Background
        ctx.fillStyle = "#111827"; // Tailwind gray-900
        ctx.fillRect(0, 0, width, height);

        // Pitch lanes
        for (let pitch = this.maxPitch; pitch >= this.minPitch; pitch--) {
            const y = this.pitchToY(pitch);
            if (y + this.rowHeight < this.rulerHeight || y > height) continue;

            const isBlack = this.isBlackKey(pitch);
            ctx.fillStyle = isBlack ? "#161E2E" : "#1F2937";
            ctx.fillRect(this.keyWidth, y, width - this.keyWidth, this.rowHeight);

            // Subtle octave divider
            if (pitch % 12 === 0) {
                ctx.fillStyle = "#374151";
                ctx.fillRect(this.keyWidth, y + this.rowHeight - 1, width - this.keyWidth, 1);
            }
        }

        // Beat and Measure Vertical Grid Lines
        const totalMeasures = (this.project && this.project.total_measures) ? this.project.total_measures : 32;
        const totalBeats = totalMeasures * 4;

        for (let beat = 0; beat <= totalBeats; beat += (1.0 / this.snapDiv)) {
            const x = this.beatToX(beat);
            if (x < this.keyWidth || x > width) continue;

            const isMeasure = (beat % 4 === 0);
            const isQuarter = (beat % 1 === 0);

            if (isMeasure) {
                ctx.strokeStyle = "#4B5563"; // measure line
                ctx.lineWidth = 1.5;
            } else if (isQuarter) {
                ctx.strokeStyle = "#2D3748"; // beat line
                ctx.lineWidth = 1.0;
            } else {
                ctx.strokeStyle = "#1F2937"; // 16th sub-beat
                ctx.lineWidth = 0.5;
            }

            ctx.beginPath();
            ctx.moveTo(x, this.rulerHeight);
            ctx.lineTo(x, height);
            ctx.stroke();
        }

        // 2. Ghost Tracks (Other tracks in muted translucent colors)
        if (this.showGhostTracks && this.project && this.project.versions) {
            const ver = this.project.versions[this.activeVersion];
            if (ver && ver.tracks) {
                for (const [tId, tObj] of Object.entries(ver.tracks)) {
                    if (tId === this.activeTrackId) continue;
                    const ghostColor = tId === "chords" ? "rgba(139, 92, 246, 0.22)" :
                                       tId === "bass" ? "rgba(59, 130, 246, 0.22)" :
                                       tId === "lead" ? "rgba(16, 185, 129, 0.22)" :
                                       tId === "gugak" ? "rgba(249, 115, 22, 0.24)" :
                                       "rgba(245, 158, 11, 0.22)";

                    ctx.fillStyle = ghostColor;
                    for (const note of (tObj.notes || [])) {
                        const nx = this.beatToX(note.time);
                        const ny = this.pitchToY(note.pitch);
                        const nw = Math.max(2, note.duration * this.pixelsPerBeat);
                        if (nx + nw >= this.keyWidth && nx <= width && ny + this.rowHeight >= this.rulerHeight && ny <= height) {
                            ctx.fillRect(nx, ny + 2, nw, this.rowHeight - 4);
                        }
                    }
                }
            }
        }

        // 3. Active Track Notes
        const activeNotes = this.getActiveTrackNotes();
        const activeColor = this.activeTrackId === "lead" ? "#10B981" :
                            this.activeTrackId === "chords" ? "#8B5CF6" :
                            this.activeTrackId === "bass" ? "#3B82F6" :
                            this.activeTrackId === "gugak" ? "#F97316" : "#F59E0B";

        for (const note of activeNotes) {
            const nx = this.beatToX(note.time);
            const ny = this.pitchToY(note.pitch);
            const nw = Math.max(3, note.duration * this.pixelsPerBeat);

            if (nx + nw < this.keyWidth || nx > width || ny + this.rowHeight < this.rulerHeight || ny > height) {
                continue;
            }

            const isSelected = (this.selectedNote === note);
            const isHovered = (this.hoveredNote === note);

            // Note body
            ctx.fillStyle = isSelected ? "#F43F5E" : (isHovered ? "#34D399" : activeColor);
            ctx.beginPath();
            ctx.roundRect(nx, ny + 1, nw, this.rowHeight - 2, 3);
            ctx.fill();

            // Border
            ctx.strokeStyle = isSelected ? "#FFE4E6" : "#FFFFFF55";
            ctx.lineWidth = isSelected ? 2 : 1;
            ctx.stroke();

            // Resize handle on right
            if (nw > 14) {
                ctx.fillStyle = "#FFFFFF88";
                ctx.fillRect(nx + nw - 4, ny + 3, 2, this.rowHeight - 6);
            }

            // Note Text: Pitch name + Lyric syllable
            ctx.fillStyle = "#FFFFFF";
            ctx.font = "bold 11px -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif";
            ctx.textBaseline = "middle";
            
            let label = "";
            if (note.lyric) {
                label = `${note.lyric} (${this.pitchToNoteName(note.pitch)})`;
            } else {
                label = this.pitchToNoteName(note.pitch);
            }

            if (nw > 20) {
                ctx.save();
                ctx.beginPath();
                ctx.rect(nx + 3, ny + 1, nw - 6, this.rowHeight - 2);
                ctx.clip();
                ctx.fillText(label, nx + 4, ny + (this.rowHeight / 2));
                ctx.restore();
            }
        }

        // 4. Playhead Vertical Glow Line
        const phX = this.beatToX(this.currentPlayheadBeat);
        if (phX >= this.keyWidth && phX <= width) {
            // Glow
            ctx.strokeStyle = "rgba(239, 68, 68, 0.4)";
            ctx.lineWidth = 4;
            ctx.beginPath();
            ctx.moveTo(phX, this.rulerHeight);
            ctx.lineTo(phX, height);
            ctx.stroke();

            // Center Line
            ctx.strokeStyle = "#EF4444";
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.moveTo(phX, 0);
            ctx.lineTo(phX, height);
            ctx.stroke();

            // Playhead pointer flag on top
            ctx.fillStyle = "#EF4444";
            ctx.beginPath();
            ctx.moveTo(phX - 6, 0);
            ctx.lineTo(phX + 6, 0);
            ctx.lineTo(phX, 10);
            ctx.closePath();
            ctx.fill();
        }

        // 5. Left Piano Keyboard Column (Frozen on X)
        ctx.fillStyle = "#1E293B";
        ctx.fillRect(0, 0, this.keyWidth, height);

        for (let pitch = this.maxPitch; pitch >= this.minPitch; pitch--) {
            const y = this.pitchToY(pitch);
            if (y + this.rowHeight < this.rulerHeight || y > height) continue;

            const isBlack = this.isBlackKey(pitch);
            ctx.fillStyle = isBlack ? "#0F172A" : "#F8FAFC";
            ctx.fillRect(0, y, this.keyWidth, this.rowHeight - 1);

            // Key divider
            ctx.fillStyle = "#334155";
            ctx.fillRect(0, y + this.rowHeight - 1, this.keyWidth, 1);

            // Note label (for C's or black keys)
            if (pitch % 12 === 0 || isBlack) {
                ctx.fillStyle = isBlack ? "#94A3B8" : "#334155";
                ctx.font = isBlack ? "9px monospace" : "bold 10px monospace";
                ctx.textBaseline = "middle";
                ctx.fillText(this.pitchToNoteName(pitch), 6, y + this.rowHeight / 2);
            }
        }

        // 6. Top Ruler & Section Headers (Frozen on Y)
        ctx.fillStyle = "#0F172A";
        ctx.fillRect(0, 0, width, this.rulerHeight);

        // Section Badges (Intro, Verse, Chorus...)
        if (this.project && this.project.sections) {
            for (const sec of this.project.sections) {
                const secStartBeat = sec.start_measure * 4;
                const secEndBeat = secStartBeat + (sec.measures * 4);
                const sx = this.beatToX(secStartBeat);
                const sw = (sec.measures * 4) * this.pixelsPerBeat;

                if (sx + sw < this.keyWidth || sx > width) continue;

                // Section Color
                const secColor = sec.type === "Chorus" ? "rgba(244, 63, 94, 0.4)" :
                                 sec.type === "Verse" ? "rgba(59, 130, 246, 0.4)" :
                                 sec.type === "Bridge" ? "rgba(168, 85, 247, 0.4)" : "rgba(100, 116, 139, 0.4)";
                
                ctx.fillStyle = secColor;
                ctx.fillRect(Math.max(this.keyWidth, sx), 2, sw, 18);
                
                ctx.fillStyle = "#F1F5F9";
                ctx.font = "bold 11px sans-serif";
                ctx.textBaseline = "middle";
                ctx.fillText(`${sec.name} (${sec.measures}M)`, Math.max(this.keyWidth + 4, sx + 4), 11);
            }
        }

        // Measure Number ticks
        for (let beat = 0; beat <= totalBeats; beat += 4) {
            const mx = this.beatToX(beat);
            if (mx < this.keyWidth || mx > width) continue;

            const measureNum = Math.floor(beat / 4) + 1;
            ctx.fillStyle = "#94A3B8";
            ctx.font = "10px monospace";
            ctx.textBaseline = "bottom";
            ctx.fillText(`M${measureNum}`, mx + 4, this.rulerHeight - 4);

            ctx.fillStyle = "#475569";
            ctx.fillRect(mx, this.rulerHeight - 6, 1, 6);
        }

        // Top Left Corner Box
        ctx.fillStyle = "#020617";
        ctx.fillRect(0, 0, this.keyWidth, this.rulerHeight);
        ctx.fillStyle = "#38BDF8";
        ctx.font = "bold 11px sans-serif";
        ctx.textBaseline = "middle";
        ctx.fillText("PIANO", 8, this.rulerHeight / 2);
    }

    findNoteAt(x, y) {
        if (x < this.keyWidth || y < this.rulerHeight) return null;
        const notes = this.getActiveTrackNotes();
        for (let i = notes.length - 1; i >= 0; i--) {
            const note = notes[i];
            const nx = this.beatToX(note.time);
            const ny = this.pitchToY(note.pitch);
            const nw = Math.max(3, note.duration * this.pixelsPerBeat);

            if (x >= nx && x <= nx + nw && y >= ny && y <= ny + this.rowHeight) {
                const isResize = (x >= nx + nw - 8);
                return { note, isResize };
            }
        }
        return null;
    }

    attachEvents() {
        // Resize observer
        window.addEventListener("resize", () => {
            this.initCanvasSize();
            this.render();
        });

        // Mouse Down
        this.canvas.addEventListener("mousedown", (e) => {
            const rect = this.canvas.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;

            // 1. Click on Top Ruler -> Seek Playhead
            if (y < this.rulerHeight && x >= this.keyWidth) {
                const beat = Math.max(0, this.xToBeat(x));
                this.setPlayhead(beat);
                if (this.onSeek) this.onSeek(beat);
                return;
            }

            // 2. Click on Piano Key -> Sound Preview
            if (x < this.keyWidth && y >= this.rulerHeight) {
                const pitch = this.yToPitch(y);
                if (this.audioEngine) {
                    this.audioEngine.init();
                    this.audioEngine.playSynthNote(
                        this.audioEngine.ctx, this.activeTrackId, pitch,
                        this.audioEngine.ctx.currentTime, 0.4, 0.8
                    );
                }
                return;
            }

            // 3. Middle click or Space/Alt -> Pan
            if (e.button === 1 || e.altKey) {
                this.isDragging = true;
                this.dragMode = "pan";
                this.dragStartX = x;
                this.dragStartY = y;
                return;
            }

            // 4. Click Note or Grid
            const hit = this.findNoteAt(x, y);
            if (hit) {
                this.selectedNote = hit.note;
                this.isDragging = true;
                this.dragMode = hit.isResize ? "resize" : "move";
                this.dragStartX = x;
                this.dragStartY = y;
                this.dragOrigNote = { ...hit.note };

                // Preview sound
                if (this.audioEngine) {
                    this.audioEngine.init();
                    this.audioEngine.playSynthNote(
                        this.audioEngine.ctx, this.activeTrackId, hit.note.pitch,
                        this.audioEngine.ctx.currentTime, 0.3, 0.8
                    );
                }
            } else {
                // Click empty space -> Create new Note
                const clickedPitch = this.yToPitch(y);
                const rawBeat = this.xToBeat(x);
                const snappedBeat = this.snapBeat(rawBeat);

                const newNote = {
                    pitch: clickedPitch,
                    time: snappedBeat,
                    duration: 1.0, // 1 quarter note default
                    velocity: 85,
                    lyric: "",
                };

                const notes = this.getActiveTrackNotes();
                notes.push(newNote);
                notes.sort((a, b) => a.time - b.time);

                this.selectedNote = newNote;
                this.isDragging = true;
                this.dragMode = "resize"; // immediately allow dragging length
                this.dragStartX = x;
                this.dragStartY = y;
                this.dragOrigNote = { ...newNote };

                // Play preview sound
                if (this.audioEngine) {
                    this.audioEngine.init();
                    this.audioEngine.playSynthNote(
                        this.audioEngine.ctx, this.activeTrackId, clickedPitch,
                        this.audioEngine.ctx.currentTime, 0.35, 0.8
                    );
                }

                if (this.onNoteChanged) this.onNoteChanged();
            }
            this.render();
        });

        // Mouse Move
        this.canvas.addEventListener("mousemove", (e) => {
            const rect = this.canvas.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;

            if (this.isDragging && this.dragMode) {
                if (this.dragMode === "pan") {
                    this.scrollX = Math.max(0, this.scrollX - (x - this.dragStartX));
                    this.scrollY = Math.max(0, this.scrollY - (y - this.dragStartY));
                    this.dragStartX = x;
                    this.dragStartY = y;
                    this.render();
                    return;
                }

                if (!this.selectedNote || !this.dragOrigNote) return;

                if (this.dragMode === "move") {
                    const deltaBeats = (x - this.dragStartX) / this.pixelsPerBeat;
                    const newTime = Math.max(0, this.snapBeat(this.dragOrigNote.time + deltaBeats));
                    const newPitch = this.yToPitch(y);

                    if (this.selectedNote.pitch !== newPitch) {
                        // Pitch shifted -> play sound
                        if (this.audioEngine) {
                            this.audioEngine.playSynthNote(
                                this.audioEngine.ctx, this.activeTrackId, newPitch,
                                this.audioEngine.ctx.currentTime, 0.2, 0.8
                            );
                        }
                    }

                    this.selectedNote.time = newTime;
                    this.selectedNote.pitch = newPitch;
                } else if (this.dragMode === "resize") {
                    const deltaBeats = (x - this.dragStartX) / this.pixelsPerBeat;
                    const minDur = 1.0 / this.snapDiv;
                    const newDur = Math.max(minDur, this.snapBeat(this.dragOrigNote.duration + deltaBeats));
                    this.selectedNote.duration = newDur;
                }

                this.render();
                return;
            }

            // Hover state & cursor styling
            const hit = this.findNoteAt(x, y);
            this.hoveredNote = hit ? hit.note : null;

            if (hit && hit.isResize) {
                this.canvas.style.cursor = "ew-resize";
            } else if (hit) {
                this.canvas.style.cursor = "move";
            } else if (x < this.keyWidth) {
                this.canvas.style.cursor = "pointer";
            } else if (y < this.rulerHeight) {
                this.canvas.style.cursor = "pointer";
            } else {
                this.canvas.style.cursor = "crosshair";
            }
            this.render();
        });

        // Mouse Up
        window.addEventListener("mouseup", () => {
            if (this.isDragging) {
                this.isDragging = false;
                this.dragMode = null;
                this.dragOrigNote = null;
                const notes = this.getActiveTrackNotes();
                notes.sort((a, b) => a.time - b.time);
                if (this.onNoteChanged) this.onNoteChanged();
                this.render();
            }
        });

        // Double Click -> Delete note
        this.canvas.addEventListener("dblclick", (e) => {
            const rect = this.canvas.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;

            const hit = this.findNoteAt(x, y);
            if (hit) {
                this.deleteNote(hit.note);
            }
        });

        // Wheel -> Scroll & Zoom
        this.canvas.addEventListener("wheel", (e) => {
            e.preventDefault();
            if (e.ctrlKey) {
                // Zoom
                const zoomFactor = e.deltaY > 0 ? 0.9 : 1.1;
                this.pixelsPerBeat = Math.max(15, Math.min(120, this.pixelsPerBeat * zoomFactor));
            } else if (e.shiftKey) {
                // Horizontal scroll
                this.scrollX = Math.max(0, this.scrollX + e.deltaY);
            } else {
                // Vertical scroll
                this.scrollY = Math.max(0, this.scrollY + e.deltaY * 0.8);
            }
            this.render();
        }, { passive: false });

        // Keydown -> Delete selected note
        window.addEventListener("keydown", (e) => {
            if ((e.key === "Delete" || e.key === "Backspace") && this.selectedNote) {
                // Don't delete if focused in an input/textarea
                if (["INPUT", "TEXTAREA"].includes(document.activeElement.tagName)) return;
                this.deleteNote(this.selectedNote);
            }
        });
    }

    deleteNote(noteToDelete) {
        const notes = this.getActiveTrackNotes();
        const idx = notes.indexOf(noteToDelete);
        if (idx !== -1) {
            notes.splice(idx, 1);
            this.selectedNote = null;
            this.hoveredNote = null;
            if (this.onNoteChanged) this.onNoteChanged();
            this.render();
        }
    }
}

window.PianoRoll = PianoRoll;
