<script setup>
import { computed, onMounted, ref } from 'vue'
import { audioFetch, audioJsonFetch } from '../api'
import { session } from '../session'
import { route, navigate } from '../router'
import { formatMoney, orderStatusLabel } from '../format'

const detail = ref(null)
const reason = ref('')
const loading = ref(true)
const submitting = ref(false)
const error = ref('')
const result = ref(null)

const userId = computed(() => session.user?.audio_user_id)
const order = computed(() => detail.value?.order || null)
const canCancel = computed(() => order.value && ['created', 'paying'].includes(order.value.orderStatus))

async function load() {
  try {
    detail.value = await audioFetch(`/api/v1/orders/${route.params.id}`, userId.value)
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function submit() {
  if (submitting.value) return
  submitting.value = true
  error.value = ''
  try {
    result.value = await audioJsonFetch('/api/v1/support-tickets', userId.value, {
      ticketType: 'other',
      relatedType: 'content_order',
      relatedId: Number(route.params.id),
      ticketTitle: `申请取消订单 ${order.value.orderNo}`,
      ticketContent: reason.value || '用户申请取消订单',
    })
  } catch (e) {
    error.value = e.message
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <button class="back-link" @click="navigate(`/me/orders/${route.params.id}`)">← 返回订单详情</button>

    <div v-if="loading" class="spinner"></div>

    <template v-else-if="result">
      <div class="card success-card">
        <div class="seal">笺</div>
        <h1>取消申请已提交</h1>
        <p>工单号：{{ result.ticketNo }}</p>
        <p class="meta">客服会核对订单状态后为您处理，请留意站内消息</p>
        <button class="btn btn-primary" @click="navigate(`/me/orders/${route.params.id}`)">回到订单</button>
      </div>
    </template>

    <template v-else-if="order">
      <div class="card form-card">
        <h1>取消订单</h1>
        <p class="lead">
          订单 {{ order.orderNo }} · {{ order.firstItemName || '听书订单' }} ·
          应付 ¥{{ formatMoney(order.payableAmount) }}
        </p>

        <p v-if="error" class="notice error">{{ error }}</p>
        <p v-if="!canCancel" class="notice warn">
          该订单当前状态为「{{ orderStatusLabel(order.orderStatus) }}」，无法取消。
        </p>

        <div v-else>
          <p class="notice">提交取消申请后，客服会核对订单与支付情况，并在站内消息中回复处理结果。</p>
          <div class="field">
            <label>取消原因（选填）</label>
            <textarea v-model="reason" placeholder="例如：下单重复、暂时不需要了……"></textarea>
          </div>
          <div class="form-foot">
            <button class="btn btn-primary" :disabled="submitting" @click="submit">
              {{ submitting ? '提交中…' : '提交取消申请' }}
            </button>
            <button class="btn btn-ghost" @click="navigate('/chat')">先问问小满</button>
          </div>
        </div>
      </div>
    </template>

    <p v-else-if="error" class="notice error">{{ error }}</p>
  </div>
</template>
