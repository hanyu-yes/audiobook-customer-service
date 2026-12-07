<script setup>
import { reactive, ref } from 'vue'
import { demoLogin, passwordLogin, registerAccount } from '../api'
import { setSession } from '../session'
import { navigate } from '../router'

const accounts = [
  { username: 'user_001', name: '听友000002', desc: 'VIP 会员 · 有订单与退款记录', glyph: '满' },
  { username: 'user_002', name: '听友000016', desc: '普通用户 · 有退款申请记录', glyph: '书' },
  { username: 'user_003', name: '听友000003', desc: '普通用户 · 全新会话体验', glyph: '声' },
]

const mode = ref('login')
const loading = ref('')
const error = ref('')
const loginForm = reactive({ username: '', password: '' })
const registerForm = reactive({ username: '', nickname: '', password: '', confirm: '' })

function switchMode(next) {
  mode.value = next
  error.value = ''
}

async function submitLogin() {
  if (!loginForm.username.trim() || !loginForm.password) {
    error.value = '请输入用户名和密码'
    return
  }
  loading.value = 'form'
  error.value = ''
  try {
    const data = await passwordLogin({
      username: loginForm.username.trim(),
      password: loginForm.password,
    })
    setSession(data)
    navigate('/')
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = ''
  }
}

async function submitRegister() {
  const username = registerForm.username.trim()
  if (!username || !registerForm.password) {
    error.value = '请输入用户名和密码'
    return
  }
  if (registerForm.password !== registerForm.confirm) {
    error.value = '两次输入的密码不一致'
    return
  }
  loading.value = 'form'
  error.value = ''
  try {
    const data = await registerAccount({
      username,
      password: registerForm.password,
      nickname: registerForm.nickname.trim() || undefined,
    })
    setSession(data)
    navigate('/')
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = ''
  }
}

async function login(username) {
  loading.value = username
  error.value = ''
  try {
    const data = await demoLogin(username)
    setSession(data)
    navigate('/')
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = ''
  }
}
</script>

<template>
  <div class="login-page">
    <div class="login-card">
      <div class="login-branding">
        <div class="brand-seal">满</div>
        <div>
          <h1>听见文字<br />的温度</h1>
          <p>悬疑、人文、历史与故事<br />在声音里慢慢展开<br />小满听书，陪你静心聆听</p>
        </div>
        <div class="quote-line">MOMENT OF LISTENING · 小满听书</div>
      </div>
      <div class="login-panel">
        <div class="auth-tabs">
          <button
            class="auth-tab"
            :class="{ active: mode === 'login' }"
            @click="switchMode('login')"
          >
            登录
          </button>
          <button
            class="auth-tab"
            :class="{ active: mode === 'register' }"
            @click="switchMode('register')"
          >
            注册
          </button>
        </div>

        <form v-if="mode === 'login'" class="auth-form" @submit.prevent="submitLogin">
          <p class="hint">使用已注册的账号登录</p>
          <label class="auth-field">
            <span>用户名</span>
            <input
              v-model="loginForm.username"
              autocomplete="username"
              placeholder="请输入用户名"
            />
          </label>
          <label class="auth-field">
            <span>密码</span>
            <input
              v-model="loginForm.password"
              type="password"
              autocomplete="current-password"
              placeholder="请输入密码"
            />
          </label>
          <p v-if="error" class="notice error">{{ error }}</p>
          <button class="auth-submit" type="submit" :disabled="!!loading">
            {{ loading === 'form' ? '正在登录…' : '登 录' }}
          </button>
        </form>

        <form v-else class="auth-form" @submit.prevent="submitRegister">
          <p class="hint">注册后自动绑定一位听友档案，可查询其订单、会员等数据</p>
          <label class="auth-field">
            <span>用户名</span>
            <input
              v-model="registerForm.username"
              autocomplete="username"
              placeholder="3-32 位字母、数字或下划线"
            />
          </label>
          <label class="auth-field">
            <span>昵称（可选）</span>
            <input v-model="registerForm.nickname" placeholder="不填则使用用户名" />
          </label>
          <label class="auth-field">
            <span>密码</span>
            <input
              v-model="registerForm.password"
              type="password"
              autocomplete="new-password"
              placeholder="6-64 位字符"
            />
          </label>
          <label class="auth-field">
            <span>确认密码</span>
            <input
              v-model="registerForm.confirm"
              type="password"
              autocomplete="new-password"
              placeholder="请再次输入密码"
            />
          </label>
          <p v-if="error" class="notice error">{{ error }}</p>
          <button class="auth-submit" type="submit" :disabled="!!loading">
            {{ loading === 'form' ? '正在注册…' : '注 册' }}
          </button>
        </form>

        <div class="auth-divider"><span>或使用演示账号快速体验</span></div>
        <div class="account-list">
          <button
            v-for="account in accounts"
            :key="account.username"
            class="account-item compact"
            :disabled="!!loading"
            @click="login(account.username)"
          >
            <span class="account-avatar">{{ account.glyph }}</span>
            <span>
              <b>{{ account.name }}</b>
              <span>{{ loading === account.username ? '正在进入…' : account.desc }}</span>
            </span>
          </button>
        </div>
        <div class="login-foot">小满听书 · 智能客服演示 · AI 服务由听书平台提供</div>
      </div>
    </div>
  </div>
</template>
