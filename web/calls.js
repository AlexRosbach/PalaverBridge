/* Voice calls and text requests. The key lives only in this module's memory. */
import {language, label, onLanguage, t} from './i18n.js'
import {$, drawServices, hideKey, icon, mountShell, showApp} from './shell.js'
import {startWave} from './wave.js'

const NAMES = {haru: 'Haru', llm: 'LLM', hermes: 'Hermes', openclaw: 'OpenClaw', homeassistant: 'Home Assistant'}
const secure = window.isSecureContext
const hasMic = secure && navigator.mediaDevices?.getUserMedia && window.AudioWorkletNode && window.AudioContext

let token = '', status = null, target = 'haru', run = null, controller = null, asking = false
let wave = null

const choices = Object.entries(NAMES).map(([id, name]) => {
  const button = document.createElement('button')
  button.type = 'button'
  button.dataset.target = id
  button.innerHTML = icon(id)
  button.append(name)
  button.onclick = () => choose(id)
  $('choices').append(button)
  return button
})

const available = id => !!(id === 'haru' ? status?.haru : status?.targets?.[id])

function notice(message = '') {
  for (const id of ['note', 'loginNote']) {
    $(id).textContent = message
    $(id).hidden = !message
  }
}

function resetHistory() {
  $('messages').replaceChildren($('empty'))
  $('empty').hidden = false
  $('clear').hidden = true
  run?.replies.clear()
}

function addMessage(own, text) {
  const line = document.createElement('p'), author = document.createElement('b'), content = document.createElement('span')
  author.textContent = own ? t('you') : NAMES[target]
  content.textContent = text
  line.append(author, content)
  if (own) line.className = 'own'
  const log = $('messages')
  log.append(line)
  // The placeholder stays as the first child, so the oldest message is the second one.
  if (log.childElementCount > 101) log.children[1].remove()
  $('empty').hidden = true
  $('clear').hidden = false
  log.scrollTop = log.scrollHeight
  return content
}

/* Returns the text key and the badge style for the current state. */
function callState(ready, occupied, canTalk, chat) {
  if (run) {
    if (!run.ready) return ['st_connecting', 'busy']
    if (run.muted) return ['st_muted', 'busy']
    if (run.playing) return ['st_speaking', 'live']
    return run.waiting ? ['st_waiting', 'busy'] : ['st_listening', 'live']
  }
  if (asking) return ['st_waiting', 'busy']
  if (!ready) return ['st_down', 'off']
  if (occupied) return ['st_occupied', 'busy']
  if (!canTalk) return chat ? ['st_text_only', ''] : ['st_no_mic', 'off']
  return ['st_ready', 'ok']
}

function describe(ready, occupied, chat) {
  if (!ready) return 'd_down'
  if (occupied) return 'd_occupied'
  if (!secure) return 'd_insecure'
  if (!hasMic) return 'd_no_mic'
  if (chat) return status.voice ? 'd_agent' : 'd_no_voice'
  return 'd_haru'
}

function draw() {
  document.title = t('calls_title')
  const busy = !!(run || controller)
  $('connect').disabled = $('key').disabled = busy
  showApp(!!status)
  if (!status) return
  const name = NAMES[target], chat = target !== 'haru', ready = available(target)
  const occupied = !chat && status.busy && !run
  const canTalk = !!(ready && !occupied && (!chat || status.voice) && hasMic)

  const active = choices.filter(button => available(button.dataset.target)).length + (status.voice ? 1 : 0)
  drawServices(active, choices.length + 1, status.version)
  for (const button of choices) {
    const id = button.dataset.target, up = available(id)
    button.disabled = busy || !up
    button.setAttribute('aria-pressed', String(id === target))
    button.title = up ? NAMES[id] : t('target_down', {name: NAMES[id]})
  }
  $('refresh').disabled = busy
  $('title').textContent = name
  const [text, style] = callState(ready, occupied, canTalk, chat)
  $('label').textContent = t(text)
  $('label').className = 'badge ' + style
  $('clock').hidden = !run?.ready
  $('start').hidden = !!run
  $('start').disabled = busy || !canTalk
  $('stop').hidden = !run
  $('mute').hidden = !run?.ready
  $('mute').setAttribute('aria-pressed', String(!!run?.muted))
  label($('mute'), run?.muted ? 'mic_unmute' : 'mic_mute')
  $('slash').toggleAttribute('hidden', !run?.muted)
  $('ask').hidden = !chat || !!run
  $('question').placeholder = t('message_to', {name})
  $('question').setAttribute('aria-label', $('question').placeholder)
  $('question').disabled = $('send').disabled = !ready || busy
  $('empty').textContent = t(chat && !run ? 'empty_chat' : 'empty_call')
  $('description').textContent = t(describe(ready, occupied, chat), {name})
  wave.active = !!run
}

async function request(path, key, data) {
  const current = controller = new AbortController()
  const timer = setTimeout(() => current.abort(), data ? 125000 : 18000)
  draw()
  try {
    const response = await fetch(path, {
      method: data ? 'POST' : 'GET', signal: current.signal, redirect: 'error', cache: 'no-store', credentials: 'omit',
      headers: {Authorization: 'Bearer ' + key, 'Accept-Language': language(),
        ...(data ? {'Content-Type': 'application/json'} : {})},
      body: data ? JSON.stringify(data) : undefined,
    })
    const result = await response.json().catch(() => ({}))
    if (controller !== current) return null
    if (response.ok) return result
    if (response.status === 401 || response.status === 403) {
      logout()
      notice(t('e_key_rejected'))
    } else {
      notice(result.error?.message || t('e_request', {status: response.status}))
    }
  } catch (error) {
    if (controller === current) notice(t(error.name === 'AbortError' ? 'e_timeout' : 'e_unreachable'))
  } finally {
    clearTimeout(timer)
    if (controller === current) {
      controller = null
      draw()
    }
  }
  return null
}

async function login(key) {
  if (controller || run || !key) return
  notice()
  const result = await request('/api/status', key)
  if (!result) return
  if (typeof result.haru !== 'boolean' || !result.targets) return notice(t('e_bad_status'))
  const first = !status
  token = key
  status = result
  // Start with a target that works instead of an unavailable default.
  if (first && !available(target)) target = Object.keys(NAMES).find(available) || 'haru'
  $('key').value = ''
  hideKey()
  draw()
}

function logout() {
  token = ''
  status = null
  controller?.abort()
  controller = null
  asking = false
  target = 'haru'
  $('key').value = $('question').value = ''
  hideKey()
  end()
  resetHistory()
}

function choose(id) {
  if (run || controller || target === id || !available(id)) return
  target = id
  $('question').value = ''
  resetHistory()
  notice()
  draw()
}

async function ask(event) {
  event.preventDefault()
  const text = $('question').value.trim()
  if (!text || run || controller || target === 'haru' || !available(target)) return
  $('question').value = ''
  notice()
  addMessage(true, text)
  asking = true
  const result = await request('/api/ask', token, {target, text})
  asking = false
  if (result && token) {
    if (typeof result.answer === 'string') addMessage(false, result.answer)
    else notice(t('e_no_text'))
  }
  draw()
}

function end(reason = '') {
  const previous = run
  run = null
  if (previous) {
    clearInterval(previous.clock)
    clearTimeout(previous.timeout)
    previous.stream?.getTracks().forEach(track => track.stop())
    previous.source?.disconnect()
    previous.node?.disconnect()
    previous.node?.port.close()
    previous.ws?.close()
    previous.ctx?.close().catch(() => {})
  }
  notice(reason)
  draw()
}

function decodePcm(base64) {
  const bytes = atob(base64)
  if (bytes.length % 2) throw Error('Odd PCM16 length')
  const pcm = new Float32Array(bytes.length / 2)
  for (let i = 0; i < pcm.length; i++) {
    const value = bytes.charCodeAt(2 * i) + 256 * bytes.charCodeAt(2 * i + 1)
    pcm[i] = (value < 32768 ? value : value - 65536) / 32768
  }
  return pcm
}

function startClock(call) {
  const start = Date.now()
  $('clock').textContent = '00:00'
  call.clock = setInterval(() => {
    const seconds = Math.floor((Date.now() - start) / 1000)
    $('clock').textContent = [Math.floor(seconds / 60), seconds % 60].map(n => String(n).padStart(2, '0')).join(':')
  }, 1000)
}

function transcriptDelta(call, event) {
  const value = event.delta || event.transcript
  if (!value) return
  const id = event.item_id || event.response_id || 'current'
  let span = call.replies.get(id)
  if (!span) {
    span = addMessage(false, '')
    call.replies.set(id, span)
  }
  if (event.type.endsWith('.done')) span.textContent = value
  else span.textContent += value
  $('messages').scrollTop = $('messages').scrollHeight
}

function handleServer(call, event) {
  switch (event.type) {
    case 'error':
      return end(event.error?.message || t('e_call_ended'))
    case 'session.created':
      if (call.configured) return
      call.configured = true
      call.ws.send(JSON.stringify({type: 'session.update',
        session: {audio: {input: {format: {type: 'audio/pcm', rate: 24000}}}}}))
      return
    case 'session.updated':
      if (!call.configured || call.ready) return
      clearTimeout(call.timeout)
      call.ready = true
      call.node.port.postMessage({type: 'start'})
      startClock(call)
      return draw()
    case 'response.output_audio.delta': {
      call.waiting = false
      const pcm = decodePcm(event.delta)
      call.node.port.postMessage({type: 'audio', pcm}, [pcm.buffer])
      return
    }
    case 'input_audio_buffer.committed':
      // Recognition can take several seconds with a larger model.
      call.waiting = true
      return draw()
    case 'conversation.item.input_audio_transcription.failed':
      call.waiting = false
      notice(event.error?.message || t('e_transcription'))
      return draw()
    case 'conversation.item.input_audio_transcription.completed': {
      const text = event.transcript?.trim()
      call.waiting = !!text
      if (text) {
        notice()
        addMessage(true, text)
      }
      return draw()
    }
    case 'response.output_audio_transcript.delta':
    case 'response.output_audio_transcript.done':
      return transcriptDelta(call, event)
    case 'response.done': {
      const response = event.response || {}
      call.waiting = false
      call.node.port.postMessage({type: response.status === 'cancelled' ? 'reset' : 'done'})
      call.replies.clear()
      if (response.status === 'failed') notice(response.status_details?.error?.message || t('e_answer'))
      return draw()
    }
  }
}

function handleAudio(call, data, fail) {
  if (run !== call || !call.ready) return
  if (data.type === 'level') {
    wave.strength = Math.max(wave.strength, Math.min(1, data.peak * 3.5))
    if (call.playing !== data.playing) {
      call.playing = data.playing
      draw()
    }
  } else if (data.type === 'overrun') {
    fail('e_buffer')
  } else if (data.type === 'input' && call.ws.readyState === WebSocket.OPEN) {
    if (call.ws.bufferedAmount > 128000) return fail('e_slow')
    const bytes = new Uint8Array(data.buf)
    if (call.muted) bytes.fill(0)
    call.ws.send(JSON.stringify({type: 'input_audio_buffer.append', audio: btoa(String.fromCharCode(...bytes))}))
  }
}

function connect(call, fail) {
  const address = new URL('/v1/realtime', location.href)
  address.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
  address.searchParams.set('model', target === 'haru' ? 'haru-4b' : target)
  address.searchParams.set('lang', language())
  const ws = call.ws = new WebSocket(address)
  call.timeout = setTimeout(() => fail('e_no_reply'), 40000)
  // The key travels in the first message, never in the URL.
  ws.onopen = () => { if (run === call) ws.send(JSON.stringify({type: 'bridge.auth', key: token})) }
  ws.onclose = () => fail('e_closed')
  ws.onerror = () => fail('e_socket')
  ws.onmessage = event => {
    if (run !== call) return
    try { handleServer(call, JSON.parse(event.data)) } catch { fail('e_bad_audio') }
  }
}

async function start() {
  if (run || controller || !token || $('start').disabled) return
  const call = run = {ready: false, muted: false, playing: false, waiting: false, replies: new Map()}
  const fail = key => { if (run === call) end(t(key)) }
  notice()
  draw()
  try {
    call.ctx = new AudioContext({latencyHint: 'interactive'})
    await call.ctx.resume()
    if (run !== call) return
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: false}})
    if (run !== call) return stream.getTracks().forEach(track => track.stop())
    call.stream = stream
    stream.getAudioTracks()[0].onended = () => fail('e_mic_ended')
    await call.ctx.audioWorklet.addModule('/static/audio-worklet.js')
    if (run !== call) return
    call.node = new AudioWorkletNode(call.ctx, 'palaver-duplex', {outputChannelCount: [1]})
    call.node.onprocessorerror = () => fail('e_audio_stopped')
    call.node.port.onmessage = ({data}) => handleAudio(call, data, fail)
    call.source = call.ctx.createMediaStreamSource(stream)
    call.source.connect(call.node)
    call.node.connect(call.ctx.destination)
    connect(call, fail)
  } catch (error) {
    fail({NotAllowedError: 'e_mic_denied', NotFoundError: 'e_mic_missing'}[error.name] || 'e_audio_start')
  }
}

function toggleMute() {
  if (!run?.ready) return
  run.muted = !run.muted
  run.stream.getAudioTracks().forEach(track => { track.enabled = !run.muted })
  run.node.port.postMessage({type: 'mute', value: run.muted})
  if (run.muted && target !== 'haru' && run.ws.readyState === WebSocket.OPEN) {
    run.ws.send(JSON.stringify({type: 'input_audio_buffer.clear'}))
  }
  draw()
}

mountShell('/')
wave = startWave($('wave'))
document.addEventListener('themechange', () => wave.redraw())
onLanguage(draw)
$('login').onsubmit = event => { event.preventDefault(); login($('key').value.trim()) }
$('logout').onclick = logout
$('refresh').onclick = () => login(token)
$('clear').onclick = resetHistory
$('ask').onsubmit = ask
$('start').onclick = start
$('stop').onclick = () => end()
$('mute').onclick = toggleMute
window.addEventListener('pagehide', logout)
draw()
