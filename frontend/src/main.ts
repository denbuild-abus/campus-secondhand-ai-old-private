import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus, { ElMessage } from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import 'element-plus/dist/index.css'
import App from './App.vue'
import router from './router'
import { AUTH_EXPIRED_EVENT } from './api/http'
import { useUserStore } from './stores/user'
import './styles/main.css'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)
app.use(ElementPlus, { locale: zhCn })

let lastAuthNoticeAt = 0

window.addEventListener(AUTH_EXPIRED_EVENT, () => {
  const userStore = useUserStore(pinia)
  userStore.clearAuth()

  const now = Date.now()
  if (now - lastAuthNoticeAt > 2500) {
    lastAuthNoticeAt = now
    ElMessage.warning('登录状态已失效，请重新登录')
  }

  const current = router.currentRoute.value
  if (current.meta.requiresAuth) {
    void router.replace({ path: '/login', query: { redirect: current.fullPath } })
  }
})

app.mount('#app')

