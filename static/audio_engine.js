/**
 * LyricFlow AI - Web Audio Multi-Track Synthesizer & Playback Engine
 * Provides real-time synthesized playback of Lead, Chords, Bass, and Drums,
 * beat-accurate scheduling, track volume/mute/solo, and Offline WAV rendering.
 */

class AudioEngine {
    constructor() {
        this.ctx = null;
        this.isPlaying = false;
        this.bpm = 95;
        this.currentBeat = 0;
        this.totalBeats = 64;
        this.project = null;
        this.activeVersion = "A";
        
        // Track settings (vocal, lead, chords, bass, drums)
        this.tracks = {
            vocal: { volume: 0.90, mute: false, solo: false },
            lead: { volume: 0.70, mute: false, solo: false },
            chords: { volume: 0.70, mute: false, solo: false },
            bass: { volume: 0.80, mute: false, solo: false },
            drums: { volume: 0.85, mute: false, solo: false },
            gugak: { volume: 0.65, mute: false, solo: false },
        };
        
        // Vocal audio clips & active nodes
        this.vocalClips = [];
        this.activeVocalNodes = [];
        // 가사 노래 보컬: 클립이 리드 멜로디를 대신 부를 때, 그 클립을 만든 리드 음표의 서명
        this.sungSignature = null;

        // Playhead listener
        this.onProgress = null; // callback(currentBeat)
        this.onEnded = null;
        
        // Scheduling
        this.lookahead = 25.0; // ms
        this.scheduleAheadTime = 0.2; // seconds
        this.nextNoteTime = 0.0;
        this.timerID = null;
        this.playbackStartAudioTime = 0;
        this.playbackStartBeat = 0;

        // 국악 instruments & 창 guide vocal (static/gugak_synth.js)
        const SynthClass = window.ModernSynth || window.GugakSynth;
        this.gugak = SynthClass ? new SynthClass() : null;
        this.voiceMeta = new WeakMap(); // lead note -> {syllable, continuation, lastOfSyllable}
    }

    init() {
        if (!this.ctx) {
            const AudioCtx = window.AudioContext || window.webkitAudioContext;
            this.ctx = new AudioCtx();
        }
        if (this.ctx.state === "suspended") {
            this.ctx.resume();
        }
    }

    setProject(project, activeVersion = "A") {
        this.project = project;
        this.activeVersion = activeVersion;
        this.bpm = project.bpm || 95;
        this.totalBeats = (project.total_measures || 16) * 4;
        this.prepareVoiceMeta(project);
    }

    /** Which syllable each 창 note sings (melisma notes continue the previous syllable). */
    prepareVoiceMeta(project) {
        if (!project || !project.versions) return;
        for (const ver of Object.values(project.versions)) {
            const notes = ver && ver.tracks && ver.tracks.lead ? ver.tracks.lead.notes || [] : [];
            const sorted = [...notes].sort((a, b) => a.time - b.time);
            let lastSyl = "";
            sorted.forEach((n, i) => {
                const cont = !n.lyric;
                if (n.lyric) lastSyl = n.lyric;
                const next = sorted[i + 1];
                const lastOfSyllable = !next || !!next.lyric || next.time - (n.time + n.duration) > 0.1;
                this.voiceMeta.set(n, { syllable: lastSyl, continuation: cont, lastOfSyllable });
            });
        }
    }

    /** Plays one note with the track's instrument (국악 synth) or the default synth. */
    playNote(ctx, trackId, trackObj, note, startTime, duration, gainLevel) {
        // a note may carry its own instrument (e.g. strings layered in the piano track)
        const inst = note.inst || (trackObj && trackObj.instrument);
        if (this.gugak && inst && this.gugak.canPlay(inst)) {
            let meta = this.voiceMeta.get(note);
            if (!meta) meta = { syllable: note.lyric || "", continuation: !note.lyric, lastOfSyllable: true };
            meta.male = this.project && this.project.vocal_range === "male";
            this.gugak.play(ctx, inst, note, startTime, duration, gainLevel, meta);
            return;
        }
        this.playSynthNote(ctx, trackId, note.pitch, startTime, duration, gainLevel);
    }

    async setVocalClips(clips, sungSignature = null) {
        this.stopVocalPlayback();
        this.vocalClips = [];
        this.sungSignature = null;
        if (!clips || !Array.isArray(clips)) return;

        this.init();
        for (const clip of clips) {
            if (!clip.audio_base64) continue;
            try {
                const binaryString = atob(clip.audio_base64);
                const bytes = new Uint8Array(binaryString.length);
                for (let i = 0; i < binaryString.length; i++) {
                    bytes[i] = binaryString.charCodeAt(i);
                }
                const audioBuffer = await this.ctx.decodeAudioData(bytes.buffer);
                this.vocalClips.push({
                    sectionName: clip.section_name,
                    startBeat: clip.start_beat,
                    durationBeats: clip.duration_beats,
                    buffer: audioBuffer
                });
            } catch (err) {
                console.warn("Failed to decode vocal clip for section:", clip.section_name, err);
            }
        }
        if (sungSignature && this.vocalClips.length) this.sungSignature = sungSignature;
    }

    /** 리드 음표(시각·길이·음높이·가사)와 템포로 만든 서명 — 가사 보컬이 지금 멜로디와 맞는지 확인용. */
    leadSignature(project = this.project, version = this.activeVersion) {
        const ver = project && project.versions && project.versions[version];
        if (!ver || !ver.tracks || !ver.tracks.lead) return "";
        const notes = [...(ver.tracks.lead.notes || [])].sort((a, b) => a.time - b.time);
        let h = 2166136261 >>> 0;
        const feed = (str) => {
            for (let i = 0; i < str.length; i++) {
                h ^= str.charCodeAt(i);
                h = Math.imul(h, 16777619) >>> 0;
            }
        };
        feed(String(Math.round((ver.bpm || project.bpm || 0) * 100)));
        for (const n of notes) feed(`|${Math.round(n.time * 1000)}:${Math.round(n.duration * 1000)}:${n.pitch}:${n.lyric || ""}`);
        return h.toString(16);
    }

    /** 가사 보컬 클립이 지금 리드 멜로디와 맞으면 true (이때 합성 가이드 보컬은 쉬고 클립이 노래함). */
    leadSungActive() {
        return !!(this.sungSignature && this.vocalClips.length && this.sungSignature === this.leadSignature());
    }

    /** 이 트랙의 음표를 소리 낼지 (가사 보컬이 리드를 대신하면 리드 합성음은 쉼). */
    trackPlays(trackId) {
        if (!this.isTrackAudible(trackId)) return false;
        if (trackId === "lead" && this.leadSungActive()) return false;
        return true;
    }

    /** 보컬 클립 출력: 가사 보컬은 악기와 같은 리버브 버스로, 낭독 클립은 그대로. */
    vocalOutput(ctx, gainNode) {
        if (this.sungSignature && this.gugak && typeof this.gugak.bus === "function") {
            const bus = this.gugak.bus(ctx);
            gainNode.connect(bus.dry);
            const send = ctx.createGain();
            send.gain.value = 0.38;
            gainNode.connect(send);
            send.connect(bus.send);
        } else {
            gainNode.connect(ctx.destination);
        }
    }

    startVocalPlayback(startBeat, nowAudioTime) {
        this.stopVocalPlayback();
        if (!this.vocalClips || this.vocalClips.length === 0 || !this.ctx) return;

        const secPerBeat = 60.0 / this.bpm;
        const vocalAudible = this.isTrackAudible("vocal");
        const vocalVol = this.tracks.vocal ? this.tracks.vocal.volume : 0.90;

        for (const clip of this.vocalClips) {
            const clipStartSec = clip.startBeat * secPerBeat;
            const clipEndSec = clipStartSec + clip.buffer.duration;
            const currentSec = startBeat * secPerBeat;

            if (clipStartSec >= currentSec) {
                const delay = clipStartSec - currentSec;
                const startTime = nowAudioTime + delay;

                const source = this.ctx.createBufferSource();
                source.buffer = clip.buffer;

                const gain = this.ctx.createGain();
                gain.gain.setValueAtTime(vocalAudible ? vocalVol : 0.0, startTime);

                source.connect(gain);
                this.vocalOutput(this.ctx, gain);

                source.start(startTime);
                this.activeVocalNodes.push({ source, gain });
            } else if (currentSec < clipEndSec) {
                const offset = currentSec - clipStartSec;
                const startTime = nowAudioTime;

                const source = this.ctx.createBufferSource();
                source.buffer = clip.buffer;

                const gain = this.ctx.createGain();
                gain.gain.setValueAtTime(vocalAudible ? vocalVol : 0.0, startTime);

                source.connect(gain);
                this.vocalOutput(this.ctx, gain);

                source.start(startTime, offset);
                this.activeVocalNodes.push({ source, gain });
            }
        }
    }

    stopVocalPlayback() {
        for (const node of this.activeVocalNodes) {
            try {
                node.source.stop();
                node.source.disconnect();
                node.gain.disconnect();
            } catch (e) {}
        }
        this.activeVocalNodes = [];
    }

    updateActiveVocalGain() {
        if (!this.ctx) return;
        const audible = this.isTrackAudible("vocal");
        const vol = this.tracks.vocal ? this.tracks.vocal.volume : 0.90;
        for (const node of this.activeVocalNodes) {
            try {
                node.gain.gain.setValueAtTime(audible ? vol : 0.0, this.ctx.currentTime);
            } catch (e) {}
        }
    }

    setTrackMute(trackId, isMuted) {
        if (this.tracks[trackId]) {
            this.tracks[trackId].mute = isMuted;
            if (trackId === "vocal") this.updateActiveVocalGain();
        }
    }

    setTrackSolo(trackId, isSolo) {
        if (this.tracks[trackId]) {
            this.tracks[trackId].solo = isSolo;
            this.updateActiveVocalGain();
        }
    }

    setTrackVolume(trackId, volume) {
        if (this.tracks[trackId]) {
            this.tracks[trackId].volume = Math.max(0, Math.min(1, volume));
            if (trackId === "vocal") this.updateActiveVocalGain();
        }
    }

    midiToFreq(midi) {
        return 440 * Math.pow(2, (midi - 69) / 12);
    }

    isTrackAudible(trackId) {
        const trk = this.tracks[trackId];
        if (!trk) return false;
        
        // Check if any track is soloed
        const hasSolo = Object.values(this.tracks).some(t => t.solo);
        if (hasSolo) {
            return trk.solo;
        }
        return !trk.mute;
    }

    play(startBeat = null) {
        this.init();
        if (this.isPlaying) return;
        
        if (startBeat !== null) {
            this.currentBeat = startBeat;
        }
        if (this.currentBeat >= this.totalBeats) {
            this.currentBeat = 0;
        }
        
        this.isPlaying = true;
        this.playbackStartBeat = this.currentBeat;
        this.playbackStartAudioTime = this.ctx.currentTime;
        
        this.startVocalPlayback(this.currentBeat, this.playbackStartAudioTime);
        this.scheduleQueue();
    }

    pause() {
        this.isPlaying = false;
        this.stopVocalPlayback();
        if (this.timerID) {
            clearTimeout(this.timerID);
            this.timerID = null;
        }
    }

    stop() {
        this.pause();
        this.stopVocalPlayback();
        this.currentBeat = 0;
        if (this.onProgress) this.onProgress(0);
    }

    seek(beat) {
        this.currentBeat = Math.max(0, Math.min(this.totalBeats, beat));
        if (this.isPlaying) {
            this.playbackStartBeat = this.currentBeat;
            this.playbackStartAudioTime = this.ctx.currentTime;
            this.startVocalPlayback(this.currentBeat, this.playbackStartAudioTime);
        }
        if (this.onProgress) this.onProgress(this.currentBeat);
    }

    scheduleQueue() {
        if (!this.isPlaying) return;
        
        const secondsPerBeat = 60.0 / this.bpm;
        const now = this.ctx.currentTime;
        const elapsedSinceStart = now - this.playbackStartAudioTime;
        const estimatedBeat = this.playbackStartBeat + (elapsedSinceStart / secondsPerBeat);
        
        this.currentBeat = estimatedBeat;
        if (this.onProgress) {
            this.onProgress(this.currentBeat);
        }
        
        if (this.currentBeat >= this.totalBeats) {
            this.stop();
            if (this.onEnded) this.onEnded();
            return;
        }
        
        // Schedule notes in the lookahead window [estimatedBeat, estimatedBeat + lookaheadBeats]
        const lookaheadBeats = this.scheduleAheadTime / secondsPerBeat;
        const windowStart = estimatedBeat;
        const windowEnd = estimatedBeat + lookaheadBeats;
        
        this.scheduleNotesInRange(windowStart, windowEnd, now, secondsPerBeat);
        
        this.timerID = setTimeout(() => this.scheduleQueue(), this.lookahead);
    }

    scheduleNotesInRange(startBeat, endBeat, nowAudioTime, secondsPerBeat) {
        if (!this.project || !this.project.versions) return;
        const verData = this.project.versions[this.activeVersion];
        if (!verData || !verData.tracks) return;

        for (const [trackId, trackObj] of Object.entries(verData.tracks)) {
            if (!this.trackPlays(trackId)) continue;
            
            const trkVol = this.tracks[trackId].volume;
            const notes = trackObj.notes || [];
            
            for (const note of notes) {
                if (note.time >= startBeat && note.time < endBeat) {
                    const delaySeconds = (note.time - this.currentBeat) * secondsPerBeat;
                    const startTime = Math.max(nowAudioTime, nowAudioTime + delaySeconds);
                    const durSeconds = Math.max(0.05, note.duration * secondsPerBeat);
                    const velFactor = (note.velocity || 80) / 127.0;
                    
                    this.playNote(this.ctx, trackId, trackObj, note, startTime, durSeconds, trkVol * velFactor);
                }
            }
        }
    }

    playSynthNote(ctx, trackId, pitch, startTime, duration, gainLevel) {
        const masterGain = ctx.createGain();
        masterGain.gain.setValueAtTime(gainLevel * 0.35, startTime);
        masterGain.connect(ctx.destination);

        if (trackId === "lead") {
            // Vocal/Lead: Smooth triangle + subtle vibrato + formant filter
            const osc = ctx.createOscillator();
            const vibrato = ctx.createOscillator();
            const vibGain = ctx.createGain();
            const filter = ctx.createBiquadFilter();

            osc.type = "triangle";
            osc.frequency.setValueAtTime(this.midiToFreq(pitch), startTime);

            vibrato.frequency.setValueAtTime(5.5, startTime); // 5.5 Hz vibrato
            vibGain.gain.setValueAtTime(3.5, startTime);
            vibrato.connect(osc.frequency);
            vibrato.start(startTime);
            vibrato.stop(startTime + duration);

            filter.type = "lowpass";
            filter.frequency.setValueAtTime(2800, startTime);

            // Envelope
            masterGain.gain.setValueAtTime(0.001, startTime);
            masterGain.gain.linearRampToValueAtTime(gainLevel * 0.45, startTime + 0.05);
            masterGain.gain.setValueAtTime(gainLevel * 0.40, startTime + duration - 0.05);
            masterGain.gain.exponentialRampToValueAtTime(0.0001, startTime + duration);

            osc.connect(filter);
            filter.connect(masterGain);
            osc.start(startTime);
            osc.stop(startTime + duration);

        } else if (trackId === "chords") {
            // Keys/Chords: FM style electric/acoustic piano
            const osc1 = ctx.createOscillator();
            const osc2 = ctx.createOscillator();
            const filter = ctx.createBiquadFilter();

            osc1.type = "sine";
            osc1.frequency.setValueAtTime(this.midiToFreq(pitch), startTime);

            osc2.type = "triangle";
            osc2.frequency.setValueAtTime(this.midiToFreq(pitch) * 2.0, startTime);

            filter.type = "lowpass";
            filter.frequency.setValueAtTime(3500, startTime);
            filter.frequency.exponentialRampToValueAtTime(800, startTime + duration);

            // Envelope: sharp attack, gentle decay
            masterGain.gain.setValueAtTime(gainLevel * 0.35, startTime);
            masterGain.gain.exponentialRampToValueAtTime(gainLevel * 0.15, startTime + 0.25);
            masterGain.gain.exponentialRampToValueAtTime(0.0001, startTime + duration);

            osc1.connect(filter);
            osc2.connect(filter);
            filter.connect(masterGain);
            osc1.start(startTime);
            osc2.start(startTime);
            osc1.stop(startTime + duration);
            osc2.stop(startTime + duration);

        } else if (trackId === "bass") {
            // Bass: Sub sine + punchy saw
            const oscSub = ctx.createOscillator();
            const oscSaw = ctx.createOscillator();
            const filter = ctx.createBiquadFilter();

            const freq = this.midiToFreq(pitch);
            oscSub.type = "sine";
            oscSub.frequency.setValueAtTime(freq, startTime);

            oscSaw.type = "sawtooth";
            oscSaw.frequency.setValueAtTime(freq, startTime);

            filter.type = "lowpass";
            filter.frequency.setValueAtTime(450, startTime);
            filter.frequency.exponentialRampToValueAtTime(150, startTime + duration);

            masterGain.gain.setValueAtTime(gainLevel * 0.5, startTime);
            masterGain.gain.exponentialRampToValueAtTime(0.0001, startTime + duration);

            oscSub.connect(filter);
            oscSaw.connect(filter);
            filter.connect(masterGain);
            oscSub.start(startTime);
            oscSaw.start(startTime);
            oscSub.stop(startTime + duration);
            oscSaw.stop(startTime + duration);

        } else if (trackId === "drums") {
            // Synthesized Drums by pitch
            if (pitch === 36) {
                // Kick drum: rapid pitch drop sine
                const kickOsc = ctx.createOscillator();
                kickOsc.frequency.setValueAtTime(130, startTime);
                kickOsc.frequency.exponentialRampToValueAtTime(40, startTime + 0.12);

                masterGain.gain.setValueAtTime(gainLevel * 0.7, startTime);
                masterGain.gain.exponentialRampToValueAtTime(0.0001, startTime + 0.25);

                kickOsc.connect(masterGain);
                kickOsc.start(startTime);
                kickOsc.stop(startTime + 0.25);

            } else if (pitch === 38) {
                // Snare drum: tone + filtered white noise
                const snareOsc = ctx.createOscillator();
                snareOsc.type = "triangle";
                snareOsc.frequency.setValueAtTime(180, startTime);

                const noiseBuffer = ctx.createBuffer(1, ctx.sampleRate * 0.2, ctx.sampleRate);
                const noiseData = noiseBuffer.getChannelData(0);
                for (let i = 0; i < noiseData.length; i++) {
                    noiseData[i] = Math.random() * 2 - 1;
                }
                const noise = ctx.createBufferSource();
                noise.buffer = noiseBuffer;

                const noiseFilter = ctx.createBiquadFilter();
                noiseFilter.type = "highpass";
                noiseFilter.frequency.setValueAtTime(1000, startTime);

                masterGain.gain.setValueAtTime(gainLevel * 0.6, startTime);
                masterGain.gain.exponentialRampToValueAtTime(0.0001, startTime + 0.18);

                snareOsc.connect(masterGain);
                noise.connect(noiseFilter);
                noiseFilter.connect(masterGain);

                snareOsc.start(startTime);
                noise.start(startTime);
                snareOsc.stop(startTime + 0.18);
                noise.stop(startTime + 0.18);

            } else {
                // Hi-Hat / Cymbal (42 closed, 46 open, 49 crash)
                const isCrash = (pitch === 49);
                const isOpen = (pitch === 46 || isCrash);
                const decay = isCrash ? 0.8 : (isOpen ? 0.35 : 0.08);

                const noiseBuffer = ctx.createBuffer(1, ctx.sampleRate * decay, ctx.sampleRate);
                const noiseData = noiseBuffer.getChannelData(0);
                for (let i = 0; i < noiseData.length; i++) {
                    noiseData[i] = Math.random() * 2 - 1;
                }
                const noise = ctx.createBufferSource();
                noise.buffer = noiseBuffer;

                const filter = ctx.createBiquadFilter();
                filter.type = "highpass";
                filter.frequency.setValueAtTime(7000, startTime);

                masterGain.gain.setValueAtTime(gainLevel * (isCrash ? 0.5 : 0.35), startTime);
                masterGain.gain.exponentialRampToValueAtTime(0.0001, startTime + decay);

                noise.connect(filter);
                filter.connect(masterGain);
                noise.start(startTime);
                noise.stop(startTime + decay);
            }
        }
    }

    /**
     * Renders the entire song to a lossless 16-bit stereo WAV file using OfflineAudioContext.
     * @param {boolean} includeVocal - Whether to include AI guide vocals (true: demo vocal track, false: instrumental MR)
     */
    async renderWav(includeVocal = true) {
        if (!this.project || !this.project.versions) return null;
        const verData = this.project.versions[this.activeVersion];
        if (!verData) return null;

        const secondsPerBeat = 60.0 / this.bpm;
        const totalSeconds = (this.totalBeats * secondsPerBeat) + 2.0; // tail for reverb/decay
        const sampleRate = 44100;
        
        const OfflineCtx = window.OfflineAudioContext || window.webkitOfflineAudioContext;
        const offlineCtx = new OfflineCtx(2, Math.ceil(totalSeconds * sampleRate), sampleRate);

        for (const [trackId, trackObj] of Object.entries(verData.tracks)) {
            if (!this.trackPlays(trackId)) continue;
            const trkVol = this.tracks[trackId].volume;
            const notes = trackObj.notes || [];

            for (const note of notes) {
                const startTime = note.time * secondsPerBeat;
                const durSeconds = Math.max(0.05, note.duration * secondsPerBeat);
                const velFactor = (note.velocity || 80) / 127.0;
                this.playNote(offlineCtx, trackId, trackObj, note, startTime, durSeconds, trkVol * velFactor);
            }
        }

        // Include AI Guide Vocal in WAV render if requested and audible
        if (includeVocal && this.isTrackAudible("vocal") && this.vocalClips && this.vocalClips.length > 0) {
            const vocalVol = this.tracks.vocal ? this.tracks.vocal.volume : 0.90;
            const vocalGain = offlineCtx.createGain();
            vocalGain.gain.setValueAtTime(vocalVol, 0);
            this.vocalOutput(offlineCtx, vocalGain);

            for (const clip of this.vocalClips) {
                if (!clip.buffer) continue;
                const source = offlineCtx.createBufferSource();
                source.buffer = clip.buffer;
                source.connect(vocalGain);
                const clipStartTime = (clip.startBeat || 0) * secondsPerBeat;
                source.start(clipStartTime);
            }
        }

        const renderedBuffer = await offlineCtx.startRendering();
        return this.audioBufferToWavBlob(renderedBuffer);
    }

    audioBufferToWavBlob(buffer) {
        const numChannels = buffer.numberOfChannels;
        const sampleRate = buffer.sampleRate;
        const format = 1; // PCM
        const bitDepth = 16;
        
        const bytesPerSample = bitDepth / 8;
        const blockAlign = numChannels * bytesPerSample;
        
        const chL = buffer.getChannelData(0);
        const chR = numChannels > 1 ? buffer.getChannelData(1) : chL;
        const length = buffer.length;
        const dataByteLength = length * blockAlign;
        
        const wavBuffer = new ArrayBuffer(44 + dataByteLength);
        const view = new DataView(wavBuffer);
        
        // Write RIFF header
        function writeString(offset, string) {
            for (let i = 0; i < string.length; i++) {
                view.setUint8(offset + i, string.charCodeAt(i));
            }
        }
        
        writeString(0, 'RIFF');
        view.setUint32(4, 36 + dataByteLength, true);
        writeString(8, 'WAVE');
        writeString(12, 'fmt ');
        view.setUint32(16, 16, true); // SubChunk1Size
        view.setUint16(20, format, true);
        view.setUint16(22, numChannels, true);
        view.setUint32(24, sampleRate, true);
        view.setUint32(28, sampleRate * blockAlign, true);
        view.setUint16(32, blockAlign, true);
        view.setUint16(34, bitDepth, true);
        writeString(36, 'data');
        view.setUint32(40, dataByteLength, true);
        
        // Write PCM interleaved samples
        let offset = 44;
        for (let i = 0; i < length; i++) {
            let sL = Math.max(-1, Math.min(1, chL[i]));
            view.setInt16(offset, sL < 0 ? sL * 0x8000 : sL * 0x7FFF, true);
            offset += 2;
            
            let sR = Math.max(-1, Math.min(1, chR[i]));
            view.setInt16(offset, sR < 0 ? sR * 0x8000 : sR * 0x7FFF, true);
            offset += 2;
        }
        
        return new Blob([wavBuffer], { type: 'audio/wav' });
    }
}

window.AudioEngine = AudioEngine;
