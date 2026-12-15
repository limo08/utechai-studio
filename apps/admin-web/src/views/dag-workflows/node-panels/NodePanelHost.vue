<template>
  <n-config-provider :theme-overrides="cozeThemeOverrides">
    <component :is="panelComponent" :node="node" :graph="graph" />
  </n-config-provider>
</template>

<script setup lang="ts">
import { computed, provide } from 'vue';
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

const inputTheme = {
  borderRadius: '6px',
  paddingSmall: '0 8px',
  fontSizeSmall: '12px',
  heightSmall: '28px',
  border: '1px solid rgba(6, 7, 9, 0.15)',
  borderHover: '1px solid rgba(6, 7, 9, 0.3)',
  borderFocus: '1px solid #4e40e5',
  boxShadowFocus: '0 0 0 2px rgba(81, 71, 255, 0.1)',
  color: '#ffffff',
  colorFocus: '#ffffff',
  textColor: 'rgba(6, 7, 9, 0.82)',
  placeholderColor: 'rgba(28, 29, 35, 0.35)',
  caretColor: '#4e40e5',
  lineHeightTextarea: '18px',
};

const selectionTheme = {
  borderRadius: '6px',
  heightSmall: '28px',
  fontSizeSmall: '12px',
  paddingSingle: '0 18px 0 8px',
  paddingMultiple: '3px 18px 0 8px',
  border: '1px solid rgba(6, 7, 9, 0.15)',
  borderHover: '1px solid rgba(6, 7, 9, 0.3)',
  borderActive: '1px solid rgba(6, 7, 9, 0.3)',
  borderFocus: '1px solid #4e40e5',
  boxShadowActive: '0 0 0 2px rgba(81, 71, 255, 0.1)',
  boxShadowFocus: '0 0 0 2px rgba(81, 71, 255, 0.1)',
  color: '#ffffff',
  colorActive: '#ffffff',
  textColor: 'rgba(6, 7, 9, 0.82)',
  placeholderColor: 'rgba(28, 29, 35, 0.35)',
  caretColor: '#4e40e5',
};

const cozeThemeOverrides = {
  common: {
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
};
</script>

<style src="./panel.css"></style>
