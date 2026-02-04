import { defineStore } from 'pinia'

const STORAGE_KEY = 'ai_translator_tasks'

export const useTaskStore = defineStore('task', {
  state: () => ({
    tasks: []
  }),

  getters: {
    getTaskById: (state) => (taskId) => {
      return state.tasks.find(task => task.id === taskId)
    }
  },

  actions: {
    loadTasks() {
      const saved = localStorage.getItem(STORAGE_KEY)
      if (saved) {
        this.tasks = JSON.parse(saved)
      }
    },

    saveTask(task) {
      // 检查是否已存在
      const index = this.tasks.findIndex(t => t.id === task.id)
      
      if (index === -1) {
        // 新任务，添加到开头
        this.tasks.unshift({
          ...task,
          createdAt: new Date().toISOString()
        })
      } else {
        // 更新现有任务
        this.tasks[index] = {
          ...this.tasks[index],
          ...task
        }
      }
      
      this._saveToLocalStorage()
    },

    updateTask(taskId, updates) {
      const task = this.tasks.find(t => t.id === taskId)
      if (task) {
        Object.assign(task, updates)
        this._saveToLocalStorage()
      }
    },

    deleteTask(taskId) {
      const index = this.tasks.findIndex(t => t.id === taskId)
      if (index !== -1) {
        this.tasks.splice(index, 1)
        this._saveToLocalStorage()
      }
    },

    clearCompletedTasks() {
      this.tasks = this.tasks.filter(task => task.status !== 'completed')
      this._saveToLocalStorage()
    },

    clearAllTasks() {
      this.tasks = []
      this._saveToLocalStorage()
    },

    _saveToLocalStorage() {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(this.tasks))
    }
  }
})
