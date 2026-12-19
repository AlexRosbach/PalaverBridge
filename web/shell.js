/* Sidebar, top bar, theme and language. Shared by the calls and the settings page. */
import {label, language, setLanguage, t, translatePage} from './i18n.js'

export const $ = id => document.getElementById(id)
const REPOSITORY = 'https://github.com/AlexRosbach/PalaverBridge'
const root = document.documentElement

export function add(tag, parent, {text, i18n, className, ...properties} = {}) {
  const node = document.createElement(tag)
  if (text) node.textContent = text
  if (i18n) node.dataset.i18n = i18n
  if (className) node.className = className
  Object.assign(node, properties)
  parent.append(node)
  return node
}

export const ICONS = {
  haru: 'M3 10v4m4-8v12m5-15v18m5-14v10m4-7v4',
  voice: 'M4 6h5m5 0h6M4 18h9m5 0h2M9 3v6h5V3Zm4 12v6h5v-6Z',
  stt: 'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0Zm-4 5v2a7 7 0 0 0 14 0v-2m-7 9v3',
  tts: 'M3 9h4l5-4v14l-5-4H3Zm13 0q3 3 0 6m3-9q6 6 0 12',
  llm: 'M12 2 3 7v10l9 5 9-5V7ZM3 7l9 5 9-5m-9 5v10',
  hermes: 'm3 6 18-3-7 18-3-8-8-7ZM11 13 21 3',
  openclaw: 'M9 4a5 5 0 1 0-5 8l2 5 6 4 6-4 2-5a5 5 0 1 0-5-8l3 3-4 2v3h-4V9L6 7Zm3 8v9',
  homeassistant: 'm3 11 9-8 9 8v9H3zm9 9v-6l-4-3m4 5 4-4',
  tokens: 'M8 11a4 4 0 1 0 0 8 4 4 0 0 0 0-8Zm3 1 8-8m-3 3 3 3m-6 0 2 2',
  access: 'M6 10V8a6 6 0 0 1 12 0v2M5 10h14v11H5Zm7 4v3',
  phone: 'M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2Z',
  gear: 'M3 6h4m4 0h10M3 18h10m4 0h4M3 12h10m4 0h4M7 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0m6 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0m0 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
  menu: 'M4 6h16M4 12h16M4 18h16',
  close: 'M6 18 18 6M6 6l12 12',
  logout: 'M10 4H5v16h5m5-13 5 5-5 5M9 12h11',
  refresh: 'M20 5v6h-6M4 19v-6h6M5 8a8 8 0 0 1 15 3M4 13a8 8 0 0 0 15 3',
  sun: 'M12 3v1m0 16v1m9-9h-1M4 12H3m15.4 6.4-.7-.7M6.3 6.3l-.7-.7m12.8 0-.7.7M6.3 17.7l-.7.7M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z',
  moon: 'M20.4 15.4A9 9 0 0 1 8.6 3.6a9 9 0 1 0 11.8 11.8Z',
}

export const icon = name => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS[name]}"/></svg>`

/* Only constant markup from this file reaches innerHTML. Server values are set as text. */
const link = (href, key, image, page) => `<a href="${href}"${page === href ? ' aria-current="page"' : ''}>${icon(image)}<span data-i18n="${key}"></span></a>`
const tools = () => `
  <button type="button" class="lang-button" data-role="language" data-i18n-label="switch_language"></button>
  <button type="button" class="icon-button" data-role="theme"></button>`

export function mountShell(page) {
  document.querySelector('.auth-tools').innerHTML = tools()
  $('sidebar').innerHTML = `
    <div class="sidebar-brand">
      <img src="/logo.svg" alt="">
      <span><strong>PalaverBridge</strong><small data-i18n="tagline"></small></span>
      <button type="button" class="icon-button sidebar-close" id="menuClose" data-i18n-label="menu_close">${icon('close')}</button>
    </div>
    <div class="service-summary">
      <div><span data-i18n="services"></span><span id="sideTotal"></span></div>
      <progress class="meter" id="sideMeter" max="1" value="0" aria-hidden="true"></progress>
      <div><span class="text-success" id="sideActive"></span><span id="sideInactive"></span></div>
    </div>
    <nav data-i18n-aria="nav_main">
      <p data-i18n="nav_voice"></p>${link('/', 'nav_calls', 'phone', page)}
      <p data-i18n="nav_admin"></p>${link('/settings', 'nav_settings', 'gear', page)}
    </nav>
    <div class="sidebar-foot">
      <div>PalaverBridge <span id="version"></span></div>
      <a href="${REPOSITORY}" target="_blank" rel="noopener noreferrer">GitHub</a> /
      <a href="${REPOSITORY}/issues" target="_blank" rel="noopener noreferrer" data-i18n="report_bug"></a>
    </div>`
  $('topbar').innerHTML = `
    <button type="button" class="icon-button menu-button" id="menuOpen" aria-controls="sidebar" aria-expanded="false" data-i18n-label="menu_open">${icon('menu')}</button>
    <div class="topbar-status"><span class="mono text-success" id="topActive"></span><i>/</i><span class="mono" id="topTotal"></span><span data-i18n="services_active"></span></div>
    ${tools()}
    ${page === '/' ? `<button type="button" class="icon-button" id="refresh" data-i18n-label="refresh">${icon('refresh')}</button>` : ''}
    <button type="button" class="btn btn-ghost" id="logout" data-i18n-label="logout">${icon('logout')}<span data-i18n="logout"></span></button>`

  const menu = open => {
    $('app').classList.toggle('menu-open', open)
    $('menuOpen').setAttribute('aria-expanded', String(open))
  }
  $('menuOpen').onclick = () => { menu(true); $('menuClose').focus() }
  $('menuClose').onclick = () => { menu(false); $('menuOpen').focus() }
  $('backdrop').onclick = () => menu(false)
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && $('app').classList.contains('menu-open')) $('menuClose').click()
  })

  for (const button of document.querySelectorAll('[data-role=language]')) {
    button.onclick = () => { setLanguage(language() === 'de' ? 'en' : 'de'); drawTools() }
  }
  for (const button of document.querySelectorAll('[data-role=theme]')) {
    button.onclick = () => {
      const light = root.classList.toggle('light')
      try { localStorage.setItem('palaverbridge-theme', light ? 'light' : 'dark') } catch { /* optional */ }
      drawTools()
      document.dispatchEvent(new Event('themechange'))
    }
  }
  translatePage()
  drawTools()
}

function drawTools() {
  const light = root.classList.contains('light')
  for (const button of document.querySelectorAll('[data-role=language]')) button.textContent = language().toUpperCase()
  for (const button of document.querySelectorAll('[data-role=theme]')) {
    button.innerHTML = icon(light ? 'moon' : 'sun')
    label(button, light ? 'to_dark' : 'to_light')
  }
}

/* Show either the sign-in card or the application. */
export function showApp(visible) {
  $('app').hidden = !visible
  $('auth').hidden = visible
  $('app').classList.remove('menu-open')
  $('menuOpen').setAttribute('aria-expanded', 'false')
}

export function drawServices(active, total, version) {
  $('sideTotal').textContent = active + '/' + total
  $('sideMeter').max = total
  $('sideMeter').value = active
  $('sideActive').textContent = t('active_count', {n: active})
  $('sideInactive').textContent = t('inactive_count', {n: total - active})
  $('topActive').textContent = active
  $('topTotal').textContent = total
  $('version').textContent = version ? 'v' + version : ''
}
