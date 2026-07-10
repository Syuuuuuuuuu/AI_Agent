<template>
  <div class="card animate-enter">
    <div class="card-header">
      <h2>🔬 调研进行中</h2>
    </div>
    <div class="card-body">
      <!-- 状态横幅 -->
      <StatusBanner :status="status" :message="message" />

      <!-- 进度步骤 -->
      <div class="steps-container">
        <div
          v-for="(step, i) in steps"
          :key="step.key"
          class="step"
          :class="{
            completed: i < currentStepIndex,
            active: i === currentStepIndex,
          }"
        >
          <div class="step-dot">
            <span v-if="i < currentStepIndex">✓</span>
            <span v-else>{{ step.icon }}</span>
          </div>
          <div class="step-label">{{ step.label }}</div>
        </div>
      </div>

      <!-- 调研课题 -->
      <div class="topic-info">
        <div class="topic-label">调研课题</div>
        <div class="topic-value">{{ topic }}</div>
      </div>

      <!-- 加载动画 -->
      <div class="loading-section">
        <div class="pulse-ring"></div>
        <div class="loading-text">{{ message }}</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import StatusBanner from './StatusBanner.vue'

const props = defineProps({
  topic: { type: String, default: '' },
  status: { type: String, default: 'pending' },
  progress: { type: Object, default: null },
})

const steps = [
  { key: 'planning',   label: '研究规划', icon: '📋' },
  { key: 'searching',  label: '联网搜索', icon: '🔍' },
  { key: 'analyzing',  label: '信息分析', icon: '🧠' },
  { key: 'generating', label: '生成报告', icon: '📝' },
  { key: 'completed',  label: '完成',     icon: '✅' },
]

const currentStepIndex = computed(() => {
  const phase = props.progress?.phase || 'planning'
  return steps.findIndex(s => s.key === phase)
})

const message = computed(() => {
  return props.progress?.message || '处理中...'
})
</script>

<style scoped>
.card {
  background: var(--surface-card);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-lg);
  overflow: hidden;
}

.card-header {
  padding: 18px 24px;
  border-bottom: 1px solid var(--border-default);
}

.card-header h2 {
  font-size: 1rem;
  font-weight: 600;
}

.card-body {
  padding: 24px;
}

/* 步骤条 */
.steps-container {
  display: flex;
  margin-top: 28px;
  position: relative;
}

.steps-container::before {
  content: '';
  position: absolute;
  top: 17px;
  left: 10%;
  width: 80%;
  height: 2px;
  background: var(--border-default);
  z-index: 0;
}

.step {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  position: relative;
  z-index: 1;
}

.step-dot {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--surface-elevated);
  border: 2px solid var(--border-default);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.85rem;
  transition: all var(--duration-normal) var(--ease-out);
}

.step.active .step-dot {
  background: rgba(99, 102, 241, 0.12);
  border-color: var(--color-primary);
  box-shadow: 0 0 14px var(--color-primary-glow);
  animation: pulse-glow 2s infinite;
}

.step.completed .step-dot {
  background: var(--color-success);
  border-color: var(--color-success);
  color: #fff;
}

.step-label {
  font-size: 0.72rem;
  color: var(--text-tertiary);
  text-align: center;
  max-width: 70px;
  transition: color var(--duration-fast) var(--ease-out);
}

.step.active .step-label {
  color: var(--color-primary-light);
  font-weight: 600;
}

.step.completed .step-label {
  color: var(--color-success);
}

/* 课题信息 */
.topic-info {
  margin-top: 24px;
  padding: 14px 18px;
  background: var(--surface-elevated);
  border-radius: var(--radius-md);
}

.topic-label {
  font-size: 0.78rem;
  color: var(--text-tertiary);
  margin-bottom: 4px;
}

.topic-value {
  font-weight: 500;
  font-size: 0.95rem;
}

/* 加载 */
.loading-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-top: 24px;
  gap: 12px;
}

.pulse-ring {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  border: 3px solid var(--border-default);
  border-top-color: var(--color-primary);
  animation: spin 1s linear infinite;
}

.loading-text {
  font-size: 0.85rem;
  color: var(--text-tertiary);
}
</style>
