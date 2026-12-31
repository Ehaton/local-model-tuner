/**
 * Local Model Tuner in Hermes: a sidebar button and a page.
 * The page is the app's own index.html in a sealed frame. It can't reach the network or Hermes:
 * it only sends messages here, and this file passes the allowed ones to dashboard/plugin_api.py.
 */
import { Button, PALETTE_AREA, ROUTES_AREA, SIDEBAR_NAV_AREA, host } from '@hermes/plugin-sdk'
import { useEffect, useRef, useState } from 'react'
import { jsx, jsxs } from 'react/jsx-runtime'

const ID = 'local-model-tuner'
const PATH = '/local-model-tuner'
const ACTIONS = ['apply', 'restore', 'power', 'test', 'preset', 'engine', 'lookup', 'download', 'transfer']
const COLORS = { card: '--ui-bg-card', bg: '--ui-bg-input', ink: '--ui-text-primary', soft: '--ui-text-secondary', line: '--ui-stroke-secondary', accent: '--ui-accent' }
let draft = {} // unsaved changes, so opening a chat and coming back doesn't lose them

/** Hermes' current colours as plain rgb on its real background, whatever form the theme writes them in. */
function readTheme(el) {
  const pen = document.createElement('canvas').getContext('2d', { willReadFrequently: true })
  const probe = document.createElement('i')
  el.append(probe)
  const flat = list => {
    pen.clearRect(0, 0, 1, 1)
    for (const c of list) { pen.fillStyle = c; pen.fillRect(0, 0, 1, 1) }
    const [r, g, b, a] = pen.getImageData(0, 0, 1, 1).data
    return a ? `rgb(${r} ${g} ${b})` : ''
  }
  const css = getComputedStyle(el)
  const value = name => {
    if (!css.getPropertyValue(name).trim()) return ''
    probe.style.color = `var(${name})`
    return getComputedStyle(probe).color
  }
  // See-through themes: judge colours on a plain dark or light base, picked from the text colour.
  const text = flat([value(COLORS.ink)]).match(/\d+/g)
  const dark = text ? text.reduce((sum, x) => sum + Number(x), 0) > 382 : matchMedia('(prefers-color-scheme: dark)').matches
  const layers = [dark ? 'rgb(32 32 34)' : 'rgb(255 255 255)']
  for (let n = el, under = []; n; n = n.parentElement) { under.unshift(getComputedStyle(n).backgroundColor); if (!n.parentElement) layers.push(...under) }
  const card = value(COLORS.card)
  const colors = {}
  for (const [k, name] of Object.entries(COLORS)) {
    const c = value(name)
    if (c) colors[k] = flat(k === 'card' ? [...layers, c] : [...layers, card || 'transparent', c])
  }
  probe.remove()
  return { scheme: dark ? 'dark' : 'light', colors }
}

function explain(error) {
  const text = String((error && error.message) || error)
  return /\b(403|404)\b/.test(text) ? 'This page works with Odin. Open an Odin chat, then try again.' : 'Couldn\'t reach Hermes\' own service. Try again in a moment.'
}

function Page({ ctx }) {
  const frame = useRef(null)
  const [html, setHtml] = useState('')
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let live = true
    ctx.rest('/page', { timeoutMs: 30000 }).then(
      r => { if (live) r.html ? (setError(''), setHtml(r.html)) : setError(r.lost || 'Something went wrong.') },
      e => { if (live) setError(explain(e)) }
    )
    return () => { live = false }
  }, [ctx, attempt])

  useEffect(() => {
    if (!html || !frame.current) return undefined
    const el = frame.current
    const onReload = () => { draft = {}; setHtml(''); setAttempt(n => n + 1) }
    const send = m => el.contentWindow && el.contentWindow.postMessage({ tuner: 1, ...m }, '*')
    const theme = () => {
      const t = readTheme(el.parentElement)
      el.style.colorScheme = t.scheme // a frame is see-through only when both sides agree on light or dark
      return t
    }
    const onMessage = async e => {
      const m = e.data
      if (e.source !== el.contentWindow || !m || m.tuner !== 1) return
      if (m.type === 'ready') send({ type: 'init', theme: theme(), keep: { speeds: ctx.storage.get('speeds') || [], draft } })
      if (m.type === 'keep' && m.keep) {
        draft = m.keep.draft || {}
        ctx.storage.set('speeds', (m.keep.speeds || []).slice(0, 6))
      }
      if (m.type === 'reload') return onReload() // the engine changed, and its page has other settings
      if (m.type === 'call') {
        if (m.path !== 'state' && !ACTIONS.includes(m.path)) return
        try {
          const r = m.path === 'state' ? await ctx.rest('/state', { timeoutMs: 30000 }) : await ctx.rest(`/action/${m.path}`, { method: 'POST', body: m.body || {}, timeoutMs: 35000 })
          send({ type: 'reply', id: m.id, ...r })
        } catch (err) {
          send({ type: 'reply', id: m.id, lost: explain(err) })
        }
      }
    }
    window.addEventListener('message', onMessage)
    let timer = 0
    const watch = new MutationObserver(() => {
      clearTimeout(timer)
      timer = setTimeout(() => send({ type: 'theme', theme: theme() }), 150)
    })
    watch.observe(document.documentElement, { attributes: true })
    el.srcdoc = html
    return () => {
      window.removeEventListener('message', onMessage)
      watch.disconnect()
      clearTimeout(timer)
    }
  }, [ctx, html])

  useEffect(() => { // clears by itself once the cause is gone
    if (!error) return undefined
    const again = setTimeout(() => setAttempt(n => n + 1), 15000)
    return () => clearTimeout(again)
  }, [error, attempt])

  if (error) {
    return jsxs('div', {
      role: 'alert',
      style: { height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 12, padding: 24, textAlign: 'center', color: 'var(--ui-text-secondary)' },
      children: [jsx('div', { children: error }), jsx(Button, { onClick: () => setAttempt(n => n + 1), children: 'Try again' })]
    })
  }
  return jsx('div', {
    style: { height: '100%', width: '100%', overflow: 'hidden' },
    children: html
      ? jsx('iframe', { ref: frame, title: 'Local Model Tuner', sandbox: 'allow-scripts allow-forms', referrerPolicy: 'no-referrer', style: { width: '100%', height: '100%', border: 0, display: 'block' } })
      : jsx('div', { style: { padding: 24, color: 'var(--ui-text-secondary)' }, children: 'Opening Local Model Tuner' })
  })
}

export default {
  id: ID,
  name: 'Local Model Tuner',
  register(ctx) {
    ctx.register({ id: 'page', area: ROUTES_AREA, data: { path: PATH }, render: () => jsx(Page, { ctx }) })
    ctx.register({ id: 'nav', area: SIDEBAR_NAV_AREA, order: 70, data: { path: PATH, label: 'Local Model Tuner', codicon: 'settings' } })
    ctx.register({
      id: 'open',
      area: PALETTE_AREA,
      data: { id: `${ID}.open`, label: 'Open Local Model Tuner', keywords: ['qwen', 'basalt', 'llama', 'model', 'download', 'hugging face', 'settings', 'context', 'temperature'], run: () => host.navigate(PATH) }
    })
  }
}
