<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowRight, Camera, MagicStick, Plus } from '@element-plus/icons-vue'
import NavBar from '@/components/NavBar.vue'
import BrandMark from '@/components/BrandMark.vue'

const route = useRoute()
const showChrome = computed(() => !route.meta.hideChrome)
</script>

<template>
  <div class="app-shell">
    <NavBar v-if="showChrome" />

    <main class="app-main" :class="{ 'app-main--plain': !showChrome }">
      <router-view v-slot="{ Component }">
        <transition name="page-fade" mode="out-in">
          <component :is="Component" :key="route.path" />
        </transition>
      </router-view>
    </main>

    <footer v-if="showChrome" class="app-footer">
      <div class="container footer-inner">
        <div class="footer-brand">
          <BrandMark :size="38" />
          <div>
            <strong>闲物集</strong>
            <p>让每一件闲置，都被认真看见。</p>
          </div>
        </div>
        <div class="footer-links">
          <router-link to="/">发现好物</router-link>
          <router-link to="/publish"><el-icon><Plus /></el-icon>发布闲置</router-link>
          <router-link to="/search?mode=image"><el-icon><Camera /></el-icon>以图搜图</router-link>
        </div>
        <div class="footer-note">
          <span><el-icon><MagicStick /></el-icon>多模态检索 · 智能推荐 · AI 文案</span>
          <p>基于多模态大模型的二手闲置交易系统 · 毕业设计演示</p>
        </div>
      </div>
      <div class="footer-bottom">
        <div class="container footer-bottom-inner">
          <span>© {{ new Date().getFullYear() }} 闲物集 Xianwuji</span>
          <span>校园二手闲置 · 让好物继续发光 <el-icon><ArrowRight /></el-icon></span>
        </div>
      </div>
    </footer>
  </div>
</template>

<style scoped>
.app-shell {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.app-main {
  flex: 1;
  min-height: 60vh;
}

.app-main--plain {
  min-height: 100vh;
}

.page-fade-enter-active,
.page-fade-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}

.page-fade-enter-from {
  opacity: 0;
  transform: translateY(6px);
}

.page-fade-leave-to {
  opacity: 0;
}

.app-footer {
  margin-top: 72px;
  background: #0f2a22;
  color: rgba(255, 255, 255, 0.72);
}

.footer-inner {
  display: grid;
  grid-template-columns: 1.1fr auto 1.1fr;
  align-items: center;
  gap: 32px;
  padding-top: 40px;
  padding-bottom: 34px;
}

.footer-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.footer-brand strong {
  display: block;
  color: #fff;
  font-size: 18px;
  letter-spacing: 0.5px;
}

.footer-brand p {
  margin: 3px 0 0;
  font-size: 12.5px;
  color: rgba(255, 255, 255, 0.55);
}

.footer-links {
  display: flex;
  align-items: center;
  gap: 24px;
}

.footer-links a {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: rgba(255, 255, 255, 0.72);
  font-size: 13.5px;
  text-decoration: none;
  transition: color 0.2s;
}

.footer-links a:hover {
  color: #6ee7b7;
}

.footer-note {
  text-align: right;
  font-size: 12.5px;
}

.footer-note span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: #a7f3d0;
  font-weight: 600;
}

.footer-note p {
  margin: 6px 0 0;
  color: rgba(255, 255, 255, 0.48);
}

.footer-bottom {
  border-top: 1px solid rgba(255, 255, 255, 0.08);
}

.footer-bottom-inner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  min-height: 52px;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.42);
}

.footer-bottom-inner span:last-child {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

@media (max-width: 900px) {
  .footer-inner {
    grid-template-columns: 1fr;
    gap: 20px;
  }

  .footer-note {
    text-align: left;
  }
}
</style>
