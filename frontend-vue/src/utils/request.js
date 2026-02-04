import axios from 'axios'
import { ElMessage } from 'element-plus'

// 创建 axios 实例
const request = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 600000, // 10分钟超时（翻译可能很耗时）
  headers: {
    'Content-Type': 'application/json'
  }
})

// 请求拦截器
request.interceptors.request.use(
  config => {
    return config
  },
  error => {
    console.error('请求错误:', error)
    return Promise.reject(error)
  }
)

// 响应拦截器
request.interceptors.response.use(
  response => {
    return response.data
  },
  error => {
    console.error('响应错误:', error)
    
    let message = '请求失败'
    
    if (error.response) {
      // 服务器返回错误
      message = error.response.data?.detail || error.response.statusText
    } else if (error.request) {
      // 请求发送但没有收到响应
      message = '无法连接到服务器，请检查后端服务'
    } else {
      // 其他错误
      message = error.message
    }
    
    ElMessage.error(message)
    
    return Promise.reject(new Error(message))
  }
)

export default request
