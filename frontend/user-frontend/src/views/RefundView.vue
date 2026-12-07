<script setup>
import { computed, onMounted, ref } from 'vue'
import { audioFetch, audioJsonFetch } from '../api'
import { session } from '../session'
import { route, navigate } from '../router'
import { formatMoney, orderStatusLabel, refundStatusLabel } from '../format'

const detail = ref(null)
const selections = ref([])
const reason = ref('')
const loading = ref(true)
const submitting = ref(false)
const error = ref('')
const result = ref(null)

const userId = computed(() => session.user?.audio_user_id)
const order = computed(() => detail.value?.order || null)
const refundablePayment = computed(
  () => detail.value?.payments?.find((payment) => payment.paymentStatus === 'success') || null,
)
const existingRefunds = computed(() =>
  (detail.value?.refunds || []).filter((refund) =>
    ['requested', 'approved', 'success'].includes(refund.refundStatus),
  ),
)
const refundedTotal = computed(() =>
  existingRefunds.value.reduce((sum, refund) => sum + Number(refund.refundAmount || 0), 0),
)
const remainingAmount = computed(() => {
  if (!refundablePayment.value) return 0
  return Math.max(0, Number(refundablePayment.value.paymentAmount || 0) - refundedTotal.value)
})

function totalRefund() {
  return selections.value
    .filter((selection) => selection.checked)
    .reduce((sum, selection) => sum + Number(selection.refundAmount || 0), 0)
}

async function load() {
  try {
    detail.value = await audioFetch(`/api/v1/orders/${route.params.id}`, userId.value)
    selections.value = (detail.value.items || []).map((item) => ({
      itemId: item.itemId,
      itemName: item.itemName,
      itemType: item.itemType,
      maxQuantity: item.quantity,
      checked: true,
      refundQuantity: item.quantity,
      refundAmount: item.payableAmount,
    }))
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function submit() {
  if (submitting.value) return
  if (!refundablePayment.value) {
    error.value = '该订单没有可退款的支付记录'
    return
  }
  const items = selections.value
    .filter((selection) => selection.checked)
    .map((selection) => ({
      orderItemId: selection.itemId,
      refundQuantity: Number(selection.refundQuantity),
      refundAmount: Number(selection.refundAmount),
    }))
  if (!items.length) {
    error.value = '请至少选择一项退款内容'
    return
  }
  if (totalRefund() > remainingAmount.value + 0.001) {
    error.value = `退款金额超出可退范围，剩余可退 ¥${formatMoney(remainingAmount.value)}`
    return
  }
  submitting.value = true
  error.value = ''
  try {
    result.value = await audioJsonFetch('/api/v1/refunds', userId.value, {
      paymentId: refundablePayment.value.paymentId,
      refundReason: reason.value || null,
      items,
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
        <div class="seal">退</div>
        <h1>退款申请已提交</h1>
        <p>退款单号：{{ result.refund?.refundNo }}</p>
        <p class="meta">
          退款金额 ¥{{ formatMoney(result.refund?.refundAmount) }} ·
          状态 {{ refundStatusLabel(result.refund?.refundStatus) }}
        </p>
        <p class="meta">客服会根据平台规则尽快审核，请留意退款进度</p>
        <button class="btn btn-primary" @click="navigate(`/me/orders/${route.params.id}`)">回到订单</button>
      </div>
    </template>

    <template v-else-if="order">
      <div class="card form-card">
        <h1>申请退款</h1>
        <p class="lead">
          订单 {{ order.orderNo }} · 当前状态 {{ orderStatusLabel(order.orderStatus) }} ·
          可退支付记录 {{ refundablePayment?.paymentNo || '无' }}
        </p>

        <p v-if="error" class="notice error">{{ error }}</p>
        <p v-if="!refundablePayment" class="notice warn">该订单暂无可退款的支付记录，无法提交退款申请。</p>
        <p v-else-if="existingRefunds.length" class="notice warn">
          该订单已有退款记录，累计 ¥{{ formatMoney(refundedTotal) }}（{{ refundStatusLabel(existingRefunds[0].refundStatus) }}），
          当前剩余可退 ¥{{ formatMoney(remainingAmount) }}
        </p>
        <p v-if="refundablePayment && remainingAmount <= 0" class="notice warn">
          该订单累计退款已达支付金额上限，暂无可退内容。
        </p>

        <div v-if="refundablePayment && remainingAmount > 0">
          <div class="field">
            <label>选择退款内容</label>
            <div class="refund-items">
              <div
                v-for="selection in selections"
                :key="selection.itemId"
                class="refund-item"
                :class="{ checked: selection.checked }"
              >
                <input v-model="selection.checked" class="checkbox" type="checkbox" />
                <span class="name">{{ selection.itemName }}</span>
                <span class="minis">
                  数量
                  <input v-model.number="selection.refundQuantity" type="number" min="1" :max="selection.maxQuantity" />
                </span>
                <span class="minis">
                  金额 ¥
                  <input v-model.number="selection.refundAmount" type="number" min="0.01" step="0.01" />
                </span>
              </div>
            </div>
          </div>

          <div class="field">
            <label>退款原因（选填）</label>
            <textarea v-model="reason" placeholder="说说退款的原因，方便客服更快为您处理"></textarea>
          </div>

          <div class="form-foot">
            <button class="btn btn-primary" :disabled="submitting" @click="submit">
              {{ submitting ? '提交中…' : `提交退款申请 · ¥${formatMoney(totalRefund())}` }}
            </button>
            <span class="meta" style="color: var(--muted); font-size: 12px">提交后可在订单详情查看退款进度</span>
          </div>
        </div>
      </div>
    </template>

    <p v-else-if="error" class="notice error">{{ error }}</p>
  </div>
</template>
