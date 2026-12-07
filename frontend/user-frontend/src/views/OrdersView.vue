<script setup>
import { computed, onMounted, ref } from 'vue'
import { audioFetch } from '../api'
import { session } from '../session'
import { navigate } from '../router'
import { formatDate, formatMoney, orderStatusLabel } from '../format'

const orders = ref([])
const loading = ref(true)
const error = ref('')

const userId = computed(() => session.user?.audio_user_id)

function statusClass(status) {
  if (['created', 'paying'].includes(status)) return 'pill-amber'
  if (status === 'paid') return 'pill-green'
  if (status === 'refunding') return 'pill-amber'
  return 'pill-gray'
}

function openOrder(order) {
  navigate(`/me/orders/${order.orderId}`)
}

onMounted(async () => {
  try {
    const data = await audioFetch('/api/v1/orders?pageSize=50', userId.value)
    orders.value = data.list || []
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>我的订单</h1>
        <p class="sub">会员、专辑与章节购买记录都在这里</p>
      </div>
    </div>

    <p v-if="error" class="notice error">{{ error }}</p>
    <div v-if="loading" class="spinner"></div>

    <div v-else-if="orders.length" class="order-list">
      <article v-for="order in orders" :key="order.orderId" class="order-row" @click="openOrder(order)">
        <div class="order-main">
          <div class="no">{{ order.orderNo }}</div>
          <h3>{{ order.firstItemName || '听书订单' }}{{ order.itemCount > 1 ? ` 等 ${order.itemCount} 件` : '' }}</h3>
          <div class="date">下单于 {{ formatDate(order.createdAt) }}</div>
        </div>
        <div class="order-amount">
          <b>¥{{ formatMoney(order.payableAmount) }}</b>
          <span>{{ order.currencyCode || 'CNY' }}</span>
        </div>
        <div class="order-side">
          <span class="pill" :class="statusClass(order.orderStatus)">{{ orderStatusLabel(order.orderStatus) }}</span>
          <span class="link-btn">查看详情 →</span>
        </div>
      </article>
    </div>

    <div v-else class="empty-state card">
      <div class="glyph">笺</div>
      <p>还没有订单，去书阁挑一本喜欢的专辑吧</p>
    </div>
  </div>
</template>
