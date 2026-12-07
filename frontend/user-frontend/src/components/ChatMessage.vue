<script setup>
import { computed } from 'vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify'

const props = defineProps({
  message: { type: Object, required: true },
  streaming: { type: Boolean, default: false },
})

defineEmits(['choice', 'action'])

const role = computed(() => String(props.message.role || '').toLowerCase())
const content = computed(() => {
  const raw = props.message.content
  if (typeof raw === 'string') return { text: raw }
  return raw || {}
})

const roleTag = computed(() => ({ ai: 'AI 顾问', human: '人工客服', user: '我' })[role.value] || role.value)
const avatarGlyph = computed(() => ({ ai: '满', human: '客', user: '我' })[role.value] || '·')

const plainText = computed(() => content.value?.text || '')

const htmlText = computed(() => {
  if (role.value !== 'ai') return ''
  return DOMPurify.sanitize(marked.parse(plainText.value || ''))
})

const choices = computed(() => (role.value === 'ai' ? content.value?.choices || [] : []))
const pageAction = computed(() => (role.value === 'ai' ? content.value?.page_action || null : null))
const handoffNotice = computed(() => (role.value === 'ai' && content.value?.reply_type === 'REQUEST_HANDOFF' ? '转人工申请已登记，请稍候' : ''))
</script>

<template>
  <div class="msg" :class="role">
    <div class="avatar">{{ avatarGlyph }}</div>
    <div class="bubble-wrap">
      <div class="role-tag">{{ roleTag }}</div>

      <div v-if="role === 'ai'" class="bubble" :class="{ 'bubble-streaming': streaming }" v-html="htmlText"></div>
      <div v-else class="bubble">{{ plainText }}</div>

      <div v-if="choices.length" class="choice-list">
        <button
          v-for="(choice, index) in choices"
          :key="index"
          class="choice-item"
          @click="$emit('choice', choice)"
        >
          <span class="label">{{ choice.label }}</span>
          <span v-if="choice.description" class="desc">{{ choice.description }}</span>
        </button>
      </div>

      <button v-if="pageAction" class="page-action" @click="$emit('action', pageAction)">
        {{ pageAction.label }}<span>→</span>
      </button>

      <p v-if="handoffNotice" class="handoff-note">{{ handoffNotice }}</p>
    </div>
  </div>
</template>

<style scoped>
.bubble-streaming::after {
  content: '▍';
  display: inline-block;
  margin-left: 2px;
  color: #4f7d6d;
  animation: stream-blink 1s steps(1) infinite;
}

@keyframes stream-blink {
  50% {
    opacity: 0;
  }
}

.handoff-note {
  margin: 10px 2px 0;
  font-size: 12px;
  color: #8a6a2f;
  letter-spacing: 0.04em;
}
</style>
