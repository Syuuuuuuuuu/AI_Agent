<template>
  <div class="card animate-enter" style="animation-delay: 0.2s">
    <div class="card-header">
      <h2>💡 示例课题（点击直接填入）</h2>
    </div>
    <div class="card-body">
      <div class="examples-grid">
        <div
          v-for="(ex, i) in examples"
          :key="i"
          class="example-card"
          @click="$emit('select', ex)"
        >
          <div class="example-topic">{{ ex.topic }}</div>
          <div v-if="ex.areas?.length" class="example-areas">
            <span v-for="a in ex.areas" :key="a" class="area-tag">{{ a }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>

  <div class="card animate-enter" style="animation-delay: 0.35s">
    <div class="card-header">
      <h2>⚡ 工作流程</h2>
    </div>
    <div class="card-body">
      <div class="workflow">
        <div class="wf-step">
          <div class="wf-num">1</div>
          <div class="wf-text">
            <strong>提交课题</strong>
            <span>输入 AI/科技前沿话题</span>
          </div>
        </div>
        <div class="wf-arrow">→</div>
        <div class="wf-step">
          <div class="wf-num">2</div>
          <div class="wf-text">
            <strong>确认方向</strong>
            <span>Agent 反问帮你聚焦</span>
          </div>
        </div>
        <div class="wf-arrow">→</div>
        <div class="wf-step">
          <div class="wf-num">3</div>
          <div class="wf-text">
            <strong>多轮搜索</strong>
            <span>自动联网深度调研</span>
          </div>
        </div>
        <div class="wf-arrow">→</div>
        <div class="wf-step">
          <div class="wf-num">4</div>
          <div class="wf-text">
            <strong>生成报告</strong>
            <span>结构化报告+引用来源</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineEmits(['select'])

const examples = [
  {
    topic: '人工智能在2026年的前沿进展',
    areas: ['LLM', '多模态', 'AI Agent'],
  },
  {
    topic: '量子计算最新突破与应用前景',
    areas: ['量子芯片', '量子纠错'],
  },
  {
    topic: '具身智能（Embodied AI）技术发展现状',
    areas: ['人形机器人', '灵巧操作'],
  },
  {
    topic: 'AI 编程助手的技术演进与对比分析',
    areas: ['代码生成', 'Agent范式'],
  },
]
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

.examples-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 12px;
}

.example-card {
  padding: 16px 18px;
  background: var(--surface-elevated);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: all var(--duration-fast) var(--ease-out);
}

.example-card:hover {
  border-color: var(--color-primary);
  background: rgba(99, 102, 241, 0.04);
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
}

.example-topic {
  font-size: 0.9rem;
  font-weight: 500;
  margin-bottom: 8px;
  line-height: 1.5;
}

.example-areas {
  display: flex;
  gap: 5px;
  flex-wrap: wrap;
}

.area-tag {
  font-size: 0.7rem;
  padding: 2px 8px;
  background: rgba(99, 102, 241, 0.08);
  color: var(--color-primary-light);
  border-radius: var(--radius-full);
  font-weight: 500;
}

/* 工作流程 */
.workflow {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.wf-step {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: 1;
  min-width: 140px;
}

.wf-num {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--surface-elevated);
  border: 2px solid var(--border-default);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 0.85rem;
  flex-shrink: 0;
}

.wf-text strong {
  display: block;
  font-size: 0.85rem;
  margin-bottom: 2px;
}

.wf-text span {
  font-size: 0.75rem;
  color: var(--text-tertiary);
}

.wf-arrow {
  color: var(--text-tertiary);
  font-size: 1.2rem;
  flex-shrink: 0;
}
</style>
