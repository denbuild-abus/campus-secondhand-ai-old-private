<script setup lang="ts">
withDefaults(defineProps<{ size?: number; light?: boolean }>(), {
  size: 36,
  light: false,
})
</script>

<template>
  <svg
    :width="size"
    :height="size"
    viewBox="0 0 48 48"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    class="brand-mark"
    aria-hidden="true"
  >
    <defs>
      <linearGradient id="bm-bg" x1="4" y1="2" x2="44" y2="46" gradientUnits="userSpaceOnUse">
        <stop stop-color="#22b98c" />
        <stop offset="1" stop-color="#0b6b51" />
      </linearGradient>
    </defs>
    <rect x="1" y="1" width="46" height="46" rx="13" :fill="light ? 'rgba(255,255,255,0.16)' : 'url(#bm-bg)'" />
    <rect
      x="1"
      y="1"
      width="46"
      height="46"
      rx="13"
      :stroke="light ? 'rgba(255,255,255,0.35)' : 'rgba(255,255,255,0.18)'"
      stroke-width="1.5"
    />
    <!-- 购物袋 -->
    <path
      d="M14.5 18.5h19l1.7 17.2a2.6 2.6 0 0 1-2.6 2.8H15.4a2.6 2.6 0 0 1-2.6-2.8l1.7-17.2Z"
      fill="#ffffff"
      fill-opacity="0.96"
    />
    <path
      d="M18.4 19.5v-2.6a5.6 5.6 0 0 1 11.2 0v2.6"
      stroke="#ffffff"
      stroke-width="2.4"
      stroke-linecap="round"
    />
    <!-- 袋上的叶片：闲置流转、循环再生 -->
    <path
      d="M20 29.6c0-4.1 2.9-6.8 7.7-7.1-.1 4.6-2.8 7.3-7.2 7.4"
      fill="#0f8a68"
    />
    <path d="M19.6 31.8c1.8-2.2 3.9-4 6.3-5.4" stroke="#0f8a68" stroke-width="1.5" stroke-linecap="round" />
  </svg>
</template>

<style scoped>
.brand-mark {
  display: block;
  flex-shrink: 0;
  filter: drop-shadow(0 4px 10px rgba(15, 138, 104, 0.28));
}
</style>