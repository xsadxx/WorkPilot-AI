<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'

const router = useRouter(); const auth = useAuthStore(); const displayName = ref(''); const email = ref(''); const password = ref(''); const confirmPassword = ref(''); const loading = ref(false)
async function submit() {
  if (!displayName.value || !email.value || !password.value) return ElMessage.warning('请完整填写表单')
  if (password.value.length < 8) return ElMessage.warning('密码至少需要 8 位字符')
  if (password.value !== confirmPassword.value) return ElMessage.warning('两次输入的密码不一致')
  loading.value = true
  try { await auth.register(email.value, password.value, displayName.value); await router.push('/') } catch (error: any) { ElMessage.error(error?.response?.data?.detail || '注册失败，请稍后重试') } finally { loading.value = false }
}
</script>

<template>
  <main class="auth-page"><section class="auth-brand"><div class="brand"><span class="brand-mark">W</span><span>WorkPilot AI</span></div><div class="auth-slogan"><p class="eyebrow light">START YOUR WORKSPACE</p><h1>建立你的<br /><em>个人工作中枢</em></h1><p>注册后会自动创建专属 Workspace，所有数据从第一天开始隔离保护。</p></div></section><section class="auth-card"><p class="eyebrow">GET STARTED</p><h2>创建个人账户</h2><p class="auth-muted">马上开始组织你的 AI 工作流</p><el-form @submit.prevent="submit"><el-form-item label="称呼"><el-input v-model="displayName" placeholder="例如：张三" /></el-form-item><el-form-item label="邮箱"><el-input v-model="email" type="email" placeholder="you@example.com" /></el-form-item><el-form-item label="密码"><el-input v-model="password" type="password" show-password placeholder="至少 8 位字符" /></el-form-item><el-form-item label="确认密码"><el-input v-model="confirmPassword" type="password" show-password placeholder="再次输入密码" @keyup.enter="submit" /></el-form-item><el-button class="auth-submit" type="primary" :loading="loading" @click="submit">创建账户</el-button></el-form><p class="auth-switch">已有账户？<router-link to="/login">返回登录</router-link></p></section></main>
</template>
