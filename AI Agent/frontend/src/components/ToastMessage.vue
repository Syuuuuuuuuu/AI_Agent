<template>
  <div class="toast" :class="`toast-${type}`">
    <span class="toast-icon">{{ iconMap[type] }}</span>
    <span class="toast-text">{{ message }}</span>
  </div>
</template>

<script setup>
defineProps({
  message: { type: String, required: true },
  type: { type: String, default: 'info' }, // success | error | warning | info
})

const iconMap = {
  success: '✅',
  error: '❌',
  warning: '⚠️',
  info: 'ℹ️',
}
</script>

<style scoped>
.toast {
  position: fixed;
  bottom: 24px;
  right: 24px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 22px;
  background: var(--surface-card);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-lg);
  z-index: 1000;
  animation: slideInRight 0.35s var(--ease-out);
  max-width: 420px;
  font-size: 0.9rem;
}

.toast-success { border-left: 3px solid var(--color-success); }
.toast-error   { border-left: 3px solid var(--color-error); }
.toast-warning { border-left: 3px solid var(--color-warning); }
.toast-info    { border-left: 3px solid var(--color-info); }

.toast-icon {
  font-size: 1.1rem;
  flex-shrink: 0;
}

.toast-text {
  color: var(--text-primary);
  line-height: 1.4;
}
</style>
