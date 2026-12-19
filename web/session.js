/* First setup and sign-in. One password and one HttpOnly cookie cover both pages. */
import {label, language, onLanguage, t} from './i18n.js'

const $ = id => document.getElementById(id)
const MIN_LENGTH = 8
let mode = 'login', busy = false, signedIn = null

/* Only constant markup reaches innerHTML. */
const MARKUP = `
  <div class="auth-tools"></div>
  <svg class="auth-rings" viewBox="0 0 200 200" aria-hidden="true"><circle cx="100" cy="100" r="95"/><circle cx="100" cy="100" r="70"/><circle cx="100" cy="100" r="45"/><circle cx="100" cy="100" r="20"/><path d="M5 100h190M100 5v190"/></svg>
  <div class="auth-panel">
    <div class="auth-brand">
      <img src="/logo.svg" alt="">
      <h1>PalaverBridge</h1>
      <p data-i18n="tagline"></p>
      <p id="authIntro"></p>
    </div>
    <form id="login" class="card auth-card" novalidate>
      <input class="visually-hidden" type="text" name="username" value="PalaverBridge" autocomplete="username" tabindex="-1" aria-hidden="true" readonly>
      <div>
        <label for="password" data-i18n="password"></label>
        <div class="secret">
          <input id="password" class="input" type="password" name="password" maxlength="256">
          <button id="show" type="button" class="icon-button" aria-pressed="false"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12Q12-3 22 12 12 27 2 12Zm7 0a3 3 0 1 0 6 0 3 3 0 1 0-6 0"/></svg></button>
        </div>
      </div>
      <div id="repeatField">
        <label for="repeat" data-i18n="password_repeat"></label>
        <input id="repeat" class="input" type="password" autocomplete="new-password" maxlength="256">
      </div>
      <button id="enter" class="btn btn-primary"></button>
      <p id="authHelp" class="hint small"></p>
    </form>
    <p id="loginNote" class="alert error" role="alert" hidden></p>
    <p id="insecure" class="alert warn" data-i18n="http_plain" hidden></p>
  </div>`

export async function api(path, {data, method = data ? 'POST' : 'GET', signal} = {}) {
  const response = await fetch(path, {
    method, signal, redirect: 'error', cache: 'no-store', credentials: 'same-origin',
    headers: {'Accept-Language': language(), ...(data ? {'Content-Type': 'application/json'} : {})},
    body: data ? JSON.stringify(data) : undefined,
  })
  const result = await response.json().catch(() => ({}))
  return {ok: response.ok, status: response.status, code: result.error?.code, message: result.error?.message, result}
}

export const failure = answer => answer.message || t('e_request', {status: answer.status})

/* Returns a text key if a new password cannot be used. */
export function passwordProblem(password, repeat) {
  if (password.length < MIN_LENGTH) return 'e_password_short'
  return password === repeat ? '' : 'e_password_repeat'
}

function note(message = '') {
  $('loginNote').textContent = message
  $('loginNote').hidden = !message
}

function hidePassword(hidden = true) {
  for (const id of ['password', 'repeat']) $(id).type = hidden ? 'password' : 'text'
  $('show').setAttribute('aria-pressed', String(!hidden))
  label($('show'), hidden ? 'show_password' : 'hide_password')
}

function draw() {
  const setup = mode === 'setup'
  $('authIntro').textContent = t(setup ? 'setup_intro' : 'login_intro')
  $('authHelp').textContent = t(setup ? 'setup_help' : 'login_help')
  $('enter').textContent = t(setup ? 'set_password' : 'sign_in')
  $('enter').disabled = $('password').disabled = $('repeat').disabled = busy
  $('login').hidden = mode === 'expired'
  $('repeatField').hidden = !setup
  $('password').autocomplete = setup ? 'new-password' : 'current-password'
  if (mode === 'expired') note(t('e_setup_expired'))
}

async function submit(event) {
  event.preventDefault()
  const password = $('password').value
  if (busy || !password) return $('password').focus()
  const problem = mode === 'setup' && passwordProblem(password, $('repeat').value)
  if (problem) return note(t(problem))
  note()
  busy = true
  draw()
  let answer
  try {
    answer = await api(mode === 'setup' ? '/api/setup' : '/api/login', {data: {password}})
  } catch { /* handled below */ }
  busy = false
  draw()
  if (answer?.ok) {
    $('password').value = $('repeat').value = ''
    hidePassword()
    return signedIn()
  }
  // Someone else may have finished the setup in the meantime.
  if (answer?.code === 'already_configured') return checkSession(failure(answer))
  note(answer ? failure(answer) : t('e_unreachable'))
  $('password').select()
}

/* Ask the server which card to show, or continue with an existing session. */
export async function checkSession(message = '') {
  try {
    const answer = await api('/api/session')
    if (!answer.ok) return note(failure(answer))
    const {configured, authenticated, setup_open: open} = answer.result
    if (authenticated) return signedIn()
    mode = configured ? 'login' : open ? 'setup' : 'expired'
    note(message)
  } catch {
    note(t('e_unreachable'))
  }
  draw()
  $('auth').hidden = false
  if (mode !== 'expired') $('password').focus({preventScroll: true})
}

export const signOut = () => api('/api/logout', {data: {}}).catch(() => {})

export function mountSession(callback) {
  signedIn = callback
  $('auth').innerHTML = MARKUP
  $('insecure').hidden = window.isSecureContext
  $('login').onsubmit = submit
  $('show').onclick = () => hidePassword($('password').type === 'text')
  onLanguage(() => { note(); draw() })
  hidePassword()
  draw()
}
