/* Browsers deliver 44.1 or 48 kHz. On the network it is always mono PCM16 at 24 kHz. */
const RATE = 24000
const PACKET = 960 // samples, 40 ms

class PalaverDuplex extends AudioWorkletProcessor {
  constructor() {
    super()
    this.capture = false
    this.muted = false
    this.packet = new DataView(new ArrayBuffer(PACKET * 2))
    this.index = 0
    this.inputPhase = 0
    this.last = 0
    this.tick = 0
    this.reset()
    this.port.onmessage = ({data}) => {
      if (data.type === 'start') this.capture = true
      if (data.type === 'mute') {
        this.muted = data.value
        if (this.muted) { this.index = 0; this.last = 0 }
      }
      if (data.type === 'reset') this.reset()
      if (data.type === 'done') this.draining = true
      if (data.type === 'audio' && data.pcm.length) {
        this.queue.push(data.pcm)
        this.draining = false
        this.available += data.pcm.length
        if (this.available > RATE * 240) this.port.postMessage({type: 'overrun'})
      }
    }
  }

  reset() {
    this.queue = []
    this.offset = this.available = this.outputPhase = 0
    this.draining = this.playing = false
  }

  record(sample) {
    this.inputPhase += RATE
    while (this.inputPhase >= sampleRate) {
      this.inputPhase -= sampleRate
      const value = sample + (this.last - sample) * this.inputPhase / RATE
      this.packet.setInt16(this.index * 2, Math.max(-32768, Math.min(32767, Math.round(value * 32768))), true)
      if (++this.index === PACKET) {
        this.port.postMessage({type: 'input', buf: this.packet.buffer}, [this.packet.buffer])
        this.packet = new DataView(new ArrayBuffer(PACKET * 2))
        this.index = 0
      }
    }
    this.last = sample
  }

  play() {
    const current = this.queue[0], a = current[this.offset]
    const b = current[this.offset + 1] ?? this.queue[1]?.[0] ?? a
    const value = a + (b - a) * this.outputPhase / sampleRate
    this.outputPhase += RATE
    while (this.outputPhase >= sampleRate && this.available) {
      this.outputPhase -= sampleRate
      if (++this.offset === this.queue[0].length) { this.queue.shift(); this.offset = 0 }
      if (!--this.available) { this.playing = false; this.outputPhase = 0 }
    }
    return value
  }

  process(inputs, outputs) {
    const input = inputs[0]?.[0], output = outputs[0][0]
    if (!this.playing && (this.available >= PACKET * 2 || this.draining)) this.playing = true
    let peak = 0
    for (let i = 0; i < output.length; i++) {
      if (this.capture) {
        const sample = this.muted ? 0 : (input?.[i] || 0)
        peak = Math.max(peak, Math.abs(sample))
        this.record(sample)
      }
      if (this.playing && this.available) {
        output[i] = this.play()
        peak = Math.max(peak, Math.abs(output[i]))
      }
    }
    if (++this.tick % 12 === 0) {
      this.port.postMessage({type: 'level', peak, playing: this.playing && !!this.available})
    }
    return true
  }
}

registerProcessor('palaver-duplex', PalaverDuplex)
