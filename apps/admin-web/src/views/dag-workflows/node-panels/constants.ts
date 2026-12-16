import type { DagGraph } from '@/api/dag-workflows';
import type { VariableOption } from './types';

export const INPUT_TYPE_OPTIONS = [
  { label: 'str. String', value: 'string' },
  { label: 'int. Integer', value: 'integer' },
  { label: 'num. Number', value: 'number' },
  { label: 'bool. Boolean', value: 'boolean' },
  { label: 'time. Time', value: 'time' },
  { label: '{} Object', value: 'object' },
  { label: 'Array<Object>', value: 'array<object>' },
  { label: 'File', value: 'file' },
];

export const SHORT_TYPE_OPTIONS = [
  { label: 'str.', value: 'string' },
  { label: 'int.', value: 'integer' },
  { label: 'num.', value: 'number' },
  { label: 'bool.', value: 'boolean' },
  { label: 'time.', value: 'time' },
  { label: 'obj.', value: 'object' },
  { label: 'arr.', value: 'array<object>' },
  { label: 'file.', value: 'file' },
];

export const OUTPUT_TYPE_OPTIONS = INPUT_TYPE_OPTIONS;

export interface ParsedTypeValue {
  base: string;
  element?: string;
  raw: string;
}

export const TYPE_NAMES: Record<string, string> = {
  string: 'String',
  integer: 'Integer',
  number: 'Number',
  boolean: 'Boolean',
  time: 'Time',
  object: 'Object',
  array: 'Array',
  file: 'File',
  image: 'Image',
  video: 'Video',
  audio: 'Audio',
  document: 'Document',
  other: 'Other',
};

export const BASE_TYPE_DEFS = [
  { value: 'string', name: 'String', prefix: 'str.' },
  { value: 'integer', name: 'Integer', prefix: 'int.' },
  { value: 'number', name: 'Number', prefix: 'num.' },
  { value: 'boolean', name: 'Boolean', prefix: 'bool.' },
  { value: 'time', name: 'Time', prefix: 'time.' },
  { value: 'object', name: 'Object', prefix: '{}' },
  { value: 'array', name: 'Array', prefix: 'arr.' },
  { value: 'file', name: 'File', prefix: 'file.' },
];

export const ARRAY_ITEM_TYPES = ['string', 'integer', 'number', 'boolean', 'time', 'object'];
export const FILE_ITEM_TYPES = ['image', 'video', 'audio', 'document', 'other'];

/** Parse the persisted type value (including legacy/short aliases and Array<T>/File<T>). */
export function parseTypeValue(type?: string): ParsedTypeValue {
  const raw = String(type ?? '').trim();
  if (!raw) return { base: 'string', raw: 'string' };
  const generic = /^(array|file)\s*<\s*([^>]+?)\s*>$/i.exec(raw);
  if (generic) {
    const base = generic[1].toLowerCase();
    const element = generic[2].toLowerCase();
    return { base, element, raw };
  }
  const key = raw.toLowerCase().replace(/[\s_-]+/g, '');
  if (['string', 'str', 'text', 'str.', 'string类型'].includes(key)) return { base: 'string', raw: 'string' };
  if (['integer', 'int', 'int64', 'long', 'int.', '整数'].includes(key)) return { base: 'integer', raw: 'integer' };
  if (['number', 'num', 'float', 'double', 'num.', '数字'].includes(key)) return { base: 'number', raw: 'number' };
  if (['boolean', 'bool', 'bool.', '布尔'].includes(key)) return { base: 'boolean', raw: 'boolean' };
  if (['time', 'datetime', 'date', 'time.'].includes(key)) return { base: 'time', raw: 'time' };
  if (['object', 'obj', 'obj.', '{}', 'json', 'map', '对象'].includes(key)) return { base: 'object', raw: 'object' };
  if (['array', 'arr', 'arr.', 'list', '数组'].includes(key)) return { base: 'array', element: 'object', raw: 'array<object>' };
  if (['array[]', '[]array'].includes(key)) return { base: 'array', element: 'object', raw: 'array<object>' };
  if (['file', 'file.', '文件'].includes(key)) return { base: 'file', element: 'image', raw: 'file<image>' };
  if (raw.startsWith('str.')) return { base: 'string', raw: 'string' };
  if (raw.startsWith('int.')) return { base: 'integer', raw: 'integer' };
  if (raw.startsWith('num.')) return { base: 'number', raw: 'number' };
  if (raw.startsWith('bool.')) return { base: 'boolean', raw: 'boolean' };
  if (raw.startsWith('time.')) return { base: 'time', raw: 'time' };
  return { base: raw, raw };
}

/** True for object schemas that need nested child-field configuration.
 *  Covers both Array<Object> (array<object>) and plain Object outputs. */
export function isObjectOutputType(type?: string): boolean {
  const parsed = parseTypeValue(type);
  if (parsed.base === 'object') return true;
  if (parsed.base === 'array') {
    return !parsed.element || parsed.element === 'object';
  }
  return false;
}

export function normalizeTypeValue(type?: string): { value: string; label?: string } {
  const parsed = parseTypeValue(type);
  if (parsed.base === 'array') {
    const element = parsed.element || 'object';
    return { value: `array<${element}>` };
  }
  if (parsed.base === 'file') {
    const element = parsed.element || 'image';
    return { value: `file<${element}>` };
  }
  if (['string', 'integer', 'number', 'boolean', 'time', 'object'].includes(parsed.base)) {
    return { value: parsed.base };
  }
  return { value: parsed.raw || 'string', label: parsed.raw || 'string' };
}

export function typePrefix(type?: string): string {
  const parsed = parseTypeValue(type);
  return BASE_TYPE_DEFS.find((item) => item.value === parsed.base)?.prefix || 'str.';
}

export function cleanTypeName(type?: string): string {
  const parsed = parseTypeValue(type);
  if (parsed.base === 'array') {
    return `Array<${TYPE_NAMES[parsed.element || 'object'] || 'Object'}>`;
  }
  if (parsed.base === 'file') {
    return `File<${TYPE_NAMES[parsed.element || 'image'] || 'Image'}>`;
  }
  return TYPE_NAMES[parsed.base] || parsed.raw || 'String';
}

export function shortTypeLabel(type?: string): string {
  return typePrefix(type);
}

export function fullTypeLabel(type?: string): string {
  const parsed = parseTypeValue(type);
  if (parsed.base === 'array') return cleanTypeName(type);
  if (parsed.base === 'file') return cleanTypeName(type);
  const name = TYPE_NAMES[parsed.base] || 'String';
  if (parsed.base === 'object') return `{} ${name}`;
  return `${typePrefix(type)} ${name}`;
}

/** Label for the closed TypeSelect trigger. */
export function typeDisplayLabel(type?: string, compact = false): string {
  const parsed = parseTypeValue(type);
  if (compact) return typePrefix(type);
  if (parsed.base === 'array' || parsed.base === 'file') return cleanTypeName(type);
  return fullTypeLabel(type);
}

export const CONDITION_OPERATOR_KEYS = [
  'equals',
  'not_equals',
  'contains',
  'not_contains',
  'is_empty',
  'is_not_empty',
  'gt',
  'gte',
  'lt',
  'lte',
] as const;

export function isEmptyOperator(operator: string): boolean {
  return operator === 'is_empty' || operator === 'is_not_empty';
}

export const CODE_LANGUAGE_OPTIONS = [
  { label: 'Python', value: 'python' },
  { label: 'JavaScript', value: 'javascript' },
];

export const HTTP_METHOD_OPTIONS = ['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'HEAD'].map((value) => ({
  label: value,
  value,
}));

export const HTTP_BODY_TYPE_KEYS = ['none', 'json', 'form-data', 'x-www-form-urlencoded', 'raw-text'] as const;

export const KNOWN_CAPABILITIES = [
  'knowledge.search@v1',
  'knowledge.browse@v1',
  'knowledge.read_document@v1',
  'research.search_web@v1',
  'research.collect_url@v1',
  'research.progressive@v1',
  'document.parse@v1',
  'document.extract_resources@v1',
  'document.review_source@v1',
  'document.annotate@v1',
  'document.transform@v1',
  'document.fill_form@v1',
  'vision.extract_facts@v1',
  'data.compute_metrics@v1',
  'data.run_script@v1',
  'artifact.table_generate@v1',
  'artifact.export@v1',
  'presentation.create@v1',
  'content.produce@v1',
  'image.generate@v1',
  'browser.task@v1',
  'skills.install_skillhub@v1',
];

function pushVariable(out: VariableOption[], group: string, name: string, ref: string) {
  if (!name || !ref) return;
  out.push({ group, label: `${group}.${name}`, ref });
}

/** Collect variables that can be referenced from the current node. */
export function collectVariables(graph: DagGraph, excludeId: string): VariableOption[] {
  const out: VariableOption[] = [];
  for (const node of graph.nodes || []) {
    if (!node || node.id === excludeId) continue;
    const config = node.config || {};
    const group = node.type === 'start' ? '开始' : (node.title || node.id);
    if (node.type === 'start') {
      for (const item of config.inputs || []) {
        if (item?.name) pushVariable(out, '开始', item.name, `start.${item.name}`);
      }
      continue;
    }
    if (node.type === 'input') {
      for (const item of config.inputs || []) {
        if (item?.name) pushVariable(out, group, item.name, `${node.id}.${item.name}`);
      }
      continue;
    }
    if (node.type === 'end' || node.type === 'output') continue;
    if (node.type === 'variable') {
      if (config.name) pushVariable(out, 'vars', String(config.name), `vars.${config.name}`);
      for (const group of Array.isArray(config.groups) ? config.groups : []) {
        if (group?.name) pushVariable(out, group, String(group.name), `vars.${group.name}`);
      }
      continue;
    }
    if (node.type === 'condition') {
      pushVariable(out, group, 'result', `${node.id}.result`);
      continue;
    }
    if (node.type === 'setvariable') {
      for (const item of config.assignments || []) {
        if (item?.name) pushVariable(out, group, String(item.name), `${node.id}.${item.name}`);
      }
      continue;
    }
    if (node.type === 'question') {
      pushVariable(out, group, 'answer', `${node.id}.answer`);
      continue;
    }
    if (node.type === 'break' || node.type === 'continue') continue;
    if (node.type === 'loop' || node.type === 'batch') {
      pushVariable(out, group, 'item', `${node.id}.item`);
      pushVariable(out, group, 'index', `${node.id}.index`);
      for (const row of Array.isArray(config.inputParameters) ? config.inputParameters : []) {
        if (row?.name) pushVariable(out, group, String(row.name), `${node.id}.${row.name}`);
      }
      for (const row of Array.isArray(config.variableParameters) ? config.variableParameters : []) {
        if (row?.name) pushVariable(out, 'vars', String(row.name), `vars.${row.name}`);
      }
    }
    const outputs = Array.isArray(config.outputs) ? config.outputs : [];
    if (outputs.length) {
      for (const item of outputs) {
        if (item?.name) pushVariable(out, group, String(item.name), `${node.id}.${item.name}`);
      }
      continue;
    }
    if (node.type === 'llm') {
      const key = config.outputKey || 'text';
      pushVariable(out, group, String(key), `${node.id}.${key}`);
    } else if (node.type === 'tool' || node.type === 'knowledge') {
      pushVariable(out, group, 'result', `${node.id}.result`);
    } else if (node.type === 'json') {
      const key = config.outputKey || 'output';
      pushVariable(out, group, String(key), `${node.id}.${key}`);
    } else if (node.type === 'http') {
      const key = config.outputKey || 'response';
      pushVariable(out, group, String(key), `${node.id}.${key}`);
    } else if (node.type === 'text') {
      pushVariable(out, group, 'output', `${node.id}.output`);
    }
  }
  return out;
}
