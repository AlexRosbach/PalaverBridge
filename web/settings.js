/* Administration. Stored secrets never reach the browser, only their names do. */
import {onLanguage, t} from './i18n.js'
import {api, checkSession, failure, mountSession, passwordProblem, signOut} from './session.js'
import {$, drawServices, icon, mountShell, showApp} from './shell.js'

const SECRET = 'secret'
// [group, model alias reported by the gateway, [key, placeholder or SECRET, min, max]...]
const GROUPS = [
  ['haru', 'haru-4b', ['HARU_WS_URL', 'ws://127.0.0.1:8890/v1/dialogue'], ['HARU_MAX_SECONDS', '600', 5, 3600], ['HARU_RMS', '65', 1, 8000]],
  ['voice', 'openwebui', ['VOICE_URL', 'http://127.0.0.1:8892/v1'], ['VOICE_TOKEN', SECRET], ['VAD_RMS', '430', 20, 12000]],
  ['stt', null, ['STT_BASE_URL', 'https://stt.example.org/v1'], ['STT_API_KEY', SECRET], ['STT_MODEL', 'whisper-1']],
  ['tts', null, ['TTS_BASE_URL', 'https://tts.example.org/v1'], ['TTS_API_KEY', SECRET], ['TTS_MODEL', 'tts-1'], ['TTS_VOICE', 'alloy']],
  ['llm', 'llm', ['LLM_BASE_URL', 'http://127.0.0.1:11434/v1'], ['LLM_MODEL', 'qwen4'], ['LLM_API_KEY', SECRET]],
  ['hermes', 'hermes', ['HERMES_BASE_URL', 'http://hermes-host:8642/v1'], ['HERMES_MODEL', 'hermes-agent'], ['HERMES_API_KEY', SECRET]],
  ['openclaw', 'openclaw', ['OPENCLAW_BASE_URL', 'http://openclaw:18789/v1'], ['OPENCLAW_MODEL', 'openclaw:main'], ['OPENCLAW_API_KEY', SECRET]],
  ['homeassistant', 'homeassistant', ['HA_URL', 'http://homeassistant.local:8123'], ['HA_TOKEN', SECRET], ['HA_LANGUAGE', 'de'], ['HA_AGENT_ID', 'conversation.home_assistant']],
]
const MODELS = GROUPS.map(([, model]) => model).filter(Boolean)

let config = null, pending = null, active = 0, dirty = 0
const fields = new Map(), panels = []

function add(tag, parent, {text, i18n, className, ...properties} = {}) {
  const node = document.createElement(tag)
  if (text) node.textContent = text
  if (i18n) node.dataset.i18n = i18n
  if (className) node.className = className
  Object.assign(node, properties)
  parent.append(node)
  return node
}

function select(index) {
  active = index
  if (config) panels[index].tab.scrollIntoView({block: 'nearest', inline: 'nearest'})
  panels.forEach(({tab, panel}, i) => {
    tab.setAttribute('aria-pressed', String(i === index))
    panel.hidden = i !== index
  })
}

function buildField(parent, group, address, [key, sample, min, max]) {
  const secret = sample === SECRET
  const box = add('div', parent, {className: 'field'})
  const caption = add('label', box, {htmlFor: key})
  add('span', caption, {i18n: key})
  add('span', caption, {text: key, className: 'mono'})
  const input = add('input', box, {
    id: key, className: 'input', type: secret ? 'password' : min ? 'number' : 'text',
    autocomplete: 'off', spellcheck: false, autocapitalize: 'none', oninput: changed,
  })
  if (min) Object.assign(input, {min, max, required: true})
  else input.maxLength = secret ? 8192 : 1024
  if (!secret) input.placeholder = sample
  if (key.endsWith('_URL')) input.inputMode = 'url'
  if (key === 'VOICE_URL') input.required = true
  const hint = add('small', box, {id: 'hint-' + key})
  input.setAttribute('aria-describedby', hint.id)
  const field = {input, secret, address, group, hint, min, max}
  if (secret) {
    const line = add('label', box, {className: 'remove'})
    field.remove = add('input', line, {type: 'checkbox'})
    add('span', line, {i18n: 'delete_key'})
    field.remove.onchange = () => {
      if (field.remove.checked) input.value = ''
      input.disabled = field.remove.checked
      changed()
    }
    field.warning = add('small', box, {i18n: 'address_changed', className: 'warning', hidden: true})
  }
  fields.set(key, field)
}

GROUPS.forEach(([id, , ...specs], index) => {
  const tab = add('button', $('nav'), {type: 'button', onclick: () => select(index)})
  tab.innerHTML = icon(id)
  add('span', tab, {i18n: 'g_' + id})
  const panel = add('section', $('cards'), {id: 'section-' + id, className: 'card section-card'})
  tab.setAttribute('aria-controls', panel.id)
  const head = add('div', panel, {className: 'section-head'})
  add('h2', head, {i18n: 'g_' + id})
  const badge = add('span', head, {className: 'badge'})
  add('p', panel, {i18n: 'i_' + id, className: 'hint'})
  const grid = add('div', panel, {className: 'fields'})
  for (const spec of specs) buildField(grid, index, specs[0][0], spec)
  panels.push({tab, panel, badge})
})

/* The password is not part of the configuration. It has its own form and its own request. */
function buildAccess() {
  const tab = add('button', $('nav'), {type: 'button', onclick: () => select(GROUPS.length)})
  tab.innerHTML = icon('access')
  add('span', tab, {i18n: 'g_access'})
  const panel = add('section', $('cards'), {id: 'section-access', className: 'card section-card'})
  tab.setAttribute('aria-controls', panel.id)
  add('h2', add('div', panel, {className: 'section-head'}), {i18n: 'g_access'})
  add('p', panel, {i18n: 'i_access', className: 'hint'})
  const grid = add('div', panel, {className: 'fields'})
  for (const [id, key, autocomplete] of [['currentPassword', 'password_current', 'current-password'],
    ['newPassword', 'password_new', 'new-password'], ['newPasswordRepeat', 'password_repeat', 'new-password']]) {
    const box = add('div', grid, {className: 'field'})
    add('label', box, {htmlFor: id, i18n: key})
    const input = add('input', box, {id, className: 'input', type: 'password', autocomplete, maxLength: 256})
    input.setAttribute('form', 'passwordForm')
  }
  const button = add('button', add('div', panel, {className: 'password-actions'}),
    {id: 'changePassword', i18n: 'change_password', className: 'btn btn-primary'})
  button.setAttribute('form', 'passwordForm')
  panels.push({tab, panel})
}

buildAccess()

async function changePassword(event) {
  event.preventDefault()
  const [current, next, repeat] = ['currentPassword', 'newPassword', 'newPasswordRepeat'].map(id => $(id).value)
  const problem = passwordProblem(next, repeat)
  if (problem) return showMessage(t(problem))
  $('changePassword').disabled = true
  showMessage()
  try {
    const answer = await api('/api/password', {data: {current, password: next}})
    if (answer.ok) {
      $('passwordForm').reset()
      showMessage('', t('password_changed'))
    } else if (answer.status === 401) {
      close()
      checkSession(t('e_session'))
    } else {
      showMessage(failure(answer))
    }
  } catch {
    showMessage(t('e_unreachable'))
  } finally {
    $('changePassword').disabled = false
  }
}

function showMessage(error = '', saved = '') {
  for (const [id, text] of [['error', error], ['saved', saved]]) {
    $(id).textContent = text
    $(id).hidden = !text
  }
}

function diff() {
  const changes = {}
  if (!config) return changes
  for (const [key, {input, secret, remove}] of fields) {
    const value = input.value.trim()
    if (secret ? value || remove.checked : value !== (config.values[key] || '')) changes[key] = value
  }
  return changes
}

const withoutSlash = value => value.replace(/\/+$/, '')

function changed() {
  const changes = diff(), keys = Object.keys(changes)
  dirty = keys.length
  for (const [key, field] of fields) {
    field.input.setCustomValidity('')
    if (!field.secret) continue
    const next = changes[field.address]
    const moved = next !== undefined && withoutSlash(next) !== withoutSlash(config?.values[field.address] || '')
    field.warning.hidden = !(moved && config?.secrets.includes(key) && !(key in changes))
  }
  panels.forEach(({tab}, index) => tab.classList.toggle('edited', keys.some(key => fields.get(key).group === index)))
  drawCount()
  showMessage()
}

function drawCount() {
  $('count').textContent = !dirty ? t('no_changes') : dirty === 1 ? t('one_change') : t('n_changes', {n: dirty})
  $('save').disabled = $('reset').disabled = !dirty || !!pending
  $('save').textContent = t(pending ? 'saving' : 'save')
}

/* Everything that depends on the language or on the loaded configuration, but not on user input. */
function draw() {
  document.title = t('settings_title')
  for (const [key, field] of fields) {
    const tip = t(key + '_tip')
    field.hint.textContent = field.min ? tip + ' ' + t('range', {min: field.min, max: field.max}) : tip
    if (field.secret) field.input.placeholder = t(config?.secrets.includes(key) ? 'key_stored' : 'key_none')
  }
  drawCount()
  if (!config) return
  const enabled = MODELS.filter(model => config.models.includes(model)).length
  drawServices(enabled, MODELS.length, config.version)
  $('host').textContent = config.bind_ip + ':' + config.port
  $('wyoming').textContent = config.wyoming || t('off')
  $('modelCount').textContent = enabled + ' / ' + MODELS.length
  GROUPS.forEach(([id, model], index) => {
    const on = model ? config.models.includes(model) : !!config.values[id.toUpperCase() + '_BASE_URL']
    const text = model ? (on ? 's_on' : 's_off') : (on ? 's_external' : 's_local')
    panels[index].badge.textContent = t(text)
    panels[index].badge.classList.toggle('ok', on)
  })
}

function restore() {
  for (const [key, {input, secret, remove}] of fields) {
    input.value = secret ? '' : (config?.values[key] || '')
    input.disabled = false
    if (secret) {
      remove.checked = false
      remove.parentElement.hidden = !config?.secrets.includes(key)
    }
  }
  select(active)
  changed()
  draw()
}

function lock(value) {
  for (const {input, secret, remove} of fields.values()) {
    input.disabled = value || !!remove?.checked
    if (secret) remove.disabled = value
  }
  drawCount()
}

function close() {
  pending?.abort()
  pending = null
  config = null
  active = 0
  $('passwordForm').reset()
  lock(false)
  restore()
  showApp(false)
}

async function logout() {
  if (dirty && !confirm(t('confirm_logout'))) return
  close()
  await signOut()
  checkSession()
}

async function request(values) {
  if (pending) return
  const current = pending = new AbortController()
  const timer = setTimeout(() => current.abort(), 20000)
  showApp(true)
  lock(true)
  showMessage()
  try {
    const answer = await api('/admin/settings', values ? {method: 'PUT', data: {values}, signal: current.signal}
      : {signal: current.signal})
    if (pending !== current) return
    const result = answer.result
    if (answer.status === 401) {
      close()
      checkSession(t('e_session'))
    } else if (!answer.ok) {
      showMessage(failure(answer))
    } else if (!result.values || !Array.isArray(result.secrets) || !Array.isArray(result.models)) {
      showMessage(t('e_bad_status'))
    } else {
      config = result
      restore()
      if (values) showMessage('', t('saved'))
    }
  } catch {
    if (pending === current) showMessage(t(values ? 'e_save_unknown' : 'e_unreachable'))
  } finally {
    clearTimeout(timer)
    if (pending === current) {
      pending = null
      lock(false)
    }
  }
}

function validAddress(key, value) {
  try {
    const url = new URL(value)
    const protocols = key === 'HARU_WS_URL' ? ['ws:', 'wss:'] : ['http:', 'https:']
    if (key === 'HA_URL' && /\/(?:api|v1)\/?$/.test(url.pathname)) return false
    return protocols.includes(url.protocol) && !!url.hostname && !url.username && !url.password
      && !url.search && !url.hash && !/\s/.test(value)
  } catch {
    return false
  }
}

function submit(event) {
  event.preventDefault()
  if (!config || pending || !dirty) return
  for (const [key, field] of fields) {
    if (field.warning && !field.warning.hidden) {
      select(field.group)
      showMessage(t('g_' + GROUPS[field.group][0]) + ' · ' + t('address_changed'))
      field.input.focus()
      return
    }
    const value = field.input.value.trim()
    const invalid = value && key.endsWith('_URL') && !validAddress(key, value)
    field.input.setCustomValidity(invalid ? t('check_address') + ' ' + field.hint.textContent : '')
    if (!field.input.checkValidity()) {
      select(field.group)
      field.input.reportValidity()
      return
    }
  }
  request(diff())
}

mountSession(() => request())
mountShell('/settings')
onLanguage(() => { showMessage(); draw() })
$('panel').onsubmit = submit
$('reset').onclick = restore
$('passwordForm').onsubmit = changePassword
$('logout').onclick = logout
window.addEventListener('beforeunload', event => {
  if (dirty) {
    event.preventDefault()
    event.returnValue = true
  }
})
restore()
checkSession()
