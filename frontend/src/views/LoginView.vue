<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'

const router = useRouter(); const auth = useAuthStore(); const email = ref(''); const password = ref(''); const loading = ref(false)
async function submit() {
  if (!email.value || !password.value) return ElMessage.warning('请输入邮箱和密码')
  loading.value = true
  try { await auth.login(email.value, password.value); await router.push('/') } catch (error: any) { ElMessage.error(error?.response?.data?.detail || '登录失败，请检查邮箱和密码') } finally { loading.value = false }
}
</script>

<template>
  <main class="auth-page"><section class="auth-brand"><div class="brand"><span class="brand-mark">W</span><span>WorkPilot AI</span></div><div class="auth-slogan"><p class="eyebrow light">PERSONAL AI WORKSPACE</p><h1>把工作交给<br /><em>更聪明的伙伴</em></h1><p>集中管理对话、知识、任务和智能体，让每一天都更高效。</p></div></section><section class="auth-card"><p class="eyebrow">WELCOME BACK</p><h2>登录你的工作空间</h2><p class="auth-muted">继续使用 WorkPilot AI</p><el-form @submit.prevent="submit"><el-form-item label="邮箱"><el-input v-model="email" type="email" placeholder="you@example.com" /></el-form-item><el-form-item label="密码"><el-input v-model="password" type="password" show-password placeholder="至少 8 位字符" @keyup.enter="submit" /></el-form-item><el-button class="auth-submit" type="primary" :loading="loading" @click="submit">登录</el-button></el-form><p class="auth-switch">还没有账户？<router-link to="/register">创建个人账户</router-link></p></section></main>
</template>
