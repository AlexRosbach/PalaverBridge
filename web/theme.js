'use strict'
// Loaded in <head> before the first paint, so the saved theme and language never flash.
{
  let theme, lang
  try {
    theme = localStorage.getItem('voxbridge-theme')
    lang = localStorage.getItem('voxbridge-lang')
  } catch { /* Storage can be blocked. The defaults still work. */ }
  document.documentElement.classList.toggle('light', theme === 'light')
  if (lang === 'en') document.documentElement.lang = 'en'
}
