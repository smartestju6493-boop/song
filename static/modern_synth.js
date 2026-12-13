/**
 * LyricFlow AI - 현대 악기 합성기 (Modern Synth)
 *
 * Extends the 국악 synth with the instruments the fusion versions use, all
 * synthesized in the browser (works offline):
 *   piano, epiano (Rhodes-style FM), guitar (steel-string Karplus-Strong),
 *   synth_keys (pluck/pad), bass_finger, bass_synth, bass_upright,
 *   kit_ballad / kit_indie / kit_kpop / kit_lofi drum kits (장구 included:
 *   41 = 쿵, 37 = 덕).
 * The voice (창·보컬), 대금, 가야금, 해금 and 장구 come from GugakSynth.
 */

const MODERN_INSTRUMENTS = new Set([
    "piano", "epiano", "guitar", "synth_keys", "strings", "pad", "bass_finger", "bass_synth", "bass_upright", "bass_808",
    "kit_ballad", "kit_indie", "kit_kpop", "kit_lofi",
]);

class ModernSynth extends window.GugakSynth {
    constructor() {
        super();
        this.guitarCache = new WeakMap();
    }

    canPlay(instrument) {
        return MODERN_INSTRUMENTS.has(instrument) || window.GugakSynth.isGugakInstrument(instrument);
    }

    play(ctx, instrument, note, t0, dur, gain, meta = {}) {
        switch (instrument) {
            case "piano": return this.piano(ctx, note, t0, dur, gain);
            case "epiano": return this.epiano(ctx, note, t0, dur, gain);
            case "guitar": return this.guitar(ctx, note, t0, dur, gain);
            case "synth_keys": return this.synthKeys(ctx, note, t0, dur, gain);
            case "strings": return this.strings(ctx, note, t0, dur, gain);
            case "pad": return this.pad(ctx, note, t0, dur, gain);
            case "bass_808": return this.bass808(ctx, note, t0, dur, gain);
            case "bass_finger": return this.bassFinger(ctx, note, t0, dur, gain);
            case "bass_synth": return this.bassSynth(ctx, note, t0, dur, gain);
            case "bass_upright": return this.bassUpright(ctx, note, t0, dur, gain);
            case "kit_ballad":
            case "kit_indie":
            case "kit_kpop":
            case "kit_lofi":
                return this.kit(ctx, instrument.slice(4), note, t0, dur, gain);
            default:
                return super.play(ctx, instrument, note, t0, dur, gain, meta);
        }
    }

    env(ctx, t0, peak, attack, decayTo, decayTime, end, release) {
        const g = ctx.createGain();
        g.gain.setValueAtTime(0.0001, t0);
        g.gain.linearRampToValueAtTime(peak, t0 + attack);
        g.gain.setTargetAtTime(peak * decayTo, t0 + attack, decayTime / 3);
        g.gain.setTargetAtTime(0.0001, Math.max(t0 + attack, end), release / 4);
        return g;
    }

    // ------------------------------------------------------------- piano
    piano(ctx, note, t0, dur, gain) {
        const f = this.midiToFreq(note.pitch);
        const vel = (note.velocity || 70) / 127;
        const out = ctx.createGain();
        out.gain.value = gain * 0.22;
        const low = Math.max(0, (60 - note.pitch) / 36);
        const end = t0 + dur;
        const stopAt = end + 0.6;
        for (let k = 1; k <= 6; k++) {
            const o = ctx.createOscillator();
            o.type = "sine";
            o.frequency.value = f * k * Math.sqrt(1 + 0.0004 * k * k);
            const a = (1 / Math.pow(k, 1.25)) * (k > 2 ? 0.4 + 0.6 * vel : 1);
            const T = (2.6 + 2.0 * low) / Math.sqrt(k);
            const g = ctx.createGain();
            g.gain.setValueAtTime(0.0001, t0);
            g.gain.linearRampToValueAtTime(a, t0 + 0.004);
            g.gain.setTargetAtTime(0.0001, t0 + 0.004, T / 4);
            g.gain.setTargetAtTime(0.0001, end, 0.08);   // damper
            o.connect(g);
            g.connect(out);
            o.start(t0);
            o.stop(stopAt);
        }
        // hammer
        const n = ctx.createBufferSource();
        n.buffer = this.noise(ctx);
        const bp = ctx.createBiquadFilter();
        bp.type = "bandpass";
        bp.frequency.value = 2500;
        bp.Q.value = 1;
        const ng = ctx.createGain();
        ng.gain.setValueAtTime(0.12 * vel, t0);
        ng.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.03);
        n.connect(bp);
        bp.connect(ng);
        ng.connect(out);
        n.start(t0, Math.random());
        n.stop(t0 + 0.04);
        this.output(ctx, out, 0.28);
    }

    // ------------------------------------------------------------ epiano
    epiano(ctx, note, t0, dur, gain) {
        const f = this.midiToFreq(note.pitch);
        const car = ctx.createOscillator();
        car.type = "sine";
        car.frequency.value = f;
        const mod = ctx.createOscillator();
        mod.type = "sine";
        mod.frequency.value = f;
        const idx = ctx.createGain();
        idx.gain.setValueAtTime(f * 2.2, t0);
        idx.gain.setTargetAtTime(f * 0.25, t0, 0.12);
        mod.connect(idx);
        idx.connect(car.frequency);
        const end = t0 + dur;
        const amp = this.env(ctx, t0, gain * 0.2, 0.004, 0.55, 0.9, end, 0.35);
        const trem = ctx.createOscillator();
        trem.frequency.value = 4.6;
        const tremG = ctx.createGain();
        tremG.gain.value = gain * 0.025;
        trem.connect(tremG);
        tremG.connect(amp.gain);
        const lp = ctx.createBiquadFilter();
        lp.type = "lowpass";
        lp.frequency.value = 3200;
        car.connect(lp);
        lp.connect(amp);
        this.output(ctx, amp, 0.3);
        [car, mod, trem].forEach(o => { o.start(t0); o.stop(end + 0.5); });
    }

    // ------------------------------------------------------------ guitar
    guitarBuffer(ctx, pitch) {
        let m = this.guitarCache.get(ctx);
        if (!m) { m = new Map(); this.guitarCache.set(ctx, m); }
        if (m.has(pitch)) return m.get(pitch);
        const sr = ctx.sampleRate;
        const N = Math.max(2, Math.round(sr / this.midiToFreq(pitch) - 0.5));
        const len = Math.floor(sr * 2.2);
        const buf = ctx.createBuffer(1, len, sr);
        const d = buf.getChannelData(0);
        let prev = 0;
        for (let i = 0; i < N; i++) {       // pick: brighter than the 가야금 finger pluck
            prev = prev * 0.25 + (Math.random() * 2 - 1) * 0.75;
            d[i] = prev;
        }
        const decay = 0.9965;
        for (let i = N; i < len; i++) d[i] = decay * 0.5 * (d[i - N] + d[i - N + 1]);
        let peak = 0;
        for (let i = 0; i < len; i++) peak = Math.max(peak, Math.abs(d[i]));
        if (peak > 0) for (let i = 0; i < len; i++) d[i] /= peak;
        m.set(pitch, buf);
        return buf;
    }

    guitar(ctx, note, t0, dur, gain) {
        const src = ctx.createBufferSource();
        src.buffer = this.guitarBuffer(ctx, note.pitch);
        const body = ctx.createBiquadFilter();
        body.type = "peaking";
        body.frequency.value = 180;
        body.gain.value = 4;
        const lp = ctx.createBiquadFilter();
        lp.type = "lowpass";
        lp.frequency.value = 4200;
        const amp = ctx.createGain();
        const end = t0 + Math.min(dur + 0.1, 2.1);
        amp.gain.setValueAtTime(gain * 0.5, t0);
        amp.gain.setTargetAtTime(0.0001, end, 0.05);
        src.connect(body);
        body.connect(lp);
        lp.connect(amp);
        this.output(ctx, amp, 0.22);
        src.start(t0);
        src.stop(end + 0.3);
    }

    // -------------------------------------------------------- synth keys
    synthKeys(ctx, note, t0, dur, gain) {
        const f = this.midiToFreq(note.pitch);
        const pluck = dur < 0.4;
        const lp = ctx.createBiquadFilter();
        lp.type = "lowpass";
        lp.Q.value = 2;
        lp.frequency.setValueAtTime(pluck ? 3600 : 900, t0);
        lp.frequency.setTargetAtTime(pluck ? 900 : 1800, t0, pluck ? 0.06 : 0.4);
        const end = t0 + dur;
        const amp = pluck
            ? this.env(ctx, t0, gain * 0.26, 0.003, 0.0, 0.25, end, 0.08)
            : this.env(ctx, t0, gain * 0.15, 0.18, 0.85, 1.0, end, 0.4);
        const oscs = [-8, 8].map(dt => {
            const o = ctx.createOscillator();
            o.type = "sawtooth";
            o.frequency.value = f;
            o.detune.value = dt;
            o.connect(lp);
            return o;
        });
        lp.connect(amp);
        this.output(ctx, amp, pluck ? 0.25 : 0.4);
        oscs.forEach(o => { o.start(t0); o.stop(end + 0.6); });
    }

    // ------------------------------------------------------ strings / pad
    strings(ctx, note, t0, dur, gain) {
        const f = this.midiToFreq(note.pitch);
        const hp = ctx.createBiquadFilter();
        hp.type = "highpass";
        hp.frequency.value = 160;
        const lp = ctx.createBiquadFilter();
        lp.type = "lowpass";
        lp.frequency.value = 2400;
        lp.Q.value = 0.5;
        const end = t0 + dur;
        const amp = this.env(ctx, t0, gain * 0.075, Math.min(0.45, dur * 0.3), 0.92, 1.5, end, 0.7);
        const vib = ctx.createOscillator();
        vib.frequency.value = 5.0;
        const vibG = ctx.createGain();
        vibG.gain.value = 6;
        vib.connect(vibG);
        const oscs = [-11, 0, 11].map(dt => {
            const o = ctx.createOscillator();
            o.type = "sawtooth";
            o.frequency.value = f;
            o.detune.value = dt;
            vibG.connect(o.detune);
            o.connect(hp);
            return o;
        });
        hp.connect(lp);
        lp.connect(amp);
        this.output(ctx, amp, 0.55);
        [...oscs, vib].forEach(o => { o.start(t0); o.stop(end + 0.9); });
    }

    pad(ctx, note, t0, dur, gain) {
        const f = this.midiToFreq(note.pitch);
        const lp = ctx.createBiquadFilter();
        lp.type = "lowpass";
        lp.frequency.setValueAtTime(700, t0);
        lp.frequency.linearRampToValueAtTime(1600, t0 + Math.min(dur, 2));
        const end = t0 + dur;
        const amp = this.env(ctx, t0, gain * 0.085, Math.min(0.3, dur * 0.2), 0.9, 1.2, end, 0.5);
        const oscs = [-12, 12].map(dt => {
            const o = ctx.createOscillator();
            o.type = "sawtooth";
            o.frequency.value = f;
            o.detune.value = dt;
            o.connect(lp);
            return o;
        });
        lp.connect(amp);
        this.output(ctx, amp, 0.5);
        oscs.forEach(o => { o.start(t0); o.stop(end + 0.7); });
    }

    // --------------------------------------------------------------- bass
    bass808(ctx, note, t0, dur, gain) {
        const f = this.midiToFreq(note.pitch);
        const o = ctx.createOscillator();
        o.type = "sine";
        o.frequency.setValueAtTime(f * 1.6, t0);
        o.frequency.exponentialRampToValueAtTime(f, t0 + 0.05);
        const shaper = ctx.createWaveShaper();
        const curve = new Float32Array(256);
        for (let i = 0; i < 256; i++) {
            const x = (i / 255) * 2 - 1;
            curve[i] = Math.tanh(2.2 * x);
        }
        shaper.curve = curve;
        const lp = ctx.createBiquadFilter();
        lp.type = "lowpass";
        lp.frequency.value = 900;
        const end = t0 + dur;
        const amp = this.env(ctx, t0, gain * 0.3, 0.004, 0.7, Math.max(0.4, dur), end, 0.06);
        o.connect(shaper);
        shaper.connect(lp);
        lp.connect(amp);
        this.output(ctx, amp, 0.02);
        o.start(t0);
        o.stop(end + 0.2);
    }

    bassFinger(ctx, note, t0, dur, gain) {
        const f = this.midiToFreq(note.pitch);
        const o = ctx.createOscillator();
        o.type = "triangle";
        o.frequency.value = f;
        const s = ctx.createOscillator();
        s.type = "sine";
        s.frequency.value = f;
        const lp = ctx.createBiquadFilter();
        lp.type = "lowpass";
        lp.frequency.setValueAtTime(1400, t0);
        lp.frequency.setTargetAtTime(500, t0, 0.08);
        const end = t0 + dur;
        const amp = this.env(ctx, t0, gain * 0.22, 0.006, 0.6, 0.4, end, 0.08);
        o.connect(lp);
        s.connect(lp);
        lp.connect(amp);
        this.output(ctx, amp, 0.04);
        [o, s].forEach(x => { x.start(t0); x.stop(end + 0.2); });
    }

    bassSynth(ctx, note, t0, dur, gain) {
        const f = this.midiToFreq(note.pitch);
        const saw = ctx.createOscillator();
        saw.type = "sawtooth";
        saw.frequency.value = f;
        const sub = ctx.createOscillator();
        sub.type = "sine";
        sub.frequency.value = f / (note.pitch > 45 ? 2 : 1);
        const lp = ctx.createBiquadFilter();
        lp.type = "lowpass";
        lp.Q.value = 3;
        lp.frequency.setValueAtTime(1600, t0);
        lp.frequency.setTargetAtTime(320, t0, 0.05);
        const end = t0 + dur;
        const amp = this.env(ctx, t0, gain * 0.13, 0.004, 0.75, 0.3, end, 0.04);
        const subG = ctx.createGain();
        subG.gain.value = 1.6;
        saw.connect(lp);
        sub.connect(subG);
        subG.connect(amp);
        lp.connect(amp);
        this.output(ctx, amp, 0.03);
        [saw, sub].forEach(x => { x.start(t0); x.stop(end + 0.15); });
    }

    bassUpright(ctx, note, t0, dur, gain) {
        const f = this.midiToFreq(note.pitch);
        const o = ctx.createOscillator();
        o.type = "triangle";
        o.frequency.value = f;
        const lp = ctx.createBiquadFilter();
        lp.type = "lowpass";
        lp.frequency.value = 700;
        const end = t0 + dur;
        const amp = this.env(ctx, t0, gain * 0.5, 0.01, 0.35, 0.5, end, 0.12);
        o.connect(lp);
        lp.connect(amp);
        this.output(ctx, amp, 0.06);
        o.start(t0);
        o.stop(end + 0.3);
    }

    // --------------------------------------------------------------- drums
    noiseHit(ctx, t0, type, freq, q, peak, decay, send = 0.08) {
        const n = ctx.createBufferSource();
        n.buffer = this.noise(ctx);
        const f = ctx.createBiquadFilter();
        f.type = type;
        f.frequency.value = freq;
        f.Q.value = q;
        const g = ctx.createGain();
        g.gain.setValueAtTime(peak, t0);
        g.gain.exponentialRampToValueAtTime(0.0001, t0 + decay);
        n.connect(f);
        f.connect(g);
        this.output(ctx, g, send);
        n.start(t0, Math.random());
        n.stop(t0 + decay + 0.02);
    }

    toneHit(ctx, t0, f1, f2, peak, decay, type = "sine", send = 0.05) {
        const o = ctx.createOscillator();
        o.type = type;
        o.frequency.setValueAtTime(f1, t0);
        o.frequency.exponentialRampToValueAtTime(f2, t0 + decay * 0.7);
        const g = ctx.createGain();
        g.gain.setValueAtTime(peak, t0);
        g.gain.exponentialRampToValueAtTime(0.0001, t0 + decay);
        o.connect(g);
        this.output(ctx, g, send);
        o.start(t0);
        o.stop(t0 + decay + 0.02);
    }

    kit(ctx, style, note, t0, dur, gain) {
        const p = note.pitch;
        const lofi = style === "lofi";
        const big = style === "kpop";
        const g = gain * 0.55;
        switch (p) {
            case 41: case 37:                                   // 장구
                return this.janggu(ctx, note, t0, dur, gain);
            case 36:                                            // kick
                this.toneHit(ctx, t0, big ? 160 : 130, big ? 42 : 50, g * (big ? 1.25 : 1.0), big ? 0.5 : 0.38);
                if (!lofi) this.noiseHit(ctx, t0, "highpass", 3000, 0.7, g * 0.12, 0.012);
                return;
            case 38:                                            // snare
                this.toneHit(ctx, t0, 200, 170, g * 0.45, 0.12, "triangle");
                this.noiseHit(ctx, t0, lofi ? "lowpass" : "bandpass", lofi ? 3000 : 1900, lofi ? 0.7 : 0.8, g * 0.55, lofi ? 0.16 : 0.2, 0.15);
                return;
            case 39:                                            // clap
                for (let k = 0; k < 3; k++) this.noiseHit(ctx, t0 + k * 0.011, "bandpass", 1300, 1.2, g * 0.45, 0.03, 0.12);
                this.noiseHit(ctx, t0 + 0.033, "bandpass", 1300, 1.0, g * 0.4, 0.18, 0.2);
                return;
            case 42:                                            // closed hat
                return this.noiseHit(ctx, t0, "highpass", lofi ? 6000 : 7500, 0.8, g * 0.22, lofi ? 0.04 : 0.05, 0.04);
            case 46:                                            // open hat
                return this.noiseHit(ctx, t0, "highpass", 7000, 0.8, g * 0.2, 0.32, 0.06);
            case 49:                                            // crash
                this.noiseHit(ctx, t0, "highpass", 4500, 0.6, g * 0.3, 1.6, 0.2);
                return;
            case 70:                                            // shaker
                return this.noiseHit(ctx, t0, "bandpass", 6500, 1.5, g * 0.16, 0.06, 0.05);
            case 75:                                            // rim click
                this.toneHit(ctx, t0, 1700, 1500, g * 0.25, 0.03, "triangle");
                return this.noiseHit(ctx, t0, "bandpass", 3500, 2, g * 0.15, 0.025);
            default:
                return this.noiseHit(ctx, t0, "bandpass", 2000, 1, g * 0.2, 0.08);
        }
    }
}

window.ModernSynth = ModernSynth;
