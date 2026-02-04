<template>
  <header class="app-header">
    <h1>📚 AI 论文翻译助手</h1>
    <p class="subtitle">智能识别 PDF 文档并翻译为中文</p>
  </header>
</template>

<script setup>
</script>

<style scoped>
.app-header {
  text-align: center;
  color: white;
}

h1 {
  font-size: 2.5rem;
  font-weight: 700;
  margin-bottom: 8px;
}

.subtitle {
  font-size: 1.1rem;
  opacity: 0.9;
}

@media (max-width: 768px) {
  h1 {
    font-size: 2rem;
  }
  
  .subtitle {
    font-size: 1rem;
  }
}
</style>
