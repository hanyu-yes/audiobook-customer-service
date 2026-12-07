import { reactive } from 'vue'

export const route = reactive({ name: 'hall', params: {}, fullPath: '/' })

export function parsePath(pathname) {
  const parts = pathname.split('/').filter(Boolean)
  if (pathname === '/' || parts[0] === 'hall') {
    return { name: 'hall', params: {}, fullPath: '/' }
  }
  if (parts[0] === 'login') {
    return { name: 'login', params: {}, fullPath: '/login' }
  }
  if (parts[0] === 'orders' && parts.length === 1) {
    return { name: 'orders', params: {}, fullPath: '/orders' }
  }
  if (parts[0] === 'chat') {
    return { name: 'chat', params: {}, fullPath: '/chat' }
  }
  if (parts[0] === 'me' && parts[1] === 'orders' && parts[2]) {
    const id = parts[2]
    if (parts[3] === 'refund') {
      return { name: 'refund', params: { id }, fullPath: pathname }
    }
    if (parts[3] === 'cancel') {
      return { name: 'cancel', params: { id }, fullPath: pathname }
    }
    return { name: 'orderDetail', params: { id }, fullPath: pathname }
  }
  return { name: 'hall', params: {}, fullPath: '/' }
}

export function navigate(path, { replace = false } = {}) {
  if (replace) {
    history.replaceState({}, '', path)
  } else {
    history.pushState({}, '', path)
  }
  Object.assign(route, parsePath(path))
}

let initialized = false

export function initRouter() {
  if (initialized) return
  initialized = true
  Object.assign(route, parsePath(location.pathname))
  window.addEventListener('popstate', () => {
    Object.assign(route, parsePath(location.pathname))
  })
}
