<template>
  <section class="acl-panel" :class="{ 'acl-panel-compact': compact }">
    <header class="acl-header">
      <div>
        <h3>{{ title }}</h3>
        <p class="acl-hint">
          规则按「拒绝优先」生效；目录规则会自动继承到子目录和文档。
        </p>
      </div>
      <n-button size="small" :loading="loading" @click="reload">刷新</n-button>
    </header>

    <n-alert v-if="error" type="error" :show-icon="false" class="acl-alert">{{ error }}</n-alert>
    <n-alert v-if="notice" type="success" :show-icon="false" class="acl-alert">{{ notice }}</n-alert>

    <n-spin :show="loading">
      <div class="acl-grid">
        <div class="acl-card acl-rules-card">
          <h4>生效规则</h4>
          <div class="acl-scroll acl-rules-scroll">
            <div v-if="!bindings.length" class="acl-empty">暂无规则，当前使用租户默认策略。</div>
            <table v-else class="acl-table">
              <thead>
                <tr>
                  <th>来源</th>
                  <th>主体</th>
                  <th>权限</th>
                  <th>效果</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="binding in bindings" :key="binding.id">
                  <td>
                    <span class="acl-source">{{ sourceLabel(binding) }}</span>
                    <n-tag v-if="binding.inherited" size="tiny" type="info" class="acl-tag">继承</n-tag>
                  </td>
                  <td>{{ subjectLabel(binding.subjectType, binding.subjectId) }}</td>
                  <td>{{ permissionLabel(binding.permission) }}</td>
                  <td>
                    <n-tag size="tiny" :type="binding.effect === 'deny' ? 'error' : 'success'">
                      {{ binding.effect === 'deny' ? '拒绝' : '允许' }}
                    </n-tag>
                  </td>
                  <td class="acl-actions">
                    <n-button
                      v-if="!binding.inherited"
                      size="tiny"
                      quaternary
                      type="error"
                      @click="removeBinding(binding)"
                    >
                      删除
                    </n-button>
                    <span v-else class="acl-muted">在上级目录维护</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div class="acl-card acl-add-card">
          <h4>新增规则</h4>
          <div class="acl-form">
            <label>主体类型</label>
            <n-select v-model:value="form.subjectType" :options="subjectTypeOptions" size="small" />
            <template v-if="form.subjectType !== 'everyone'">
              <label>主体</label>
              <n-select
                v-model:value="form.subjectIds"
                :options="formSubjectOptions"
                multiple
                filterable
                clearable
                size="small"
                placeholder="可多选"
              />
            </template>
            <label>权限</label>
            <n-select v-model:value="form.permission" :options="permissionOptions" size="small" />
            <label>效果</label>
            <n-select v-model:value="form.effect" :options="effectOptions" size="small" />
            <n-button
              type="primary"
              size="small"
              :loading="submitting"
              :disabled="form.subjectType !== 'everyone' && !form.subjectIds.length"
              @click="addBinding"
            >
              添加规则
            </n-button>
          </div>
        </div>

        <div class="acl-card acl-preview-card">
          <h4>生效权限预览</h4>
          <div class="acl-form">
            <label>主体类型</label>
            <n-select v-model:value="preview.subjectType" :options="subjectTypeOptions" size="small" />
            <template v-if="preview.subjectType !== 'everyone'">
              <label>主体</label>
              <n-select
                v-model:value="preview.subjectIds"
                :options="previewSubjectOptions"
                multiple
                filterable
                clearable
                size="small"
                placeholder="可多选"
              />
            </template>
            <label>操作</label>
            <n-select v-model:value="preview.action" :options="permissionOptions" size="small" />
            <n-button
              size="small"
              :loading="previewing"
              :disabled="preview.subjectType !== 'everyone' && !preview.subjectIds.length"
              @click="runPreview"
            >
              预览
            </n-button>
          </div>
          <div v-if="previewResults.length" class="acl-preview-results">
            <n-alert
              v-for="item in previewResults"
              :key="`${item.subjectType}:${item.subjectId}`"
              class="acl-preview-result"
              :type="item.allowed ? 'success' : 'error'"
              :show-icon="false"
            >
              <strong>{{ subjectLabel(item.subjectType, item.subjectId) }}</strong>：
              {{ item.allowed ? '允许访问' : '拒绝访问' }}（{{ previewReasonLabel(item.reason) }}）
            </n-alert>
          </div>
        </div>
      </div>

      <div class="acl-card acl-field-card">
        <header class="acl-subheader">
          <div>
            <h4>字段级脱敏规则</h4>
            <p class="acl-hint">例如：订单金额仅指定角色可见，其他主体在检索和分块视图中看到脱敏文本。</p>
          </div>
          <n-button size="tiny" @click="fieldFormVisible = !fieldFormVisible">
            {{ fieldFormVisible ? '收起' : '新增脱敏规则' }}
          </n-button>
        </header>

        <div v-if="fieldFormVisible" class="acl-form acl-field-form">
          <label>名称</label>
          <n-input v-model:value="fieldForm.name" size="small" placeholder="例如：订单金额" />
          <label>正则</label>
          <n-input
            v-model:value="fieldForm.regex"
            size="small"
            placeholder="例如：订单金额[:：]\\s*[0-9,]+"
          />
          <label>替换文本</label>
          <n-input v-model:value="fieldForm.replacement" size="small" placeholder="[已脱敏]" />
          <label>可见主体类型</label>
          <n-select v-model:value="fieldForm.subjectType" :options="subjectTypeOptions" size="small" />
          <template v-if="fieldForm.subjectType !== 'everyone'">
            <label>可见主体</label>
            <n-select
              v-model:value="fieldForm.subjectIds"
              :options="fieldSubjectOptions"
              multiple
              filterable
              clearable
              size="small"
              placeholder="可多选"
            />
          </template>
          <n-button
            type="primary"
            size="small"
            :loading="fieldSubmitting"
            :disabled="!fieldForm.name || !fieldForm.regex || (fieldForm.subjectType !== 'everyone' && !fieldForm.subjectIds.length)"
            @click="addFieldPolicy"
          >
            保存脱敏规则
          </n-button>
        </div>

        <div class="acl-scroll acl-field-scroll">
          <div v-if="!fieldPolicies.length" class="acl-empty">暂无字段脱敏规则。</div>
          <table v-else class="acl-table">
            <thead>
              <tr>
                <th>名称</th>
                <th>匹配</th>
                <th>可见主体</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="policy in fieldPolicies" :key="policy.id">
                <td>{{ policy.name }}</td>
                <td class="acl-code">{{ policy.patterns.map((item) => item.regex).join(' / ') }}</td>
                <td>
                  <span v-if="!policy.visibleTo.length">仅规则管理员</span>
                  <span v-else>
                    {{ policy.visibleTo.map((item) => subjectLabel(item.subjectType, item.subjectId)).join('、') }}
                  </span>
                </td>
                <td class="acl-actions">
                  <n-button size="tiny" quaternary type="error" @click="removeFieldPolicy(policy)">
                    删除
                  </n-button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </n-spin>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { NAlert, NButton, NInput, NSelect, NSpin, NTag } from 'naive-ui'
import {
  createBinding,
  createFieldPolicy,
  deleteBinding,
  deleteFieldPolicy,
  fetchBindings,
  fetchFieldPolicies,
  fetchSubjects,
  previewEffectivePermission,
  type AclBinding,
  type AclEffect,
  type AclPermission,
  type AclSubjects,
  type FieldPolicy,
  type ResourceType,
  type SubjectType,
} from './api'

const props = defineProps<{
  resourceType: ResourceType
  resourceId: string
  resourceName?: string
  compact?: boolean
}>()

const loading = ref(false)
const submitting = ref(false)
const previewing = ref(false)
const fieldSubmitting = ref(false)
const fieldFormVisible = ref(false)
const error = ref('')
const notice = ref('')
const bindings = ref<AclBinding[]>([])
const fieldPolicies = ref<FieldPolicy[]>([])
const subjects = ref<AclSubjects>({ departments: [], roles: [], users: [], adminRoles: [] })
type PreviewItem = {
  subjectType: SubjectType
  subjectId: string
  allowed: boolean
  reason: string
}
const previewResults = ref<PreviewItem[]>([])

const form = reactive({
  subjectType: 'department' as SubjectType,
  subjectIds: [] as string[],
  permission: 'view' as AclPermission,
  effect: 'allow' as AclEffect,
})

const preview = reactive({
  subjectType: 'department' as SubjectType,
  subjectIds: [] as string[],
  action: 'view' as AclPermission,
})

const fieldForm = reactive({
  name: '',
  regex: '',
  replacement: '[已脱敏]',
  subjectType: 'role' as SubjectType,
  subjectIds: [] as string[],
})

const title = computed(() => props.resourceType === 'directory'
  ? `目录权限 · ${props.resourceName || props.resourceId}`
  : '文档权限')

const subjectTypeOptions = [
  { label: '所有人', value: 'everyone' },
  { label: '部门', value: 'department' },
  { label: '岗位角色', value: 'role' },
  { label: '用户', value: 'user' },
  { label: '管理员角色', value: 'admin_role' },
]

const permissionOptions = [
  { label: '查看', value: 'view' },
  { label: '下载', value: 'download' },
  { label: '管理', value: 'manage' },
]

const effectOptions = [
  { label: '允许', value: 'allow' },
  { label: '拒绝', value: 'deny' },
]

function optionsFor(subjectType: SubjectType) {
  if (subjectType === 'department') {
    return subjects.value.departments.map((item) => ({
      label: [...(item.pathNames || []), item.name || ''].filter(Boolean).join(' / '),
      value: item.id,
    }))
  }
  if (subjectType === 'role') {
    return subjects.value.roles.map((item) => ({ label: item.name || item.id, value: item.id }))
  }
  if (subjectType === 'user') {
    return subjects.value.users.map((item) => ({
      label: [item.name || item.loginName || item.id, item.orgName].filter(Boolean).join(' · '),
      value: item.id,
    }))
  }
  if (subjectType === 'admin_role') {
    return subjects.value.adminRoles.map((item) => ({ label: item, value: item }))
  }
  return []
}

const formSubjectOptions = computed(() => optionsFor(form.subjectType))
const previewSubjectOptions = computed(() => optionsFor(preview.subjectType))
const fieldSubjectOptions = computed(() => optionsFor(fieldForm.subjectType))

watch(() => form.subjectType, () => { form.subjectIds = [] })
watch(() => preview.subjectType, () => {
  preview.subjectIds = []
  previewResults.value = []
})
watch(() => preview.action, () => {
  previewResults.value = []
})
watch(() => fieldForm.subjectType, () => { fieldForm.subjectIds = [] })

function subjectLabel(subjectType: SubjectType, subjectId: string): string {
  if (subjectType === 'everyone') return '所有人'
  const option = optionsFor(subjectType).find((item) => item.value === subjectId)
  return option?.label || subjectId
}

function sourceLabel(binding: AclBinding): string {
  if (!binding.inherited) return props.resourceType === 'directory' ? '当前目录' : '当前文档'
  return binding.sourceResourceName || '上级目录'
}

function permissionLabel(permission: AclPermission): string {
  return permissionOptions.find((item) => item.value === permission)?.label || permission
}

function previewReasonLabel(reason: string): string {
  const mapping: Record<string, string> = {
    superuser: '超级管理员',
    admin_full_access: '管理员全量访问',
    tenant_default: '租户默认策略',
    explicit_allow: '显式允许',
    explicit_deny: '显式拒绝',
    no_matching_allow: '无匹配允许规则',
  }
  return mapping[reason] || reason
}

async function reload() {
  if (!props.resourceId) return
  loading.value = true
  error.value = ''
  try {
    const [bindingRows, subjectData, policyRows] = await Promise.all([
      fetchBindings(props.resourceType, props.resourceId, true),
      fetchSubjects(),
      fetchFieldPolicies(),
    ])
    bindings.value = bindingRows
    subjects.value = subjectData
    fieldPolicies.value = policyRows
  } catch (err: any) {
    error.value = err?.response?.data?.detail || err?.message || '加载权限规则失败'
  } finally {
    loading.value = false
  }
}

async function addBinding() {
  const subjectIds = form.subjectType === 'everyone' ? [''] : [...form.subjectIds]
  if (!subjectIds.length) {
    error.value = '请选择主体'
    return
  }
  submitting.value = true
  error.value = ''
  notice.value = ''
  let failureMessage = ''
  try {
    const results = await Promise.allSettled(
      subjectIds.map((subjectId) => createBinding({
        resourceType: props.resourceType,
        resourceId: props.resourceId,
        subjectType: form.subjectType,
        subjectId,
        permission: form.permission,
        effect: form.effect,
      })),
    )
    const succeeded = results.filter((item) => item.status === 'fulfilled').length
    const failed = results.filter(
      (item): item is PromiseRejectedResult => item.status === 'rejected',
    )
    if (succeeded) {
      notice.value = subjectIds.length > 1 ? `已保存 ${succeeded} 条规则` : '规则已保存'
    }
    if (failed.length) {
      const detail = failed[0]?.reason?.response?.data?.detail
      failureMessage = failed.length === subjectIds.length
        ? (detail || '保存规则失败')
        : `${failed.length} 条规则保存失败（可能已存在）${detail ? `：${detail}` : ''}`
    }
    form.subjectIds = []
    await reload()
  } catch (err: any) {
    failureMessage = err?.response?.data?.detail || err?.message || '保存规则失败'
  } finally {
    submitting.value = false
  }
  if (failureMessage) {
    error.value = failureMessage
  }
}

async function removeBinding(binding: AclBinding) {
  error.value = ''
  try {
    await deleteBinding(binding.id)
    notice.value = '规则已删除'
    await reload()
  } catch (err: any) {
    error.value = err?.response?.data?.detail || err?.message || '删除规则失败'
  }
}

async function runPreview() {
  const subjectType = preview.subjectType
  const subjectIds = subjectType === 'everyone' ? [''] : [...preview.subjectIds]
  if (!subjectIds.length) {
    error.value = '请选择主体'
    return
  }
  previewing.value = true
  error.value = ''
  try {
    const results = await Promise.all(
      subjectIds.map(async (subjectId) => {
        const result = await previewEffectivePermission({
          resourceType: props.resourceType,
          resourceId: props.resourceId,
          subjectType,
          subjectId,
          action: preview.action,
        })
        return {
          subjectType,
          subjectId,
          allowed: result.allowed,
          reason: result.reason,
        }
      }),
    )
    previewResults.value = results
  } catch (err: any) {
    previewResults.value = []
    error.value = err?.response?.data?.detail || err?.message || '权限预览失败'
  } finally {
    previewing.value = false
  }
}

async function addFieldPolicy() {
  const subjectType = fieldForm.subjectType
  const subjectIds = subjectType === 'everyone' ? [''] : [...fieldForm.subjectIds]
  if (!subjectIds.length) {
    error.value = '请选择可见主体'
    return
  }
  fieldSubmitting.value = true
  error.value = ''
  try {
    await createFieldPolicy({
      name: fieldForm.name,
      enabled: true,
      resourceType: 'all',
      resourceId: '',
      patterns: [{ name: fieldForm.name, regex: fieldForm.regex }],
      replacement: fieldForm.replacement || '[已脱敏]',
      visibleTo: subjectIds.map((subjectId) => ({ subjectType, subjectId })),
    })
    fieldForm.name = ''
    fieldForm.regex = ''
    fieldForm.subjectIds = []
    notice.value = '脱敏规则已保存'
    await reload()
  } catch (err: any) {
    error.value = err?.response?.data?.detail || err?.message || '保存脱敏规则失败'
  } finally {
    fieldSubmitting.value = false
  }
}

async function removeFieldPolicy(policy: FieldPolicy) {
  try {
    await deleteFieldPolicy(policy.id)
    notice.value = '脱敏规则已删除'
    await reload()
  } catch (err: any) {
    error.value = err?.response?.data?.detail || err?.message || '删除脱敏规则失败'
  }
}

watch(() => [props.resourceType, props.resourceId], reload)
onMounted(reload)
</script>

<style scoped>
.acl-panel { --acl-gap: 12px; display: flex; flex-direction: column; gap: var(--acl-gap); min-width: 0; max-width: 100%; container-type: inline-size; }
.acl-header, .acl-subheader { display: flex; align-items: flex-start; justify-content: space-between; gap: var(--acl-gap); }
.acl-header h3, .acl-card h4 { margin: 0 0 4px; }
.acl-hint { margin: 0; color: #667085; font-size: 12px; line-height: 1.5; }
.acl-alert { margin-bottom: 0; }
.acl-grid { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(220px, 1fr); gap: var(--acl-gap); }
.acl-add-card { order: 1; }
.acl-preview-card { order: 2; }
.acl-rules-card { order: 3; grid-column: 1 / -1; }
.acl-card { border: 1px solid #e5e7eb; border-radius: 10px; padding: 12px; background: #fff; min-width: 0; }
.acl-field-card { grid-column: 1 / -1; margin-top: var(--acl-gap); }
.acl-empty { color: #98a2b3; font-size: 12px; padding: 8px 0; }
.acl-scroll { overflow: auto; min-width: 0; scrollbar-width: thin; scrollbar-color: #d0d5dd transparent; }
.acl-rules-scroll { max-height: 320px; }
.acl-field-scroll { max-height: 260px; }
.acl-scroll::-webkit-scrollbar { width: 8px; height: 8px; }
.acl-scroll::-webkit-scrollbar-thumb { background: #d0d5dd; border-radius: 4px; }
.acl-scroll::-webkit-scrollbar-track { background: transparent; }
.acl-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.acl-table th, .acl-table td { border-bottom: 1px solid #f0f1f3; padding: 7px 6px; text-align: left; vertical-align: top; }
.acl-table th { color: #667085; font-weight: 500; }
.acl-scroll .acl-table thead th { position: sticky; top: 0; z-index: 1; background: #fff; }
.acl-source { margin-right: 6px; }
.acl-tag { margin-left: 4px; }
.acl-actions { white-space: nowrap; text-align: right; }
.acl-muted { color: #98a2b3; font-size: 11px; }
.acl-code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; word-break: break-all; }
.acl-form { display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: 8px 10px; align-items: center; }
.acl-form label { color: #475467; font-size: 12px; white-space: nowrap; }
.acl-form :deep(.n-select), .acl-form :deep(.n-input) { min-width: 0; width: 100%; }
.acl-form :deep(.n-button) { grid-column: 2; justify-self: start; }
.acl-field-form { margin-bottom: var(--acl-gap); }
.acl-preview-results { display: flex; flex-direction: column; gap: 8px; margin-top: 10px; }
.acl-preview-result { margin-top: 0; }
@container (max-width: 700px) {
  .acl-grid { grid-template-columns: minmax(0, 1fr); }
}
.acl-panel-compact .acl-grid { grid-template-columns: minmax(0, 1fr); }
@media (max-width: 760px) { .acl-grid { grid-template-columns: 1fr; } }
</style>
