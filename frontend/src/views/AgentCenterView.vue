<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import MarkdownIt from 'markdown-it'
import {
  createAgent,
  deleteAgent,
  executeAgent,
  listAgents,
  listTools,
  listModels,
  updateAgent,
  listAgentExecutions,
  listAgentConversations,
  createAgentConversation,
  getAgentConversation,
  refreshAccessToken,
  type AgentResponse,
  type ToolResponse,
  type AgentExecutionResponse,
  type AgentConversationResponse,
  type AgentConversationDetail,
  type ModelConfigResponse,
} from '@/api/client'

const agents = ref<AgentResponse[]>([])
const tools = ref<ToolResponse[]>([])
const models = ref<ModelConfigResponse[]>([])
const selected = ref<string[]>([])
const name = ref('我的工作助手')
const description = ref('一个可调用安全内置工具的个人助手')
const createModelId = ref<string | null>(null)
const input = ref('2 + 3 * 4')
const loading = ref(false)

// 对话相关状态
const activeTab = ref<'agents' | 'conversations'>('agents')
const selectedAgent = ref<AgentResponse | null>(null)
const conversations = ref<AgentConversationResponse[]>([])
const currentConversation = ref<AgentConversationDetail | null>(null)
const messageInput = ref('')
const sending = ref(false)
const markdown = new MarkdownIt({ breaks: true, linkify: true })
const renderMarkdown = (content: string) => markdown.render(content)
const getErrorMessage = (error: unknown, fallback: string) => {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  if (typeof detail === 'string' && detail) return detail
  if (error instanceof Error && error.message) return error.message
  return fallback
}

// 执行记录相关状态
const executions = ref<AgentExecutionResponse[]>([])
const showExecutions = ref(false)

// 编辑相关状态
const editDialogVisible = ref(false)
const editForm = ref({
  id: '',
  name: '',
  description: '',
  system_prompt: '',
  model_config_id: '' as string | null,
  tools: [] as string[],
  is_enabled: true,
})
const editLoading = ref(false)

const load = async () => {
  ;[agents.value, tools.value, models.value] = await Promise.all([listAgents(), listTools(), listModels()])
  if (!createModelId.value) createModelId.value = models.value.find((model) => model.is_default && model.is_enabled)?.id || null
}
const create = async () => { loading.value = true; try { await createAgent({ name: name.value, description: description.value, system_prompt: '你是一个可靠的个人工作助手。', model_config_id: createModelId.value, tools: selected.value }); await load(); ElMessage.success('智能体已创建并接入模型') } catch { ElMessage.error('创建失败，请检查模型配置和登录状态') } finally { loading.value = false } }
const run = async (agent: AgentResponse, tool: string) => {
  const toolArguments = tool === 'calculator'
    ? { expression: input.value }
    : tool === 'time_query'
      ? { timezone: 'Asia/Shanghai' }
    : {}
  try {
    const result = await executeAgent(agent.id, { input_text: input.value, tool_name: tool, tool_arguments: toolArguments })
    if (tool === 'time_query' || tool === 'weather_nationwide') {
      let output = result.output_text || ''
      try {
        const data = JSON.parse(output)
        if (tool === 'time_query' && data.formatted_time) {
          output = `北京时间：${data.formatted_time}\n时区：${data.timezone}\nISO 时间：${data.iso_time}`
        } else {
          output = JSON.stringify(data, null, 2)
        }
      } catch { /* 保留原始结果 */ }
      const title = tool === 'time_query' ? '当前北京时间' : '全国实时天气'
      await ElMessageBox.alert(output, title, { confirmButtonText: '关闭', customClass: 'tool-result-dialog' })
    } else {
      ElMessage.success(`${tool} 执行结果：${result.output_text || ''}`)
    }
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '执行失败，请确认工具已绑定且参数有效')
  }
}
const remove = async (agent: AgentResponse) => { try { await ElMessageBox.confirm(`确定删除智能体"${agent.name}"吗？`, '确认删除', { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }); await deleteAgent(agent.id); await load(); ElMessage.success('智能体已删除') } catch (error: any) { if (error !== 'cancel' && error !== 'close') ElMessage.error(error?.response?.data?.detail || '删除失败') } }

// 对话相关方法
const selectAgent = async (agent: AgentResponse) => {
  selectedAgent.value = agent
  conversations.value = await listAgentConversations(agent.id)
  if (conversations.value.length > 0) {
    currentConversation.value = await getAgentConversation(agent.id, conversations.value[0].id)
  } else {
    currentConversation.value = null
  }
  activeTab.value = 'conversations'
}

const newConversation = async () => {
  if (!selectedAgent.value) return
  const conversation = await createAgentConversation(selectedAgent.value.id, '新对话')
  conversations.value.unshift(conversation)
  currentConversation.value = await getAgentConversation(selectedAgent.value.id, conversation.id)
}

const selectConversation = async (conversationId: string) => {
  if (!selectedAgent.value) return
  currentConversation.value = await getAgentConversation(selectedAgent.value.id, conversationId)
}

const sendMessage = async () => {
  if (!selectedAgent.value || !currentConversation.value || !messageInput.value.trim() || sending.value) return
  const directToolRequest = /天气|气温|温度|下雨|降雨|风速|湿度|现在几点|几点了|当前时间|北京时间|当地时间/.test(messageInput.value)
  if (!models.value.some((model) => model.is_enabled) && !directToolRequest) {
    ElMessage.warning('请先在模型中心配置并启用模型')
    return
  }
  
  const content = messageInput.value.trim()
  messageInput.value = ''
  sending.value = true
  
  try {
    // 添加用户消息到UI
    currentConversation.value.messages.push({
      id: `temp-user-${Date.now()}`,
      role: 'user',
      content: content,
      token_count: null,
      created_at: new Date().toISOString(),
    })
    
    const assistant = {
      id: `temp-assistant-${Date.now()}`,
      role: 'assistant',
      content: '',
      token_count: null,
      created_at: new Date().toISOString(),
    }
    currentConversation.value.messages.push(assistant)
    let token = localStorage.getItem('workpilot_access_token')
    let response = await fetch(`/api/agents/${selectedAgent.value.id}/conversations/${currentConversation.value.id}/messages/stream`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ content }),
    })
    if (response.status === 401) {
      token = await refreshAccessToken()
      if (token) response = await fetch(`/api/agents/${selectedAgent.value.id}/conversations/${currentConversation.value.id}/messages/stream`, {
        method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ content }),
      })
    }
    if (!response.ok) { const detail = await response.json().catch(() => ({})); throw new Error(detail.detail || '发送失败') }
    const reader = response.body?.getReader()
    if (!reader) throw new Error('浏览器不支持流式响应')
    const decoder = new TextDecoder(); let buffer = ''
    while (true) {
      const { value, done } = await reader.read(); if (done) break
      buffer += decoder.decode(value, { stream: true })
      const chunks = buffer.split('\n\n'); buffer = chunks.pop() || ''
      for (const chunk of chunks) {
        const line = chunk.split('\n').find((item) => item.startsWith('data: ')); if (!line) continue
        const event = JSON.parse(line.slice(6))
        if (event.type === 'delta') assistant.content += event.content
        if (event.type === 'done') assistant.token_count = event.token_count
        if (event.type === 'error') throw new Error(event.message)
      }
    }
    conversations.value = await listAgentConversations(selectedAgent.value.id)
    currentConversation.value = await getAgentConversation(selectedAgent.value.id, currentConversation.value.id)
  } catch (error: any) {
    currentConversation.value?.messages.splice(-2)
    ElMessage.error(getErrorMessage(error, '发送失败'))
  } finally {
    sending.value = false
  }
}

// 执行记录相关方法
const showExecutionHistory = async (agent: AgentResponse) => {
  selectedAgent.value = agent
  executions.value = await listAgentExecutions(agent.id)
  showExecutions.value = true
}

// 编辑相关方法
const openEditDialog = (agent: AgentResponse) => {
  editForm.value = {
    id: agent.id,
    name: agent.name,
    description: agent.description,
    system_prompt: agent.system_prompt,
    model_config_id: agent.model_config_id,
    tools: agent.tools,
    is_enabled: agent.is_enabled,
  }
  editDialogVisible.value = true
}

const saveEdit = async () => {
  editLoading.value = true
  try {
    await updateAgent(editForm.value.id, {
      name: editForm.value.name,
      description: editForm.value.description,
      system_prompt: editForm.value.system_prompt,
      model_config_id: editForm.value.model_config_id,
      tools: editForm.value.tools,
      is_enabled: editForm.value.is_enabled,
    })
    await load()
    editDialogVisible.value = false
    ElMessage.success('智能体已更新')
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '更新失败')
  } finally {
    editLoading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="settings-page agent-page">
    <div class="settings-header">
      <div>
        <p class="eyebrow">AGENT CENTER</p>
        <h1>智能体中心</h1>
        <p>创建可控、可追踪的个人 AI 助手。</p>
      </div>
      <router-link class="back-link" to="/">← 返回工作台</router-link>
    </div>
    
    <el-tabs v-model="activeTab" class="agent-tabs">
      <el-tab-pane label="智能体管理" name="agents">
        <div class="agent-layout">
          <section class="panel agent-form">
            <h2>创建智能体</h2>
            <el-input v-model="name" placeholder="名称" />
            <el-input v-model="description" class="agent-input" placeholder="描述" />
            <el-select v-model="createModelId" placeholder="使用 AI 助手默认模型" clearable>
              <el-option v-for="model in models.filter((item) => item.is_enabled)" :key="model.id" :label="`${model.name} · ${model.model_name}`" :value="model.id" />
            </el-select>
            <p class="agent-hint">不选择时，自动使用 AI 助手的默认模型。</p>
            <p class="agent-label">绑定安全工具</p>
            <el-checkbox-group v-model="selected">
              <el-checkbox v-for="tool in tools" :key="tool.name" :label="tool.name">
                {{ tool.name }} · {{ tool.description }}
              </el-checkbox>
            </el-checkbox-group>
            <el-button type="primary" :loading="loading" @click="create">创建并保存</el-button>
          </section>
          
          <section class="panel agent-list">
            <div class="panel-heading">
              <div>
                <p class="eyebrow">MY AGENTS</p>
                <h2>我的智能体</h2>
              </div>
              <el-button text @click="load">刷新</el-button>
            </div>
            <div v-if="!agents.length" class="empty-state">还没有智能体，先创建一个吧。</div>
            <article v-for="agent in agents" :key="agent.id" class="agent-card">
              <div>
                <strong>{{ agent.name }}</strong>
                <p>{{ agent.description }}</p>
                <small>v{{ agent.version }} · {{ agent.tools.length ? agent.tools.join('、') : '仅模型对话' }}</small>
              </div>
              <div class="agent-actions">
                <el-input v-model="input" size="small" placeholder="算式或城市名称" />
                <el-button v-if="agent.tools.includes('calculator')" size="small" @click="run(agent, 'calculator')">计算</el-button>
                <el-button v-if="agent.tools.includes('time_query')" size="small" @click="run(agent, 'time_query')">查时间</el-button>
                <el-button v-if="agent.tools.includes('weather_nationwide')" size="small" @click="run(agent, 'weather_nationwide')">全国天气</el-button>
                <el-button type="primary" link size="small" @click="selectAgent(agent)">对话</el-button>
                <el-button type="info" link size="small" @click="showExecutionHistory(agent)">记录</el-button>
                <el-button type="warning" link size="small" @click="openEditDialog(agent)">编辑</el-button>
                <el-button type="danger" link size="small" @click="remove(agent)">删除</el-button>
              </div>
            </article>
          </section>
        </div>
      </el-tab-pane>
      
      <el-tab-pane label="对话" name="conversations" :disabled="!selectedAgent">
        <div v-if="selectedAgent" class="conversation-layout">
          <aside class="conversation-sidebar">
            <div class="sidebar-header">
              <h3>{{ selectedAgent.name }}</h3>
              <el-button size="small" @click="newConversation">新建对话</el-button>
            </div>
            <div class="conversation-list">
              <div
                v-for="conv in conversations"
                :key="conv.id"
                class="conversation-item"
                :class="{ active: currentConversation?.id === conv.id }"
                @click="selectConversation(conv.id)"
              >
                {{ conv.title }}
              </div>
            </div>
          </aside>
          
          <main class="conversation-main">
            <div v-if="!currentConversation" class="chat-welcome">
              <h2>开始与 {{ selectedAgent.name }} 对话</h2>
              <p>选择一个现有对话或创建新对话</p>
            </div>
            
            <div v-else class="chat-container">
              <header class="chat-header">
                <h2>{{ currentConversation.title }}</h2>
                <router-link v-if="!models.some((model) => model.is_enabled)" class="model-link" to="/models">
                  先配置模型 →
                </router-link>
              </header>
              
              <div class="message-box">
                <div
                  v-for="message in currentConversation.messages"
                  :key="message.id"
                  class="message-row"
                  :class="message.role"
                >
                  <div class="message-avatar">
                    {{ message.role === 'user' ? '你' : '✦' }}
                  </div>
                  <div class="message-content">
                    <span class="message-role">
                      {{ message.role === 'user' ? '你' : selectedAgent.name }}
                    </span>
                    <div class="markdown-message" v-html="renderMarkdown(message.content)"></div>
                  </div>
                </div>
              </div>
              
              <form class="composer" @submit.prevent="sendMessage">
                <textarea
                  v-model="messageInput"
                  :disabled="sending"
                  placeholder="输入消息..."
                  rows="3"
                  @keydown.enter.exact.prevent="sendMessage"
                ></textarea>
                <el-button native-type="submit" type="primary" :loading="sending" :disabled="!messageInput.trim()">
                  发送
                </el-button>
              </form>
            </div>
          </main>
        </div>
        <div v-else class="empty-state">
          请先选择一个智能体
        </div>
      </el-tab-pane>
    </el-tabs>
    
    <!-- 编辑对话框 -->
    <el-dialog v-model="editDialogVisible" title="编辑智能体" width="600px">
      <el-form :model="editForm" label-width="120px">
        <el-form-item label="名称">
          <el-input v-model="editForm.name" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="editForm.description" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="系统提示词">
          <el-input v-model="editForm.system_prompt" type="textarea" :rows="5" />
        </el-form-item>
        <el-form-item label="绑定模型">
          <el-select v-model="editForm.model_config_id" clearable placeholder="使用默认模型">
            <el-option v-for="model in models.filter((item) => item.is_enabled)" :key="model.id" :label="model.name" :value="model.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="绑定工具">
          <el-checkbox-group v-model="editForm.tools">
            <el-checkbox v-for="tool in tools" :key="tool.name" :label="tool.name">
              {{ tool.name }}
            </el-checkbox>
          </el-checkbox-group>
        </el-form-item>
        <el-form-item label="启用状态">
          <el-switch v-model="editForm.is_enabled" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="editLoading" @click="saveEdit">保存</el-button>
      </template>
    </el-dialog>
    
    <!-- 执行记录对话框 -->
    <el-dialog v-model="showExecutions" title="执行记录" width="800px">
      <el-table :data="executions" style="width: 100%">
        <el-table-column prop="id" label="ID" width="100" />
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'success' ? 'success' : 'danger'">
              {{ row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="input_text" label="输入" show-overflow-tooltip />
        <el-table-column prop="output_text" label="输出" show-overflow-tooltip />
        <el-table-column prop="token_count" label="Token" width="80" />
        <el-table-column prop="started_at" label="开始时间" width="180">
          <template #default="{ row }">
            {{ new Date(row.started_at).toLocaleString() }}
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>
  </div>
</template>
