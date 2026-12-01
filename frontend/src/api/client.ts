import axios from 'axios'

export const apiClient = axios.create({ baseURL: import.meta.env.VITE_API_BASE_URL || '/api', timeout: 10_000 })

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('workpilot_access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

let refreshing = false
let refreshPromise: Promise<string | null> | null = null
export async function refreshAccessToken(): Promise<string | null> {
  const refresh = localStorage.getItem('workpilot_refresh_token')
  if (!refresh) return null
  if (!refreshing) {
    refreshing = true
    refreshPromise = apiClient.post<AuthResponse>('/auth/refresh', { refresh_token: refresh }).then(({ data }) => {
      localStorage.setItem('workpilot_access_token', data.access_token); localStorage.setItem('workpilot_refresh_token', data.refresh_token)
      localStorage.setItem('workpilot_user', JSON.stringify(data.user)); localStorage.setItem('workpilot_workspace', JSON.stringify(data.workspace)); return data.access_token
    }).catch(() => null).finally(() => { refreshing = false; refreshPromise = null })
  }
  return refreshPromise
}
apiClient.interceptors.response.use((response) => response, async (error) => {
  const original: any = error.config
  if (error.response?.status !== 401 || !localStorage.getItem('workpilot_refresh_token') || original?._retry || original?.url?.includes('/auth/refresh')) throw error
  original._retry = true
  const token = await refreshAccessToken()
  if (!token) throw error
  original.headers.Authorization = `Bearer ${token}`
  return apiClient(original)
})

export interface HealthResponse {
  status: 'ok' | 'degraded'
  service: string
  environment: string
  dependencies: Record<string, { ok: boolean; detail: string }>
}

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>('/health')
  return data
}

export interface UserResponse { id: string; email: string; display_name: string | null; is_active: boolean; created_at: string }
export interface WorkspaceResponse { id: string; name: string; role: string; created_at: string }
export interface AuthResponse { access_token: string; refresh_token: string; token_type: string; expires_in: number; user: UserResponse; workspace: WorkspaceResponse }

export async function login(email: string, password: string): Promise<AuthResponse> {
  const { data } = await apiClient.post<AuthResponse>('/auth/login', { email, password })
  return data
}

export async function register(email: string, password: string, displayName: string): Promise<AuthResponse> {
  const { data } = await apiClient.post<AuthResponse>('/auth/register', { email, password, display_name: displayName })
  return data
}

export interface ModelConfigResponse { id: string; name: string; provider: string; model_name: string; base_url: string; api_key_masked: string; is_default: boolean; is_enabled: boolean; created_at: string }
export interface ConversationResponse { id: string; title: string; model_config_id: string | null; created_at: string; updated_at: string }
export interface MessageResponse { id: string; role: string; content: string; token_count: number | null; created_at: string }
export interface ConversationDetail extends ConversationResponse { messages: MessageResponse[] }

export async function listModels(): Promise<ModelConfigResponse[]> { return (await apiClient.get<ModelConfigResponse[]>('/models')).data }
export async function createModel(payload: { name: string; model_name: string; base_url: string; api_key: string; is_default: boolean }): Promise<ModelConfigResponse> { return (await apiClient.post<ModelConfigResponse>('/models', payload)).data }
export async function updateModel(id: string, payload: { is_enabled?: boolean; is_default?: boolean; name?: string }): Promise<ModelConfigResponse> { return (await apiClient.patch<ModelConfigResponse>(`/models/${id}`, payload)).data }
export async function testModelConnection(id: string): Promise<{ ok: boolean; message: string; model: string }> { return (await apiClient.post<{ ok: boolean; message: string; model: string }>(`/models/${id}/test`)).data }
export async function deleteModel(id: string): Promise<void> { await apiClient.delete(`/models/${id}`) }
export async function listConversations(): Promise<ConversationResponse[]> { return (await apiClient.get<ConversationResponse[]>('/conversations')).data }
export async function createConversation(title = '新对话', modelConfigId?: string): Promise<ConversationResponse> { return (await apiClient.post<ConversationResponse>('/conversations', { title, model_config_id: modelConfigId || null })).data }
export async function getConversation(id: string): Promise<ConversationDetail> { return (await apiClient.get<ConversationDetail>(`/conversations/${id}`)).data }
export async function deleteConversation(id: string): Promise<void> { await apiClient.delete(`/conversations/${id}`) }

export interface ToolResponse { name: string; description: string; schema: Record<string, unknown> }
export interface AgentResponse { id: string; name: string; description: string; system_prompt: string; model_config_id: string | null; tools: string[]; is_enabled: boolean; version: number; created_at: string; updated_at: string }
export interface AgentExecutionResponse { id: string; agent_id: string; status: string; input_text: string; output_text: string | null; error_message: string | null; token_count: number | null; started_at: string; completed_at: string | null }
export interface AgentMessageResponse { id: string; role: string; content: string; token_count: number | null; created_at: string }
export interface AgentConversationResponse { id: string; agent_id: string; title: string; created_at: string; updated_at: string }
export interface AgentConversationDetail extends AgentConversationResponse { messages: AgentMessageResponse[] }
export async function listTools(): Promise<ToolResponse[]> { return (await apiClient.get<ToolResponse[]>('/tools')).data }
export async function listAgents(): Promise<AgentResponse[]> { return (await apiClient.get<AgentResponse[]>('/agents')).data }
export async function createAgent(payload: { name: string; description: string; system_prompt: string; model_config_id?: string | null; tools: string[] }): Promise<AgentResponse> { return (await apiClient.post<AgentResponse>('/agents', payload)).data }
export async function deleteAgent(id: string): Promise<void> { await apiClient.delete(`/agents/${id}`) }
export async function updateAgent(id: string, payload: { name: string; description: string; system_prompt: string; model_config_id?: string | null; tools: string[]; is_enabled: boolean }): Promise<AgentResponse> { return (await apiClient.patch<AgentResponse>(`/agents/${id}`, payload)).data }
export async function executeAgent(id: string, payload: { input_text: string; tool_name?: string; tool_arguments?: Record<string, unknown> }): Promise<AgentExecutionResponse> { return (await apiClient.post<AgentExecutionResponse>(`/agents/${id}/execute`, payload)).data }
export async function listAgentExecutions(id: string): Promise<AgentExecutionResponse[]> { return (await apiClient.get<AgentExecutionResponse[]>(`/agents/${id}/executions`)).data }
export async function listAgentConversations(id: string): Promise<AgentConversationResponse[]> { return (await apiClient.get<AgentConversationResponse[]>(`/agents/${id}/conversations`)).data }
export async function createAgentConversation(id: string, title = '新对话'): Promise<AgentConversationResponse> { return (await apiClient.post<AgentConversationResponse>(`/agents/${id}/conversations`, { title })).data }
export async function getAgentConversation(agentId: string, conversationId: string): Promise<AgentConversationDetail> { return (await apiClient.get<AgentConversationDetail>(`/agents/${agentId}/conversations/${conversationId}`)).data }

// 用户资料与密码
export async function getUserProfile(): Promise<UserResponse> { return (await apiClient.get<UserResponse>('/auth/me')).data }
export async function updateUserProfile(payload: { display_name: string }): Promise<UserResponse> { return (await apiClient.patch<UserResponse>('/auth/me', payload)).data }
export async function changePassword(payload: { current_password: string; new_password: string }): Promise<{ message: string }> { return (await apiClient.post<{ message: string }>('/auth/password', payload)).data }
export async function logoutApi(): Promise<{ message: string }> { return (await apiClient.post<{ message: string }>('/auth/logout')).data }
