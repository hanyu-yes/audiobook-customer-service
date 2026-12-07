<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { audioFetch } from '../api'
import { session } from '../session'
import { formatCount, priceLabel } from '../format'

const COVER_PALETTES = [
  ['#dfe9e2', '#a9c2b2'],
  ['#f3ead9', '#d8bd93'],
  ['#e6eaf2', '#aebbd2'],
  ['#f2e6e2', '#d3aa9f'],
  ['#eaeedd', '#b9c9a6'],
  ['#f4f0e2', '#d8cba2'],
  ['#e6ecec', '#adc3c1'],
  ['#ece7f1', '#bfaecb'],
]

const SORT_OPTIONS = [
  { key: 'popular', label: '热门' },
  { key: 'newest', label: '上新' },
  { key: 'rating', label: '高分' },
]

const categories = ref([])
const albums = ref([])
const activeCategory = ref(null)
const sortBy = ref('popular')
const page = ref(1)
const total = ref(0)
const loading = ref(false)
const error = ref('')

const userId = computed(() => session.user?.audio_user_id)
const hasMore = computed(() => albums.value.length < total.value)

function coverStyle(album) {
  const [from, to] = COVER_PALETTES[Math.abs(Number(album.albumId) || 0) % COVER_PALETTES.length]
  return { background: `linear-gradient(145deg, ${from} 0%, ${to} 100%)` }
}

function coverGlyph(album) {
  return (album.albumTitle || '书').trim().slice(0, 1)
}

function narratorOf(album) {
  return album.primaryNarrator?.narratorName || album.primaryAuthor?.authorName || '小满听书'
}

async function loadCategories() {
  // 演示库的分类数据分两套字典，专辑实际挂在 level-2 根类目上：
  // 用热门专辑的 categoryName 反查这些根类目，保证筛选项都有内容
  try {
    const [categoryData, sample] = await Promise.all([
      audioFetch('/api/v1/categories', userId.value),
      audioFetch('/api/v1/albums?pageNo=1&pageSize=30&sortBy=popular', userId.value),
    ])
    const levelTwoRoots = (categoryData.categories || []).filter(
      (category) => category.categoryLevel === 2 && !(category.children || []).length,
    )
    const rootsByName = new Map(levelTwoRoots.map((category) => [category.categoryName, category]))
    const seen = new Set()
    const picked = []
    for (const album of sample.list || []) {
      const category = rootsByName.get(album.categoryName)
      if (category && !seen.has(category.categoryId)) {
        seen.add(category.categoryId)
        picked.push(category)
      }
    }
    categories.value = picked.slice(0, 8)
  } catch {
    categories.value = []
  }
}

async function loadAlbums(reset = false) {
  if (reset) {
    page.value = 1
    albums.value = []
  }
  loading.value = true
  error.value = ''
  try {
    const params = new URLSearchParams({
      pageNo: String(page.value),
      pageSize: '12',
      sortBy: sortBy.value,
    })
    if (activeCategory.value) params.set('categoryId', String(activeCategory.value))
    const data = await audioFetch(`/api/v1/albums?${params.toString()}`, userId.value)
    albums.value = reset ? data.list : [...albums.value, ...data.list]
    total.value = data.total
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function selectCategory(categoryId) {
  activeCategory.value = categoryId
}

function loadMore() {
  page.value += 1
  loadAlbums(false)
}

watch([activeCategory, sortBy], () => loadAlbums(true))

onMounted(() => {
  loadAlbums(true)
  loadCategories()
})
</script>

<template>
  <div>
    <section class="hero">
      <div class="eyebrow">XIAOMAN AUDIO · 听书大厅</div>
      <h1>静心听书，慢品人间</h1>
      <p>悬疑、人文、历史与故事，找到今晚陪你入眠的声音。听书遇到问题，随时唤一声小满。</p>
    </section>

    <div class="filters">
      <div class="chip-row">
        <button class="chip" :class="{ active: activeCategory === null }" @click="selectCategory(null)">全部</button>
        <button
          v-for="category in categories"
          :key="category.categoryId"
          class="chip"
          :class="{ active: activeCategory === category.categoryId }"
          @click="selectCategory(category.categoryId)"
        >
          {{ category.categoryName }}
        </button>
      </div>
      <div class="sort-row">
        <button
          v-for="option in SORT_OPTIONS"
          :key="option.key"
          class="sort-btn"
          :class="{ active: sortBy === option.key }"
          @click="sortBy = option.key"
        >
          {{ option.label }}
        </button>
      </div>
    </div>

    <p v-if="error" class="notice error">{{ error }}</p>

    <div v-if="albums.length" class="album-grid">
      <article v-for="album in albums" :key="album.albumId" class="album-card">
        <div class="album-cover" :style="coverStyle(album)">
          <span class="glyph">{{ coverGlyph(album) }}</span>
          <span class="price-tag" :class="{ paid: album.priceType === 'album_paid' }">{{ priceLabel(album) }}</span>
          <span class="watermark">小满听书</span>
        </div>
        <div class="album-body">
          <h3 :title="album.albumTitle">{{ album.albumTitle }}</h3>
          <p class="album-meta">{{ narratorOf(album) }} 演播 · {{ album.categoryName }}</p>
          <div class="album-foot">
            <span>{{ formatCount(album.playCount) }} 次播放</span>
            <span class="rating">★ {{ album.ratingScore != null ? album.ratingScore : '—' }}</span>
          </div>
        </div>
      </article>
    </div>

    <div v-else-if="loading" class="spinner"></div>
    <div v-else class="empty-state">
      <div class="glyph">书</div>
      <p>这个分类下还没有专辑</p>
    </div>

    <button v-if="hasMore" class="btn btn-ghost load-more" :disabled="loading" @click="loadMore">
      {{ loading ? '加载中…' : '加载更多' }}
    </button>
  </div>
</template>
