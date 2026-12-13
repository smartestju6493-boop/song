/**
 * LyricFlow AI - 국악 합성기 (Gugak Synth)
 *
 * Browser-only synthesis (Web Audio API, works offline) for traditional
 * Korean projects:
 *   - voice     : 창 가이드 보컬 — sings each note on the vowel of its Hangul
 *                 syllable (formant filters), with a short consonant onset,
 *                 nasal codas (ㄴ·ㅁ·ㅇ) and 시김새 pitch gestures.
 *   - gayageum  : plucked silk string (Karplus-Strong buffer, cached per pitch)
 *   - daegeum   : bamboo flute (harmonics + breath + 청 buzz)
 *   - haegeum   : two-string fiddle (bowed, nasal)
 *   - drone_pad : soft sustained pad (창작국악)
 *   - janggu    : 쿵 (41), 덕 (37), 북 (36)
 *
 * 시김새 (note.ornament):
 *   yoseong     요성: wide vibrato that starts after `onset` of the note
 *   toeseong    퇴성: pitch falls by `depth` semitones from `at` of the note
 *   chuseong    추성: pitch pushed up by `depth` semitones near the end
 *   grace_above 앞꾸밈음: starts `depth` semitones above and drops into the note
 * note.slide_from: legato glide from the previous pitch (portamento).
 */

const GUGAK_INSTRUMENTS = new Set(["voice", "gayageum", "daegeum", "haegeum", "drone_pad", "janggu"]);

// Formants (Hz) for an adult female voice; male voices are scaled down.
const VOWEL_FORMANTS = {
    a:  [850, 1220, 2810],
    eo: [650, 1080, 2650],
    o:  [470, 830, 2700],
    u:  [360, 800, 2600],
    eu: [400, 1600, 2700],
    i:  [310, 2700, 3300],
    e:  [560, 2100, 2900],
};

// 중성 index (0-20) -> [glide start vowel or null, target vowel]
const JUNG_TO_VOWEL = [
    [null, "a"], [null, "e"], ["i", "a"], ["i", "e"], [null, "eo"], [null, "e"], ["i", "eo"], ["i", "e"],
    [null, "o"], ["u", "a"], ["u", "e"], ["u", "e"], ["i", "o"], [null, "u"], ["u", "eo"], ["u", "e"],
    ["u", "i"], ["i", "u"], [null, "eu"], ["eu", "i"], [null, "i"],
];

class GugakSynth {
    constructor() {
        this.buses = new WeakMap();      // ctx -> {dry, send}
        this.ksCache = new WeakMap();    // ctx -> Map(pitch -> AudioBuffer)
        this.noiseCache = new WeakMap(); // ctx -> AudioBuffer
    }

    static isGugakInstrument(name) {
        return GUGAK_INSTRUMENTS.has(name);
    }

    canPlay(name) {
        return GUGAK_INSTRUMENTS.has(name);
    }

    midiToFreq(m) {
        return 440 * Math.pow(2, (m - 69) / 12);
    }

    // ------------------------------------------------------------------
    // Shared bus: dry + hall reverb send
    // ------------------------------------------------------------------
    bus(ctx) {
        let b = this.buses.get(ctx);
        if (b) return b;
        const dry = ctx.createGain();
        dry.gain.value = 0.85;
        const comp = ctx.createDynamicsCompressor();
        comp.threshold.value = -12;
        comp.knee.value = 6;
        comp.ratio.value = 4;
        comp.attack.value = 0.005;
        comp.release.value = 0.2;
        dry.connect(comp);
        comp.connect(ctx.destination);

        const send = ctx.createGain();
        send.gain.value = 1.0;
        const conv = ctx.createConvolver();
        conv.buffer = this.impulse(ctx, 2.4, 2.8);
        const wet = ctx.createGain();
        wet.gain.value = 0.32;
        send.connect(conv);
        conv.connect(wet);
        wet.connect(comp);
        b = { dry, send };
        this.buses.set(ctx, b);
        return b;
    }

    impulse(ctx, seconds, decay) {
        const len = Math.floor(ctx.sampleRate * seconds);
        const buf = ctx.createBuffer(2, len, ctx.sampleRate);
        for (let ch = 0; ch < 2; ch++) {
            const d = buf.getChannelData(ch);
            for (let i = 0; i < len; i++) {
                d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, decay);
            }
        }
        return buf;
    }

    noise(ctx) {
        let n = this.noiseCache.get(ctx);
        if (n) return n;
        const len = ctx.sampleRate * 2;
        n = ctx.createBuffer(1, len, ctx.sampleRate);
        const d = n.getChannelData(0);
        for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
        this.noiseCache.set(ctx, n);
        return n;
    }

    output(ctx, node, sendLevel) {
        const b = this.bus(ctx);
        node.connect(b.dry);
        if (sendLevel > 0) {
            const s = ctx.createGain();
            s.gain.value = sendLevel;
            node.connect(s);
            s.connect(b.send);
        }
    }

    // ------------------------------------------------------------------
    // 시김새: pitch automation shared by all melodic instruments
    // ------------------------------------------------------------------
    applyPitchGestures(ctx, params, note, t0, dur, defaults = {}) {
        const orn = note.ornament || null;
        const set = (v, t) => params.forEach(p => p.setValueAtTime(v, t));
        const ramp = (v, t) => params.forEach(p => p.linearRampToValueAtTime(v, t));

        let base = 0;
        if (note.slide_from !== undefined && note.slide_from !== null && note.slide_from !== note.pitch) {
            const glide = Math.min(0.09, dur * 0.25);
            set((note.slide_from - note.pitch) * 100, t0);
            ramp(0, t0 + glide);
        } else if (orn && orn.type === "scoop") {
            // 살짝 아래에서 밀어 올려 들어가는 소리 (팝 보컬의 스쿱)
            set(-(orn.depth || 1) * 100, t0);
            ramp(0, t0 + Math.min(0.12, dur * 0.3));
        } else if (orn && orn.type === "grace_above") {
            const hold = Math.min(0.07, dur * 0.2);
            set((orn.depth || 2) * 100, t0);
            set((orn.depth || 2) * 100, t0 + hold);
            ramp(0, t0 + hold + Math.min(0.08, dur * 0.2));
        } else {
            set(base, t0);
        }

        if (orn && orn.type === "toeseong") {
            const start = t0 + dur * (orn.at !== undefined ? orn.at : 0.55);
            set(0, start);
            ramp(-(orn.depth || 1) * 100, t0 + dur * 0.92);
        } else if (orn && orn.type === "chuseong") {
            const start = t0 + dur * 0.6;
            set(0, start);
            ramp((orn.depth || 1) * 100, t0 + dur * 0.88);
        }

        // Vibrato: 요성 (wide) or the instrument's natural light vibrato
        let depthCents = defaults.vibratoCents || 0;
        let rate = defaults.vibratoRate || 5;
        let onset = defaults.vibratoOnset || 0.35;
        if (orn && orn.type === "yoseong") {
            depthCents = (orn.depth || 0.6) * 75;
            rate = orn.rate || 4.5;
            onset = orn.onset !== undefined ? orn.onset : 0.3;
        }
        if (depthCents > 0 && dur > 0.25) {
            const lfo = ctx.createOscillator();
            lfo.frequency.value = rate;
            const lg = ctx.createGain();
            const on = t0 + dur * onset;
            lg.gain.setValueAtTime(0, t0);
            lg.gain.setValueAtTime(0, on);
            lg.gain.linearRampToValueAtTime(depthCents, Math.min(t0 + dur, on + 0.3));
            lfo.connect(lg);
            params.forEach(p => lg.connect(p));
            lfo.start(t0);
            lfo.stop(t0 + dur + 0.05);
        }
    }

    // ------------------------------------------------------------------
    // Entry point
    // ------------------------------------------------------------------
    play(ctx, instrument, note, t0, dur, gain, meta = {}) {
        switch (instrument) {
            case "voice": return this.voice(ctx, note, t0, dur, gain, meta);
            case "gayageum": return this.gayageum(ctx, note, t0, dur, gain);
            case "daegeum": return this.daegeum(ctx, note, t0, dur, gain);
            case "haegeum": return this.haegeum(ctx, note, t0, dur, gain);
            case "drone_pad": return this.dronePad(ctx, note, t0, dur, gain);
            case "janggu": return this.janggu(ctx, note, t0, dur, gain);
        }
    }

    // ------------------------------------------------------------------
    // 창 가이드 보컬
    // ------------------------------------------------------------------
    decompose(syl) {
        if (!syl) return null;
        const code = syl.charCodeAt(0) - 0xac00;
        if (code < 0 || code > 11171) return null;
        return { cho: Math.floor(code / 588), jung: Math.floor((code % 588) / 28), jong: code % 28 };
    }

    voice(ctx, note, t0, dur, gain, meta) {
        const syl = meta.syllable || note.lyric || "";
        const parts = this.decompose(syl);
        const [glideFrom, target] = parts ? JUNG_TO_VOWEL[parts.jung] : [null, "a"];
        const scale = meta.male ? 0.86 : 1.0;
        const F = VOWEL_FORMANTS[target].map(f => f * scale);
        const F0 = glideFrom && !meta.continuation ? VOWEL_FORMANTS[glideFrom].map(f => f * scale) : F;

        const f0 = this.midiToFreq(note.pitch);
        const src = ctx.createGain();
        const saw = ctx.createOscillator();
        saw.type = "sawtooth";
        saw.frequency.value = f0;
        const tri = ctx.createOscillator();
        tri.type = "triangle";
        tri.frequency.value = f0;
        tri.detune.value = 3;
        const triG = ctx.createGain();
        triG.gain.value = 0.6;
        saw.connect(src);
        tri.connect(triG);
        triG.connect(src);
        // second, slightly detuned saw: a softer double-tracked tone
        const saw2 = ctx.createOscillator();
        saw2.type = "sawtooth";
        saw2.frequency.value = f0;
        saw2.detune.value = -7;
        const saw2G = ctx.createGain();
        saw2G.gain.value = 0.45;
        saw2.connect(saw2G);
        saw2G.connect(src);
        // slow natural pitch drift
        const drift = ctx.createOscillator();
        drift.frequency.value = 0.7 + Math.random() * 0.4;
        const driftG = ctx.createGain();
        driftG.gain.value = 5;
        drift.connect(driftG);
        driftG.connect(saw.detune);
        driftG.connect(tri.detune);
        driftG.connect(saw2.detune);

        // Breathiness
        const br = ctx.createBufferSource();
        br.buffer = this.noise(ctx);
        const brF = ctx.createBiquadFilter();
        brF.type = "bandpass";
        brF.frequency.value = 2500;
        brF.Q.value = 0.8;
        const brG = ctx.createGain();
        brG.gain.value = 0.07;
        br.connect(brF);
        brF.connect(brG);
        brG.connect(src);

        const mix = ctx.createGain();
        const amps = [1.0, 0.55, 0.22];
        const bws = [100, 140, 210];
        const formantGains = [];
        for (let i = 0; i < 3; i++) {
            const bp = ctx.createBiquadFilter();
            bp.type = "bandpass";
            bp.Q.value = F[i] / bws[i];
            bp.frequency.setValueAtTime(F0[i], t0);
            if (F0 !== F) bp.frequency.linearRampToValueAtTime(F[i], t0 + Math.min(0.09, dur * 0.3));
            const g = ctx.createGain();
            g.gain.value = amps[i] * 5.0;
            src.connect(bp);
            bp.connect(g);
            g.connect(mix);
            formantGains.push(g);
        }
        // Nasal coda (ㄴ 4, ㅁ 16, ㅇ 21): close the upper formants at the end of the syllable
        if (parts && meta.lastOfSyllable && [4, 16, 21].includes(parts.jong) && dur > 0.25) {
            const t = t0 + dur * 0.72;
            [1, 2].forEach(i => {
                formantGains[i].gain.setValueAtTime(amps[i] * 5.0, t);
                formantGains[i].gain.linearRampToValueAtTime(amps[i] * 1.2, t + Math.min(0.12, dur * 0.2));
            });
        }

        const lp = ctx.createBiquadFilter();
        lp.type = "lowpass";
        lp.frequency.value = 4600;
        const amp = ctx.createGain();
        const attack = meta.continuation ? 0.02 : 0.05;
        const level = gain * 0.16;
        amp.gain.setValueAtTime(0.0001, t0);
        amp.gain.linearRampToValueAtTime(level, t0 + attack);
        amp.gain.setValueAtTime(level, Math.max(t0 + attack, t0 + dur - 0.06));
        amp.gain.linearRampToValueAtTime(0.0001, t0 + dur);
        mix.connect(lp);
        lp.connect(amp);
        this.output(ctx, amp, 0.35);

        this.applyPitchGestures(ctx, [saw.detune, tri.detune, saw2.detune], note, t0, dur,
            { vibratoCents: dur > 0.8 ? 13 : 0, vibratoRate: 5.4, vibratoOnset: 0.55 });

        // Consonant onset
        if (parts && !meta.continuation) this.consonant(ctx, parts.cho, t0, gain);

        [saw, tri, saw2, drift, br].forEach(o => { o.start(t0); o.stop(t0 + dur + 0.05); });
    }

    consonant(ctx, cho, t0, gain) {
        // 초성 index: ㄱ0 ㄲ1 ㄴ2 ㄷ3 ㄸ4 ㄹ5 ㅁ6 ㅂ7 ㅃ8 ㅅ9 ㅆ10 ㅇ11 ㅈ12 ㅉ13 ㅊ14 ㅋ15 ㅌ16 ㅍ17 ㅎ18
        const spec = {
            0: [1800, 4, 0.025], 1: [1800, 4, 0.02], 15: [1800, 3, 0.04],
            3: [3500, 4, 0.02], 4: [3500, 4, 0.018], 16: [3500, 3, 0.04],
            7: [1000, 3, 0.02], 8: [1000, 3, 0.018], 17: [1000, 2, 0.04],
            9: [6000, 1.5, 0.07], 10: [6000, 1.5, 0.08],
            12: [4000, 2, 0.045], 13: [4000, 2, 0.04], 14: [4000, 1.5, 0.06],
            18: [1500, 0.7, 0.05],
        }[cho];
        if (!spec) return;
        const [freq, q, len] = spec;
        const n = ctx.createBufferSource();
        n.buffer = this.noise(ctx);
        const f = ctx.createBiquadFilter();
        f.type = "bandpass";
        f.frequency.value = freq;
        f.Q.value = q;
        const g = ctx.createGain();
        g.gain.setValueAtTime(gain * 0.35, t0);
        g.gain.exponentialRampToValueAtTime(0.0001, t0 + len);
        n.connect(f);
        f.connect(g);
        this.output(ctx, g, 0.1);
        n.start(t0, Math.random());
        n.stop(t0 + len + 0.01);
    }

    // ------------------------------------------------------------------
    // 가야금: Karplus-Strong plucked string
    // ------------------------------------------------------------------
    ksBuffer(ctx, pitch) {
        let m = this.ksCache.get(ctx);
        if (!m) { m = new Map(); this.ksCache.set(ctx, m); }
        if (m.has(pitch)) return m.get(pitch);
        const sr = ctx.sampleRate;
        const f = this.midiToFreq(pitch);
        const N = Math.max(2, Math.round(sr / f - 0.5));
        const len = Math.floor(sr * 2.6);
        const buf = ctx.createBuffer(1, len, sr);
        const d = buf.getChannelData(0);
        let prev = 0;
        for (let i = 0; i < N; i++) {           // soft finger pluck: low-passed noise burst
            prev = prev * 0.55 + (Math.random() * 2 - 1) * 0.45;
            d[i] = prev;
        }
        const decay = Math.min(0.9985, 0.9975 + (60 - pitch) * 0.00004);
        for (let i = N; i < len; i++) {
            d[i] = decay * 0.5 * (d[i - N] + d[i - N + 1 < i ? i - N + 1 : i - N]);
        }
        let peak = 0;
        for (let i = 0; i < len; i++) peak = Math.max(peak, Math.abs(d[i]));
        if (peak > 0) for (let i = 0; i < len; i++) d[i] /= peak;
        m.set(pitch, buf);
        return buf;
    }

    gayageum(ctx, note, t0, dur, gain) {
        const src = ctx.createBufferSource();
        src.buffer = this.ksBuffer(ctx, note.pitch);
        const lp = ctx.createBiquadFilter();
        lp.type = "lowpass";
        lp.frequency.value = 2200 + (note.velocity || 70) * 15;
        const body = ctx.createBiquadFilter();       // 오동나무 울림통
        body.type = "peaking";
        body.frequency.value = 280;
        body.gain.value = 5;
        const amp = ctx.createGain();
        const ring = Math.min(2.4, Math.max(dur + 0.4, 0.6));
        amp.gain.setValueAtTime(gain * 0.7, t0);
        amp.gain.setValueAtTime(gain * 0.7, t0 + ring - 0.15);
        amp.gain.linearRampToValueAtTime(0.0001, t0 + ring);
        src.connect(lp);
        lp.connect(body);
        body.connect(amp);
        this.output(ctx, amp, 0.25);
        // 농현: 왼손으로 줄을 눌러 떨거나 꺾음
        this.applyPitchGestures(ctx, [src.detune], note, t0, Math.min(ring, dur + 0.4), {});
        src.start(t0);
        src.stop(t0 + ring + 0.02);
    }

    // ------------------------------------------------------------------
    // 대금: harmonics + breath + 청 buzz
    // ------------------------------------------------------------------
    daegeum(ctx, note, t0, dur, gain) {
        const f0 = this.midiToFreq(note.pitch);
        const oscs = [];
        const sum = ctx.createGain();
        [[1, 1.0], [2, 0.28], [3, 0.1]].forEach(([h, a]) => {
            const o = ctx.createOscillator();
            o.type = "sine";
            o.frequency.value = f0 * h;
            const g = ctx.createGain();
            g.gain.value = a;
            o.connect(g);
            g.connect(sum);
            oscs.push(o);
        });
        const br = ctx.createBufferSource();
        br.buffer = this.noise(ctx);
        const brF = ctx.createBiquadFilter();
        brF.type = "bandpass";
        brF.frequency.value = f0 * 2;
        brF.Q.value = 1.2;
        const brG = ctx.createGain();
        brG.gain.value = 0.18;
        br.connect(brF);
        brF.connect(brG);
        brG.connect(sum);
        // 청 울림 (membrane buzz)
        const buzz = ctx.createBiquadFilter();
        buzz.type = "bandpass";
        buzz.frequency.value = 2600;
        buzz.Q.value = 3;
        const buzzG = ctx.createGain();
        buzzG.gain.value = 0.9;
        oscs[2].connect(buzz);
        buzz.connect(buzzG);
        buzzG.connect(sum);

        const amp = ctx.createGain();
        const level = gain * 0.32;
        amp.gain.setValueAtTime(0.0001, t0);
        amp.gain.linearRampToValueAtTime(level * 0.8, t0 + 0.12);
        amp.gain.linearRampToValueAtTime(level, t0 + Math.min(dur * 0.6, 0.6));
        amp.gain.setValueAtTime(level, Math.max(t0 + 0.13, t0 + dur - 0.1));
        amp.gain.linearRampToValueAtTime(0.0001, t0 + dur);
        sum.connect(amp);
        this.output(ctx, amp, 0.4);
        this.applyPitchGestures(ctx, oscs.map(o => o.detune), note, t0, dur,
            { vibratoCents: dur > 0.8 ? 18 : 0, vibratoRate: 4.4, vibratoOnset: 0.4 });
        [...oscs, br].forEach(o => { o.start(t0); o.stop(t0 + dur + 0.05); });
    }

    // ------------------------------------------------------------------
    // 해금: bowed, nasal
    // ------------------------------------------------------------------
    haegeum(ctx, note, t0, dur, gain) {
        const o = ctx.createOscillator();
        o.type = "sawtooth";
        o.frequency.value = this.midiToFreq(note.pitch);
        const hp = ctx.createBiquadFilter();
        hp.type = "highpass";
        hp.frequency.value = 260;
        const nasal = ctx.createBiquadFilter();
        nasal.type = "peaking";
        nasal.frequency.value = 1150;
        nasal.Q.value = 1.6;
        nasal.gain.value = 9;
        const lp = ctx.createBiquadFilter();
        lp.type = "lowpass";
        lp.frequency.value = 3600;
        const amp = ctx.createGain();
        const level = gain * 0.19;
        amp.gain.setValueAtTime(0.0001, t0);
        amp.gain.linearRampToValueAtTime(level, t0 + 0.07);
        amp.gain.setValueAtTime(level, Math.max(t0 + 0.08, t0 + dur - 0.06));
        amp.gain.linearRampToValueAtTime(0.0001, t0 + dur);
        o.connect(hp);
        hp.connect(nasal);
        nasal.connect(lp);
        lp.connect(amp);
        this.output(ctx, amp, 0.3);
        this.applyPitchGestures(ctx, [o.detune], note, t0, dur,
            { vibratoCents: dur > 0.5 ? 22 : 0, vibratoRate: 5.5, vibratoOnset: 0.3 });
        o.start(t0);
        o.stop(t0 + dur + 0.05);
    }

    dronePad(ctx, note, t0, dur, gain) {
        const f = this.midiToFreq(note.pitch);
        const lp = ctx.createBiquadFilter();
        lp.type = "lowpass";
        lp.frequency.value = 750;
        const amp = ctx.createGain();
        const level = gain * 0.14;
        const att = Math.min(0.9, dur * 0.3);
        amp.gain.setValueAtTime(0.0001, t0);
        amp.gain.linearRampToValueAtTime(level, t0 + att);
        amp.gain.setValueAtTime(level, Math.max(t0 + att, t0 + dur - 0.8));
        amp.gain.linearRampToValueAtTime(0.0001, t0 + dur);
        const oscs = [-7, 7].map(dt => {
            const o = ctx.createOscillator();
            o.type = "sawtooth";
            o.frequency.value = f;
            o.detune.value = dt;
            o.connect(lp);
            return o;
        });
        lp.connect(amp);
        this.output(ctx, amp, 0.45);
        oscs.forEach(o => { o.start(t0); o.stop(t0 + dur + 0.05); });
    }

    // ------------------------------------------------------------------
    // 장구 (쿵 41 / 덕 37) and 북 (36)
    // ------------------------------------------------------------------
    janggu(ctx, note, t0, dur, gain) {
        const p = note.pitch;
        gain *= 0.45;
        if (p === 41) {          // 쿵: 북편, low warm membrane struck by hand
            const o = ctx.createOscillator();
            o.type = "sine";
            o.frequency.setValueAtTime(105, t0);
            o.frequency.exponentialRampToValueAtTime(68, t0 + 0.28);
            const g = ctx.createGain();
            g.gain.setValueAtTime(gain * 0.9, t0);
            g.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.5);
            o.connect(g);
            const n = ctx.createBufferSource();
            n.buffer = this.noise(ctx);
            const nf = ctx.createBiquadFilter();
            nf.type = "lowpass";
            nf.frequency.value = 700;
            const ng = ctx.createGain();
            ng.gain.setValueAtTime(gain * 0.25, t0);
            ng.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.08);
            n.connect(nf);
            nf.connect(ng);
            this.output(ctx, g, 0.12);
            this.output(ctx, ng, 0.05);
            o.start(t0); o.stop(t0 + 0.55);
            n.start(t0, Math.random()); n.stop(t0 + 0.1);
        } else if (p === 37) {   // 덕: 채편, thin skin struck with a bamboo stick
            const n = ctx.createBufferSource();
            n.buffer = this.noise(ctx);
            const hp = ctx.createBiquadFilter();
            hp.type = "bandpass";
            hp.frequency.value = 3200;
            hp.Q.value = 0.9;
            const ng = ctx.createGain();
            ng.gain.setValueAtTime(gain * 0.55, t0);
            ng.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.07);
            n.connect(hp);
            hp.connect(ng);
            const o = ctx.createOscillator();
            o.type = "triangle";
            o.frequency.setValueAtTime(460, t0);
            o.frequency.exponentialRampToValueAtTime(330, t0 + 0.1);
            const og = ctx.createGain();
            og.gain.setValueAtTime(gain * 0.4, t0);
            og.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.13);
            o.connect(og);
            this.output(ctx, ng, 0.1);
            this.output(ctx, og, 0.1);
            n.start(t0, Math.random()); n.stop(t0 + 0.09);
            o.start(t0); o.stop(t0 + 0.15);
        } else {                 // 북 (창작국악 accent)
            const o = ctx.createOscillator();
            o.type = "sine";
            o.frequency.setValueAtTime(78, t0);
            o.frequency.exponentialRampToValueAtTime(46, t0 + 0.35);
            const g = ctx.createGain();
            g.gain.setValueAtTime(gain * 1.0, t0);
            g.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.7);
            o.connect(g);
            this.output(ctx, g, 0.15);
            o.start(t0); o.stop(t0 + 0.75);
        }
    }
}

window.GugakSynth = GugakSynth;
