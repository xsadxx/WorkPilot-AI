<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getUserProfile, updateUserProfile, changePassword, logoutApi } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

// 资料编辑
const profileForm = ref({ display_name: '' })
const profileLoading = ref(false)
const profileSaving = ref(false)

// 密码修改
const passwordForm = ref({ current_password: '', new_password: '', confirm_password: '' })
const passwordSaving = ref(false)

async function loadProfile() {
  profileLoading.value = true
  try {
    const user = await getUserProfile()
    profileForm.value.display_name = user.display_name || ''
  } catch {
    ElMessage.error('无法加载用户资料')
  } finally {
    profileLoading.value = false
  }
}

async function saveProfile() {
  if (!profileForm.value.display_name.trim()) {
    ElMessage.warning('显示名称不能为空')
    return
  }
  profileSaving.value = true
  try {
    const updated = await updateUserProfile({ display_name: profileForm.value.display_name.trim() })
    // 同步更新 auth store 和 localStorage
    auth.user = updated
    localStorage.setItem('workpilot_user', JSON.stringify(updated))
    ElMessage.success('资料已更新')
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '更新失败')
  } finally {
    profileSaving.value = false
  }
}

async function savePassword() {
  const { current_password, new_password, confirm_password } = passwordForm.value
  if (!current_password || !new_password || !confirm_password) {
    ElMessage.warning('请填写所有密码字段')
    return
  }
  if (new_password.length < 8) {
    ElMessage.warning('新密码至少 8 个字符')
    return
  }
  if (new_password !== confirm_password) {
    ElMessage.warning('两次输入的新密码不一致')
    return
  }
  passwordSaving.value = true
  try {
    await changePassword({ current_password, new_password })
    ElMessage.success('密码修改成功，请重新登录')
    // 清空表单
    passwordForm.value = { current_password: '', new_password: '', confirm_password: '' }
    // 退出登录跳转
    doLogout()
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '密码修改失败')
  } finally {
    passwordSaving.value = false
  }
}

async function doLogout() {
  try {
    await logoutApi()
  } catch {
    // 即使后端报错也继续前端清理
  }
  auth.logout()
  router.push('/login')
}

async function confirmLogout() {
  try {
    await ElMessageBox.confirm('确定要退出登录吗？', '退出确认', { type: 'warning', confirmButtonText: '退出', cancelButtonText: '取消' })
    doLogout()
  } catch {
    // 用户取消
  }
}

onMounted(loadProfile)
</script>

<template>
  <div class="settings-page user-settings-page">
    <div class="settings-header">
      <div>
        <p class="eyebrow">USER SETTINGS</p>
        <h1>个人设置</h1>
        <p>管理你的账户资料与安全设置。</p>
      </div>
      <router-link class="back-link" to="/">← 返回工作台</router-link>
    </div>

    <div class="settings-layout">
      <!-- 资料编辑 -->
      <section class="panel">
        <p class="eyebrow">PROFILE</p>
        <h2>个人资料</h2>
        <el-form v-loading="profileLoading" label-width="100px">
          <el-form-item label="邮箱">
            <el-input :model-value="auth.user?.email" disabled />
          </el-form-item>
          <el-form-item label="显示名称">
            <el-input v-model="profileForm.display_name" placeholder="输入你的显示名称" />
          </el-form-item>
          <el-form-item label="注册时间">
            <el-input :model-value="auth.user?.created_at ? new Date(auth.user.created_at).toLocaleString() : ''" disabled />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :loading="profileSaving" @click="saveProfile">保存资料</el-button>
          </el-form-item>
        </el-form>
      </section>

      <!-- 修改密码 -->
      <section class="panel">
        <p class="eyebrow">SECURITY</p>
        <h2>修改密码</h2>
        <el-form label-width="100px">
          <el-form-item label="当前密码">
            <el-input v-model="passwordForm.current_password" type="password" show-password placeholder="输入当前密码" />
          </el-form-item>
          <el-form-item label="新密码">
            <el-input v-model="passwordForm.new_password" type="password" show-password placeholder="至少 8 个字符" />
          </el-form-item>
          <el-form-item label="确认新密码">
            <el-input v-model="passwordForm.confirm_password" type="password" show-password placeholder="再次输入新密码" />
          </el-form-item>
          <el-form-item>
            <el-button type="warning" :loading="passwordSaving" @click="savePassword">修改密码</el-button>
          </el-form-item>
        </el-form>
      </section>

      <!-- 退出登录 -->
      <section class="panel danger-zone">
        <p class="eyebrow">DANGER ZONE</p>
        <h2>退出登录</h2>
        <p>退出后将清除本地登录状态，需要重新登录才能继续使用。</p>
        <el-button type="danger" @click="confirmLogout">退出登录</el-button>
      </section>
    </div>
  </div>
</template>

<style scoped>
.settings-layout {
  max-width: 720px;
  display: flex;
  flex-direction: column;
  gap: 24px;
}
.danger-zone {
  border-color: var(--el-color-danger-light-7);
}
</style>
