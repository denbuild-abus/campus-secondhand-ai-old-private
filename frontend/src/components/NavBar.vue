<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowDown, Camera, Plus, Search } from '@element-plus/icons-vue'
import BrandMark from './BrandMark.vue'
import ImageSearchModal from './ImageSearchModal.vue'
import { useUserStore } from '@/stores/user'
import { getInitial } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const keyword = ref(typeof route.query.q === 'string' ? route.query.q : '')
const imageModalVisible = ref(false)

watch(
  () => route.query.q,
  (value) => {
    if (route.path === '/search') {
      keyword.value = typeof value === 'string' ? value : ''
    }
  },
)

function submitSearch() {
  const q = keyword.value.trim()
  if (!q) {
    ElMessage.info('请输入想搜索的关键词')
    return
  }
  void router.push({ path: '/search', query: { q } })
}

function onCommand(command: string | number | object) {
  const cmd = String(command)
  if (cmd === 'profile') void router.push('/profile')
  else if (cmd === 'publish') void router.push('/publish')
  else if (cmd === 'logout') {
    userStore.clearAuth()
    ElMessage.success('已退出登录')
    if (route.meta.requiresAuth) void router.replace('/')
  }
}
</script>

<template>
  <header class="navbar">
    <div class="container navbar__inner">
      <router-link to="/" class="navbar__brand" aria-label="闲物集首页">
        <BrandMark :size="38" />
        <span class="navbar__brand-text">
          <strong>闲物集</strong>
          <small>校园二手闲置</small>
        </span>
      </router-link>

      <div class="navbar__search">
        <el-input
          v-model="keyword"
          size="large"
          class="navbar__input"
          placeholder="搜索闲置好物，如 iPhone、考研书、自行车…"
          clearable
          @keyup.enter="submitSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
        <el-button type="primary" size="large" class="navbar__search-btn" @click="submitSearch">
          搜索
        </el-button>
        <el-button size="large" class="navbar__camera-btn" @click="imageModalVisible = true">
          <el-icon style="margin-right: 5px"><Camera /></el-icon>
          以图搜物
        </el-button>
      </div>

      <div class="navbar__actions">
        <el-button type="primary" size="large" round @click="router.push('/publish')">
          <el-icon style="margin-right: 4px"><Plus /></el-icon>
          发布闲置
        </el-button>

        <el-dropdown v-if="userStore.isLoggedIn" trigger="click" @command="onCommand">
          <span class="navbar__user">
            <el-avatar :size="34" :src="userStore.avatarUrl || undefined" class="navbar__avatar">
              {{ getInitial(userStore.displayName) }}
            </el-avatar>
            <span class="navbar__user-name">{{ userStore.displayName }}</span>
            <el-icon><ArrowDown /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="profile">个人中心</el-dropdown-item>
              <el-dropdown-item command="publish">发布闲置</el-dropdown-item>
              <el-dropdown-item divided command="logout">退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <template v-else>
          <el-button size="large" text @click="router.push('/login')">登录</el-button>
          <el-button size="large" plain @click="router.push('/register')">注册</el-button>
        </template>
      </div>
    </div>

    <ImageSearchModal v-model="imageModalVisible" />
  </header>
</template>

<style scoped>
.navbar {
  position: sticky;
  top: 0;
  z-index: 100;
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: saturate(180%) blur(14px);
  border-bottom: 1px solid var(--border);
}

.navbar__inner {
  min-height: var(--nav-height);
  display: flex;
  align-items: center;
  gap: 20px;
  padding-top: 10px;
  padding-bottom: 10px;
}

.navbar__brand {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.navbar__brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.15;
}

.navbar__brand-text strong {
  font-size: 19px;
  font-weight: 800;
  letter-spacing: 1px;
  color: var(--brand-deep);
}

.navbar__brand-text small {
  font-size: 11px;
  letter-spacing: 2px;
  color: var(--muted);
  margin-top: 2px;
}

.navbar__search {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.navbar__input {
  flex: 1;
  min-width: 120px;
}

.navbar__input :deep(.el-input__wrapper) {
  border-radius: 999px;
  padding-left: 14px;
  background: #f4f7f5;
  box-shadow: 0 0 0 1px transparent inset;
  transition: box-shadow 0.2s, background 0.2s;
}

.navbar__input :deep(.el-input__wrapper.is-focus) {
  background: #fff;
  box-shadow: 0 0 0 1px var(--brand) inset;
}

.navbar__search-btn {
  border-radius: 999px;
  padding: 0 20px;
}

.navbar__camera-btn {
  border-radius: 999px;
  border-color: #cfe3db;
  color: var(--brand-dark);
  background: var(--brand-softer);
  padding: 0 16px;
}

.navbar__camera-btn:hover {
  background: var(--brand-soft);
  border-color: var(--brand);
  color: var(--brand-dark);
}

.navbar__actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.navbar__user {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 4px 10px 4px 4px;
  border-radius: 999px;
  cursor: pointer;
  outline: none;
  transition: background 0.2s;
}

.navbar__user:hover {
  background: #f1f5f3;
}

.navbar__avatar {
  background: linear-gradient(135deg, #22b98c, #0b6b51);
  color: #fff;
  font-weight: 700;
  font-size: 14px;
}

.navbar__user-name {
  max-width: 92px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text);
}

@media (max-width: 1080px) {
  .navbar__brand-text small {
    display: none;
  }

  .navbar__camera-btn {
    padding: 0 12px;
  }
}

@media (max-width: 860px) {
  .navbar__inner {
    flex-wrap: wrap;
    gap: 10px;
  }

  .navbar__search {
    order: 3;
    flex-basis: 100%;
  }

  .navbar__actions {
    margin-left: auto;
  }

  .navbar__user-name {
    display: none;
  }
}
</style>