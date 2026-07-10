<template>
  <div class="report-container animate-enter">
    <!-- 完成提示 -->
    <div class="card">
      <div class="card-body">
        <StatusBanner status="completed" :message="completionMsg" />
      </div>
    </div>

    <!-- 报告 -->
    <div class="card report-card">
      <div class="report-header">
        <div class="report-title">{{ result.topic }}</div>
        <div class="report-stats">
          <span class="stat">🔍 {{ result.search_rounds || 0 }} 轮搜索</span>
          <span class="stat">📚 {{ result.citations?.length || 0 }} 引用</span>
          <span class="stat">📄 {{ charCount }} 字符</span>
        </div>
      </div>
      <div class="report-body markdown-body" v-html="renderedReport"></div>
    </div>

    <!-- 操作 -->
    <div class="actions">
      <button class="btn-action" @click="copyReport">
        📋 复制报告
      </button>
      <button class="btn-action" @click="downloadReport">
        💾 下载 Markdown
      </button>
      <button class="btn-action" @click="$emit('newResearch')">
        🔍 开始新调研
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { marked } from 'marked'
import StatusBanner from './StatusBanner.vue'

const props = defineProps({
  result: { type: Object, required: true },
  progress: { type: Object, default: null },
})

defineEmits(['newResearch'])

// 配置 marked
marked.setOptions({
  breaks: true,
  gfm: true,
  headerIds: false,
  mangle: false,
})

const completionMsg = computed(() => {
  return props.progress?.message || '研究完成'
})

const charCount = computed(() => {
  return (props.result.report?.length || 0).toLocaleString()
})

const renderedReport = computed(() => {
  const text = props.result.report || ''
  if (!text) return '<p style="color:var(--text-tertiary)">暂无报告内容</p>'

  // 预处理 [citation:N] 为可点击标记
  let processed = text.replace(
    /\[citation:(\d+(?:,\d+)*)\]/g,
    (_match, nums) => {
      return nums.split(',').map(n =>
        `<sup><span class="citation-badge" data-cite="${n.trim()}">[${n.trim()}]</span></sup>`
      ).join('')
    }
  )

  return marked.parse(processed)
})

function copyReport() {
  const text = props.result.report || ''
  navigator.clipboard.writeText(text).then(() => {
    // 触发全局 toast（通过事件冒泡）
    window.dispatchEvent(new CustomEvent('toast', {
      detail: { message: '报告已复制到剪贴板', type: 'success' }
    }))
  }).catch(() => {
    window.dispatchEvent(new CustomEvent('toast', {
      detail: { message: '复制失败，请手动选择文本', type: 'error' }
    }))
  })
}

function downloadReport() {
  const blob = new Blob([props.result.report || ''], { type: 'text/markdown' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `research-report-${props.result.task_id?.slice(0, 8) || 'download'}.md`
  a.click()
  URL.revokeObjectURL(url)
}
</script>

<style scoped>
.report-container {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.card {
  background: var(--surface-card);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-lg);
  overflow: hidden;
}

.card-body {
  padding: 18px 24px;
}

.report-card {
  animation: fadeIn 0.4s var(--ease-out);
}

.report-header {
  padding: 16px 24px;
  border-bottom: 1px solid var(--border-default);
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
}

.report-title {
  font-weight: 600;
  font-size: 0.95rem;
}

.report-stats {
  display: flex;
  gap: 16px;
}

.stat {
  font-size: 0.78rem;
  color: var(--text-tertiary);
  white-space: nowrap;
}

.report-body {
  padding: 32px 36px;
  line-height: 1.85;
  overflow-x: auto;
}

/* 操作按钮 */
.actions {
  display: flex;
  gap: 10px;
  justify-content: center;
}

.btn-action {
  padding: 10px 18px;
  background: var(--surface-elevated);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
  color: var(--text-secondary);
  font-size: 0.85rem;
  font-weight: 500;
  cursor: pointer;
  transition: all var(--duration-fast) var(--ease-out);
  font-family: var(--font-sans);
}

.btn-action:hover {
  background: var(--surface-hover);
  color: var(--text-primary);
  border-color: var(--border-light);
}

@media (max-width: 600px) {
  .report-body {
    padding: 20px;
  }

  .report-stats {
    gap: 10px;
  }
}
</style>
