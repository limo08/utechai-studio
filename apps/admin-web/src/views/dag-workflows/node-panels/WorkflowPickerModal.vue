<template>
  <n-modal :show="show" :mask-closable="true" @update:show="(value: boolean) => emit('update:show', value)">
    <div class="wf-picker-modal" @pointerdown.stop>
      <aside class="wf-picker-side">
        <div class="wf-picker-side-title">{{ t('dagWorkflows.npAddWorkflow') }}</div>
        <n-input v-model:value="keyword" size="small" :placeholder="t('dagWorkflows.npSearch')" class="wf-picker-search">
          <template #prefix>
            <svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="7" cy="7" r="4.5" /><path d="m10.5 10.5 3 3" /></svg>
          </template>
        </n-input>
        <button class="wf-picker-new" type="button">
          {{ t('dagWorkflows.npCreateWorkflow') }}
          <svg viewBox="0 0 12 12" width="11" height="11" fill="none" stroke="currentColor" stroke-width="1.5"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" /></svg>
        </button>
        <button class="wf-picker-source active" type="button">
          <span class="wf-picker-source-ico"><svg viewBox="0 0 16 16" width="12" height="12"><rect x="2.5" y="3" width="11" height="10" rx="1.5" fill="currentColor" /><path d="M5 6.5h6M5 9.5h4" stroke="#fff" stroke-width="1.2" /></svg></span>
          {{ t('dagWorkflows.npResourceWorkflow') }}
        </button>
      </aside>
      <main class="wf-picker-main">
        <div class="wf-picker-top">
          <div class="wf-picker-filters">
            <button type="button">{{ t('dagWorkflows.npType') }}: {{ t('dagWorkflows.npAll') }}<svg viewBox="0 0 12 12" width="10" height="10" fill="none" stroke="currentColor" stroke-width="1.4"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" /></svg></button>
            <button type="button">{{ t('dagWorkflows.npStatus') }}: {{ t('dagWorkflows.npPublished') }}<svg viewBox="0 0 12 12" width="10" height="10" fill="none" stroke="currentColor" stroke-width="1.4"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" /></svg></button>
          </div>
          <button class="wf-picker-close" type="button" @click="emit('update:show', false)">×</button>
        </div>
        <div class="wf-picker-list">
          <div v-for="workflow in filtered" :key="workflow.id" class="wf-picker-row">
            <span class="wf-picker-row-ico" :style="{ background: workflow.color }">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                <path d="M5 7h4v4H5zM15 13h4v4h-4zM9 9h2a2 2 0 0 1 2 2v4" />
              </svg>
            </span>
            <div class="wf-picker-row-copy">
              <div class="wf-picker-row-title">
                <span class="wf-name">{{ workflow.name }}</span>
                <span class="wf-check"><svg viewBox="0 0 12 12" width="12" height="12"><circle cx="6" cy="6" r="6" fill="#2fc25b" /><path d="m3.3 6.2 1.7 1.7 3.4-3.5" fill="none" stroke="#fff" stroke-width="1.2" stroke-linecap="round" /></svg></span>
                <span class="wf-published">{{ t('dagWorkflows.npPublished') }}</span>
              </div>
              <div class="wf-picker-row-desc">{{ workflow.description }}</div>
              <div class="wf-picker-row-tags">
                <span v-for="tag in workflow.tags" :key="tag" class="wf-tag">{{ tag }}</span>
              </div>
              <div class="wf-picker-row-date">{{ t('dagWorkflows.npPublishedAt') }} {{ workflow.date }}</div>
            </div>
            <button class="wf-picker-add" type="button" @click="selectWorkflow(workflow)">{{ t('dagWorkflows.npAdd') }}</button>
          </div>
          <div v-if="!filtered.length" class="wf-picker-empty">{{ t('dagWorkflows.npNoWorkflows') }}</div>
        </div>
      </main>
    </div>
  </n-modal>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { t } from '@/composables/i18n';
import { listDagWorkflows, type DagWorkflow } from '@/api/dag-workflows';

interface PickerWorkflow {
  id: string;
  slug: string;
  name: string;
  description: string;
  tags: string[];
  date: string;
  color: string;
  raw?: DagWorkflow;
}

const props = defineProps<{ show: boolean }>();
const emit = defineEmits<{
  (event: 'update:show', value: boolean): void;
  (event: 'select', workflow: PickerWorkflow): void;
}>();

const keyword = ref('');
const rows = ref<PickerWorkflow[]>([]);
const loaded = ref(false);
const colors = ['#1fb6a6', '#59c061', '#b25cff', '#7b61ff', '#59c061'];

function fallbackRows(): PickerWorkflow[] {
  return [
    { id: 'learn_english_1_914', slug: 'learn_english_1_914', name: 'learn_english_1_914', description: 'learn_english', tags: ['USER_INPUT', 'CONVERSATION_NAME'], date: '2025-11-25', color: '#1fb6a6' },
    { id: 'EDU_Book_Question_Answer_2_826_1_564', slug: 'EDU_Book_Question_Answer_2_826_1_564', name: 'EDU_Book_Question_Answer_2_826_1_564', description: '根据用户的问题进行分析，并结合课本知识点来解答问题，实现自由对话', tags: ['BOT_USER_INPUT'], date: '2025-11-11', color: '#59c061' },
    { id: 'EDU_Special_Training_2_036_1_411', slug: 'EDU_Special_Training_2_036_1_411', name: 'EDU_Special_Training_2_036_1_411', description: '错题专项训练,根据学生的错题，进行个性化训练，以便提高薄弱知识点', tags: ['BOT_USER_INPUT'], date: '2025-11-11', color: '#59c061' },
    { id: 'EDU_Classroom_Activities_2_446_1_606', slug: 'EDU_Classroom_Activities_2_446_1_606', name: 'EDU_Classroom_Activities_2_446_1_606', description: '根据课程大纲，生成适合当前数学知识点的课堂互动活动', tags: ['BOT_USER_INPUT'], date: '2025-11-11', color: '#59c061' },
    { id: 'FlashCard_Images_2_575_1_458', slug: 'FlashCard_Images_2_575_1_458', name: 'FlashCard_Images_2_575_1_458', description: '根据教学闪卡生成的内容设计图像', tags: ['BOT_USER_INPUT', 'BackContent', 'FrontContent', 'ImageUrl'], date: '2025-11-11', color: '#b25cff' },
    { id: 'EDU_Flash_Cards_2_297_1_000', slug: 'EDU_Flash_Cards_2_297_1_000', name: 'EDU_Flash_Cards_2_297_1_000', description: '根据课程大纲，生成适合当前课堂知识点的教学闪卡内容。', tags: ['BOT_USER_INPUT'], date: '2025-11-11', color: '#59c061' },
  ];
}

watch(() => props.show, async (show) => {
  if (!show) return;
  if (loaded.value) return;
  loaded.value = true;
  try {
    const workflows = await listDagWorkflows();
    const mapped = workflows.map((workflow, index) => {
      const graph = workflow.editorGraph || workflow.graph;
      const startNodes = Array.isArray(graph?.nodes) ? graph.nodes.filter((node: any) => node.type === 'start') : [];
      const tags = [...new Set(
        startNodes.flatMap((start: any) => (
          Array.isArray(start?.config?.inputs)
            ? start.config.inputs.map((item: any) => String(item?.name || '')).filter(Boolean)
            : []
        )),
      )];
      return {
        id: workflow.id,
        slug: workflow.slug,
        name: workflow.name || workflow.slug,
        description: workflow.description || workflow.whenToUse || '',
        tags: tags.length ? tags : ['BOT_USER_INPUT'],
        date: String(workflow.publishedAt || workflow.updatedAt || '').slice(0, 10),
        color: colors[index % colors.length],
        raw: workflow,
      };
    });
    rows.value = mapped.length ? mapped : fallbackRows();
  } catch {
    rows.value = fallbackRows();
  }
});

const filtered = computed(() => {
  const key = keyword.value.trim().toLowerCase();
  if (!key) return rows.value;
  return rows.value.filter((item) => `${item.name} ${item.description} ${item.tags.join(' ')}`.toLowerCase().includes(key));
});

function selectWorkflow(workflow: PickerWorkflow) {
  emit('select', workflow);
  emit('update:show', false);
}
</script>

<style scoped>
.wf-picker-modal {
  display: flex;
  width: min(1136px, calc(100vw - 32px));
  height: min(790px, calc(100vh - 32px));
  overflow: hidden;
  border-radius: 6px;
  background: #fff;
  box-shadow: 0 18px 60px rgba(6, 7, 9, 0.18);
}
.wf-picker-side {
  flex: 0 0 212px;
  width: 212px;
  padding: 20px 16px;
  border-right: 1px solid #eceef2;
  background: #f7f8fa;
}
.wf-picker-side-title {
  margin-bottom: 16px;
  color: #1d2129;
  font-size: 17px;
  font-weight: 600;
}
.wf-picker-search {
  margin-bottom: 12px;
}
.wf-picker-new {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  height: 34px;
  margin-bottom: 12px;
  border: none;
  border-radius: 6px;
  background: #5b61ff;
  color: #fff;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
}
.wf-picker-source {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  height: 36px;
  padding: 0 12px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #1d2129;
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}
.wf-picker-source.active {
  background: #e9ebef;
  font-weight: 500;
}
.wf-picker-source-ico {
  display: inline-grid;
  place-items: center;
  width: 20px;
  height: 20px;
  border-radius: 4px;
  background: #1d2129;
  color: #fff;
}
.wf-picker-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: #fbfbfc;
}
.wf-picker-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 62px;
  padding: 0 24px;
}
.wf-picker-filters {
  display: flex;
  align-items: center;
  gap: 22px;
}
.wf-picker-filters button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 0;
  border: none;
  background: transparent;
  color: #1d2129;
  font-size: 13px;
  cursor: pointer;
}
.wf-picker-close {
  width: 28px;
  height: 28px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #1d2129;
  font-size: 20px;
  line-height: 1;
  cursor: pointer;
}
.wf-picker-close:hover {
  background: #eceef2;
}
.wf-picker-list {
  flex: 1;
  overflow: auto;
  padding: 0 24px;
}
.wf-picker-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px 0;
  border-top: 1px solid #e5e6eb;
}
.wf-picker-row-ico {
  display: inline-grid;
  place-items: center;
  flex: 0 0 auto;
  width: 34px;
  height: 34px;
  border-radius: 8px;
  color: #fff;
}
.wf-picker-row-copy {
  flex: 1;
  min-width: 0;
}
.wf-picker-row-title {
  display: flex;
  align-items: center;
  gap: 6px;
}
.wf-name {
  color: #1d2129;
  font-size: 14px;
  font-weight: 500;
  line-height: 20px;
}
.wf-check {
  display: inline-flex;
  align-items: center;
}
.wf-published {
  color: #1d2129;
  font-size: 12px;
}
.wf-picker-row-desc {
  margin-top: 3px;
  color: #86909c;
  font-size: 12px;
  line-height: 18px;
}
.wf-picker-row-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 7px;
}
.wf-tag {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 7px;
  border-radius: 4px;
  background: #f2f3f5;
  color: #4e5969;
  font-size: 11px;
}
.wf-picker-row-date {
  margin-top: 8px;
  color: #86909c;
  font-size: 12px;
}
.wf-picker-add {
  flex: 0 0 auto;
  width: 84px;
  height: 34px;
  border: 1px solid #e5e6eb;
  border-radius: 6px;
  background: #f7f8fa;
  color: #1d2129;
  font-size: 13px;
  cursor: pointer;
}
.wf-picker-add:hover {
  background: #eef0ff;
  border-color: #c7cbff;
  color: #4e40e5;
}
.wf-picker-empty {
  padding: 60px 0;
  color: #86909c;
  font-size: 13px;
  text-align: center;
}
</style>
