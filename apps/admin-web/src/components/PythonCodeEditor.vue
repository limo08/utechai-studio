<template>
  <div ref="editorHost" class="python-code-editor" :class="theme" />
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { EditorState } from '@codemirror/state';
import { indentWithTab } from '@codemirror/commands';
import { HighlightStyle, syntaxHighlighting } from '@codemirror/language';
import { tags } from '@lezer/highlight';
import { keymap, placeholder as editorPlaceholder } from '@codemirror/view';
import { EditorView, basicSetup } from 'codemirror';
import { python } from '@codemirror/lang-python';
import { javascript } from '@codemirror/lang-javascript';

const props = withDefaults(defineProps<{
  modelValue?: string;
  placeholder?: string;
  language?: 'python' | 'javascript';
  readOnly?: boolean;
  theme?: 'dark' | 'light';
}>(), {
  modelValue: '',
  placeholder: '',
  language: 'python',
  readOnly: false,
  theme: 'dark',
});

const emit = defineEmits<{
  (event: 'update:modelValue', value: string): void;
}>();

const editorHost = ref<HTMLElement | null>(null);
let editorView: EditorView | null = null;
let syncingFromEditor = false;

const darkTheme = EditorView.theme({
  '&': {
    height: '100%',
    backgroundColor: '#1e1e1e',
    color: '#d4d4d4',
    fontSize: '12px',
  },
  '&.cm-focused': {
    outline: 'none',
  },
  '.cm-scroller': {
    overflow: 'auto',
    fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace',
    lineHeight: '17px',
  },
  '.cm-content': {
    minHeight: '100%',
    padding: '8px 0',
    caretColor: '#aeafad',
  },
  '.cm-line': {
    padding: '0 12px 0 8px',
  },
  '.cm-gutters': {
    minWidth: '34px',
    borderRight: 'none',
    backgroundColor: '#1e1e1e',
    color: '#858585',
  },
  '.cm-lineNumbers .cm-gutterElement': {
    minWidth: '22px',
    padding: '0 7px 0 5px',
  },
  '.cm-foldGutter .cm-gutterElement': {
    minWidth: '14px',
    padding: '0 2px',
    color: '#c5c5c5',
  },
  '.cm-activeLine': {
    backgroundColor: '#1e1e1e',
  },
  '.cm-activeLineGutter': {
    backgroundColor: '#1e1e1e',
    color: '#c6c6c6',
  },
  '.cm-selectionBackground, ::selection': {
    backgroundColor: '#264f78 !important',
  },
  '.cm-cursor': {
    borderLeftColor: '#aeafad',
  },
  '.cm-searchMatch': {
    backgroundColor: '#515c6a',
  },
  '.cm-searchMatch.cm-searchMatch-selected': {
    backgroundColor: '#3a4d60',
  },
  '.cm-tooltip, .cm-panels': {
    backgroundColor: '#2a2d2e',
    color: '#e2e8f0',
  },
  '.cm-panels': {
    borderColor: '#334155',
  },
}, { dark: true });

const darkHighlightStyle = HighlightStyle.define([
  { tag: [tags.comment, tags.lineComment, tags.blockComment], color: '#6a9955' },
  { tag: [tags.keyword, tags.controlKeyword, tags.operatorKeyword], color: '#c586c0' },
  { tag: [tags.string, tags.special(tags.string)], color: '#ce9178' },
  { tag: [tags.number, tags.bool, tags.null], color: '#b5cea8' },
  { tag: [tags.function(tags.variableName), tags.function(tags.propertyName)], color: '#dcdcaa' },
  { tag: [tags.variableName, tags.propertyName], color: '#9cdcfe' },
  { tag: [tags.definition(tags.variableName)], color: '#9cdcfe' },
  { tag: [tags.typeName, tags.className], color: '#4ec9b0' },
  { tag: [tags.operator, tags.punctuation], color: '#d4d4d4' },
]);

const lightTheme = EditorView.theme({
  '&': {
    height: '100%',
    backgroundColor: '#ffffff',
    color: 'rgba(6, 7, 9, 0.82)',
    fontSize: '12px',
  },
  '&.cm-focused': {
    outline: 'none',
  },
  '.cm-scroller': {
    overflow: 'auto',
    fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace',
    lineHeight: '1.65',
  },
  '.cm-content': {
    minHeight: '100%',
    padding: '8px 0',
    caretColor: '#4e40e5',
  },
  '.cm-line': {
    padding: '0 8px',
  },
  '.cm-gutters': {
    minWidth: '36px',
    borderRight: '1px solid rgba(6, 7, 9, 0.08)',
    backgroundColor: '#fcfcff',
    color: 'rgba(28, 29, 35, 0.35)',
  },
  '.cm-lineNumbers .cm-gutterElement': {
    minWidth: '28px',
    padding: '0 6px',
  },
  '.cm-activeLine': {
    backgroundColor: 'rgba(81, 71, 255, 0.04)',
  },
  '.cm-activeLineGutter': {
    backgroundColor: 'rgba(81, 71, 255, 0.06)',
    color: 'rgba(6, 7, 9, 0.5)',
  },
  '.cm-selectionBackground, ::selection': {
    backgroundColor: 'rgba(81, 71, 255, 0.15) !important',
  },
  '.cm-cursor': {
    borderLeftColor: '#4e40e5',
  },
  '.cm-searchMatch': {
    backgroundColor: 'rgba(250, 204, 21, 0.35)',
  },
  '.cm-searchMatch.cm-searchMatch-selected': {
    backgroundColor: 'rgba(250, 204, 21, 0.55)',
  },
  '.cm-tooltip, .cm-panels': {
    backgroundColor: '#ffffff',
    color: 'rgba(6, 7, 9, 0.82)',
  },
  '.cm-panels': {
    borderColor: 'rgba(6, 7, 9, 0.12)',
  },
}, { dark: false });

function createEditor() {
  if (!editorHost.value) return;
  editorView?.destroy();
  editorView = new EditorView({
    parent: editorHost.value,
    state: EditorState.create({
      doc: props.modelValue || '',
      extensions: [
        basicSetup,
        props.language === 'javascript' ? javascript() : python(),
        keymap.of([indentWithTab]),
        EditorState.tabSize.of(4),
        EditorState.readOnly.of(props.readOnly),
        props.theme === 'light' ? lightTheme : [darkTheme, syntaxHighlighting(darkHighlightStyle)],
        editorPlaceholder(props.placeholder),
        EditorView.updateListener.of((update) => {
          if (!update.docChanged) return;
          syncingFromEditor = true;
          emit('update:modelValue', update.state.doc.toString());
          queueMicrotask(() => {
            syncingFromEditor = false;
          });
        }),
      ],
    }),
  });
}

onMounted(createEditor);

watch(() => props.language, () => {
  createEditor();
});

watch(() => props.modelValue, (value) => {
  if (!editorView || syncingFromEditor) return;
  const nextValue = value || '';
  const currentValue = editorView.state.doc.toString();
  if (currentValue === nextValue) return;
  editorView.dispatch({
    changes: { from: 0, to: currentValue.length, insert: nextValue },
  });
});

onBeforeUnmount(() => {
  editorView?.destroy();
  editorView = null;
});
</script>

<style scoped>
.python-code-editor {
  width: 100%;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  background: #0f172a;
}

.python-code-editor.light {
  background: #ffffff;
}
</style>
