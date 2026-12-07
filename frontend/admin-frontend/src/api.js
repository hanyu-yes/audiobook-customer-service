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
    throw new Error(message)
  }
  return body
}

function authHeaders(token, extra = {}) {
  return { Authorization: `Bearer ${token}`, ...extra }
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

export async function listHandoffs(token) {
  return parseResponse(
    await fetch(`${API_BASE}/api/v1/handoffs`, { headers: authHeaders(token) }),
  )
}

export async function getHandoffMessages(token, handoffId) {
  return parseResponse(
    await fetch(`${API_BASE}/api/v1/handoffs/${handoffId}/messages`, {
      headers: authHeaders(token),
    }),
  )
}

export async function acceptHandoff(token, handoffId) {
  return parseResponse(
    await fetch(`${API_BASE}/api/v1/handoffs/${handoffId}/accept`, {
      method: 'POST',
      headers: authHeaders(token),
    }),
  )
}

export async function replyHandoff(token, handoffId, text) {
  return parseResponse(
    await fetch(`${API_BASE}/api/v1/handoffs/${handoffId}/messages`, {
      method: 'POST',
      headers: authHeaders(token, { 'Content-Type': 'application/json' }),
      body: JSON.stringify({ text }),
    }),
  )
}

export async function resolveHandoff(token, handoffId) {
  return parseResponse(
    await fetch(`${API_BASE}/api/v1/handoffs/${handoffId}/resolve`, {
      method: 'POST',
      headers: authHeaders(token),
    }),
  )
}

const AI_BASE = '/ai-api'

export async function adminMetrics(token) {
  return parseResponse(
    await fetch(`${API_BASE}/api/v1/admin/metrics`, { headers: authHeaders(token) }),
  )
}

export async function aiMetrics(token) {
  return parseResponse(
    await fetch(`${AI_BASE}/api/v1/admin/metrics`, { headers: authHeaders(token) }),
  )
}

export async function listRuns(token) {
  return parseResponse(
    await fetch(`${AI_BASE}/api/v1/runs`, { headers: authHeaders(token) }),
  )
}

export async function getTraceDetail(token, traceId) {
  return parseResponse(
    await fetch(`${AI_BASE}/api/v1/runs/${traceId}`, { headers: authHeaders(token) }),
  )
}

export async function listKnowledge(token) {
  return parseResponse(
    await fetch(`${AI_BASE}/api/v1/knowledge`, { headers: authHeaders(token) }),
  )
}

export async function uploadKnowledge(token, file) {
  const form = new FormData()
  form.append('file', file)
  return parseResponse(
    await fetch(`${AI_BASE}/api/v1/knowledge/upload`, {
      method: 'POST',
      headers: authHeaders(token),
      body: form,
    }),
  )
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
