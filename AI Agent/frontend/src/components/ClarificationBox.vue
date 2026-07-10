<template>
  <div class="clarify-container animate-enter">
    <!-- 状态提示 -->
    <div class="card">
      <div class="card-body">
        <StatusBanner status="awaiting_reply" :message="statusMsg" />
      </div>
    </div>

    <!-- 反问内容 -->
    <div class="clarify-card">
      <div class="clarify-question">
        <span class="quote-icon">💬</span>
        <p>{{ clarification.question }}</p>
      </div>

      <!-- 建议方向 -->
      <div v-if="clarification.suggestions?.length" class="suggestions-section">
        <div class="suggestions-label">建议的聚焦方向（点击快速填入）</div>
        <div class="suggestions-list">
          <button
            v-for="(s, i) in clarification.suggestions"
            :key="i"
            class="suggestion-chip"
            @click="reply = s"
          >
            {{ s }}
          </button>
        </div>
      </div>

      <!-- 回复输入 -->
      <div class="reply-row">
        <input
          ref="replyInputRef"
          v-model="reply"
          type="text"
          class="reply-input"
          placeholder="输入你的聚焦方向，帮助 Agent 更精准地调研..."
          maxlength="1000"
          @keydown.enter="handleSubmit"
        />
        <button
          class="btn-send"
          :disabled="!reply.trim() || submitting"
          @click="handleSubmit"
        >
          <span v-if="submitting" class="spinner-sm"></span>
          <span v-else>→</span>
        </button>
      </div>

      <div class="skip-row">
        <button class="btn-skip" @click="$emit('skip')">
          让模型自行决定方向
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import StatusBanner from './StatusBanner.vue'

const props = defineProps({
  clarification: { type: Object, required: true },
  submitting: { type: Boolean, default: false },
})

const emit = defineEmits(['reply', 'skip'])

const reply = ref('')
const replyInputRef = ref(null)

const statusMsg = 'Agent 希望进一步明确研究方向，请回复以下问题'

function handleSubmit() {
  if (!reply.value.trim() || props.submitting) return
  emit('reply', reply.value.trim())
}

onMounted(() => {
  replyInputRef.value?.focus()
})
</script>

<style scoped>
.clarify-container {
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

.clarify-card {
  background: rgba(99, 102, 241, 0.04);
  border: 1px solid rgba(99, 102, 241, 0.2);
  border-radius: var(--radius-lg);
  padding: 28px;
  animation: scaleIn 0.35s var(--ease-out);
}

.clarify-question {
  display: flex;
  gap: 14px;
  margin-bottom: 20px;
}

.quote-icon {
  font-size: 1.4rem;
  flex-shrink: 0;
  margin-top: 2px;
}

.clarify-question p {
  font-size: 1.05rem;
  line-height: 1.7;
  color: var(--text-primary);
  font-weight: 500;
}

/* 建议 */
.suggestions-section {
  margin-bottom: 20px;
}

.suggestions-label {
  font-size: 0.8rem;
  color: var(--text-tertiary);
  margin-bottom: 10px;
}

.suggestions-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.suggestion-chip {
  padding: 7px 16px;
  background: var(--surface-elevated);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-full);
  color: var(--text-secondary);
  font-size: 0.83rem;
  cursor: pointer;
  transition: all var(--duration-fast) var(--ease-out);
  font-family: var(--font-sans);
}

.suggestion-chip:hover {
  background: rgba(99, 102, 241, 0.12);
  border-color: var(--color-primary);
  color: var(--color-primary-light);
}

/* 回复输入 */
.reply-row {
  display: flex;
  gap: 10px;
}

.reply-input {
  flex: 1;
  padding: 12px 16px;
  background: var(--surface-ground);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
  color: var(--text-primary);
  font-size: 0.95rem;
  outline: none;
  transition: border-color var(--duration-fast) var(--ease-out),
              box-shadow var(--duration-fast) var(--ease-out);
  font-family: var(--font-sans);
}

.reply-input:focus {
  border-color: var(--color-primary);
  box-shadow: 0 0 0 3px var(--color-primary-glow);
}

.reply-input::placeholder {
  color: var(--text-disabled);
}

.btn-send {
  width: 48px;
  height: 48px;
  border: none;
  background: linear-gradient(135deg, var(--color-primary), var(--color-primary-dark));
  color: #fff;
  border-radius: var(--radius-md);
  font-size: 1.2rem;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all var(--duration-fast) var(--ease-out);
  flex-shrink: 0;
  box-shadow: 0 2px 10px var(--color-primary-glow);
}

.btn-send:hover:not(:disabled) {
  transform: scale(1.05);
}

.btn-send:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.skip-row {
  text-align: center;
  margin-top: 16px;
}

.btn-skip {
  background: none;
  border: none;
  color: var(--text-tertiary);
  font-size: 0.82rem;
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 3px;
  transition: color var(--duration-fast) var(--ease-out);
  font-family: var(--font-sans);
}

.btn-skip:hover {
  color: var(--text-secondary);
}

.spinner-sm {
  width: 18px;
  height: 18px;
  border: 2px solid rgba(255,255,255,0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
}
</style>
