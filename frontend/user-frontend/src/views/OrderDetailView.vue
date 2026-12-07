<script setup>
import { computed, onMounted, ref } from 'vue'
import { audioFetch } from '../api'
import { session } from '../session'
import { route, navigate } from '../router'
import {
  formatDate,
  formatMoney,
  orderStatusLabel,
  paymentStatusLabel,
  refundStatusLabel,
} from '../format'

const detail = ref(null)
const loading = ref(true)
const error = ref('')

const userId = computed(() => session.user?.audio_user_id)
const order = computed(() => detail.value?.order || null)
const canCancel = computed(() => order.value && ['created', 'paying'].includes(order.value.orderStatus))
const refundablePayment = computed(
  () => detail.value?.payments?.find((payment) => payment.paymentStatus === 'success') || null,
)
const canRefund = computed(() => order.value?.orderStatus === 'paid' && !!refundablePayment.value)

function statusClass(status) {
  if (['created', 'paying'].includes(status)) return 'pill-amber'
  if (status === 'paid') return 'pill-green'
  if (status === 'refunding') return 'pill-amber'
  return 'pill-gray'
}

function go(path) {
  navigate(path)
}

onMounted(async () => {
  try {
    detail.value = await audioFetch(`/api/v1/orders/${route.params.id}`, userId.value)
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div>
    <button class="back-link" @click="go('/orders')">← 返回订单列表</button>

    <p v-if="error" class="notice error">{{ error }}</p>
    <div v-if="loading" class="spinner"></div>

    <template v-else-if="order">
      <div class="card detail-grid">
        <div class="detail-head">
          <div>
            <h1>订单详情</h1>
            <div class="no">{{ order.orderNo }}</div>
          </div>
          <div class="detail-actions">
            <span class="pill" :class="statusClass(order.orderStatus)">{{ orderStatusLabel(order.orderStatus) }}</span>
            <button v-if="canCancel" class="btn btn-ghost" @click="go(`/me/orders/${order.orderId}/cancel`)">取消订单</button>
            <button v-if="canRefund" class="btn btn-primary" @click="go(`/me/orders/${order.orderId}/refund`)">申请退款</button>
          </div>
        </div>

        <div class="section">
          <h2>订单信息</h2>
          <div class="kv-grid">
            <div class="kv"><span>订单状态</span><b>{{ orderStatusLabel(order.orderStatus) }}</b></div>
            <div class="kv"><span>应付金额</span><b>¥{{ formatMoney(order.payableAmount) }}</b></div>
            <div class="kv"><span>优惠金额</span><b>¥{{ formatMoney(order.discountAmount) }}</b></div>
            <div class="kv"><span>下单时间</span><b>{{ formatDate(order.createdAt, true) }}</b></div>
            <div class="kv"><span>支付时间</span><b>{{ formatDate(order.paidAt, true) }}</b></div>
          </div>
        </div>

        <div class="section">
          <h2>购买内容</h2>
          <div v-for="item in detail.items" :key="item.itemId" class="item-line">
            <div>
              <div class="name">{{ item.itemName }}</div>
              <div class="sub">{{ item.itemType === 'vip_plan' ? '会员套餐' : item.itemType === 'album' ? '专辑' : '章节' }} · 数量 ×{{ item.quantity }}</div>
            </div>
            <div class="amount">¥{{ formatMoney(item.payableAmount) }}</div>
          </div>
        </div>

        <div v-if="detail.payments?.length" class="section">
          <h2>支付记录</h2>
          <div v-for="payment in detail.payments" :key="payment.paymentId" class="item-line">
            <div>
              <div class="name">{{ payment.paymentChannel }} · {{ payment.paymentNo }}</div>
              <div class="sub">{{ formatDate(payment.paidAt || payment.createdAt, true) }}</div>
            </div>
            <div class="amount">¥{{ formatMoney(payment.paymentAmount) }} · {{ paymentStatusLabel(payment.paymentStatus) }}</div>
          </div>
        </div>

        <div v-if="detail.refunds?.length" class="section">
          <h2>退款记录</h2>
          <div v-for="refund in detail.refunds" :key="refund.refundId" class="item-line">
            <div>
              <div class="name">{{ refund.refundNo }}</div>
              <div class="sub">申请于 {{ formatDate(refund.requestedAt, true) }}</div>
            </div>
            <div class="amount">¥{{ formatMoney(refund.refundAmount) }} · {{ refundStatusLabel(refund.refundStatus) }}</div>
          </div>
        </div>

        <div v-if="detail.entitlements?.length" class="section">
          <h2>已开通权益</h2>
          <div v-for="item in detail.entitlements" :key="item.entitlementId" class="item-line">
            <div>
              <div class="name">{{ item.targetName }}</div>
              <div class="sub">{{ item.targetType === 'vip' ? '会员权益' : item.targetType === 'album' ? '专辑收听权益' : '章节权益' }}</div>
            </div>
            <span class="pill pill-green">{{ item.entitlementStatus }}</span>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>
