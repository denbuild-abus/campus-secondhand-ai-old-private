<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { ArrowLeft, Camera, Lock, MagicStick, User, UserFilled } from '@element-plus/icons-vue'
import BrandMark from '@/components/BrandMark.vue'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const formRef = ref<FormInstance>()
const submitting = ref(false)

const form = reactive({
  username: '',
  nickname: '',
  password: '',
  confirmPassword: '',
})

const rules: FormRules = {
  username: [
    { required: true, message: '请设置用户名', trigger: 'blur' },
    {
      pattern: /^[a-zA-Z0-9_]{3,20}$/,
      message: '用户名需为 3-20 位字母、数字或下划线',
      trigger: 'blur',
    },
  ],
  nickname: [
    { required: true, message: '请填写昵称', trigger: 'blur' },
    { min: 1, max: 20, message: '昵称长度需为 1-20 个字符', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请设置密码', trigger: 'blur' },
    { min: 6, max: 32, message: '密码长度需为 6-32 位', trigger: 'blur' },
  ],
  confirmPassword: [
    { required: true, message: '请再次输入密码', trigger: 'blur' },
    {
      validator: (_rule: unknown, value: string, callback: (error?: Error) => void) => {
        if (value !== form.password) callback(new Error('两次输入的密码不一致'))
        else callback()
      },
      trigger: 'blur',
    },
  ],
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
    const user = await userStore.register({
      username: form.username.trim(),
      nickname: form.nickname.trim(),
      password: form.password,
    })
    ElMessage.success(`注册成功，欢迎加入闲物集，${user.nickname}！`)
    const redirect = typeof route.query.redirect === 'string' && route.query.redirect ? route.query.redirect : '/'
    void router.replace(redirect)
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '注册失败，请稍后重试')
  } finally {
    submitting.value = false
  }
}

function goLogin() {
  void router.push({ path: '/login', query: route.query.redirect ? { redirect: route.query.redirect } : {} })
}
</script>

<template>
  <div class="auth-page">
    <aside class="auth-brand">
      <router-link to="/" class="auth-brand__logo">
        <BrandMark :size="42" light />
        <div>
          <strong>闲物集</strong>
          <span>校园二手闲置</span>
        </div>
      </router-link>

      <div class="auth-brand__hero">
        <h1>加入闲物集<br />让好物继续发光</h1>
        <p>注册一个账号，就能发布闲置、用 AI 写文案、以图搜同款，还能获得专属于你的智能推荐。</p>
      </div>

      <ul class="auth-brand__features">
        <li>
          <span><el-icon><Camera /></el-icon></span>
          <div>
            <strong>发布即入库</strong>
            <p>商品图文自动写入向量库，几秒后即可被搜到</p>
          </div>
        </li>
        <li>
          <span><el-icon><MagicStick /></el-icon></span>
          <div>
            <strong>AI 文案助手</strong>
            <p>不会写描述？上传照片一键生成标题和卖点</p>
          </div>
        </li>
        <li>
          <span><el-icon><User /></el-icon></span>
          <div>
            <strong>站内留言沟通</strong>
            <p>买卖双方直接留言回复，支持当面交易</p>
          </div>
        </li>
      </ul>

      <p class="auth-brand__foot">© {{ new Date().getFullYear() }} 闲物集 · 毕业设计作品演示</p>
    </aside>

    <main class="auth-main">
      <div class="auth-card">
        <router-link to="/" class="auth-back">
          <el-icon><ArrowLeft /></el-icon>
          返回首页
        </router-link>

        <h2>创建账号</h2>
        <p class="auth-card__sub">只需一分钟，开启你的校园闲置淘货之旅</p>

        <el-form ref="formRef" :model="form" :rules="rules" label-position="top" size="large" @submit.prevent="submit">
          <el-form-item label="用户名" prop="username">
            <el-input v-model="form.username" placeholder="3-20 位字母、数字或下划线，登录时使用" autocomplete="username" clearable>
              <template #prefix><el-icon><User /></el-icon></template>
            </el-input>
          </el-form-item>

          <el-form-item label="昵称" prop="nickname">
            <el-input v-model="form.nickname" placeholder="展示给其他同学的名字，如：爱淘的小黄" maxlength="20" clearable>
              <template #prefix><el-icon><UserFilled /></el-icon></template>
            </el-input>
          </el-form-item>

          <el-form-item label="密码" prop="password">
            <el-input
              v-model="form.password"
              type="password"
              placeholder="6-32 位密码"
              autocomplete="new-password"
              show-password
            >
              <template #prefix><el-icon><Lock /></el-icon></template>
            </el-input>
          </el-form-item>

          <el-form-item label="确认密码" prop="confirmPassword">
            <el-input
              v-model="form.confirmPassword"
              type="password"
              placeholder="请再次输入密码"
              autocomplete="new-password"
              show-password
              @keyup.enter="submit"
            >
              <template #prefix><el-icon><Lock /></el-icon></template>
            </el-input>
          </el-form-item>

          <el-button type="primary" size="large" class="auth-submit" :loading="submitting" native-type="submit">
            {{ submitting ? '正在注册…' : '注 册' }}
          </el-button>
        </el-form>

        <p class="auth-switch">
          已经有账号了？
          <el-button text type="primary" @click="goLogin">直接登录</el-button>
        </p>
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
  margin-bottom: 24px;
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