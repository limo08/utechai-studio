<template>
  <n-config-provider :theme-overrides="cozeThemeOverrides">
    <component :is="panelComponent" :node="node" :graph="graph" />
  </n-config-provider>
</template>

<script setup lang="ts">
import { computed, provide } from 'vue';
import { useTheme } from '@/composables/theme';
import type { DagGraph, DagNode } from '@/api/dag-workflows';
import { collectVariables } from './constants';
import { NODE_VISUALS, resolvePanelKey } from './nodeMeta';
import { NODE_PANEL_CONTEXT } from './types';
import StartNodePanel from './StartNodePanel.vue';
import EndNodePanel from './EndNodePanel.vue';
import OutputNodePanel from './OutputNodePanel.vue';
import LlmNodePanel from './LlmNodePanel.vue';
import ToolNodePanel from './ToolNodePanel.vue';
import KnowledgeNodePanel from './KnowledgeNodePanel.vue';
import SubworkflowNodePanel from './SubworkflowNodePanel.vue';
import CodeNodePanel from './CodeNodePanel.vue';
import ConditionNodePanel from './ConditionNodePanel.vue';
import IntentNodePanel from './IntentNodePanel.vue';
import LoopNodePanel from './LoopNodePanel.vue';
import BatchNodePanel from './BatchNodePanel.vue';
import VariableNodePanel from './VariableNodePanel.vue';
import SetVariableNodePanel from './SetVariableNodePanel.vue';
import TextNodePanel from './TextNodePanel.vue';
import JsonNodePanel from './JsonNodePanel.vue';
import HttpNodePanel from './HttpNodePanel.vue';
import DatabaseNodePanel from './DatabaseNodePanel.vue';
import QuestionNodePanel from './QuestionNodePanel.vue';
import AsyncTaskPanel from './AsyncTaskPanel.vue';
import GenericNodePanel from './GenericNodePanel.vue';

const props = defineProps<{
  node: DagNode;
  graph: DagGraph;
}>();

const panelMap: Record<string, any> = {
  start: StartNodePanel,
  input: StartNodePanel,
  end: EndNodePanel,
  output: OutputNodePanel,
  llm: LlmNodePanel,
  tool: ToolNodePanel,
  knowledge: KnowledgeNodePanel,
  knowledgeWrite: KnowledgeNodePanel,
  knowledgeSearch: KnowledgeNodePanel,
  knowledgeDelete: KnowledgeNodePanel,
  subworkflow: SubworkflowNodePanel,
  code: CodeNodePanel,
  condition: ConditionNodePanel,
  intent: IntentNodePanel,
  loop: LoopNodePanel,
  batch: BatchNodePanel,
  variable: VariableNodePanel,
  setvariable: SetVariableNodePanel,
  parallel: AsyncTaskPanel,
  asyncTask: AsyncTaskPanel,
  text: TextNodePanel,
  json: JsonNodePanel,
  jsonStringify: JsonNodePanel,
  jsonParse: JsonNodePanel,
  http: HttpNodePanel,
  database: DatabaseNodePanel,
  dbInsert: DatabaseNodePanel,
  dbUpdate: DatabaseNodePanel,
  dbQuery: DatabaseNodePanel,
  dbDelete: DatabaseNodePanel,
  dbSql: DatabaseNodePanel,
  question: QuestionNodePanel,
};

const variables = computed(() => collectVariables(props.graph, props.node.id));
provide(NODE_PANEL_CONTEXT, { variables });

const panelComponent = computed(() => {
  const key = resolvePanelKey(props.node);
  if (panelMap[key]) return panelMap[key];
  if (key !== props.node.type && NODE_VISUALS[key]) return GenericNodePanel;
  return panelMap[props.node.type] || GenericNodePanel;
});

const { activeTheme } = useTheme();
const isDark = computed(() => activeTheme.value === 'dark');

function buildInputTheme(dark: boolean) {
  return {
    borderRadius: '6px',
    paddingSmall: '0 8px',
    fontSizeSmall: '12px',
    heightSmall: '28px',
    border: dark ? '1px solid #354359' : '1px solid rgba(6, 7, 9, 0.15)',
    borderHover: dark ? '1px solid #526da0' : '1px solid rgba(6, 7, 9, 0.3)',
    borderFocus: dark ? '1px solid #6f77ff' : '1px solid #4e40e5',
    boxShadowFocus: dark ? '0 0 0 2px rgba(111, 119, 255, 0.2)' : '0 0 0 2px rgba(81, 71, 255, 0.1)',
    color: dark ? '#1e2b3d' : '#ffffff',
    colorFocus: dark ? '#1e2b3d' : '#ffffff',
    textColor: dark ? '#e7edf7' : 'rgba(6, 7, 9, 0.82)',
    placeholderColor: dark ? '#7f90a8' : 'rgba(28, 29, 35, 0.35)',
    caretColor: dark ? '#9ab9ff' : '#4e40e5',
    lineHeightTextarea: '18px',
  };
}

function buildSelectionTheme(dark: boolean) {
  return {
    borderRadius: '6px',
    heightSmall: '28px',
    fontSizeSmall: '12px',
    paddingSingle: '0 18px 0 8px',
    paddingMultiple: '3px 18px 0 8px',
    border: dark ? '1px solid #354359' : '1px solid rgba(6, 7, 9, 0.15)',
    borderHover: dark ? '1px solid #526da0' : '1px solid rgba(6, 7, 9, 0.3)',
    borderActive: dark ? '1px solid #526da0' : '1px solid rgba(6, 7, 9, 0.3)',
    borderFocus: dark ? '1px solid #6f77ff' : '1px solid #4e40e5',
    boxShadowActive: dark ? '0 0 0 2px rgba(111, 119, 255, 0.2)' : '0 0 0 2px rgba(81, 71, 255, 0.1)',
    boxShadowFocus: dark ? '0 0 0 2px rgba(111, 119, 255, 0.2)' : '0 0 0 2px rgba(81, 71, 255, 0.1)',
    color: dark ? '#1e2b3d' : '#ffffff',
    colorActive: dark ? '#1e2b3d' : '#ffffff',
    textColor: dark ? '#e7edf7' : 'rgba(6, 7, 9, 0.82)',
    placeholderColor: dark ? '#7f90a8' : 'rgba(28, 29, 35, 0.35)',
    caretColor: dark ? '#9ab9ff' : '#4e40e5',
  };
}

const cozeThemeOverrides = computed(() => {
  const dark = isDark.value;
  const inputTheme = buildInputTheme(dark);
  const selectionTheme = buildSelectionTheme(dark);
  return {
    common: dark
      ? {
          primaryColor: '#6f77ff',
          primaryColorHover: '#858cff',
          primaryColorPressed: '#5d64e6',
          primaryColorSuppl: '#6f77ff',
          borderRadius: '6px',
          borderRadiusSmall: '4px',
          fontSize: '12px',
          fontSizeSmall: '12px',
          fontSizeMedium: '12px',
          heightSmall: '28px',
          heightMedium: '32px',
          borderColor: '#354359',
          dividerColor: '#2a3a52',
          textColor1: '#e7edf7',
          textColor2: '#d5e0f0',
          textColor3: '#aebdd1',
          placeholderColor: '#7f90a8',
          iconColor: '#aebdd1',
          inputColor: '#1e2b3d',
          railColor: '#354359',
          bodyColor: '#192333',
          cardColor: '#192333',
          modalColor: '#1e2b3d',
          popoverColor: '#1e2b3d',
          tableColor: '#192333',
          actionColor: '#1e2b3d',
          hoverColor: '#26364a',
          pressedColor: '#30435b',
          tagColor: '#1e2b3d',
          errorColor: '#ff6b6b',
          errorColorHover: '#ff8585',
          errorColorPressed: '#e05252',
          errorColorSuppl: '#ff6b6b',
        }
      : {
          primaryColor: '#4e40e5',
          primaryColorHover: '#6358ea',
          primaryColorPressed: '#3f33c6',
          primaryColorSuppl: '#4e40e5',
          borderRadius: '6px',
          borderRadiusSmall: '4px',
          fontSize: '12px',
          fontSizeSmall: '12px',
          fontSizeMedium: '12px',
          heightSmall: '28px',
          heightMedium: '32px',
          borderColor: 'rgba(6, 7, 9, 0.15)',
          dividerColor: 'rgba(6, 7, 9, 0.08)',
          textColor1: 'rgba(6, 7, 9, 0.82)',
          textColor2: 'rgba(6, 7, 9, 0.82)',
          textColor3: 'rgba(6, 7, 9, 0.5)',
          placeholderColor: 'rgba(28, 29, 35, 0.35)',
          iconColor: 'rgba(6, 7, 9, 0.5)',
          inputColor: '#ffffff',
          railColor: 'rgba(6, 7, 9, 0.14)',
          errorColor: '#f53f3f',
          errorColorHover: '#f76965',
          errorColorPressed: '#d93030',
          errorColorSuppl: '#f53f3f',
        },
    Input: inputTheme,
    InputNumber: { peers: { Input: inputTheme } },
    Select: {
      peers: {
        InternalSelection: selectionTheme,
        InternalSelectMenu: {
          optionFontSizeSmall: '12px',
          optionHeightSmall: '28px',
          borderRadius: '6px',
          ...(dark
            ? {
                color: '#1e2b3d',
                optionTextColor: '#e7edf7',
                optionTextColorActive: '#9ab9ff',
                optionColorPending: '#26364a',
                optionColorActive: 'rgba(111, 119, 255, 0.18)',
                optionCheckColor: '#9ab9ff',
              }
            : {}),
        },
      },
    },
    Checkbox: { borderRadius: '3px', fontSizeSmall: '12px' },
    Radio: { buttonBorderRadius: '6px', buttonHeightSmall: '28px', fontSizeSmall: '12px' },
    Switch: {
      railBorderRadiusSmall: '8px',
      railBorderRadiusMedium: '8px',
      buttonBorderRadiusSmall: '8px',
      buttonBorderRadiusMedium: '8px',
    },
    ...(dark
      ? {
          Popover: { color: '#1e2b3d', textColor: '#e7edf7', borderColor: '#354359' },
          Tooltip: { color: '#26364a', textColor: '#e7edf7' },
          Modal: { color: '#1e2b3d', textColor: '#e7edf7' },
          Card: { color: '#192333', borderColor: '#354359', titleTextColor: '#e7edf7', textColor: '#d5e0f0' },
        }
      : {}),
  };
});
</script>

<style src="./panel.css"></style>
