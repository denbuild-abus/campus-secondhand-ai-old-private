<script setup lang="ts">
import { useRouter } from 'vue-router'
import { ArrowRight, Camera, HomeFilled, MagicStick } from '@element-plus/icons-vue'
import BrandMark from '@/components/BrandMark.vue'

const router = useRouter()
</script>

<template>
  <div class="notfound">
    <div class="notfound__card surface">
      <div class="notfound__brand">
        <BrandMark :size="52" />
      </div>
      <div class="notfound__code">4<span>0</span>4</div>
      <h1>这件“页面”好像已经被领走啦</h1>
      <p>你访问的地址不存在、已失效，或者链接输入有误。不如回首页看看同学们的闲置好物？</p>

      <div class="notfound__actions">
        <el-button type="primary" size="large" round @click="router.push('/')">
          <el-icon style="margin-right: 6px"><HomeFilled /></el-icon>
          回到首页
        </el-button>
        <el-button size="large" round plain @click="router.push('/search?mode=image')">
          <el-icon style="margin-right: 6px"><Camera /></el-icon>
          以图搜同款
        </el-button>
        <el-button size="large" round plain @click="router.push('/publish')">
          <el-icon style="margin-right: 6px"><MagicStick /></el-icon>
          去发布闲置
        </el-button>
      </div>

      <div class="notfound__tips">
        <span><el-icon><ArrowRight /></el-icon>推荐你从首页的「猜你喜欢」开始逛</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.notfound {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 70vh;
  padding: 40px 16px;
}

.notfound__card {
  width: 100%;
  max-width: 640px;
  padding: 46px 40px 40px;
  text-align: center;
  background: linear-gradient(180deg, #ffffff 0%, #f4fbf8 100%);
  border-color: #d6ede3;
}

.notfound__brand {
  display: flex;
  justify-content: center;
  margin-bottom: 14px;
}

.notfound__code {
  font-size: 92px;
  font-weight: 900;
  line-height: 1;
  letter-spacing: 6px;
  color: #d9efe6;
  text-shadow: 0 6px 0 #f1faf6;
  font-variant-numeric: tabular-nums;
}

.notfound__code span {
  color: var(--brand);
}

.notfound__card h1 {
  margin-top: 16px;
  font-size: 23px;
  font-weight: 800;
  color: var(--text);
}

.notfound__card p {
  margin: 12px auto 0;
  max-width: 440px;
  font-size: 14px;
  line-height: 1.8;
  color: var(--muted);
}

.notfound__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
  margin-top: 26px;
}

.notfound__actions .el-button {
  margin-left: 0;
}

.notfound__tips {
  margin-top: 22px;
  font-size: 12.5px;
  color: var(--muted);
}

.notfound__tips span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

@media (max-width: 640px) {
  .notfound__card {
    padding: 32px 20px 28px;
  }

  .notfound__code {
    font-size: 72px;
  }
}
</style>