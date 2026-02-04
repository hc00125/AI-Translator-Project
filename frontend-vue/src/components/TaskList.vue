<template>
  <section class="tasks-section">
    <h2>翻译任务</h2>
    
    <!-- 空状态 -->
    <div v-if="tasks.length === 0" class="empty-state">
      <el-icon :size="64" color="#9CA3AF">
        <Finished />
      </el-icon>
      <p>暂无翻译任务</p>
    </div>

    <!-- 任务列表 -->
    <div v-else class="tasks-list">
      <TaskCard
        v-for="task in tasks"
        :key="task.id"
        :task="task"
        :cancelling="isCancelling(task.id)"
        @download="handleDownload"
        @cancel="handleCancel"
        @delete="handleDelete"
      />
    </div>
  </section>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { Finished } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import TaskCard from './TaskCard.vue'
import { getTaskStatus, cancelTask, deleteTask, getDownloadUrl } from '@/api/translator'
import { useTaskStore } from '@/stores/task'

const taskStore = useTaskStore()
const tasks = ref([])
const pollingIntervals = new Map()
const cancellingTasks = ref(new Set())

// 从 store 加载任务
onMounted(() => {
  taskStore.loadTasks()
  tasks.value = taskStore.tasks
  
  // 恢复未完成任务的轮询（包含 pending 和 processing）
  tasks.value.forEach(task => {
    if (task.status === 'processing' || task.status === 'pending') {
      startPolling(task.id)
    }
  })
})

// 清理轮询
onUnmounted(() => {
  pollingIntervals.forEach(interval => clearInterval(interval))
  pollingIntervals.clear()
})

// 添加任务
const addTask = (task) => {
  tasks.value.unshift(task)
  taskStore.saveTask(task)
  startPolling(task.id)
}

// 更新任务
const updateTask = (taskId, updates) => {
  const task = tasks.value.find(t => t.id === taskId)
  if (task) {
    Object.assign(task, updates)
    taskStore.updateTask(taskId, updates)
  }
}

// 开始轮询
const startPolling = (taskId) => {
  if (pollingIntervals.has(taskId)) {
    clearInterval(pollingIntervals.get(taskId))
  }

  const interval = setInterval(async () => {
    try {
      // 轮询前检查本地是否已取消，避免覆写状态
      const localTask = tasks.value.find(t => t.id === taskId)
      if (localTask && localTask.status === 'cancelled') {
        clearInterval(interval)
        pollingIntervals.delete(taskId)
        return
      }

      const data = await getTaskStatus(taskId)
      
      if (data.status === 'completed') {
        updateTask(taskId, { status: 'completed', progress: 100 })
        clearInterval(interval)
        pollingIntervals.delete(taskId)
      } else if (data.status === 'cancelled') {
        updateTask(taskId, { status: 'cancelled', progress: 0 })
        clearInterval(interval)
        pollingIntervals.delete(taskId)
      } else if (data.status === 'processing') {
        updateTask(taskId, { status: 'processing', progress: data.progress || 0 })
      } else if (data.status === 'not_found') {
        updateTask(taskId, { status: 'processing', progress: 0 })
      }
    } catch (error) {
      console.error('轮询错误:', error)
    }
  }, 2000)

  pollingIntervals.set(taskId, interval)
}

// 停止轮询
const stopPolling = (taskId) => {
  if (pollingIntervals.has(taskId)) {
    clearInterval(pollingIntervals.get(taskId))
    pollingIntervals.delete(taskId)
  }
}

// 下载任务
const handleDownload = (taskId) => {
  const downloadUrl = getDownloadUrl(taskId)
  const a = document.createElement('a')
  a.href = downloadUrl
  a.download = `translation_${taskId}.zip`
  a.click()
}

// 终止任务
const handleCancel = async (taskId) => {
  try {
    await ElMessageBox.confirm(
      '确定要终止这个翻译任务吗？',
      '提示',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      }
    )
    
    // 先停止轮询，避免竞态覆写
    stopPolling(taskId)
    
    // 设置 loading 状态
    cancellingTasks.value.add(taskId)
    
    // 发送终止请求
    await cancelTask(taskId)
    
    // 更新任务状态
    updateTask(taskId, { status: 'cancelled', progress: 0 })
    
    ElMessage.success('任务已终止')
  } catch (error) {
    if (error !== 'cancel') {
      console.error('终止任务失败:', error)
      ElMessage.error(error.response?.data?.detail || '终止任务失败')
      // 失败时恢复轮询
      const task = tasks.value.find(t => t.id === taskId)
      if (task && (task.status === 'processing' || task.status === 'pending')) {
        startPolling(taskId)
      }
    }
  } finally {
    cancellingTasks.value.delete(taskId)
  }
}

// 删除任务
const handleDelete = async (taskId) => {
  try {
    await ElMessageBox.confirm(
      '确定要删除这个任务吗？删除后无法恢复。',
      '删除任务',
      {
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        type: 'warning',
        confirmButtonClass: 'el-button--danger'
      }
    )

    // 停止可能存在的轮询
    stopPolling(taskId)

    // 调用后端删除接口（清理服务器文件）
    try {
      await deleteTask(taskId)
    } catch (err) {
      // 后端可能找不到该任务（僵尸任务），忽略 404
      if (err.response?.status !== 404) {
        console.warn('后端删除失败，仅清理本地:', err)
      }
    }

    // 从本地列表和 store 中移除
    tasks.value = tasks.value.filter(t => t.id !== taskId)
    taskStore.deleteTask(taskId)

    ElMessage.success('任务已删除')
  } catch (error) {
    if (error !== 'cancel') {
      console.error('删除任务失败:', error)
      ElMessage.error('删除任务失败')
    }
  }
}

// 检查任务是否正在取消中
const isCancelling = (taskId) => {
  return cancellingTasks.value.has(taskId)
}

// 暴露方法给父组件
defineExpose({
  addTask
})
</script>

<style scoped>
.tasks-section {
  padding: 40px;
}

h2 {
  font-size: 1.5rem;
  font-weight: 700;
  margin-bottom: 24px;
}

.empty-state {
  text-align: center;
  padding: 60px 20px;
  color: #6B7280;
}

.empty-state p {
  margin-top: 16px;
  font-size: 1rem;
}

.tasks-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

@media (max-width: 768px) {
  .tasks-section {
    padding: 24px;
  }
}
</style>
