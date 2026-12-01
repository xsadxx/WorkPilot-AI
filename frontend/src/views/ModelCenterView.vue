<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { createModel, deleteModel, listModels, testModelConnection, updateModel, type ModelConfigResponse } from '@/api/client'

const models = ref<ModelConfigResponse[]>([])
const loading = ref(false)
const saving = ref(false)
const testing = ref<string | null>(null)
const form = ref({ name: '我的模型', model_name: '', base_url: 'https://api.openai.com/v1', api_key: '' })

async function load() { loading.value = true; try { models.value = await listModels() } catch { ElMessage.error('无法加载模型配置') } finally { loading.value = false } }
async function save() { if (!form.value.model_name || !form.value.api_key) return ElMessage.warning('请填写模型名称和 API Key'); saving.value = true; try { await createModel({ ...form.value, is_default: models.value.length === 0 }); form.value.api_key = ''; await load(); ElMessage.success('模型配置已保存') } catch (error: any) { ElMessage.error(error?.response?.data?.detail || '保存失败') } finally { saving.value = false } }
async function remove(model: ModelConfigResponse) { try { await ElMessageBox.confirm(`确定删除模型配置"${model.name}"吗？`, '确认删除', { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }); await deleteModel(model.id); await load(); ElMessage.success('模型配置已删除') } catch (error: any) { if (error !== 'cancel' && error !== 'close') ElMessage.error(error?.response?.data?.detail || '删除失败') } }

async function toggleEnabled(model: ModelConfigResponse) {
  try {
    await updateModel(model.id, { is_enabled: !model.is_enabled })
    await load()
    ElMessage.success(model.is_enabled ? '模型已停用' : '模型已启用')
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '操作失败')
  }
}

async function setDefault(model: ModelConfigResponse) {
  if (model.is_default) return
  try {
    await updateModel(model.id, { is_default: true })
    await load()
    ElMessage.success('已设为默认模型')
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '操作失败')
  }
}

async function testConnection(model: ModelConfigResponse) {
  testing.value = model.id
  try {
    const result = await testModelConnection(model.id)
    ElMessage.success(`连接成功：${result.model}`)
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '连接测试失败')
  } finally {
    testing.value = null
  }
}

onMounted(load)
</script>

<template>
  <main class="settings-page">
    <header class="settings-header">
      <div>
        <p class="eyebrow">MODEL CENTER</p>
        <h1>模型中心</h1>
        <p>API Key 只会加密存储，前端仅显示脱敏结果。</p>
      </div>
      <router-link class="ghost-button" to="/assistant">返回 AI 助手</router-link>
    </header>
    
    <section class="model-layout">
      <div class="panel model-form">
        <p class="eyebrow">ADD PROVIDER</p>
        <h2>添加 OpenAI 兼容模型</h2>
        <el-form>
          <el-form-item label="配置名称">
            <el-input v-model="form.name" />
          </el-form-item>
          <el-form-item label="模型名称">
            <el-input v-model="form.model_name" placeholder="例如：gpt-4o-mini" />
          </el-form-item>
          <el-form-item label="API Base URL">
            <el-input v-model="form.base_url" />
          </el-form-item>
          <el-form-item label="API Key">
            <el-input v-model="form.api_key" type="password" show-password placeholder="不会明文返回" />
          </el-form-item>
          <el-button type="primary" :loading="saving" @click="save">保存配置</el-button>
        </el-form>
      </div>
      
      <div class="panel model-list">
        <p class="eyebrow">CONNECTED MODELS</p>
        <h2>已配置模型</h2>
        <div v-if="loading" class="empty-state">加载中…</div>
        <div v-else-if="!models.length" class="empty-state">暂无模型配置</div>
        <div v-for="model in models" :key="model.id" class="model-row">
          <div>
            <strong>{{ model.name }}</strong>
            <small>{{ model.model_name }} · {{ model.base_url }}</small>
          </div>
          <span class="model-key">{{ model.api_key_masked }}</span>
          <span v-if="model.is_default" class="status-pill success">默认</span>
          <span v-if="!model.is_enabled" class="status-pill warning">已停用</span>
          <el-switch
            :model-value="model.is_enabled"
            @change="toggleEnabled(model)"
            active-text="启用"
            inactive-text="停用"
          />
          <el-button
            size="small"
            :loading="testing === model.id"
            :disabled="!model.is_enabled"
            @click="testConnection(model)"
          >
            测试连接
          </el-button>
          <el-button
            v-if="!model.is_default"
            size="small"
            @click="setDefault(model)"
          >
            设为默认
          </el-button>
          <el-button type="danger" link @click="remove(model)">删除</el-button>
        </div>
      </div>
    </section>
  </main>
</template>