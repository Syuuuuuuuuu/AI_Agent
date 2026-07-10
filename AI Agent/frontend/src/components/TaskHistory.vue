<template>
  <div class="task-history">
    <div class="panel-header">
      <h3>📋 历史任务</h3>
      <button class="btn-icon" @click="$emit('refresh')" title="刷新">
        🔄
      </button>
    </div>

    <div v-if="tasks.length === 0" class="empty-hint">
      暂无历史任务，创建你的第一个调研吧
    </div>

    <div v-else class="task-items">
      <div
        v-for="task in tasks"
        :key="task.task_id"
        class="task-item"
        :class="{ active: task.task_id === currentTaskId }"
        @click="$emit('select', task.task_id)"
      >
        <div class="task-topic">{{ task.topic }}</div>
        <div class="task-meta">
          <span class="badge" :class="`badge-${task.status}`">
            {{ statusMap[task.status] || task.status }}
          </span>
          <span class="task-time">{{ formatTime(task.created_at) }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  tasks: { type: Array, default: () => [] },
  currentTaskId: { type: String, default: null },
})

defineEmits(['select', 'refresh'])

const statusMap = {
  pending: '排队中',
  clarifying: '反问中',
  awaiting_reply: '等待回复',
  researching: '研究中',
  completed: '已完成',
  failed: '失败',
}

function formatTime(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  const diff = Date.now() - d
  if (diff < 60000) return '刚刚'
  if (diff < 3600000) return `${Math.floor(diff / 60000)}分钟前`
  if (diff < 86400000) return `${Math.floor(diff / 3600000)}小时前`
  return d.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' })
}
</script>

<style scoped>
.task-history {
  padding: 18px;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}

.panel-header h3 {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--text-secondary);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.btn-icon {
  width: 28px;
  height: 28px;
  border: none;
  background: var(--surface-elevated);
  color: var(--text-secondary);
  border-radius: var(--radius-sm);
  cursor: pointer;
  font-size: 0.8rem;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all var(--duration-fast) var(--ease-out);
}

.btn-icon:hover {
  background: var(--surface-hover);
  color: var(--text-primary);
}

.empty-hint {
  font-size: 0.8rem;
  color: var(--text-tertiary);
  text-align: center;
  padding: 24px 0;
}

.task-items {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.task-item {
  padding: 12px 14px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: all var(--duration-fast) var(--ease-out);
  border: 1px solid transparent;
}

.task-item:hover {
  background: var(--surface-hover);
}

.task-item.active {
  background: rgba(99, 102, 241, 0.08);
  border-color: var(--color-primary);
}

.task-topic {
  font-size: 0.84rem;
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-bottom: 5px;
}

.task-meta {
  display: flex;
  align-items: center;
  gap: 8px;
}

.task-time {
  font-size: 0.72rem;
  color: var(--text-tertiary);
}

/* 状态徽标 */
.badge {
  font-size: 0.65rem;
  font-weight: 600;
  padding: 1px 7px;
  border-radius: var(--radius-full);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.badge-pending        { background: rgba(59, 130, 246, 0.12);  color: var(--color-info); }
.badge-clarifying     { background: rgba(245, 158, 11, 0.12);  color: var(--color-warning); }
.badge-awaiting_reply { background: rgba(99, 102, 241, 0.12);  color: var(--color-primary-light); }
.badge-researching    { background: rgba(245, 158, 11, 0.12);  color: var(--color-warning); }
.badge-completed      { background: rgba(16, 185, 129, 0.12);  color: var(--color-success); }
.badge-failed         { background: rgba(239, 68, 68, 0.12);   color: var(--color-error); }
</style>
