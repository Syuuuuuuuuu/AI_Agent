/**
 * API 请求层
 * 封装所有与后端 AI Deep Research Agent 的通信
 */

const API_BASE = '/api'

async function request(path, options = {}) {
  const url = `${API_BASE}${path}`
  const config = {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  }

  const res = await fetch(url, config)

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }))
    throw new Error(err.detail || err.message || '请求失败')
  }

  return res.json()
}

export const api = {
  // 健康检查
  health() {
    return request('/health')
  },

  // 创建调研任务
  createResearch({ topic, focus_areas, max_search_rounds }) {
    return request('/research', {
      method: 'POST',
      body: JSON.stringify({ topic, focus_areas, max_search_rounds }),
    })
  },

  // 查询任务状态
  getTask(taskId) {
    return request(`/research/${taskId}`)
  },

  // 回复模型反问
  clarifyReply(taskId, reply) {
    return request(`/research/${taskId}/clarify`, {
      method: 'POST',
      body: JSON.stringify({ reply }),
    })
  },

  // 列出历史任务
  listTasks(limit = 20) {
    return request(`/research?limit=${limit}`)
  },
}
