const API_BASE = '/cs-api'

async function parseResponse(response) {
  if (response.status === 204) return null
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = body?.detail
    const message =
      (typeof detail === 'string' ? detail : detail?.message) ||
      body?.message ||
      response.statusText ||
      '请求失败'
    const error = new Error(message)
    error.status = response.status
    throw error
  }
  return body
}

export async function demoLogin(username) {
  return parseResponse(
    await fetch(`${API_BASE}/api/v1/auth/demo-token`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username }),
    }),
  )
}

export async function registerAccount(payload) {
  return parseResponse(
    await fetch(`${API_BASE}/api/v1/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  )
}

export async function passwordLogin(payload) {
  return parseResponse(
    await fetch(`${API_BASE}/api/v1/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  )
}

export async function accountProfile(token) {
  return parseResponse(
    await fetch(`${API_BASE}/api/v1/auth/me`, {
      headers: { Authorization: `Bearer ${token}` },
    }),
  )
}

export async function chatHistory(token) {
  return parseResponse(
    await fetch(`${API_BASE}/api/v1/chat/history`, {
      headers: { Authorization: `Bearer ${token}` },
    }),
  )
}

export async function sendChatMessage(token, payload) {
  return parseResponse(
    await fetch(`${API_BASE}/api/v1/chat/messages`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  )
}

export async function audioFetch(path, userId, options = {}) {
  if (!/^\d+$/.test(String(userId ?? ''))) {
    throw new Error('登录状态已失效，请退出后重新登录')
  }
  const response = await fetch(`/audio-api${path}`, {
    ...options,
    headers: { 'X-User-Id': String(userId), ...(options.headers || {}) },
  })
  const body = await parseResponse(response)
  if (body && body.code !== 0) {
    throw new Error(body.message || '业务服务返回异常')
  }
  return body?.data
}

export function audioJsonFetch(path, userId, payload) {
  return audioFetch(path, userId, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export function createRealtimeConnection(token, callbacks = {}) {
  let socket
  let stopped = false
  let retryTimer
  let attempts = 0
  let hasConnected = false
  const websocketProtocol = location.protocol === 'https:' ? 'wss' : 'ws'
  const websocketUrl = `${websocketProtocol}://${location.host}/cs-api/api/v1/realtime`

  const clearTimer = () => window.clearTimeout(retryTimer)

  const connect = () => {
    if (stopped) return
    callbacks.onState?.(attempts ? 'reconnecting' : 'connecting')
    socket = new WebSocket(websocketUrl)
    socket.addEventListener('open', () => socket.send(JSON.stringify({ token })))
    socket.addEventListener('message', (browserEvent) => {
      const event = JSON.parse(browserEvent.data)
      if (event.event_type === 'connected') {
        const reconnected = hasConnected
        hasConnected = true
        attempts = 0
        callbacks.onState?.('connected')
        callbacks.onConnected?.({ reconnected })
      } else {
        callbacks.onEvent?.(event)
      }
    })
    socket.addEventListener('close', () => {
      clearTimer()
      if (stopped) {
        callbacks.onState?.('closed')
        return
      }
      callbacks.onState?.('reconnecting')
      retryTimer = window.setTimeout(connect, Math.min(1000 * 2 ** attempts++, 10000))
    })
    socket.addEventListener('error', () => socket?.close())
  }

  connect()

  return {
    close() {
      stopped = true
      clearTimer()
      socket?.close(1000, 'client closed')
    },
  }
}

export function newId(prefix) {
  return `${prefix}_${Date.now()}_${Math.random().toString(16).slice(2)}`
}
