/* A fanned ribbon of lines that follows the volume of both directions. */
const DARK = ['#6366f100', '#4f46e5', '#6366f1', '#a5b4fc', '#818cf8', '#38bdf8', '#6366f100']
const LIGHT = ['#6366f100', '#4338ca', '#4f46e5', '#6366f1', '#4f46e5', '#0284c7', '#6366f100']
const LINES = 57

export function startWave(canvas) {
  const paint = canvas.getContext('2d')
  const reduced = matchMedia('(prefers-reduced-motion: reduce)')
  const state = {strength: 0, active: false, redraw() { last = -1000 }}
  let last = -1000

  function frame(now) {
    requestAnimationFrame(frame)
    if (document.hidden || now - last < (state.active ? 32 : 48)) return
    if (reduced.matches && last >= 0) return
    const w = canvas.clientWidth, h = canvas.clientHeight, scale = Math.min(devicePixelRatio || 1, 2)
    if (w < 1 || h < 1) return
    last = now
    if (canvas.width !== Math.round(w * scale) || canvas.height !== Math.round(h * scale)) {
      canvas.width = Math.round(w * scale)
      canvas.height = Math.round(h * scale)
    }
    const light = document.documentElement.classList.contains('light')
    paint.setTransform(scale, 0, 0, scale, 0, 0)
    paint.clearRect(0, 0, w, h)
    const gradient = paint.createLinearGradient(0, 0, w, 0)
    const colors = light ? LIGHT : DARK
    colors.forEach((color, i) => gradient.addColorStop(i / (colors.length - 1), color))
    paint.strokeStyle = gradient
    paint.globalCompositeOperation = light ? 'source-over' : 'lighter'
    const t = reduced.matches ? 0 : now / 1700
    const amp = .76 + .35 * state.strength
    const height = Math.min(h, 340)
    const steps = Math.max(128, Math.ceil(w / 4))
    for (let k = 0; k < LINES; k++) {
      const p = k / (LINES - 1), edge = k === 0 || k === LINES - 1
      paint.lineWidth = edge ? 1.5 : .9
      paint.globalAlpha = edge ? .74 : .127 + .065 * Math.cos(p * 13)
      paint.beginPath()
      for (let i = 0; i <= steps; i++) {
        const x = i / steps, u = x * 2 - 1
        const phase = u * 7.9 + Math.sin(t) * .85 + p * 2.35
        const envelope = (1 - u * u) * (.65 + .35 * Math.cos(5 * u + p - .55))
        const ribbon = .21 * Math.sin(phase) + .1 * Math.sin(phase * 1.52 - t * .8)
          + .31 * (p - .5) * Math.cos(6 * u - .5 + t * .5)
        paint.lineTo(x * w, h / 2 + height * (amp * envelope * ribbon + u * .026))
      }
      paint.stroke()
    }
    state.strength *= .81
  }

  addEventListener('resize', state.redraw)
  requestAnimationFrame(frame)
  return state
}
