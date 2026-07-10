<template>
  <div v-if="visible" class="citation-panel animate-fade">
    <div class="panel-header">
      <h3>📚 引用来源 ({{ citations.length }})</h3>
    </div>
    <div class="citations-list">
      <div
        v-for="c in citations"
        :key="c.index"
        :id="`cite-${c.index}`"
        class="cite-item"
        @click="openUrl(c.url)"
      >
        <span class="cite-index">{{ c.index }}</span>
        <div class="cite-info">
          <div class="cite-title">{{ c.title || `来源 ${c.index}` }}</div>
          <div v-if="c.url" class="cite-url">{{ c.url }}</div>
          <div v-if="c.snippet" class="cite-snippet">{{ c.snippet }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  citations: { type: Array, default: () => [] },
  visible: { type: Boolean, default: false },
})

function openUrl(url) {
  if (url) window.open(url, '_blank')
}
</script>

<style scoped>
.citation-panel {
  padding: 18px;
  border-top: 1px solid var(--border-default);
}

.panel-header {
  margin-bottom: 12px;
}

.panel-header h3 {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--text-secondary);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.citations-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
  max-height: 400px;
  overflow-y: auto;
}

.cite-item {
  display: flex;
  gap: 10px;
  padding: 10px 12px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: all var(--duration-fast) var(--ease-out);
  border: 1px solid transparent;
}

.cite-item:hover {
  background: var(--surface-hover);
  border-color: var(--border-light);
}

.cite-index {
  width: 24px;
  height: 24px;
  border-radius: var(--radius-xs);
  background: rgba(99, 102, 241, 0.12);
  color: var(--color-primary-light);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.7rem;
  font-weight: 700;
  flex-shrink: 0;
}

.cite-info {
  min-width: 0;
}

.cite-title {
  font-size: 0.82rem;
  font-weight: 500;
  line-height: 1.4;
}

.cite-url {
  font-size: 0.7rem;
  color: var(--text-tertiary);
  font-family: var(--font-mono);
  word-break: break-all;
  margin-top: 2px;
}

.cite-snippet {
  font-size: 0.75rem;
  color: var(--text-tertiary);
  margin-top: 4px;
  line-height: 1.4;
}
</style>
