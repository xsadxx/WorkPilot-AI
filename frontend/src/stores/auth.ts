import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { login as loginRequest, register as registerRequest, type AuthResponse, type UserResponse, type WorkspaceResponse } from '@/api/client'

const ACCESS_KEY = 'workpilot_access_token'
const REFRESH_KEY = 'workpilot_refresh_token'
const USER_KEY = 'workpilot_user'
const WORKSPACE_KEY = 'workpilot_workspace'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<UserResponse | null>(null)
  const workspace = ref<WorkspaceResponse | null>(null)
  const accessToken = ref(localStorage.getItem(ACCESS_KEY))
  const refreshToken = ref(localStorage.getItem(REFRESH_KEY))
  const isAuthenticated = computed(() => Boolean(accessToken.value && user.value))

  function applySession(session: AuthResponse) {
    user.value = session.user
    workspace.value = session.workspace
    accessToken.value = session.access_token
    refreshToken.value = session.refresh_token
    localStorage.setItem(ACCESS_KEY, session.access_token)
    localStorage.setItem(REFRESH_KEY, session.refresh_token)
    localStorage.setItem(USER_KEY, JSON.stringify(session.user))
    localStorage.setItem(WORKSPACE_KEY, JSON.stringify(session.workspace))
  }
  async function login(email: string, password: string) { applySession(await loginRequest(email, password)) }
  async function register(email: string, password: string, displayName: string) { applySession(await registerRequest(email, password, displayName)) }
  function hydrate() {
    accessToken.value = localStorage.getItem(ACCESS_KEY)
    refreshToken.value = localStorage.getItem(REFRESH_KEY)
    try {
      user.value = JSON.parse(localStorage.getItem(USER_KEY) || 'null')
      workspace.value = JSON.parse(localStorage.getItem(WORKSPACE_KEY) || 'null')
    } catch { logout() }
  }
  function logout() {
    user.value = null; workspace.value = null; accessToken.value = null; refreshToken.value = null
    localStorage.removeItem(ACCESS_KEY); localStorage.removeItem(REFRESH_KEY); localStorage.removeItem(USER_KEY); localStorage.removeItem(WORKSPACE_KEY)
  }

  return { user, workspace, accessToken, refreshToken, isAuthenticated, login, register, hydrate, logout }
})
