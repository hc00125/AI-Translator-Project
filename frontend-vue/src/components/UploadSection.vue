<template>
  <section class="upload-section">
    <!-- API 配置区域 -->
    <div class="config-section">
      <div class="config-header">
        <h3>模型配置</h3>
        <el-button 
          text 
          :icon="showConfig ? 'ArrowUp' : 'ArrowDown'"
          @click="showConfig = !showConfig"
        >
          {{ showConfig ? '收起' : '展开' }}
        </el-button>
      </div>
      
      <el-collapse-transition>
        <div v-show="showConfig" class="config-content">
          <el-form :model="configForm" label-width="120px" label-position="left">
            <el-form-item label="模型提供商">
              <el-radio-group v-model="configForm.modelProvider">
                <el-radio value="ollama">Ollama (本地)</el-radio>
                <el-radio value="openai">OpenAI API</el-radio>
              </el-radio-group>
            </el-form-item>

            <el-form-item label="模型名称">
              <el-input 
                v-model="configForm.modelName" 
                placeholder="如：qwen2.5:14b 或 gpt-3.5-turbo"
                clearable
              >
                <template #prepend>
                  <el-icon><Cpu /></el-icon>
                </template>
              </el-input>
              <div class="form-tip">
                留空使用默认模型（Ollama: qwen2.5:14b, OpenAI: gpt-3.5-turbo）
              </div>
            </el-form-item>

            <el-divider v-if="configForm.modelProvider === 'openai'" />

            <template v-if="configForm.modelProvider === 'openai'">
              <el-form-item label="API Key" required>
                <el-input 
                  v-model="configForm.apiKey" 
                  type="password"
                  placeholder="sk-..."
                  show-password
                  clearable
                >
                  <template #prepend>
                    <el-icon><Key /></el-icon>
                  </template>
                </el-input>
              </el-form-item>

              <el-form-item label="API Base URL">
                <el-input 
                  v-model="configForm.apiBaseUrl" 
                  placeholder="https://api.openai.com/v1"
                  clearable
                >
                  <template #prepend>
                    <el-icon><Link /></el-icon>
                  </template>
                </el-input>
                <div class="form-tip">
                  留空使用默认地址（支持自定义中转服务）
                </div>
              </el-form-item>
            </template>
          </el-form>
        </div>
      </el-collapse-transition>
    </div>

    <el-divider />

    <!-- 上传区域 -->
    <div 
      v-show="!selectedFile"
      class="upload-area"
      :class="{ 'drag-over': isDragging }"
      @click="handleClickUpload"
      @dragover.prevent="isDragging = true"
      @dragleave.prevent="isDragging = false"
      @drop.prevent="handleDrop"
    >
      <el-icon :size="64" color="#4F46E5">
        <Upload />
      </el-icon>
      <p class="upload-text">点击上传或拖拽 PDF 文件</p>
      <p class="upload-hint">支持 PDF 格式，最大 50MB</p>
      <el-button type="primary" size="large">
        选择文件
      </el-button>
      <input
        ref="fileInputRef"
        type="file"
        accept=".pdf"
        style="display: none"
        @change="handleFileChange"
      >
    </div>

    <!-- 文件信息 -->
    <div v-show="selectedFile" class="file-info">
      <div class="file-name-wrapper">
        <el-icon :size="40" color="#4F46E5">
          <Document />
        </el-icon>
        <div class="file-details">
          <p class="file-name">{{ selectedFile?.name }}</p>
          <p class="file-size">{{ formatFileSize(selectedFile?.size) }}</p>
        </div>
      </div>
      <div class="file-actions">
        <el-button @click="handleChangeFile">
          更换文件
        </el-button>
        <el-button 
          type="primary" 
          :loading="uploading"
          @click="handleSubmit"
        >
          {{ uploading ? '上传中...' : '开始翻译' }}
        </el-button>
      </div>
    </div>
  </section>
</template>

<script setup>
import { ref } from 'vue'
import { Upload, Document, Cpu, Key, Link } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { uploadFile } from '@/api/translator'

const emit = defineEmits(['task-created'])

const fileInputRef = ref(null)
const selectedFile = ref(null)
const isDragging = ref(false)
const uploading = ref(false)
const showConfig = ref(false)

// 配置表单
const configForm = ref({
  modelProvider: 'ollama',
  modelName: '',
  apiKey: '',
  apiBaseUrl: ''
})

// 格式化文件大小
const formatFileSize = (bytes) => {
  if (!bytes) return '0 Bytes'
  const k = 1024
  const sizes = ['Bytes', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i]
}

// 点击上传
const handleClickUpload = () => {
  fileInputRef.value?.click()
}

// 文件选择
const handleFileChange = (event) => {
  const file = event.target.files?.[0]
  if (file) {
    validateAndSetFile(file)
  }
}

// 拖拽上传
const handleDrop = (event) => {
  isDragging.value = false
  const file = event.dataTransfer.files?.[0]
  if (file) {
    validateAndSetFile(file)
  }
}

// 验证并设置文件
const validateAndSetFile = (file) => {
  if (!file.name.toLowerCase().endsWith('.pdf')) {
    ElMessage.error('仅支持 PDF 格式')
    return
  }
  
  if (file.size > 50 * 1024 * 1024) {
    ElMessage.error('文件大小不能超过 50MB')
    return
  }
  
  selectedFile.value = file
}

// 更换文件
const handleChangeFile = () => {
  selectedFile.value = null
  if (fileInputRef.value) {
    fileInputRef.value.value = ''
  }
}

// 提交上传
const handleSubmit = async () => {
  if (!selectedFile.value) {
    ElMessage.warning('请先选择文件')
    return
  }

  // 验证 OpenAI 配置
  if (configForm.value.modelProvider === 'openai' && !configForm.value.apiKey) {
    ElMessage.error('使用 OpenAI 模型必须提供 API Key')
    return
  }

  uploading.value = true
  
  try {
    const response = await uploadFile(selectedFile.value, {
      apiKey: configForm.value.apiKey || undefined,
      apiBaseUrl: configForm.value.apiBaseUrl || undefined,
      modelProvider: configForm.value.modelProvider,
      modelName: configForm.value.modelName || undefined
    })
    
    ElMessage.success('上传成功，开始翻译...')
    
    // 通知父组件创建了新任务
    emit('task-created', {
      id: response.task_id,
      filename: response.filename,
      status: 'processing',
      progress: 0
    })
    
    // 重置
    handleChangeFile()
    
  } catch (error) {
    console.error('上传失败:', error)
    ElMessage.error(error.message || '上传失败，请检查后端服务')
  } finally {
    uploading.value = false
  }
}
</script>

<style scoped>
.upload-section {
  padding: 40px;
  border-bottom: 1px solid #E5E7EB;
}

/* 配置区域样式 */
.config-section {
  margin-bottom: 24px;
}

.config-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.config-header h3 {
  font-size: 1.125rem;
  font-weight: 600;
  color: #1F2937;
  margin: 0;
}

.config-content {
  background: #F9FAFB;
  border-radius: 12px;
  padding: 24px;
}

.form-tip {
  font-size: 0.75rem;
  color: #6B7280;
  margin-top: 4px;
  line-height: 1.4;
}

.el-form-item {
  margin-bottom: 20px;
}

.el-divider {
  margin: 20px 0;
}

.upload-area {
  border: 2px dashed #E5E7EB;
  border-radius: 12px;
  padding: 60px 40px;
  text-align: center;
  transition: all 0.3s ease;
  cursor: pointer;
}

.upload-area:hover,
.upload-area.drag-over {
  border-color: #4F46E5;
  background: rgba(79, 70, 229, 0.05);
}

.upload-text {
  font-size: 1.25rem;
  font-weight: 600;
  margin: 20px 0 8px;
}

.upload-hint {
  color: #6B7280;
  margin-bottom: 24px;
}

.file-info {
  background: #F9FAFB;
  border-radius: 12px;
  padding: 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.file-name-wrapper {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: 1;
  min-width: 0;
}

.file-details {
  flex: 1;
  min-width: 0;
}

.file-name {
  font-weight: 600;
  margin-bottom: 4px;
  word-break: break-all;
}

.file-size {
  font-size: 0.875rem;
  color: #6B7280;
}

.file-actions {
  display: flex;
  gap: 8px;
}

@media (max-width: 768px) {
  .upload-section {
    padding: 24px;
  }

  .config-content {
    padding: 16px;
  }

  .upload-area {
    padding: 40px 20px;
  }

  .file-info {
    flex-direction: column;
    align-items: stretch;
  }

  .file-name-wrapper {
    width: 100%;
  }

  .file-actions {
    width: 100%;
  }

  .file-actions .el-button {
    flex: 1;
  }
}
</style>
