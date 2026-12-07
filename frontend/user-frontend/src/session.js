import { reactive } from 'vue'
import { accountProfile } from './api'

const STORAGE_KEY = 'audiobook_user_session'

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
    audio_user_id: payload.audio_user_id || null,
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

export function hasAudioId(user = session.user) {
  return /^\d+$/.test(String(user?.audio_user_id ?? ''))
}

// 旧版本会话没有 audio_user_id（或误存成 member_x），启动时向服务端补全
export async function refreshSession() {
  if (!session.token) return
  if (session.user && hasAudioId()) return
  try {
    const profile = await accountProfile(session.token)
    setSession({ access_token: session.token, ...profile })
  } catch (error) {
    if (error.status === 401) clearSession()
  }
}
