<template>
  <div id="app">
    <div class="app-background"></div>
    <el-container class="app-container">
      <el-header height="auto">
        <AppHeader />
      </el-header>
      <el-main>
        <UploadSection @task-created="handleTaskCreated" />
        <TaskList ref="taskListRef" />
      </el-main>
      <el-footer height="60px">
        <AppFooter />
      </el-footer>
    </el-container>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import AppHeader from './components/AppHeader.vue'
import AppFooter from './components/AppFooter.vue'
import UploadSection from './components/UploadSection.vue'
import TaskList from './components/TaskList.vue'

const taskListRef = ref(null)

const handleTaskCreated = (task) => {
  // 刷新任务列表
  if (taskListRef.value) {
    taskListRef.value.addTask(task)
  }
}
</script>

<style scoped>
#app {
  min-height: 100vh;
  position: relative;
}

.app-background {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  z-index: -1;
}

.app-container {
  max-width: 1200px;
  margin: 0 auto;
  padding: 20px;
  min-height: 100vh;
}

.el-header {
  padding: 0;
  margin-bottom: 40px;
}

.el-main {
  padding: 0;
  background: white;
  border-radius: 16px;
  box-shadow: 0 10px 15px rgba(0, 0, 0, 0.1);
  overflow: hidden;
}

.el-footer {
  padding: 20px 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

@media (max-width: 768px) {
  .app-container {
    padding: 10px;
  }
}
</style>
