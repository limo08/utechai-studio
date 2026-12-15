<template>
  <n-modal :show="show" :mask-closable="true" @update:show="(value: boolean) => emit('update:show', value)">
    <div class="llm-skill-modal" @pointerdown.stop>
      <header class="llm-skill-tabs">
        <div class="llm-skill-tab-list">
          <template v-for="(tab, index) in tabs" :key="tab.key">
            <button
              type="button"
              class="llm-skill-tab"
              :class="{ active: activeTab === tab.key }"
              @click="activeTab = tab.key"
            >
              {{ tab.label }}
            </button>
            <span v-if="index < tabs.length - 1" class="llm-skill-tab-sep" aria-hidden="true" />
          </template>
        </div>
        <button class="llm-skill-close" type="button" @click="emit('update:show', false)">×</button>
      </header>

      <div class="llm-skill-body">
        <aside class="llm-skill-side">
          <div class="llm-skill-side-title">{{ tabConfig.title }}</div>
          <n-input v-model:value="keyword" size="small" :placeholder="t('dagWorkflows.npSkillSearch')" class="llm-skill-search">
            <template #prefix>
              <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="7" cy="7" r="4.5" /><path d="m10.5 10.5 3 3" /></svg>
            </template>
          </n-input>
          <button class="llm-skill-create" type="button">{{ tabConfig.create }}</button>
          <div class="llm-skill-nav">
            <button class="llm-skill-nav-item active-soft" type="button">
              <svg viewBox="0 0 16 16"><circle cx="8" cy="4.6" r="2" /><path d="M4 12c0-2 1.8-3.4 4-3.4s4 1.4 4 3.4" /></svg>
              {{ tabConfig.resource }}
            </button>
            <button class="llm-skill-nav-item" type="button">
              <svg viewBox="0 0 16 16"><path d="m8 2 2 4 4.3.6-3.1 3 .7 4.4L8 11.9 4.1 14l.7-4.4-3.1-3L6 6z" /></svg>
              {{ t('dagWorkflows.npSkillFavorites') }}
            </button>
            <div class="llm-skill-nav-section">{{ tabConfig.explore }}</div>
            <button
              v-for="cat in categories"
              :key="cat"
              class="llm-skill-nav-item"
              :class="{ active: activeCategory === cat }"
              type="button"
              @click="activeCategory = cat"
            >
              <span class="llm-skill-nav-bullet" />
              {{ cat }}
            </button>
            <div class="llm-skill-feedback">
              {{ tabConfig.feedback }}
              <button type="button">{{ t('dagWorkflows.npSubmitFeedback') }}</button>
            </div>
          </div>
        </aside>

        <main class="llm-skill-main">
          <div class="llm-skill-filters">
            <button type="button" class="llm-skill-filter">{{ t('dagWorkflows.npPaidType') }} <span>{{ t('dagWorkflows.npAll') }}</span><svg viewBox="0 0 12 12"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" /></svg></button>
            <button type="button" class="llm-skill-filter">{{ t('dagWorkflows.npSourceType') }} <span>{{ t('dagWorkflows.npAll') }}</span><svg viewBox="0 0 12 12"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" /></svg></button>
            <button type="button" class="llm-skill-filter">{{ tabConfig.typeFilter }} <span>{{ t('dagWorkflows.npAll') }}</span><svg viewBox="0 0 12 12"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" /></svg></button>
            <button type="button" class="llm-skill-sort">{{ t('dagWorkflows.npSort') }} <span>{{ tabConfig.sort }}</span><svg viewBox="0 0 12 12"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" /></svg></button>
          </div>
          <div class="llm-skill-list">
            <button
              v-for="item in filteredItems"
              :key="item.id"
              type="button"
              class="llm-skill-row"
              @click="choose(item)"
            >
              <span class="llm-skill-row-icon" :style="{ background: item.iconBg, color: item.iconColor || '#fff' }">
                <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
                  <path :d="item.icon" />
                </svg>
              </span>
              <span class="llm-skill-row-copy">
                <span class="llm-skill-row-title">{{ item.title }}</span>
                <span class="llm-skill-row-desc">{{ item.desc }}</span>
                <span class="llm-skill-row-tags">
                  <span v-for="tag in item.tags" :key="tag" class="llm-skill-tag" :class="tagClass(tag)">{{ tag }}</span>
                </span>
                <span class="llm-skill-row-meta">
                  <span class="llm-skill-author-dot" />
                  <span>{{ item.author || '扣子官方' }}</span>
                  <span class="llm-skill-meta-sep">|</span>
                  <span>{{ t('dagWorkflows.npPublishedAt') }} {{ item.date }}</span>
                  <span class="llm-skill-star">☆ {{ item.stars }}</span>
                  <span class="llm-skill-stats">
                    <span>▢ {{ item.stat1 }}</span>
                    <span>▢ {{ item.stat2 }}</span>
                    <span>◔ {{ item.stat3 }}</span>
                    <span>◫ {{ item.stat4 }}</span>
                  </span>
                </span>
              </span>
              <svg class="llm-skill-row-arrow" viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.5"><path d="m4.5 2.5 3.5 3.5-3.5 3.5" /></svg>
            </button>
            <div v-if="!filteredItems.length" class="llm-skill-empty">{{ t('dagWorkflows.npNoMatchingNodes') }}</div>
          </div>
        </main>
      </div>
    </div>
  </n-modal>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { t } from '@/composables/i18n';

interface SkillItem {
  id: string;
  category: string;
  title: string;
  desc: string;
  tags: string[];
  author?: string;
  date?: string;
  stars?: string;
  stat1?: string;
  stat2?: string;
  stat3?: string;
  stat4?: string;
  group?: string;
  icon: string;
  iconBg: string;
  iconColor?: string;
}

const props = defineProps<{ show: boolean }>();
const emit = defineEmits<{
  (event: 'update:show', value: boolean): void;
  (event: 'select', skill: SkillItem): void;
}>();

const ICON_LINK = 'M9.5 14.5 14.5 9.5M8 6.5l1-1a3.5 3.5 0 0 1 5 5l-1 1M8 17.5l-1 1a3.5 3.5 0 0 1-5-5l1-1M10 14l-4-4';
const ICON_IMAGE = 'M4 5h16v14H4zM8 10a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3zM4 17l5-5 4 4 3-2 4 4';
const ICON_SEARCH = 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18';
const ICON_WEATHER = 'M7 17a4 4 0 1 1 .8-7.9A5.5 5.5 0 0 1 18.4 11 3.2 3.2 0 0 1 18 17H7z';
const ICON_CHAT = 'M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-4 3v-3H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z';
const ICON_SKILL = 'M12 3l1.9 4.7L18.8 9.6l-4.9 1.9L12 16.3l-1.9-4.8L5.2 9.6l4.9-1.9L12 3z';
const ICON_MCP = 'M8 7h8a3 3 0 0 1 3 3v4a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3v-4a3 3 0 0 1 3-3zM4 10H2v4h2M20 10h2v4h-2M8 10v4M12 10v4M16 10v4';
const ICON_FLOW = 'M5 4h5v5H5zM14 15h5v5h-5zM10 6.5h2a2 2 0 0 1 2 2V15';
const ICON_KB = 'M6 4h9a2 2 0 0 1 2 2v14H8a2 2 0 0 1-2-2V4zM9 8h5M9 12h5M17 8h1a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-1';

const tabs = computed(() => [
  { key: 'skill', label: 'Skill' },
  { key: 'plugin', label: t('dagWorkflows.npSkillTabPlugin') },
  { key: 'mcp', label: 'MCP工具' },
  { key: 'flow', label: t('dagWorkflows.npSkillTabFlow') },
  { key: 'knowledge', label: t('dagWorkflows.npSkillTabKnowledge') },
]);
const activeTab = ref('plugin');
const activeCategory = ref(t('dagWorkflows.npSkillAll'));
const keyword = ref('');

watch(() => props.show, (show) => {
  if (show) {
    keyword.value = '';
    activeCategory.value = t('dagWorkflows.npSkillAll');
  }
});

const categories = computed(() => [
  t('dagWorkflows.npSkillAll'),
  t('dagWorkflows.npSkillSmartHardware'),
  t('dagWorkflows.npSkillNews'),
  t('dagWorkflows.npSkillLife'),
  t('dagWorkflows.npSkillImage'),
  t('dagWorkflows.npSkillUtility'),
  t('dagWorkflows.npSkillWebSearch'),
  t('dagWorkflows.npSkillScience'),
  t('dagWorkflows.npSkillSocial'),
  t('dagWorkflows.npSkillGame'),
  t('dagWorkflows.npSkillFinance'),
]);

const tabConfig = computed(() => {
  const configs: Record<string, { title: string; create: string; resource: string; explore: string; feedback: string; typeFilter: string; sort: string }> = {
    skill: { title: '添加Skill', create: '创建Skill', resource: t('dagWorkflows.npSkillResourceSkill'), explore: t('dagWorkflows.npSkillExploreSkill'), feedback: t('dagWorkflows.npSkillFeedbackSkill'), typeFilter: 'Skill类型', sort: '最受欢迎' },
    plugin: { title: '添加插件', create: '创建插件', resource: t('dagWorkflows.npSkillResourceTools'), explore: t('dagWorkflows.npSkillExploreTools'), feedback: t('dagWorkflows.npSkillFeedbackPlugin'), typeFilter: '工具类型', sort: '最受欢迎' },
    mcp: { title: '添加MCP工具', create: '创建MCP工具', resource: '资源库 MCP', explore: '探索 MCP', feedback: '没找到想要的MCP工具？提交反馈', typeFilter: 'MCP类型', sort: '最受欢迎' },
    flow: { title: '添加流程', create: '创建流程', resource: '资源库流程', explore: '探索流程', feedback: '没找到想要的流程？提交反馈', typeFilter: '流程类型', sort: '最受欢迎' },
    knowledge: { title: '添加知识库', create: '创建知识库', resource: '资源库知识库', explore: '探索知识库', feedback: '没找到想要的知识库？提交反馈', typeFilter: '知识库类型', sort: '最受欢迎' },
  };
  return configs[activeTab.value] || configs.plugin;
});

const ITEMS: SkillItem[] = [
  { id: 'link_reader', category: 'plugin', title: '链接读取', desc: '该插件可以获取url链接下的标题和内容', tags: ['官方', '免费', '实用工具'], author: '扣子官方', date: '2026-11-24 15:21', stars: '40297', stat1: '1.9B', stat2: '1.3M', stat3: '1451ms', stat4: '100%', group: '实用工具', icon: ICON_LINK, iconBg: '#eef0ff', iconColor: '#4e40e5' },
  { id: 'image_understand', category: 'plugin', title: '图片理解', desc: '该插件可通过解析特定URL上的图片内容，生成含义相关的文本描述', tags: ['官方', '免费', '图像'], author: '扣子官方', date: '2025-10-09 16:01', stars: '22089', stat1: '21.9M', stat2: '1.2M', stat3: '1946ms', stat4: '98%', group: '图像', icon: ICON_IMAGE, iconBg: '#1f4fa8', iconColor: '#9fd3ff' },
  { id: 'toutiao_search', category: 'plugin', title: '头条搜索', desc: '可使用头条的搜索功能，通过关键字搜索内容或URL链接', tags: ['官方', '免费', '网页搜索'], author: '扣子官方', date: '2025-10-09 16:06', stars: '13793', stat1: '1.3B', stat2: '942.6K', stat3: '774ms', stat4: '99.9%', group: '网页搜索', icon: ICON_SEARCH, iconBg: '#e8f2ff', iconColor: '#3b7bf6' },
  { id: 'moji_weather', category: 'plugin', title: '墨迹天气', desc: '提供省、市、区县的未来40天的天气情况，包括温度、湿度、日夜风向等', tags: ['官方', '免费', '便利生活'], author: '扣子官方', date: '2025-10-09 16:05', stars: '10305', stat1: '40.7M', stat2: '620.8K', stat3: '1501ms', stat4: '100%', group: '便利生活', icon: ICON_WEATHER, iconBg: '#4e6cff', iconColor: '#fff' },
  { id: 'kimi', category: 'plugin', title: 'Kimi', desc: '调用Kimi大模型', tags: ['三方', '免费', '实用工具'], author: '扣子官方', date: '2025-10-09 15:52', stars: '8221', stat1: '8.6B', stat2: '1.7M', stat3: '1946ms', stat4: '99.8%', group: '实用工具', icon: ICON_CHAT, iconBg: '#f2f3ff', iconColor: '#4e40e5' },
  { id: 'skill_writer', category: 'skill', title: '写作助手', desc: '根据主题与要求生成结构清晰、表达流畅的文案内容', tags: ['官方', '免费', 'Skill'], author: '扣子官方', date: '2026-11-20 10:20', stars: '22180', stat1: '236K', stat2: '58K', stat3: '920ms', stat4: '99%', group: '实用工具', icon: ICON_SKILL, iconBg: '#efe9ff', iconColor: '#7b61ff' },
  { id: 'skill_analysis', category: 'skill', title: '数据分析', desc: '对表格与文本数据进行统计分析并输出结论', tags: ['官方', '免费', 'Skill'], author: '扣子官方', date: '2026-11-18 09:12', stars: '18204', stat1: '128K', stat2: '32K', stat3: '1050ms', stat4: '98%', group: '科学与教育', icon: ICON_SKILL, iconBg: '#e8f8f5', iconColor: '#00b2b2' },
  { id: 'skill_translate', category: 'skill', title: '翻译专家', desc: '支持多语言互译，保留原文格式与专业术语', tags: ['官方', '免费', 'Skill'], author: '扣子官方', date: '2026-11-12 18:30', stars: '16322', stat1: '520K', stat2: '156K', stat3: '640ms', stat4: '99%', group: '实用工具', icon: ICON_SKILL, iconBg: '#eef4ff', iconColor: '#3b7bf6' },
  { id: 'mcp_github', category: 'mcp', title: 'GitHub MCP', desc: '连接 GitHub 仓库，支持查询代码、Issue 与 Pull Request', tags: ['官方', '免费', 'MCP'], author: '扣子官方', date: '2026-11-22 11:08', stars: '9812', stat1: '82K', stat2: '12K', stat3: '830ms', stat4: '99.5%', group: '网页搜索', icon: ICON_MCP, iconBg: '#1d2129', iconColor: '#fff' },
  { id: 'mcp_filesystem', category: 'mcp', title: '文件系统 MCP', desc: '安全读写本地目录与文件，支持搜索和批量处理', tags: ['官方', '免费', 'MCP'], author: '扣子官方', date: '2026-11-19 16:40', stars: '7790', stat1: '64K', stat2: '28K', stat3: '410ms', stat4: '99%', group: '实用工具', icon: ICON_MCP, iconBg: '#e8f8f5', iconColor: '#00b2b2' },
  { id: 'flow_english', category: 'flow', title: 'learn_english_1_914', desc: 'learn_english', tags: ['流程', '免费'], author: '扣子官方', date: '2025-11-25', stars: '1204', stat1: '12K', stat2: '4.2K', stat3: '680ms', stat4: '99%', group: '实用工具', icon: ICON_FLOW, iconBg: '#4fbf63', iconColor: '#fff' },
  { id: 'flow_edu_qa', category: 'flow', title: 'EDU_Book_Question_Answer_2_826_1_564', desc: '根据用户的问题进行分析，并结合课本知识点来解答问题', tags: ['流程', '免费'], author: '扣子官方', date: '2025-11-11', stars: '982', stat1: '8.1K', stat2: '3.6K', stat3: '720ms', stat4: '99%', group: '科学与教育', icon: ICON_FLOW, iconBg: '#4fbf63', iconColor: '#fff' },
  { id: 'kb_trae', category: 'knowledge', title: 'TRAE轻量版知识库', desc: '轻量级知识库，支持文档检索与召回', tags: ['官方', '免费', '知识库'], author: '扣子官方', date: '2026-11-10 10:30', stars: '6621', stat1: '92K', stat2: '18K', stat3: '120ms', stat4: '100%', group: '实用工具', icon: ICON_KB, iconBg: '#fe9f50', iconColor: '#fff' },
  { id: 'kb_product', category: 'knowledge', title: '产品文档知识库', desc: '收录产品使用手册与常见问题，支持语义检索', tags: ['官方', '免费', '知识库'], author: '扣子官方', date: '2026-11-08 14:20', stars: '4980', stat1: '48K', stat2: '9.4K', stat3: '150ms', stat4: '100%', group: '科学与教育', icon: ICON_KB, iconBg: '#fe9f50', iconColor: '#fff' },
];

const filteredItems = computed(() => {
  const key = keyword.value.trim().toLowerCase();
  return ITEMS.filter((item) => {
    if (item.category !== activeTab.value) return false;
    if (activeCategory.value !== t('dagWorkflows.npSkillAll') && item.group !== activeCategory.value) return false;
    if (key && !`${item.title} ${item.desc} ${item.tags.join(' ')}`.toLowerCase().includes(key)) return false;
    return true;
  });
});

function tagClass(tag: string): string {
  if (tag === '官方') return 'official';
  if (tag === '免费') return 'free';
  return '';
}

function choose(item: SkillItem) {
  emit('select', item);
  emit('update:show', false);
}
</script>

<style scoped>
.llm-skill-modal {
  display: flex;
  flex-direction: column;
  width: min(1139px, calc(100vw - 32px));
  height: min(786px, calc(100vh - 32px));
  overflow: hidden;
  border-radius: 6px;
  background: #fff;
  box-shadow: 0 18px 60px rgba(6, 7, 9, 0.18);
}
.llm-skill-tabs {
  flex: 0 0 54px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px 0 26px;
  border-bottom: 1px solid #eef0f3;
  background: #fbfbfc;
}
.llm-skill-tab-list {
  display: flex;
  align-items: center;
  gap: 0;
}
.llm-skill-tab {
  height: 54px;
  padding: 0 14px;
  border: none;
  background: transparent;
  color: #4e5969;
  font-size: 15px;
  font-weight: 500;
  cursor: pointer;
}
.llm-skill-tab.active {
  color: #4e40e5;
  font-weight: 600;
}
.llm-skill-tab-sep {
  width: 1px;
  height: 14px;
  background: #d9dde5;
}
.llm-skill-close {
  width: 30px;
  height: 30px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #1d2129;
  font-size: 24px;
  line-height: 1;
  cursor: pointer;
}
.llm-skill-close:hover {
  background: #f2f3f5;
}
.llm-skill-body {
  flex: 1;
  min-height: 0;
  display: flex;
}
.llm-skill-side {
  flex: 0 0 212px;
  width: 212px;
  padding: 20px 14px 16px;
  border-right: 1px solid #eef0f3;
  background: #f7f8fa;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.llm-skill-side-title {
  margin-bottom: 14px;
  color: #1d2129;
  font-size: 16px;
  font-weight: 600;
}
.llm-skill-search {
  margin-bottom: 12px;
}
.llm-skill-create {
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
.llm-skill-nav {
  flex: 1;
  min-height: 0;
  overflow: auto;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.llm-skill-nav-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  min-height: 34px;
  padding: 0 10px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #1d2129;
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}
.llm-skill-nav-item svg {
  width: 15px;
  height: 15px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.4;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.llm-skill-nav-item:hover {
  background: #eef0f3;
}
.llm-skill-nav-item.active-soft,
.llm-skill-nav-item.active {
  background: #e9ebef;
}
.llm-skill-nav-item.active {
  color: #4e40e5;
  font-weight: 500;
}
.llm-skill-nav-bullet {
  width: 14px;
  height: 14px;
  border-radius: 4px;
  background: #4e5969;
  opacity: 0.75;
}
.llm-skill-nav-item.active .llm-skill-nav-bullet {
  background: #5b61ff;
}
.llm-skill-nav-section {
  margin: 14px 0 6px;
  padding: 0 10px;
  color: #86909c;
  font-size: 12px;
}
.llm-skill-feedback {
  margin-top: 14px;
  padding: 10px 6px 4px;
  color: #86909c;
  font-size: 12px;
  line-height: 18px;
}
.llm-skill-feedback button {
  padding: 0;
  border: none;
  background: transparent;
  color: #5b61ff;
  font-size: 12px;
  cursor: pointer;
}
.llm-skill-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  padding: 14px 24px 0 38px;
  min-height: 0;
}
.llm-skill-filters {
  flex: 0 0 48px;
  display: flex;
  align-items: center;
  gap: 10px;
}
.llm-skill-filter,
.llm-skill-sort {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 32px;
  padding: 0 10px;
  border: 1px solid #e5e6eb;
  border-radius: 6px;
  background: #fff;
  color: #4e5969;
  font-size: 12px;
  cursor: pointer;
}
.llm-skill-filter span,
.llm-skill-sort span {
  color: #1d2129;
}
.llm-skill-filter svg,
.llm-skill-sort svg {
  width: 10px;
  height: 10px;
  fill: none;
  stroke: #86909c;
  stroke-width: 1.4;
}
.llm-skill-sort {
  margin-left: auto;
}
.llm-skill-list {
  flex: 1;
  min-height: 0;
  overflow: auto;
  padding-right: 4px;
}
.llm-skill-row {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  width: 100%;
  padding: 18px 0;
  border: none;
  border-bottom: 1px solid #f0f1f3;
  background: transparent;
  text-align: left;
  cursor: pointer;
}
.llm-skill-row:hover {
  background: #fafbfc;
}
.llm-skill-row-icon {
  flex: 0 0 auto;
  width: 48px;
  height: 48px;
  display: grid;
  place-items: center;
  border-radius: 10px;
}
.llm-skill-row-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.llm-skill-row-title {
  color: #1d2129;
  font-size: 15px;
  font-weight: 600;
  line-height: 22px;
}
.llm-skill-row-desc {
  margin-top: 2px;
  color: #86909c;
  font-size: 12px;
  line-height: 18px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.llm-skill-row-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}
.llm-skill-tag {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 6px;
  border-radius: 4px;
  background: #f2f3f5;
  color: #4e5969;
  font-size: 11px;
}
.llm-skill-tag.official {
  background: #e8f8f5;
  color: #00a6a6;
}
.llm-skill-tag.free {
  background: #eef0ff;
  color: #4e40e5;
}
.llm-skill-row-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
  color: #86909c;
  font-size: 12px;
  line-height: 18px;
  white-space: nowrap;
}
.llm-skill-author-dot {
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: #6c7cff;
}
.llm-skill-meta-sep {
  color: #d9dde5;
}
.llm-skill-star {
  color: #86909c;
}
.llm-skill-stats {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 14px;
  color: #86909c;
}
.llm-skill-row-arrow {
  flex: 0 0 auto;
  margin-top: 16px;
  color: #86909c;
}
.llm-skill-empty {
  padding: 60px 0;
  color: #86909c;
  font-size: 13px;
  text-align: center;
}
</style>
