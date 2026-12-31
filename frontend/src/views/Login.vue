<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { ArrowLeft, Camera, Lock, MagicStick, User } from '@element-plus/icons-vue'
import BrandMark from '@/components/BrandMark.vue'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const formRef = ref<FormInstance>()
const submitting = ref(false)

const form = reactive({
  username: '',
  password: '',
})

const rules: FormRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 3, max: 20, message: '用户名长度需为 3-20 位', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 32, message: '密码长度需为 6-32 位', trigger: 'blur' },
  ],
}

const DEMO_ACCOUNTS = [
  { username: 'student', password: '123456', label: '校园卖家', desc: '8 件在售 · 适合演示卖家视角' },
  { username: 'buyer', password: '123456', label: '爱淘好物', desc: '带浏览/收藏历史 · 推荐更懂你' },
]

function fillDemo(account: (typeof DEMO_ACCOUNTS)[number]) {
  form.username = account.username
  form.password = account.password
  ElMessage.success(`已填入演示账号「${account.label}」，点击登录即可`)
}

async function submit() {
  if (!formRef.value || submitting.value) return
  try {
    await formRef.value.validate()
  } catch {
    return
  }
  submitting.value = true
  try {
    const user = await userStore.login({ username: form.username.trim(), password: form.password })
    ElMessage.success(`欢迎回来，${user.nickname}！`)
    const redirect = typeof route.query.redirect === 'string' && route.query.redirect ? route.query.redirect : '/'
    void router.replace(redirect)
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '登录失败，请检查用户名或密码')
  } finally {
    submitting.value = false
  }
}

function goRegister() {
  void router.push({ path: '/register', query: route.query.redirect ? { redirect: route.query.redirect } : {} })
}
</script>

<template>
  <div class="auth-page">
    <!-- 左侧品牌区 -->
    <aside class="auth-brand">
      <router-link to="/" class="auth-brand__logo">
        <BrandMark :size="42" light />
        <div>
          <strong>闲物集</strong>
          <span>校园二手闲置</span>
        </div>
      </router-link>

      <div class="auth-brand__hero">
        <h1>让闲置好物<br />找到下一位同学</h1>
        <p>基于多模态大模型的校园二手闲置交易平台，让发布更简单、检索更聪明、推荐更懂你。</p>
      </div>

      <ul class="auth-brand__features">
        <li>
          <span><el-icon><Camera /></el-icon></span>
          <div>
            <strong>以图搜同款</strong>
            <p>上传照片，CLIP 跨模态检索帮你找相似闲置</p>
          </div>
        </li>
        <li>
          <span><el-icon><MagicStick /></el-icon></span>
          <div>
            <strong>AI 一键写文案</strong>
            <p>多模态大模型看图生成标题与卖点描述</p>
          </div>
        </li>
        <li>
          <span><el-icon><User /></el-icon></span>
          <div>
            <strong>个性化推荐</strong>
            <p>多路召回 + 加权排序，越逛越懂你</p>
          </div>
        </li>
      </ul>

      <p class="auth-brand__foot">© {{ new Date().getFullYear() }} 闲物集 · 毕业设计作品演示</p>
    </aside>

    <!-- 右侧登录表单 -->
    <main class="auth-main">
      <div class="auth-card">
        <router-link to="/" class="auth-back">
          <el-icon><ArrowLeft /></el-icon>
          返回首页
        </router-link>

        <h2>欢迎回来</h2>
        <p class="auth-card__sub">登录后即可发布闲置、收藏好物与留言咨询</p>

        <el-form ref="formRef" :model="form" :rules="rules" label-position="top" size="large" @submit.prevent="submit">
          <el-form-item label="用户名" prop="username">
            <el-input v-model="form.username" placeholder="请输入用户名" autocomplete="username" clearable>
              <template #prefix><el-icon><User /></el-icon></template>
            </el-input>
          </el-form-item>

          <el-form-item label="密码" prop="password">
            <el-input
              v-model="form.password"
              type="password"
              placeholder="请输入密码"
              autocomplete="current-password"
              show-password
              @keyup.enter="submit"
            >
              <template #prefix><el-icon><Lock /></el-icon></template>
            </el-input>
          </el-form-item>

          <el-button type="primary" size="large" class="auth-submit" :loading="submitting" native-type="submit">
            {{ submitting ? '正在登录…' : '登 录' }}
          </el-button>
        </el-form>

        <p class="auth-switch">
          还没有账号？
          <el-button text type="primary" @click="goRegister">立即注册</el-button>
        </p>

        <div class="demo-box">
          <div class="demo-box__title">演示账号（密码均为 123456）</div>
          <div class="demo-box__list">
            <button
              v-for="acc in DEMO_ACCOUNTS"
              :key="acc.username"
              type="button"
              class="demo-item"
              @click="fillDemo(acc)"
            >
              <strong>{{ acc.username }} · {{ acc.label }}</strong>
              <span>{{ acc.desc }}</span>
            </button>
          </div>
          <p class="demo-box__more muted">其他演示卖家：zhe_digital / bookworm / xiaolu_style / aze_home</p>
        </div>
      </div>
    </main>
  </div>
</template>

<style scoped>
.auth-page {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr);
  min-height: 100vh;
  background: #fff;
}

.auth-brand {
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  padding: 40px 52px;
  color: #fff;
  background: radial-gradient(900px 420px at 0% 0%, #21b58a 0%, transparent 62%),
    linear-gradient(150deg, #0f7a5d 0%, #0f2a22 100%);
}

.auth-brand::after {
  content: '';
  position: absolute;
  right: -120px;
  bottom: -140px;
  width: 420px;
  height: 420px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(110, 231, 183, 0.22) 0%, transparent 70%);
  pointer-events: none;
}

.auth-brand__logo {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  align-self: flex-start;
}

.auth-brand__logo strong {
  display: block;
  font-size: 21px;
  font-weight: 800;
  letter-spacing: 2px;
}

.auth-brand__logo span {
  display: block;
  font-size: 11.5px;
  letter-spacing: 3px;
  color: rgba(255, 255, 255, 0.62);
}

.auth-brand__hero {
  margin-top: auto;
  padding-top: 48px;
  position: relative;
  z-index: 1;
}

.auth-brand__hero h1 {
  font-size: 40px;
  line-height: 1.28;
  font-weight: 800;
  letter-spacing: 1px;
}

.auth-brand__hero p {
  margin-top: 16px;
  max-width: 420px;
  font-size: 14.5px;
  line-height: 1.85;
  color: rgba(255, 255, 255, 0.76);
}

.auth-brand__features {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin: 38px 0;
  position: relative;
  z-index: 1;
}

.auth-brand__features li {
  display: flex;
  align-items: center;
  gap: 12px;
}

.auth-brand__features li > span {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.18);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 19px;
  color: #a7f3d0;
  flex-shrink: 0;
}

.auth-brand__features strong {
  display: block;
  font-size: 14.5px;
}

.auth-brand__features p {
  margin-top: 2px;
  font-size: 12.5px;
  color: rgba(255, 255, 255, 0.6);
}

.auth-brand__foot {
  margin-top: auto;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.4);
  position: relative;
  z-index: 1;
}

.auth-main {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 28px;
  background: linear-gradient(180deg, #fbfdfc 0%, #f3f8f5 100%);
}

.auth-card {
  width: 100%;
  max-width: 420px;
}

.auth-back {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: var(--muted);
  margin-bottom: 26px;
  transition: color 0.2s;
}

.auth-back:hover {
  color: var(--brand-dark);
}

.auth-card h2 {
  font-size: 28px;
  font-weight: 800;
  letter-spacing: 0.5px;
}

.auth-card__sub {
  margin-top: 8px;
  margin-bottom: 26px;
  font-size: 13.5px;
  color: var(--muted);
}

.auth-submit {
  width: 100%;
  height: 46px;
  margin-top: 6px;
  border-radius: 999px;
  font-size: 15px;
  letter-spacing: 2px;
}

.auth-switch {
  margin-top: 18px;
  text-align: center;
  font-size: 13.5px;
  color: var(--muted);
}

.demo-box {
  margin-top: 26px;
  padding: 14px 16px;
  border-radius: 14px;
  background: #f4faf7;
  border: 1px dashed #bfe0d4;
}

.demo-box__title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--brand-dark);
  margin-bottom: 10px;
}

.demo-box__list {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.demo-item {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 9px 11px;
  border-radius: 10px;
  border: 1px solid #d6ede3;
  background: #fff;
  cursor: pointer;
  text-align: left;
  transition: all 0.2s;
}

.demo-item:hover {
  border-color: var(--brand);
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(15, 138, 104, 0.12);
}

.demo-item strong {
  font-size: 12.5px;
  color: var(--text);
}

.demo-item span {
  font-size: 11px;
  color: var(--muted);
  line-height: 1.5;
}

.demo-box__more {
  margin-top: 10px;
  font-size: 11.5px;
  line-height: 1.6;
}

@media (max-width: 900px) {
  .auth-page {
    grid-template-columns: 1fr;
  }

  .auth-brand {
    padding: 28px 24px;
  }

  .auth-brand__hero {
    margin-top: 24px;
    padding-top: 0;
  }

  .auth-brand__hero h1 {
    font-size: 28px;
  }

  .auth-brand__features,
  .auth-brand__foot {
    display: none;
  }
}
</style>