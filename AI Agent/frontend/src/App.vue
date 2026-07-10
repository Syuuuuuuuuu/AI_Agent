<template>
  <div class="app-shell">
    <!-- 顶部导航 -->
    <header class="app-header">
      <div class="header-left">
        <div class="logo-icon">
          <span>🔬</span>
        </div>
        <span class="logo-text">AI Deep Research</span>
        <span class="version-tag">Beta</span>
      </div>
      <div class="header-right">
        <div class="health-indicator" :class="{ healthy: isHealthy, unhealthy: !isHealthy }">
          <span class="health-dot"></span>
          <span class="health-label">{{ isHealthy ? '服务正常' : '服务异常' }}</span>
        </div>
      </div>
    </header>

    <!-- 主布局 -->
    <div class="app-layout">
      <!-- 侧边栏 -->
      <aside class="sidebar">
        <TaskHistory
          :tasks="tasks"
          :currentTaskId="currentTaskId"
          @select="handleSelectTask"
          @refresh="loadTaskHistory"
        />
        <CitationPanel
          :citations="currentCitations"
          :visible="showCitations"
        />
      </aside>

      <!-- 内容区 -->
      <main class="main-content">
        <router-view
          ref="homeView"
          :currentTask="currentTask"
          :isLoading="isLoading"
          @submit="handleCreateResearch"
          @clarify="handleClarifyReply"
          @new-research="startNewResearch"
        />
      </main>
    </div>

    <!-- Toast 通知 -->
    <ToastMessage
      v-if="toast.show"
      :message="toast.message"
      :type="toast.type"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, provide } from 'vue'
import { useRouter } from 'vue-router'
import { api } from './api/index.js'
import TaskHistory from './components/TaskHistory.vue'
import CitationPanel from './components/CitationPanel.vue'
import ToastMessage from './components/ToastMessage.vue'

const router = useRouter()

// ========================================================
// 状态
// ========================================================
const isHealthy = ref(true)
const tasks = ref([])
const currentTaskId = ref(null)
const currentTask = ref(null)
const isLoading = ref(false)
const pollTimer = ref(null)

const toast = ref({ show: false, message: '', type: 'info' })
let toastTimer = null

// ========================================================
// 计算属性
// ========================================================
const currentCitations = computed(() => {
  return currentTask.value?.result?.citations || []
})

const showCitations = computed(() => {
  return currentCitations.value.length > 0
})

// ========================================================
// 方法
// ========================================================
function showToast(message, type = 'info') {
  clearTimeout(toastTimer)
  toast.value = { show: true, message, type }
  toastTimer = setTimeout(() => {
    toast.value.show = false
  }, 3500)
}

async function checkHealth() {
  try {
    await api.health()
    isHealthy.value = true
  } catch {
    isHealthy.value = false
  }
}

async function loadTaskHistory() {
  try {
    tasks.value = await api.listTasks(20)
  } catch {
    // 静默失败
  }
}

function startNewResearch() {
  stopPolling()
  currentTaskId.value = null
  currentTask.value = null
  router.push('/')
}

async function handleCreateResearch({ topic, focusAreas, maxRounds }) {
  isLoading.value = true
  try {
    const res = await api.createResearch({
      topic,
      focus_areas: focusAreas.length > 0 ? focusAreas : undefined,
      max_search_rounds: maxRounds,
    })
    currentTaskId.value = res.task_id
    showToast('任务已创建，Agent 正在分析课题...', 'success')
    startPolling()
    await loadTaskHistory()
  } catch (e) {
    showToast(e.message || '创建任务失败', 'error')
  } finally {
    isLoading.value = false
  }
}

async function handleClarifyReply(reply) {
  isLoading.value = true
  try {
    await api.clarifyReply(currentTaskId.value, reply)
    showToast('已收到聚焦方向，Agent 正在执行深度研究...', 'success')
    startPolling()
  } catch (e) {
    showToast(e.message || '提交失败', 'error')
  } finally {
    isLoading.value = false
  }
}

async function handleSelectTask(taskId) {
  stopPolling()
  try {
    const task = await api.getTask(taskId)
    currentTaskId.value = taskId
    currentTask.value = task
  } catch {
    showToast('加载任务失败', 'error')
  }
}

// ========================================================
// 状态轮询
// ========================================================
function startPolling() {
  stopPolling()
  pollTask()
}

function stopPolling() {
  if (pollTimer.value) {
    clearTimeout(pollTimer.value)
    pollTimer.value = null
  }
}

async function pollTask() {
  if (!currentTaskId.value) return

  try {
    const task = await api.getTask(currentTaskId.value)
    currentTask.value = task

    // 继续轮询（非终态）
    const terminal = ['completed', 'failed']
    if (!terminal.includes(task.status)) {
      const delay = task.status === 'researching' ? 800 : 2000
      pollTimer.value = setTimeout(pollTask, delay)
    } else {
      await loadTaskHistory()
    }
  } catch {
    pollTimer.value = setTimeout(pollTask, 3000)
  }
}

// ========================================================
// 提供给子组件
// ========================================================
provide('showToast', showToast)

// ========================================================
// 生命周期
// ========================================================
onMounted(() => {
  checkHealth()
  loadTaskHistory()
  // 定期健康检查
  setInterval(checkHealth, 30000)
})

onUnmounted(() => {
  stopPolling()
})
</script>

<style scoped>
/* ============================================================
   应用布局
   ============================================================ */

.app-shell {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

/* 头部导航 */
.app-header {
  height: var(--header-height);
  background: var(--surface-base);
  border-bottom: 1px solid var(--border-default);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  position: sticky;
  top: 0;
  z-index: 50;
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.logo-icon {
  width: 36px;
  height: 36px;
  background: linear-gradient(135deg, var(--color-primary), #7c3aed);
  border-radius: var(--radius-sm);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 1.1rem;
  box-shadow: 0 2px 10px var(--color-primary-glow);
}

.logo-text {
  font-weight: 700;
  font-size: 1.05rem;
  letter-spacing: -0.01em;
}

.version-tag {
  font-size: 0.65rem;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: var(--radius-full);
  background: rgba(99, 102, 241, 0.12);
  color: var(--color-primary-light);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.health-indicator {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 0.8rem;
}

.health-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  transition: background var(--duration-normal) var(--ease-out);
}

.health-indicator.healthy .health-dot {
  background: var(--color-success);
  box-shadow: 0 0 6px rgba(16, 185, 129, 0.5);
}

.health-indicator.unhealthy .health-dot {
  background: var(--color-error);
  box-shadow: 0 0 6px rgba(239, 68, 68, 0.5);
}

.health-label {
  color: var(--text-tertiary);
}

/* 主布局 */
.app-layout {
  display: flex;
  flex: 1;
  max-width: 1440px;
  width: 100%;
  margin: 0 auto;
  gap: 0;
}

/* 侧边栏 */
.sidebar {
  width: var(--sidebar-width);
  flex-shrink: 0;
  border-right: 1px solid var(--border-default);
  background: var(--surface-base);
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  height: calc(100vh - var(--header-height));
  position: sticky;
  top: var(--header-height);
}

/* 主内容 */
.main-content {
  flex: 1;
  min-width: 0;
  padding: 28px 32px;
  overflow-y: auto;
}

/* ============================================================
   响应式
   ============================================================ */

@media (max-width: 960px) {
  .app-layout {
    flex-direction: column;
  }

  .sidebar {
    width: 100%;
    height: auto;
    position: static;
    border-right: none;
    border-bottom: 1px solid var(--border-default);
    flex-direction: row;
    overflow-x: auto;
  }

  .main-content {
    padding: 20px 16px;
  }
}

@media (max-width: 600px) {
  .logo-text {
    display: none;
  }

  .app-header {
    padding: 0 16px;
  }
}
</style>
