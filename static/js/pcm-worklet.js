// Converts microphone audio to 16 kHz PCM16 in 100 ms chunks.
class PCM extends AudioWorkletProcessor {
  constructor() {
    super();
    this.ratio = sampleRate / 16000;
    this.out = new Int16Array(1600);
    this.n = 0; this.sum = 0; this.count = 0; this.pos = 0; this.energy = 0;
  }
  process(inputs) {
    const input = inputs[0][0];
    if (!input) return true;
    for (const sample of input) {
      this.sum += sample; this.count++; this.pos++;
      if (this.pos < this.ratio) continue;
      this.pos -= this.ratio;
      const v = Math.max(-1, Math.min(1, this.sum / this.count));
      this.sum = 0; this.count = 0;
      this.energy += v * v;
      this.out[this.n++] = v * 32767;
      if (this.n === this.out.length) {
        const pcm = this.out.slice().buffer;
        this.port.postMessage({pcm, level: Math.sqrt(this.energy / this.n)}, [pcm]);
        this.n = 0; this.energy = 0;
      }
    }
    return true;
  }
}
registerProcessor('pcm', PCM);
