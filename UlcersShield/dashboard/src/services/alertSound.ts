/** Audio is created/resumed only by the user's enable gesture. Never an AI score. */
export class AlertSound {
  private context: AudioContext | null = null;
  private enabled = false;
  private voices: { oscillator: OscillatorNode; gain: GainNode }[] = [];

  async enable() {
    const ctor = window.AudioContext || (window as Window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!ctor) throw new Error('This browser does not support alert sound');
    this.context ??= new ctor();
    await this.context.resume();
    if (this.context.state !== 'running') throw new Error('Browser has not enabled audio playback');
    this.enabled = true;
  }
  disable() {
    this.enabled = false;
    for (const { oscillator, gain } of this.voices) {
      try {
        gain.gain.cancelScheduledValues(this.context?.currentTime ?? 0);
        gain.gain.setValueAtTime(0, this.context?.currentTime ?? 0);
      } catch { /* The node may already have ended. */ }
      try { oscillator.stop(); } catch { /* Already ended. */ }
      try { oscillator.disconnect(); gain.disconnect(); } catch { /* Already disconnected. */ }
    }
    this.voices = [];
  }
  play(level: string) {
    const ctx = this.context;
    if (!this.enabled || !ctx || ctx.state !== 'running' || !['HIGH', 'EMERGENCY'].includes(level)) return false;
    const offsets = level === 'EMERGENCY' ? [0, .52] : [0];
    for (const offset of offsets) {
      const now = ctx.currentTime + offset, osc = ctx.createOscillator(), gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(level === 'EMERGENCY' ? 880 : 620, now);
      gain.gain.setValueAtTime(.0001, now);
      gain.gain.exponentialRampToValueAtTime(.10, now + .02);
      gain.gain.exponentialRampToValueAtTime(.0001, now + .24);
      osc.connect(gain).connect(ctx.destination);
      this.voices.push({ oscillator: osc, gain });
      osc.onended = () => { this.voices = this.voices.filter(voice => voice.oscillator !== osc); };
      osc.start(now); osc.stop(now + .26);
    }
    return true;
  }
  dispose() { this.disable(); void this.context?.close().catch(() => {}); this.context = null; }
}
