<template>
  <div class="banner" :class="`banner-${status}`">
    <span class="banner-icon">{{ icon }}</span>
    <span>{{ message }}</span>
    <span v-if="!isTerminal" class="spinner-sm"></span>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  status: { type: String, required: true },
  message: { type: String, default: '' },
})

const statusConfig = {
  pending:        { icon: '⏳', text: '任务已创建，等待 Agent 处理...' },
  clarifying:     { icon: '🤔', text: 'Agent 正在分析课题...' },
  awaiting_reply: { icon: '💬', text: '等待确认研究方向' },
  researching:    { icon: '🔍', text: 'Agent 正在执行深度研究...' },
  completed:      { icon: '✅', text: '研究完成' },
  failed:         { icon: '❌', text: '研究过程出现错误' },
}

const icon = computed(() => statusConfig[props.status]?.icon || 'ℹ️')
const defaultMsg = computed(() => statusConfig[props.status]?.text || '')

const message = computed(() => props.message || defaultMsg.value)
const isTerminal = computed(() => ['completed', 'failed'].includes(props.status))
</script>

<style scoped>
.banner {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 13px 17px;
  border-radius: var(--radius-md);
  font-size: 0.88rem;
  font-weight: 500;
  animation: fadeIn 0.3s var(--ease-out);
}

.banner-pending {
  background: rgba(59, 130, 246, 0.08);
  border: 1px solid rgba(59, 130, 246, 0.2);
  color: var(--color-info);
}

.banner-clarifying,
.banner-researching {
  background: rgba(245, 158, 11, 0.08);
  border: 1px solid rgba(245, 158, 11, 0.2);
  color: var(--color-warning);
}

.banner-awaiting_reply {
  background: rgba(99, 102, 241, 0.08);
  border: 1px solid rgba(99, 102, 241, 0.25);
  color: var(--color-primary-light);
}

.banner-completed {
  background: rgba(16, 185, 129, 0.08);
  border: 1px solid rgba(16, 185, 129, 0.2);
  color: var(--color-success);
}

.banner-failed {
  background: rgba(239, 68, 68, 0.08);
  border: 1px solid rgba(239, 68, 68, 0.2);
  color: var(--color-error);
}

.banner-icon {
  font-size: 1rem;
  flex-shrink: 0;
}

.spinner-sm {
  width: 16px;
  height: 16px;
  border: 2px solid currentColor;
  border-top-color: transparent;
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
  margin-left: auto;
}
</style>
