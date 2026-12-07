<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import ChatMessage from '../components/ChatMessage.vue'
import { chatHistory, createRealtimeConnection, newId, sendChatMessage } from '../api'
import { session } from '../session'
import { navigate } from '../router'

const SUGGESTIONS = ['推荐几本悬疑有声书', '查一下我的订单', '我的会员权益有哪些', '退款规则是什么']

const messages = ref([])
const mode = ref('AI')
const pending = ref(false)
const draft = ref('')
const error = ref('')
const connected = ref(false)
const scrollEl = ref(null)
const streamingText = ref('')
const streamingId = ref('')
const streamingMessage = computed(() => ({ role: 'ai', content: { text: streamingText.value } }))
let connection = null

const modeText = { AI: 'AI 顾问在线', QUEUED: '排队等待人工', HUMAN: '人工客服服务中' }

async function scrollToBottom() {
  await nextTick()
  if (scrollEl.value) scrollEl.value.scrollTop = scrollEl.value.scrollHeight
}

async function loadHistory() {
  try {
    const data = await chatHistory(session.token)
    mode.value = data.conversation_mode || 'AI'
    messages.value = (data.messages || [])
      .filter((message) => message.conversation_id === data.conversation_id)
      .map((message) => ({ role: String(message.role || '').toLowerCase(), content: message.content }))
    streamingText.value = ''
    streamingId.value = ''
    await scrollToBottom()
  } catch (e) {
    error.value = e.message
  }
}

async function send(text) {
  const value = String(text ?? draft.value).trim()
  if (!value) return
  draft.value = ''
  error.value = ''
  streamingText.value = ''
  streamingId.value = ''
  messages.value.push({ role: 'user', content: { text: value } })
  pending.value = true
  await scrollToBottom()
  try {
    await sendChatMessage(session.token, {
      message_id: newId('msg'),
      type: 'text',
      content: { text: value },
    })
  } catch (e) {
    pending.value = false
    error.value = e.message
  }
}

function onKeydown(event) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    send()
  }
}

function handleChoice(choice) {
  const label = choice?.label || ''
  const id = choice?.object_id
  send(`我选择订单 ${label}${id != null ? `（订单ID ${id}）` : ''}`)
}

function handleAction(action) {
  if (!action?.href) return
  if (action.href.startsWith('/')) navigate(action.href)
  else window.open(action.href, '_blank')
}

onMounted(async () => {
  await loadHistory()
  connection = createRealtimeConnection(session.token, {
    onState: (state) => {
      connected.value = state === 'connected'
    },
    onConnected: async ({ reconnected }) => {
      if (reconnected) await loadHistory()
    },
    onEvent: async (event) => {
      if (!event) return
      if (event.event_type === 'message.stream.cancel') {
        if (!event.stream_id || event.stream_id === streamingId.value) {
          streamingText.value = ''
          streamingId.value = ''
        }
        return
      }
      if (event.event_type === 'message.stream') {
        if (streamingId.value && event.stream_id && event.stream_id !== streamingId.value) return
        streamingId.value = event.stream_id || streamingId.value
        streamingText.value += event.content?.text || ''
        pending.value = false
        await scrollToBottom()
        return
      }
      const role = String(event.role || '').toLowerCase()
      if (role === 'user') return
      streamingText.value = ''
      streamingId.value = ''
      messages.value.push({ role, content: event.content })
      if (event.conversation_mode) mode.value = event.conversation_mode
      pending.value = false
      await scrollToBottom()
    },
  })
})

onBeforeUnmount(() => connection?.close())
</script>

<template>
  <div class="chat-page">
    <div class="chat-card">
      <div class="chat-head">
        <div class="agent-avatar">满</div>
        <div class="who">
          <b>小满 · 智能顾问</b>
          <span>专辑 · 订单 · 退款 · 会员 · 收听</span>
        </div>
        <span class="mode-pill" :class="mode.toLowerCase()">{{ modeText[mode] || mode }}</span>
        <span class="conn-dot" :class="{ on: connected }" :title="connected ? '实时连接正常' : '连接中'"></span>
      </div>

      <div ref="scrollEl" class="messages">
        <div v-if="!messages.length" class="empty-state">
          <div class="glyph">声</div>
          <p>您好，我是小满听书的智能顾问<br />专辑、订单、退款、会员权益，都可以问我</p>
          <div class="chip-row" style="justify-content: center; margin-top: 22px">
            <button v-for="suggestion in SUGGESTIONS" :key="suggestion" class="chip" @click="send(suggestion)">
              {{ suggestion }}
            </button>
          </div>
        </div>

        <ChatMessage
          v-for="(message, index) in messages"
          :key="index"
          :message="message"
          @choice="handleChoice"
          @action="handleAction"
        />

        <ChatMessage v-if="streamingText" :message="streamingMessage" streaming />

        <div v-else-if="pending" class="msg ai">
          <div class="avatar">满</div>
          <div class="bubble-wrap">
            <div class="role-tag">AI 顾问</div>
            <div class="bubble typing"><i></i><i></i><i></i></div>
          </div>
        </div>
      </div>

      <div v-if="mode === 'QUEUED'" class="chat-banner">正在为您转接人工客服，请稍候…</div>
      <div v-else-if="mode === 'HUMAN'" class="chat-banner human">人工客服已接入，将为您继续服务</div>
      <div v-if="error" class="chat-banner human">{{ error }}</div>

      <div class="chat-input">
        <textarea
          v-model="draft"
          rows="1"
          placeholder="输入您的问题，Enter 发送，Shift+Enter 换行"
          @keydown="onKeydown"
        ></textarea>
        <button class="send-btn" :disabled="!draft.trim()" @click="send()">发送</button>
      </div>
    </div>
  </div>
</template>
