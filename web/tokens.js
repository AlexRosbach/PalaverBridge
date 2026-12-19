/* API tokens for other programs. The server shows a new token once and stores only its hash. */
import {language, t} from './i18n.js'
import {api, failure} from './session.js'
import {$, add} from './shell.js'

const PROGRAMS = ['Hermes', 'OpenClaw', 'Home Assistant']
// [permission, text key, selected for a new token]
const ACCESS = [['haru', 'g_haru', true], ['audio', 'token_audio', true], ['llm', 'g_llm'], ['hermes', 'g_hermes'],
  ['openclaw', 'g_openclaw'], ['homeassistant', 'g_homeassistant'], ['openwebui', 'token_openwebui']]
let items = [], host = {}

const boxes = () => [...$('tokenAccess').querySelectorAll('input')]

async function copy(input) {
  input.select()
  try {
    await navigator.clipboard.writeText(input.value)
  } catch {
    // Without HTTPS there is no clipboard API.
    if (!document.execCommand('copy')) return host.showMessage(t('copy_failed'))
  }
  host.showMessage('', t('copied'))
}

/* A read-only value with a copy button. */
function value(parent, id, key, text = '') {
  const box = add('div', parent, {className: 'copy-row'})
  add('label', box, {htmlFor: id, i18n: key})
  const line = add('div', box)
  const input = add('input', line, {id, className: 'input mono', readOnly: true, value: text, autocomplete: 'off', spellcheck: false})
  add('button', line, {type: 'button', i18n: 'copy', className: 'btn btn-outline', onclick: () => copy(input)})
  return input
}

/* Run one request and report its failure. Returns the result or nothing. */
async function call(path, options) {
  try {
    const answer = await api(path, options)
    if (answer.ok) return answer.result
    if (answer.status === 401) host.expired()
    else host.showMessage(failure(answer))
  } catch {
    host.showMessage(t('e_unreachable'))
  }
}

export async function loadTokens() {
  const result = await call('/api/tokens')
  if (!result) return
  items = result.tokens
  drawTokens()
}

async function create(event) {
  event.preventDefault()
  const name = $('tokenName').value.trim()
  const access = boxes().filter(box => box.checked).map(box => box.value)
  if (!name) return $('tokenName').focus()
  if (!access.length) return host.showMessage(t('token_needs_access'))
  host.showMessage()
  $('createToken').disabled = true
  const result = await call('/api/tokens', {data: {name, access}})
  $('createToken').disabled = false
  if (!result) return
  $('tokenForm').reset()
  $('newToken').value = result.token
  $('tokenResult').hidden = false
  $('tokenResult').scrollIntoView({block: 'nearest'})
  await loadTokens()
}

async function remove(item) {
  if (!confirm(t('confirm_token', {name: item.name}))) return
  host.showMessage()
  if (!await call('/api/tokens/' + item.id, {method: 'DELETE'})) return
  // The value on display may be the one that has just been revoked.
  hideResult()
  await loadTokens()
  host.showMessage('', t('token_deleted'))
}

function hideResult() {
  $('newToken').value = ''
  $('tokenResult').hidden = true
}

export function clearTokens() {
  items = []
  $('tokenForm').reset()
  hideResult()
  drawTokens()
}

export function drawTokens() {
  const list = $('tokenList')
  const date = seconds => new Date(seconds * 1000).toLocaleDateString(language(), {dateStyle: 'medium'})
  list.replaceChildren()
  if (!items.length) add('li', list, {text: t('no_tokens'), className: 'hint'})
  for (const item of items) {
    const row = add('li', list)
    const text = add('div', row)
    add('strong', text, {text: item.name})
    add('span', text, {text: item.hint, className: 'mono'})
    add('small', text, {text: ACCESS.filter(([id]) => item.access.includes(id)).map(([, key]) => t(key)).join(', ')})
    add('small', text, {text: t('token_created', {date: date(item.created)}) + ' · '
      + (item.last_used ? t('token_used', {date: date(item.last_used)}) : t('token_unused'))})
    add('button', row, {type: 'button', text: t('delete'), className: 'btn btn-ghost', ariaLabel: t('delete') + ': ' + item.name,
      onclick: () => remove(item)})
  }
}

export function mountTokens(panel, callbacks) {
  host = callbacks
  const result = add('div', panel, {id: 'tokenResult', className: 'alert ok', hidden: true})
  add('p', result, {i18n: 'token_once'})
  value(result, 'newToken', 'token_new')

  const form = add('div', panel, {className: 'field token-form'})
  add('label', form, {htmlFor: 'tokenName', i18n: 'token_name'})
  const presets = add('div', form, {className: 'choices'})
  for (const program of PROGRAMS) {
    add('button', presets, {type: 'button', text: program, className: 'btn btn-outline', onclick: () => { $('tokenName').value = program }})
  }
  const name = add('input', form, {id: 'tokenName', className: 'input', maxLength: 60, autocomplete: 'off'})
  name.setAttribute('form', 'tokenForm')
  const access = add('fieldset', form, {id: 'tokenAccess'})
  add('legend', access, {i18n: 'token_access'})
  for (const [id, key, selected] of ACCESS) {
    const line = add('label', access)
    const box = add('input', line, {type: 'checkbox', value: id, defaultChecked: !!selected})
    box.setAttribute('form', 'tokenForm')
    add('span', line, {i18n: key})
  }
  const button = add('button', form, {id: 'createToken', i18n: 'token_create', className: 'btn btn-primary'})
  button.setAttribute('form', 'tokenForm')
  $('tokenForm').onsubmit = create

  add('h3', panel, {i18n: 'token_existing'})
  add('ul', panel, {id: 'tokenList', className: 'token-list'})

  add('h3', panel, {i18n: 'token_connection'})
  const addresses = add('div', panel, {className: 'fields'})
  value(addresses, 'apiBase', 'api_base', location.origin + '/v1')
  value(addresses, 'apiRealtime', 'api_realtime', location.origin.replace(/^http/, 'ws') + '/v1/realtime?model=haru-4b')
  value(addresses, 'apiModel', 'api_model', 'haru-4b')
  value(addresses, 'apiCompanion', 'api_companion', 'haru-hermes')
  if (/^(localhost|127\.|\[::1\])/.test(location.hostname)) add('p', panel, {i18n: 'api_loopback', className: 'alert warn'})
}
