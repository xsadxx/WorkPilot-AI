import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import HomeView from '@/views/HomeView.vue'
import LoginView from '@/views/LoginView.vue'
import RegisterView from '@/views/RegisterView.vue'
import AssistantView from '@/views/AssistantView.vue'
import ModelCenterView from '@/views/ModelCenterView.vue'
import AgentCenterView from '@/views/AgentCenterView.vue'
import UserSettingsView from '@/views/UserSettingsView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: LoginView, meta: { public: true } },
    { path: '/register', name: 'register', component: RegisterView, meta: { public: true } },
    { path: '/assistant', name: 'assistant', component: AssistantView },
    { path: '/models', name: 'models', component: ModelCenterView },
    { path: '/agents', name: 'agents', component: AgentCenterView },
    { path: '/settings', name: 'settings', component: UserSettingsView },
    { path: '/', name: 'home', component: HomeView },
  ],
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  auth.hydrate()
  if (!to.meta.public && !auth.isAuthenticated) return { name: 'login' }
  if (to.meta.public && auth.isAuthenticated) return { name: 'home' }
})

export default router
