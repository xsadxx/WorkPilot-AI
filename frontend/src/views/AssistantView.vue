<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import MarkdownIt from 'markdown-it'
import { createConversation, deleteConversation, getConversation, listConversations, listModels, refreshAccessToken, type ConversationDetail, type ConversationResponse, type ModelConfigResponse } from '@/api/client'

const conversations = ref<ConversationResponse[]>([])
const current = ref<ConversationDetail | null>(null)
const draft = ref('')
const loading = ref(false)
const sending = ref(false)
const messageBox = ref<HTMLElement | null>(null)
const models = ref<ModelConfigResponse[]>([])
const modelId = ref('')
const markdown = new MarkdownIt({ breaks: true, linkify: true })
const renderMarkdown = (content: string) => markdown.render(content)

async function loadConversations() { conversations.value = await listConversations(); if (conversations.value[0]) await selectConversation(conversations.value[0].id) }
async function selectConversation(id: string) { current.value = await getConversation(id); await scrollBottom() }
async function newConversation() { const conversation = await createConversation('新对话', modelId.value || undefined); conversations.value.unshift(conversation); await selectConversation(conversation.id) }
async function removeConversation() { if (!current.value) return; await deleteConversation(current.value.id); current.value = null; await loadConversations() }
async function scrollBottom() { await nextTick(); if (messageBox.value) messageBox.value.scrollTop = messageBox.value.scrollHeight }
async function send() {
  const content = draft.value.trim(); if (!content || !current.value || sending.value) return
  const conversation = current.value; draft.value = ''; sending.value = true
  conversation.messages.push({ id: `local-${Date.now()}`, role: 'user', content, token_count: null, created_at: new Date().toISOString() })
  const assistant = { id: `stream-${Date.now()}`, role: 'assistant', content: '', token_count: null, created_at: new Date().toISOString() }
  conversation.messages.push(assistant); await scrollBottom()
  try {
    let token = localStorage.getItem('workpilot_access_token')
    let response = await fetch(`/api/conversations/${conversation.id}/messages/stream`, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ content }) })
    if (response.status === 401) { token = await refreshAccessToken(); if (token) response = await fetch(`/api/conversations/${conversation.id}/messages/stream`, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ content }) }) }
    if (!response.ok) { const detail = await response.json().catch(() => ({})); throw new Error(detail.detail || '消息发送失败') }
    const reader = response.body?.getReader(); if (!reader) throw new Error('浏览器不支持流式响应')
    const decoder = new TextDecoder(); let buffer = ''
    while (true) {
      const { value, done } = await reader.read(); if (done) break; buffer += decoder.decode(value, { stream: true })
      const chunks = buffer.split('\n\n'); buffer = chunks.pop() || ''
      for (const chunk of chunks) { const line = chunk.split('\n').find((item) => item.startsWith('data: ')); if (!line) continue; const event = JSON.parse(line.slice(6)); if (event.type === 'delta') assistant.content += event.content; if (event.type === 'error') throw new Error(event.message); await scrollBottom() }
    }
  } catch (error: any) { conversation.messages.pop(); ElMessage.error(error.message || '模型调用失败') }
  finally { sending.value = false }
}
onMounted(async () => { loading.value = true; try { models.value = await listModels(); modelId.value = models.value.find((model) => model.is_default)?.id || ''; await loadConversations() } catch { ElMessage.error('无法加载对话') } finally { loading.value = false } })
</script>

<template>
  <div class="assistant-page"><aside class="assistant-sidebar"><div class="assistant-title"><span class="brand-mark">✦</span><div><p class="eyebrow">WORKPILOT</p><h2>AI 助手</h2></div></div><button class="new-chat-button" @click="newConversation">＋ 新建对话</button><div class="conversation-list"><button v-for="item in conversations" :key="item.id" class="conversation-item" :class="{ active: current?.id === item.id }" @click="selectConversation(item.id)">{{ item.title }}</button><div v-if="!loading && !conversations.length" class="assistant-empty">还没有对话<br />创建一个开始吧</div></div><router-link class="back-link" to="/">← 返回工作台</router-link></aside><main class="chat-main"><header class="chat-header"><div><p class="eyebrow">MULTI-TURN CONVERSATION</p><h1>{{ current?.title || 'AI 助手' }}</h1></div><div class="chat-header-actions"><el-select v-model="modelId" size="small" placeholder="默认模型"><el-option v-for="model in models.filter((item) => item.is_enabled)" :key="model.id" :label="model.name" :value="model.id" /></el-select><el-button v-if="current" type="danger" link @click="removeConversation">删除对话</el-button><router-link class="model-link" to="/models">模型中心 →</router-link></div></header><div ref="messageBox" class="message-box"><div v-if="!current" class="chat-welcome"><div class="welcome-icon">✦</div><h2>让 AI 帮你完成工作</h2><p>配置模型后，你可以开始多轮对话。消息会安全地保存在当前 Workspace。</p><button class="primary-button" @click="newConversation">开始新对话 <span>→</span></button></div><div v-else v-for="message in current.messages" :key="message.id" class="message-row" :class="message.role"><div class="message-avatar">{{ message.role === 'user' ? '你' : '✦' }}</div><div class="message-content"><span class="message-role">{{ message.role === 'user' ? '你' : 'WorkPilot AI' }}</span><div class="markdown-message" v-html="renderMarkdown(message.content || (sending && message.role === 'assistant' ? '思考中…' : ''))"></div></div></div></div><form class="composer" @submit.prevent="send"><textarea v-model="draft" :disabled="sending || !current" placeholder="输入消息，按 Enter 发送…" @keydown.enter.exact.prevent="send"></textarea><button class="send-button" :disabled="sending || !draft.trim() || !current">{{ sending ? '…' : '↑' }}</button></form></main></div>
</template>
