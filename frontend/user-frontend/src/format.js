export function formatDate(value, withTime = false) {
  if (!value) return '—'
  const parsed = new Date(String(value).replace(' ', 'T'))
  if (Number.isNaN(parsed.getTime())) return String(value)
  const pad = (n) => String(n).padStart(2, '0')
  const date = `${parsed.getFullYear()}-${pad(parsed.getMonth() + 1)}-${pad(parsed.getDate())}`
  if (!withTime) return date
  return `${date} ${pad(parsed.getHours())}:${pad(parsed.getMinutes())}`
}

export function formatMoney(value) {
  const number = Number(value)
  if (Number.isNaN(number)) return '—'
  return number.toFixed(2)
}

export function formatCount(value) {
  const number = Number(value)
  if (Number.isNaN(number)) return '—'
  if (number >= 10000) return `${(number / 10000).toFixed(1)}万`
  return String(number)
}

export const ORDER_STATUS_LABELS = {
  created: '待支付',
  paying: '支付中',
  paid: '已支付',
  cancelled: '已取消',
  refunding: '退款中',
  refunded: '已退款',
  closed: '已关闭',
}

export const REFUND_STATUS_LABELS = {
  requested: '已申请',
  approved: '已通过',
  rejected: '已拒绝',
  success: '退款成功',
  failed: '退款失败',
}

export const PAYMENT_STATUS_LABELS = {
  created: '已创建',
  processing: '处理中',
  success: '支付成功',
  failed: '支付失败',
  closed: '已关闭',
}

export function orderStatusLabel(status) {
  return ORDER_STATUS_LABELS[status] || status || '—'
}

export function refundStatusLabel(status) {
  return REFUND_STATUS_LABELS[status] || status || '—'
}

export function paymentStatusLabel(status) {
  return PAYMENT_STATUS_LABELS[status] || status || '—'
}

export function priceLabel(album) {
  if (album.priceType === 'free') return '免费'
  if (album.priceType === 'vip_free') return 'VIP 免费'
  if (album.priceType === 'album_paid') {
    return album.albumPriceAmount != null ? `¥${formatMoney(album.albumPriceAmount)}` : '付费'
  }
  if (album.priceType === 'track_paid') return '单章付费'
  return '免费'
}
