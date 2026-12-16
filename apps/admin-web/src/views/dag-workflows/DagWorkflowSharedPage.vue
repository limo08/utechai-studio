<template>
  <div class="shared-page">
    <div class="shared-head">
      <n-button secondary @click="router.push('/dag-workflows')">{{ t('dagWorkflows.sharedWorkflowBack') }}</n-button>
      <div class="shared-title">{{ data?.name || t('dagWorkflows.sharedWorkflow') }}</div>
      <div class="shared-actions" v-if="data">
        <n-tag size="small" :bordered="false">v{{ data.version }}</n-tag>
        <n-button type="primary" strong :loading="copying" @click="copyToMine">
          {{ t('dagWorkflows.sharedWorkflowCopyToMine') }}
        </n-button>
      </div>
    </div>

    <div v-if="loading" class="shared-state">
      <n-spin size="small" />
      <span>{{ t('dagWorkflows.sharedWorkflowLoading') }}</span>
    </div>
    <div v-else-if="error" class="shared-state shared-error">{{ error }}</div>
    <template v-else-if="data">
      <n-card class="shared-card" :bordered="false" size="large">
        <div class="shared-desc">{{ data.description || '—' }}</div>
        <div class="shared-when">{{ data.whenToUse || '—' }}</div>
        <div class="shared-meta">
          <span v-if="data.timeoutMs">{{ t('dagWorkflows.sharedWorkflowTimeout', { seconds: Math.round(data.timeoutMs / 1000) }) }}</span>
          <span v-if="data.updatedAt">{{ t('dagWorkflows.updatedAt') }} {{ dateText(data.updatedAt) }}</span>
          <span v-if="data.expiresAt">{{ t('dagWorkflows.shareLinkExpires', { time: dateText(data.expiresAt) }) }}</span>
        </div>
        <div class="shared-hint">{{ t('dagWorkflows.sharedWorkflowHint') }}</div>
      </n-card>

      <n-card class="shared-card" :bordered="false" size="large">
        <template #header>{{ t('dagWorkflows.sharedWorkflowNodes') }}（{{ data.graph?.nodes?.length || 0 }}）</template>
        <div class="shared-node-grid">
          <div v-for="node in data.graph?.nodes || []" :key="node.id" class="shared-node-item">
            <span class="shared-node-title">{{ node.title || node.id }}</span>
            <span class="shared-node-type">{{ node.type }}</span>
          </div>
        </div>
      </n-card>

      <n-card class="shared-card" :bordered="false" size="large">
        <template #header>{{ t('dagWorkflows.sharedWorkflowEdges') }}（{{ data.graph?.edges?.length || 0 }}）</template>
        <div v-if="!(data.graph?.edges?.length)" class="shared-empty">—</div>
        <div v-for="(edge, index) in data.graph?.edges || []" :key="`${edge.source}-${edge.target}-${index}`" class="shared-edge-row">
          <span>{{ nodeLabel(edge.source) }}</span>
          <span class="shared-edge-arrow">→</span>
          <span>{{ nodeLabel(edge.target) }}</span>
        </div>
      </n-card>
    </template>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useMessage } from 'naive-ui';
import { t } from '@/composables/i18n';
import {
  createDagWorkflow,
  getSharedDagWorkflow,
  type SharedDagWorkflow,
} from '@/api/dag-workflows';

const route = useRoute();
const router = useRouter();
const message = useMessage();
const loading = ref(false);
const copying = ref(false);
const error = ref('');
const data = ref<SharedDagWorkflow | null>(null);

function dateText(value?: string | null): string {
  if (!value) return '—';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString();
}

function nodeLabel(id: string): string {
  const node = data.value?.graph?.nodes?.find((item) => item.id === id);
  return node ? `${node.title || node.id} (${node.id})` : id;
}

async function load() {
  loading.value = true;
  error.value = '';
  try {
    data.value = await getSharedDagWorkflow(String(route.params.token || ''));
  } catch (err: any) {
    const detail = err?.response?.data?.detail;
    error.value = typeof detail === 'string' && detail
      ? detail
      : t('dagWorkflows.sharedWorkflowUnavailable');
  } finally {
    loading.value = false;
  }
}

async function copyToMine() {
  if (!data.value || copying.value) return;
  copying.value = true;
  try {
    const created = await createDagWorkflow({
      name: `${data.value.name || t('dagWorkflows.sharedWorkflow')} 副本`,
      description: data.value.description,
      whenToUse: data.value.whenToUse,
      timeoutMs: data.value.timeoutMs,
      graph: data.value.graph,
    });
    message.success(t('dagWorkflows.sharedWorkflowCopied'));
    router.push(`/dag-workflows/${created.id}/edit`);
  } catch (err: any) {
    const detail = err?.response?.data?.detail;
    message.error(typeof detail === 'string' && detail ? detail : t('dagWorkflows.actionFailed'));
  } finally {
    copying.value = false;
  }
}

onMounted(load);
</script>

<style scoped>
.shared-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-height: 100%;
}
.shared-head {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 6px 4px;
}
.shared-title {
  flex: 1;
  min-width: 0;
  color: #17233d;
  font-size: 20px;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.shared-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.shared-state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 320px;
  color: #86909c;
  font-size: 13px;
}
.shared-error {
  color: #d03050;
}
.shared-card {
  border: 1px solid #e6ebf5;
  border-radius: 12px;
  box-shadow: 0 4px 14px rgba(16, 38, 84, 0.04);
}
.shared-desc {
  color: #1d2129;
  font-size: 14px;
  line-height: 22px;
}
.shared-when {
  margin-top: 10px;
  color: #4e5969;
  font-size: 13px;
  line-height: 20px;
  white-space: pre-wrap;
}
.shared-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin-top: 14px;
  color: #86909c;
  font-size: 12px;
}
.shared-hint {
  margin-top: 12px;
  color: #86909c;
  font-size: 12px;
}
.shared-node-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 10px;
}
.shared-node-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 12px;
  border: 1px solid #e6ebf5;
  border-radius: 8px;
  background: #fafbfe;
}
.shared-node-title {
  color: #1d2129;
  font-size: 13px;
  font-weight: 600;
}
.shared-node-type {
  color: #86909c;
  font-size: 11px;
}
.shared-edge-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 0;
  color: #4e5969;
  font-size: 12px;
}
.shared-edge-arrow {
  color: #86909c;
}
.shared-empty {
  color: #86909c;
  font-size: 12px;
}
</style>
