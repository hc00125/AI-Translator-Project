<template>
  <div class="task-card">
    <div class="task-header">
      <div class="task-info">
        <p class="task-filename">{{ task.filename }}</p>
        <p class="task-id">任务ID: {{ task.id }}</p>
      </div>
      <el-tag 
        :type="statusType" 
        size="large"
        effect="light"
      >
        <el-icon v-if="task.status === 'processing'" class="rotating">
          <Loading />
        </el-icon>
        {{ statusText }}
      </el-tag>
    </div>

    <!-- 进度条 -->
    <el-progress 
      v-if="task.status === 'processing'"
      :percentage="task.progress || 0"
      :status="task.progress === 100 ? 'success' : undefined"
      :stroke-width="8"
      striped
      striped-flow
    />

    <div class="task-actions">
      <el-button 
        type="success"
        :disabled="task.status !== 'completed'"
        @click="$emit('download', task.id)"
      >
        <el-icon><Download /></el-icon>
        {{ task.status === 'completed' ? '下载结果' : '处理中...' }}
      </el-button>
      
      <el-button 
        v-if="task.status === 'processing' || task.status === 'pending'"
        type="danger"
        plain
        :loading="cancelling"
        :disabled="cancelling"
        @click="$emit('cancel', task.id)"
      >
        <template v-if="!cancelling">
          <el-icon><Close /></el-icon>
          终止任务
        </template>
        <template v-else>
          终止中...
        </template>
      </el-button>

      <el-button
        type="danger"
        text
        @click="$emit('delete', task.id)"
      >
        <el-icon><Delete /></el-icon>
        删除任务
      </el-button>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Loading, Download, Close, Delete } from '@element-plus/icons-vue'

const props = defineProps({
  task: {
    type: Object,
    required: true
  },
  cancelling: {
    type: Boolean,
    default: false
  }
})

defineEmits(['download', 'cancel', 'delete'])

const statusType = computed(() => {
  const map = {
    'pending': 'info',
    'processing': 'warning',
    'completed': 'success',
    'cancelled': 'info',
    'error': 'danger'
  }
  return map[props.task.status] || 'info'
})

const statusText = computed(() => {
  const map = {
    'pending': '等待中',
    'processing': '翻译中',
    'completed': '已完成',
    'cancelled': '已终止',
    'error': '失败'
  }
  return map[props.task.status] || props.task.status
})
</script>

<style scoped>
.task-card {
  background: #F9FAFB;
  border-radius: 12px;
  padding: 20px;
  transition: all 0.3s ease;
}

.task-card:hover {
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
}

.task-header {
  display: flex;
  justify-content: space-between;
  align-items: start;
  margin-bottom: 16px;
  gap: 16px;
}

.task-info {
  flex: 1;
  min-width: 0;
}

.task-filename {
  font-weight: 600;
  margin-bottom: 4px;
  word-break: break-all;
}

.task-id {
  font-size: 0.75rem;
  color: #6B7280;
  font-family: monospace;
}

.task-actions {
  margin-top: 16px;
}

.rotating {
  animation: rotate 1s linear infinite;
}

@keyframes rotate {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 768px) {
  .task-header {
    flex-direction: column;
  }
}
</style>
