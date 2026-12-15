<template>
  <div class="np-expr" :class="{ multiline, disabled, 'has-chip': Boolean(chip) }">
    <template v-if="!multiline">
      <div class="np-expr-control">
        <div v-if="chip" class="np-var-chip" :class="{ undefined: !chip.found }" :title="chip.title">
          <span class="np-var-chip-ico" :class="chip.tone">
            <svg viewBox="0 0 12 12" aria-hidden="true">
              <path v-if="chip.tone === 'start'" d="M3 2.2 9.2 6 3 9.8z" />
              <path v-else-if="chip.tone === 'llm'" d="M6 1.6l1 2.5 2.6 1-2.6 1-1 2.5-1-2.5-2.6-1 2.6-1 1-2.5z" />
              <circle v-else cx="6" cy="6" r="3.5" />
            </svg>
          </span>
          <span class="np-var-chip-text">{{ chip.found ? chip.label : t('dagWorkflows.npVarUndefined') }}</span>
          <button v-if="!disabled" class="np-var-chip-x" type="button" @click.stop="clear">×</button>
        </div>
        <input
          v-else
          class="np-expr-input"
          :class="{ 'is-chip-mode': false }"
          :value="inner"
          :placeholder="placeholder || t('dagWorkflows.npVarValuePlaceholder')"
          :disabled="disabled"
          @input="onInput(($event.target as HTMLInputElement).value)"
        />
        <n-dropdown
          v-if="showVariableButton && !disabled"
          trigger="click"
          placement="bottom-end"
          :options="dropdownOptions"
          @select="insertVariable"
        >
          <button class="np-ref-btn" type="button" :title="t('dagWorkflows.npInsertVariable')">
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <circle cx="8" cy="8" r="5.3" />
              <circle cx="8" cy="8" r="2.2" />
              <path d="M8 1.2v1.4M8 13.4v1.4M1.2 8h1.4M13.4 8h1.4" />
            </svg>
          </button>
        </n-dropdown>
      </div>
    </template>
    <template v-else>
      <n-input
        :value="inner"
        type="textarea"
        size="small"
        :placeholder="placeholder"
        :disabled="disabled"
        :autosize="{ minRows, maxRows }"
        @update:value="onInput"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, inject } from 'vue';
import { t } from '@/composables/i18n';
import { NODE_PANEL_CONTEXT, type VariableOption } from './types';

const props = withDefaults(defineProps<{
  modelValue?: string;
  placeholder?: string;
  multiline?: boolean;
  minRows?: number;
  maxRows?: number;
  disabled?: boolean;
  showVariableButton?: boolean;
}>(), {
  modelValue: '',
  placeholder: '',
  multiline: false,
  minRows: 2,
  maxRows: 8,
  disabled: false,
  showVariableButton: true,
});

const emit = defineEmits<{ (event: 'update:modelValue', value: string): void }>();
const context = inject(NODE_PANEL_CONTEXT, null);
const inner = computed(() => props.modelValue ?? '');

function onInput(value: string) {
  emit('update:modelValue', value);
}

function clear() {
  emit('update:modelValue', '');
}

const chip = computed(() => {
  const text = inner.value.trim();
  const match = /^\{\{\s*([^{}]+?)\s*\}\}$/.exec(text);
  if (!match) return null;
  const ref = match[1];
  const variables = context?.variables.value || [];
  const found = variables.find((item) => item.ref === ref);
  if (!found) {
    return {
      found: false,
      label: t('dagWorkflows.npVarUndefined'),
      title: ref,
      tone: 'undefined',
    };
  }
  const short = found.ref.split('.').slice(1).join('.');
  const tone = found.ref.startsWith('start.') ? 'start' : (found.group.includes('大模型') ? 'llm' : 'normal');
  return {
    found: true,
    label: `${found.group} · ${short}`,
    title: found.label,
    tone,
  };
});

const dropdownOptions = computed<any[]>(() => {
  const variables = context?.variables.value || [];
  if (!variables.length) {
    return [{ label: t('dagWorkflows.npNoVariables'), key: '__none__', disabled: true }];
  }
  const groups = new Map<string, VariableOption[]>();
  for (const variable of variables) {
    const list = groups.get(variable.group) || [];
    list.push(variable);
    groups.set(variable.group, list);
  }
  return [...groups.entries()].map(([group, items]) => ({
    type: 'group',
    label: group,
    key: `group-${group}`,
    children: items.map((item) => ({ label: item.label, key: item.ref })),
  }));
});

function insertVariable(key: string) {
  if (!key || key.startsWith('__')) return;
  const token = `{{${key}}}`;
  const current = inner.value.trim();
  const next = current ? `${current} ${token}` : token;
  emit('update:modelValue', next);
}
</script>
