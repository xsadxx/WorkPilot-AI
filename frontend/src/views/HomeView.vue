<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { fetchHealth, logoutApi, type HealthResponse } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()
const health = ref<HealthResponse | null>(null)
const loading = ref(true)
async function loadHealth() {
  loading.value = true
  try { health.value = await fetchHealth() }
  catch { ElMessage.error('无法连接后端服务，请确认 FastAPI 已启动') }
  finally { loading.value = false }
}
onMounted(loadHealth)
async function signOut() {
  try { await logoutApi() } catch { /* 忽略后端错误 */ }
  auth.logout()
  router.push('/login')
}
</script>

<template>
  <div class="shell">
    <aside class="sidebar">
      <div class="brand"><span class="brand-mark">W</span><span>WorkPilot AI</span></div>
      <nav class="nav-list" aria-label="主导航">
        <router-link class="nav-item active" to="/"><span>⌂</span>工作台</router-link>
        <router-link class="nav-item" to="/assistant"><span>✦</span>AI 助手</router-link>
        <router-link class="nav-item" to="/agents"><span>◈</span>智能体</router-link>
        <a v-for="item in ['▣ 知识库', '⌘ 工作流', '✓ 任务管理']" :key="item" class="nav-item" href="#"><span>{{ item.slice(0, 1) }}</span>{{ item.slice(2) }}</a>
        <router-link class="nav-item" to="/models"><span>◎</span>模型中心</router-link>
      </nav>
      <div class="sidebar-footer"><router-link class="nav-item" to="/settings"><span>⚙</span>个人设置</router-link></div>
    </aside>
    <main class="main-content">
      <header class="topbar"><div><p class="eyebrow">{{ auth.workspace?.name || 'PERSONAL WORKSPACE' }}</p><h1>早上好，{{ auth.user?.display_name || '开始今天的工作吧' }}</h1></div><div class="topbar-actions"><div class="avatar">{{ (auth.user?.display_name || 'P').slice(0, 1) }}</div><button class="logout-button" @click="signOut">退出</button></div></header>
      <section class="hero-card"><div><p class="eyebrow light">WORKPILOT AI</p><h2>你的个人 AI 工作伙伴</h2><p>把重复工作交给智能体，把重要知识留在自己的工作空间。</p><button class="primary-button">开始探索 AI 助手 <span>→</span></button></div><div class="hero-orbit"><div class="orbit-ring ring-one"></div><div class="orbit-ring ring-two"></div><div class="orbit-core">✦</div></div></section>
      <section class="section-heading"><div><p class="eyebrow">SYSTEM STATUS</p><h2>工作台概览</h2></div><button class="ghost-button" @click="loadHealth">刷新状态</button></section>
      <section class="stats-grid"><div v-for="stat in [{icon:'✦', color:'purple', label:'AI 对话', hint:'准备开始第一段对话'}, {icon:'◈', color:'blue', label:'智能体', hint:'创建你的专属助手'}, {icon:'▣', color:'orange', label:'知识文档', hint:'建立个人知识库'}, {icon:'✓', color:'green', label:'待办任务', hint:'今日暂无待办'}]" :key="stat.label" class="stat-card"><span class="stat-icon" :class="stat.color">{{ stat.icon }}</span><div><span class="stat-label">{{ stat.label }}</span><strong>0</strong><small>{{ stat.hint }}</small></div></div></section>
      <section class="bottom-grid"><div class="panel"><div class="panel-heading"><div><p class="eyebrow">INFRASTRUCTURE</p><h3>服务连接状态</h3></div><span class="status-pill" :class="health?.status === 'ok' ? 'success' : 'warning'">{{ loading ? '检查中' : health?.status === 'ok' ? '全部正常' : '部分离线' }}</span></div><div v-if="loading" class="empty-state">正在检查服务连接…</div><div v-else-if="health" class="service-list"><div v-for="(dependency, name) in health.dependencies" :key="name" class="service-row"><span class="service-dot" :class="{ online: dependency.ok }"></span><span class="service-name">{{ String(name).toUpperCase() }}</span><span class="service-detail">{{ dependency.ok ? '已连接' : '未连接' }}</span><span class="service-state" :class="{ online: dependency.ok }">{{ dependency.ok ? 'ONLINE' : 'OFFLINE' }}</span></div></div></div><div class="panel tips-panel"><p class="eyebrow">QUICK START</p><h3>三步开始使用</h3><div v-for="(tip, index) in [['配置基础设施','启动 Docker Compose 服务'], ['连接模型服务','在模型中心配置 API'], ['创建第一个智能体','让 AI 帮你完成工作']]" :key="tip[0]" class="tip"><span>0{{ index + 1 }}</span><div><strong>{{ tip[0] }}</strong><p>{{ tip[1] }}</p></div></div></div></section>
    </main>
  </div>
</template>
