<template>
  <div class="home">
    <!-- ============================================================ -->
    <!-- 无任务时：显示表单 + 欢迎信息 -->
    <!-- ============================================================ -->
    <template v-if="!currentTask">
      <div class="hero animate-enter">
        <div class="hero-icon">🔬</div>
        <h1 class="hero-title">
          AI 前沿科技<span class="gradient-text">深度调研</span>
        </h1>
        <p class="hero-desc">
          基于 Qwen-Deep-Research 模型，Agent 自动完成研究规划 → 多轮联网搜索
          → 信息整合 → 结构化报告生成的完整流程
        </p>
      </div>

      <ResearchForm
        :prefillTopic="prefillTopic"
        :prefillAreas="prefillAreas"
        :submitting="isLoading"
        @submit="handleSubmit"
      />

      <ExampleTopics @select="handleExampleSelect" />
    </template>

    <!-- ============================================================ -->
    <!-- 等待回复：显示反问确认 -->
    <!-- ============================================================ -->
    <template v-else-if="currentTask.status === 'awaiting_reply'">
      <ClarificationBox
        :clarification="currentTask.clarification"
        :submitting="isLoading"
        @reply="handleClarify"
        @skip="handleSkip"
      />
    </template>

    <!-- ============================================================ -->
    <!-- 已完成：显示报告 -->
    <!-- ============================================================ -->
    <template v-else-if="currentTask.status === 'completed' && currentTask.result">
      <ReportViewer
        :result="currentTask.result"
        :progress="currentTask.progress"
        @newResearch="handleNewResearch"
      />
    </template>

    <!-- ============================================================ -->
    <!-- 失败 -->
    <!-- ============================================================ -->
    <template v-else-if="currentTask.status === 'failed'">
      <div class="card animate-enter">
        <div class="card-header">
          <h2>❌ 研究失败</h2>
        </div>
        <div class="card-body">
          <StatusBanner status="failed" />
          <div v-if="currentTask.error_message" class="error-detail">
            <div class="error-label">错误详情</div>
            <pre class="error-text">{{ currentTask.error_message }}</pre>
          </div>
          <div class="centered-actions">
            <button class="btn-primary" @click="handleNewResearch">
              🔄 重新开始
            </button>
          </div>
        </div>
      </div>
    </template>

    <!-- ============================================================ -->
    <!-- 进行中：显示进度 -->
    <!-- ============================================================ -->
    <template v-else>
      <ProgressTracker
        :topic="currentTask.topic"
        :status="currentTask.status"
        :progress="currentTask.progress"
      />
    </template>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import ResearchForm from '../components/ResearchForm.vue'
import ExampleTopics from '../components/ExampleTopics.vue'
import ClarificationBox from '../components/ClarificationBox.vue'
import ProgressTracker from '../components/ProgressTracker.vue'
import ReportViewer from '../components/ReportViewer.vue'
import StatusBanner from '../components/StatusBanner.vue'

const props = defineProps({
  currentTask: { type: Object, default: null },
  isLoading: { type: Boolean, default: false },
})

const emit = defineEmits(['submit', 'clarify', 'newResearch'])

const prefillTopic = ref('')
const prefillAreas = ref([])

function handleSubmit(payload) {
  emit('submit', payload)
}

function handleExampleSelect(example) {
  prefillTopic.value = example.topic
  prefillAreas.value = example.areas
  // 滚动到表单
  document.querySelector('.card')?.scrollIntoView({ behavior: 'smooth' })
}

function handleClarify(reply) {
  emit('clarify', reply)
}

function handleSkip() {
  emit('clarify', '请根据你的专业判断，自行确定研究的重点方向')
}

function handleNewResearch() {
  prefillTopic.value = ''
  prefillAreas.value = []
  emit('newResearch')
}
</script>

<style scoped>
.home {
  display: flex;
  flex-direction: column;
  gap: 20px;
  max-width: 860px;
}

/* 欢迎区 */
.hero {
  text-align: center;
  padding: 40px 20px 24px;
}

.hero-icon {
  font-size: 3.2rem;
  margin-bottom: 16px;
}

.hero-title {
  font-size: 2rem;
  font-weight: 800;
  line-height: 1.3;
  margin-bottom: 12px;
  letter-spacing: -0.02em;
}

.hero-desc {
  font-size: 0.95rem;
  color: var(--text-secondary);
  max-width: 560px;
  margin: 0 auto;
  line-height: 1.7;
}

/* 卡片 */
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

/* 错误 */
.error-detail {
  margin-top: 20px;
  padding: 16px;
  background: rgba(239, 68, 68, 0.06);
  border: 1px solid rgba(239, 68, 68, 0.2);
  border-radius: var(--radius-md);
}

.error-label {
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--color-error);
  margin-bottom: 8px;
}

.error-text {
  font-family: var(--font-mono);
  font-size: 0.85rem;
  color: var(--text-secondary);
  white-space: pre-wrap;
  word-break: break-word;
}

.centered-actions {
  text-align: center;
  margin-top: 20px;
}

.btn-primary {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 12px 28px;
  background: linear-gradient(135deg, var(--color-primary), var(--color-primary-dark));
  color: #fff;
  border: none;
  border-radius: var(--radius-md);
  font-size: 0.95rem;
  font-weight: 600;
  cursor: pointer;
  transition: all var(--duration-fast) var(--ease-out);
  font-family: var(--font-sans);
  box-shadow: 0 2px 10px var(--color-primary-glow);
}

.btn-primary:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 20px var(--color-primary-glow);
}

@media (max-width: 600px) {
  .hero {
    padding: 24px 12px 16px;
  }

  .hero-title {
    font-size: 1.5rem;
  }
}
</style>
