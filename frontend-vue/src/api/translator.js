import request from '@/utils/request'

/**
 * 上传 PDF 文件
 * @param {File} file 
 * @param {Object} options 
 * @param {string} options.apiKey
 * @param {string} options.apiBaseUrl
 * @param {string} options.modelProvider
 * @param {string} options.modelName
 * @returns {Promise}
 */
export function uploadFile(file, options = {}) {
  const formData = new FormData()
  formData.append('file', file)
  
  if (options.apiKey) {
    formData.append('api_key', options.apiKey)
  }
  
  if (options.apiBaseUrl) {
    formData.append('api_base_url', options.apiBaseUrl)
  }
  
  if (options.modelProvider) {
    formData.append('model_provider', options.modelProvider)
  }
  
  if (options.modelName) {
    formData.append('model_name', options.modelName)
  }
  
  return request({
    url: '/upload',
    method: 'POST',
    data: formData,
    headers: {
      'Content-Type': 'multipart/form-data'
    }
  })
}

/**
 * 查询任务状态
 * @param {string} taskId 
 * @returns {Promise}
 */
export function getTaskStatus(taskId) {
  return request({
    url: `/status/${taskId}`,
    method: 'GET'
  })
}

/**
 * 终止任务
 * @param {string} taskId 
 * @returns {Promise}
 */
export function cancelTask(taskId) {
  return request({
    url: `/cancel/${taskId}`,
    method: 'POST'
  })
}

/**
 * 删除任务
 * @param {string} taskId 
 * @returns {Promise}
 */
export function deleteTask(taskId) {
  return request({
    url: `/task/${taskId}`,
    method: 'DELETE'
  })
}

/**
 * 下载任务结果
 * @param {string} taskId 
 * @returns {string} 下载链接
 */
export function getDownloadUrl(taskId) {
  const baseURL = import.meta.env.VITE_API_BASE_URL || '/api'
  return `${baseURL}/download/${taskId}`
}
