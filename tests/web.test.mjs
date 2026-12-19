// Static checks of the web console. Run with: node --test tests/web.test.mjs
import assert from 'node:assert/strict'
import {readFileSync, readdirSync} from 'node:fs'
import {test} from 'node:test'
import {MESSAGES, t} from '../web/i18n.js'

const web = new URL('../web/', import.meta.url)
const read = name => readFileSync(new URL(name, web), 'utf8')
const pages = ['index.html', 'settings.html']
const scripts = readdirSync(web).filter(name => name.endsWith('.js') && name !== 'i18n.js')
const placeholders = text => (text.match(/\{\w+\}/g) || []).sort().join()

test('both languages define the same texts', () => {
  assert.deepEqual(Object.keys(MESSAGES.en).sort(), Object.keys(MESSAGES.de).sort())
  for (const [key, text] of Object.entries(MESSAGES.de)) {
    assert.ok(text && MESSAGES.en[key], key)
    assert.equal(placeholders(MESSAGES.en[key]), placeholders(text), key)
  }
})

test('every key in the markup exists', () => {
  for (const page of [...pages, 'shell.js']) {
    for (const [, key] of read(page).matchAll(/data-i18n(?:-label|-aria)?="([^"$]+)"/g)) {
      assert.ok(MESSAGES.de[key], `${page}: ${key}`)
    }
  }
})

test('every literal key in a script exists and no text is unused', () => {
  const source = [...scripts, ...pages].map(read).join('\n')
  for (const [, key] of source.matchAll(/\b(?:t|fail)\('(\w+)'/g)) {
    if (!key.endsWith('_')) assert.ok(MESSAGES.de[key], key)
  }
  for (const key of Object.keys(MESSAGES.de)) {
    const base = key.replace(/_tip$/, '').replace(/^[gi]_/, '')
    assert.ok(new RegExp(`['"]${base}['"]`).test(source), 'Unused: ' + key)
  }
})

test('values are inserted and unknown keys fail', () => {
  assert.equal(t('n_changes', {n: 3}), '3 Änderungen')
  assert.throws(() => t('does_not_exist'))
})

test('pages contain no inline script or style, so the strict CSP holds', () => {
  for (const page of pages) {
    const html = read(page)
    assert.doesNotMatch(html, /<style|\sstyle=|\son\w+=/i, page)
    assert.doesNotMatch(html, /<script(?![^>]*\ssrc=)/i, page)
  }
})
