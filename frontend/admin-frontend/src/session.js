import { reactive } from 'vue'

const STORAGE_KEY = 'audiobook_staff_session'

function loadStored() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null')
  } catch {
    return null
  }
}

const stored = loadStored()

export const session = reactive({
  token: stored?.token || '',
  user: stored?.user || null,
})

export function setSession(payload) {
  session.token = payload.access_token
  session.user = {
    user_id: payload.user_id,
    role: payload.role,
    nickname: payload.nickname,
  }
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ token: session.token, user: session.user }))
}

export function clearSession() {
  session.token = ''
  session.user = null
  localStorage.removeItem(STORAGE_KEY)
}
