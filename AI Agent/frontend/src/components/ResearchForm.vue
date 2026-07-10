<template>
  <div class="card animate-enter">
    <div class="card-header">
      <h2>🔍 新建调研任务</h2>
    </div>
    <div class="card-body">
      <form @submit.prevent="handleSubmit">
        <!-- 课题输入 -->
        <div class="form-group">
          <label class="form-label">
            调研课题 <span class="required">*</span>
          </label>
          <textarea
            v-model="topic"
            class="form-textarea"
            placeholder="请输入 AI/科技领域的前沿课题，例如：人工智能在2026年的前沿进展"
            rows="3"
            maxlength="500"
            required
            @input="onTopicInput"
          ></textarea>
          <div class="form-hint">
            <span :class="{ 'text-warning': topic.length > 400 }">
              {{ topic.length }}
            </span>/500 字符
          </div>
        </div>

        <!-- 关注领域 -->
        <div class="form-group">
          <label class="form-label">重点关注领域（可选，最多 5 个）</label>
          <div class="tag-wrapper" @click="focusTagInput">
            <span v-for="(tag, i) in focusAreas" :key="i" class="tag">
              {{ tag }}
              <span class="tag-close" @click.stop="removeFocusArea(i)">&times;</span>
            </span>
            <input
              ref="tagInputRef"
              v-model="tagInput"
              type="text"
              class="tag-field"
              placeholder="输入后按回车添加..."
              @keydown.enter.prevent="addFocusArea"
              @keydown.,.prevent="addFocusArea"
              @keydown.backspace="onBackspace"
            />
          </div>
        </div>

        <!-- 搜索轮数 -->
        <div class="form-group">
          <label class="form-label" for="maxRounds">最大搜索轮数</label>
          <div class="rounds-selector">
            <button
              v-for="n in [3,4,5,6,7,8,9,10]"
              :key="n"
              type="button"
              class="round-btn"
              :class="{ active: maxRounds === n }"
              @click="maxRounds = n"
            >
              {{ n }}
            </button>
          </div>
          <div class="form-hint">更多轮数 → 更全面，但耗时更长</div>
        </div>

        <!-- 提交 -->
        <button
          type="submit"
          class="btn-primary"
          :disabled="!topic.trim() || submitting"
        >
          <span v-if="submitting" class="spinner-sm"></span>
          <span v-else>🚀</span>
          {{ submitting ? '提交中...' : '开始调研' }}
        </button>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref, nextTick } from 'vue'

const emit = defineEmits(['submit'])

const props = defineProps({
  prefillTopic: { type: String, default: '' },
  prefillAreas: { type: Array, default: () => [] },
  submitting: { type: Boolean, default: false },
})

const topic = ref(props.prefillTopic || '')
const focusAreas = ref([...props.prefillAreas])
const tagInput = ref('')
const maxRounds = ref(5)
const tagInputRef = ref(null)

function onTopicInput() {
  // 实时字符统计
}

function focusTagInput() {
  tagInputRef.value?.focus()
}

function addFocusArea() {
  const val = tagInput.value.replace(/,/g, '').trim()
  if (val && !focusAreas.value.includes(val) && focusAreas.value.length < 5) {
    focusAreas.value.push(val)
  }
  tagInput.value = ''
}

function removeFocusArea(index) {
  focusAreas.value.splice(index, 1)
}

function onBackspace() {
  if (!tagInput.value && focusAreas.value.length > 0) {
    focusAreas.value.pop()
  }
}

function handleSubmit() {
  if (!topic.value.trim()) return
  emit('submit', {
    topic: topic.value.trim(),
    focusAreas: focusAreas.value,
    maxRounds: maxRounds.value,
  })
}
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

.form-group {
  margin-bottom: 20px;
}

.form-label {
  display: block;
  font-size: 0.84rem;
  font-weight: 500;
  color: var(--text-secondary);
  margin-bottom: 6px;
}

.required { color: var(--color-error); }

.form-textarea {
  width: 100%;
  padding: 12px 15px;
  background: var(--surface-ground);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
  color: var(--text-primary);
  font-family: var(--font-sans);
  font-size: 0.95rem;
  line-height: 1.6;
  resize: vertical;
  outline: none;
  transition: border-color var(--duration-fast) var(--ease-out),
              box-shadow var(--duration-fast) var(--ease-out);
}

.form-textarea:focus {
  border-color: var(--color-primary);
  box-shadow: 0 0 0 3px var(--color-primary-glow);
}

.form-textarea::placeholder {
  color: var(--text-disabled);
}

.form-hint {
  font-size: 0.78rem;
  color: var(--text-tertiary);
  margin-top: 5px;
}

.text-warning { color: var(--color-warning); }

/* 标签输入 */
.tag-wrapper {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 7px 10px;
  background: var(--surface-ground);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
  min-height: 42px;
  cursor: text;
  transition: border-color var(--duration-fast) var(--ease-out),
              box-shadow var(--duration-fast) var(--ease-out);
}

.tag-wrapper:focus-within {
  border-color: var(--color-primary);
  box-shadow: 0 0 0 3px var(--color-primary-glow);
}

.tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 12px;
  background: rgba(99, 102, 241, 0.1);
  color: var(--color-primary-light);
  border-radius: var(--radius-full);
  font-size: 0.8rem;
  font-weight: 500;
  animation: scaleIn 0.2s var(--ease-out);
}

.tag-close {
  cursor: pointer;
  opacity: 0.6;
  font-size: 1rem;
  line-height: 1;
  margin-left: 2px;
}

.tag-close:hover { opacity: 1; }

.tag-field {
  flex: 1;
  min-width: 120px;
  border: none;
  background: transparent;
  color: var(--text-primary);
  font-size: 0.9rem;
  outline: none;
  padding: 4px;
  font-family: var(--font-sans);
}

/* 搜索轮数 */
.rounds-selector {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.round-btn {
  width: 42px;
  height: 38px;
  border: 1px solid var(--border-default);
  background: var(--surface-ground);
  color: var(--text-secondary);
  border-radius: var(--radius-sm);
  font-size: 0.85rem;
  font-weight: 600;
  cursor: pointer;
  transition: all var(--duration-fast) var(--ease-out);
}

.round-btn:hover {
  border-color: var(--border-light);
  color: var(--text-primary);
}

.round-btn.active {
  background: var(--color-primary);
  border-color: var(--color-primary);
  color: #fff;
  box-shadow: 0 2px 8px var(--color-primary-glow);
}

/* 提交按钮 */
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

.btn-primary:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 4px 20px var(--color-primary-glow);
}

.btn-primary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.spinner-sm {
  width: 16px;
  height: 16px;
  border: 2px solid rgba(255,255,255,0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
}
</style>
