<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { route, navigate, initRouter } from './router'
import { session, clearSession, refreshSession } from './session'
import LoginView from './views/LoginView.vue'
import HallView from './views/HallView.vue'
import OrdersView from './views/OrdersView.vue'
import OrderDetailView from './views/OrderDetailView.vue'
import RefundView from './views/RefundView.vue'
import CancelView from './views/CancelView.vue'
import ChatView from './views/ChatView.vue'

const viewMap = {
  login: LoginView,
  hall: HallView,
  orders: OrdersView,
  orderDetail: OrderDetailView,
  refund: RefundView,
  cancel: CancelView,
  chat: ChatView,
}

const currentView = computed(() => viewMap[route.name] || HallView)
const showShell = computed(() => route.name !== 'login' && !!session.token)
const ready = ref(false)

const navItems = [
  { name: 'hall', label: '书阁', path: '/' },
  { name: 'orders', label: '订单', path: '/orders' },
  { name: 'chat', label: '客服', path: '/chat' },
]

function isActive(item) {
  if (item.name === 'hall') return ['hall'].includes(route.name)
  if (item.name === 'orders') return ['orders', 'orderDetail', 'refund', 'cancel'].includes(route.name)
  return route.name === 'chat'
}

function logout() {
  clearSession()
  navigate('/login')
}

onMounted(async () => {
  initRouter()
  await refreshSession()
  ready.value = true
  if (!session.token) {
    navigate('/login', { replace: true })
  } else if (route.name === 'login') {
    navigate('/', { replace: true })
  }
})

watch(
  () => session.token,
  (token) => {
    if (!token && route.name !== 'login') navigate('/login', { replace: true })
  },
)

onBeforeUnmount(() => {})
</script>

<template>
  <div v-if="ready && showShell" class="app-shell">
    <header class="topbar">
      <div class="container topbar-inner">
        <div class="brand">
          <div class="brand-seal">满</div>
          <div class="brand-text">
            <b>小满听书</b>
            <span>MOMENT OF LISTENING</span>
          </div>
        </div>
        <nav class="nav">
          <button
            v-for="item in navItems"
            :key="item.name"
            class="nav-tab"
            :class="{ active: isActive(item) }"
            @click="navigate(item.path)"
          >
            {{ item.label }}
          </button>
        </nav>
        <div class="topbar-right">
          <div class="user-chip">
            <div class="user-avatar">{{ (session.user?.nickname || '听')[0] }}</div>
            <b>{{ session.user?.nickname || '听友' }}</b>
          </div>
          <button class="link-btn" @click="logout">退出</button>
        </div>
      </div>
    </header>

    <main class="page">
      <div class="container">
        <component :is="currentView" :key="route.fullPath" />
      </div>
    </main>

    <footer class="footer">小满听书 · 智能客服演示 · 清新淡雅</footer>
  </div>

  <component v-else-if="ready && route.name === 'login'" :is="currentView" />
</template>
