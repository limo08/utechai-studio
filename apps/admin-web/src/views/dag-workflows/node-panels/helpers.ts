import type { InputParameterRow, OutputSchemaRow, SettingOnErrorValue } from './types';

export function ensureArray<T = any>(config: Record<string, any>, key: string, fallback: T[] = []): T[] {
  if (!Array.isArray(config[key])) {
    config[key] = fallback;
  }
  return config[key] as T[];
}

export function ensureString(config: Record<string, any>, key: string, fallback = ''): string {
  if (typeof config[key] !== 'string') {
    config[key] = fallback;
  }
  return config[key] as string;
}

export function ensureNumber(config: Record<string, any>, key: string, fallback: number): number {
  if (typeof config[key] !== 'number' || Number.isNaN(config[key])) {
    config[key] = fallback;
  }
  return config[key] as number;
}

export function ensureObject<T extends Record<string, any>>(config: Record<string, any>, key: string, fallback: T): T {
  if (!config[key] || typeof config[key] !== 'object' || Array.isArray(config[key])) {
    config[key] = fallback;
  }
  return config[key] as T;
}

export function ensureSettingOnError(config: Record<string, any>): SettingOnErrorValue {
  return ensureObject<SettingOnErrorValue>(config, 'settingOnError', {
    settingOnErrorIsOpen: false,
    json: '{}',
  });
}

export function rowsFromObject(value: unknown): InputParameterRow[] {
  if (Array.isArray(value)) {
    return value.map((item) => ({
      name: String(item?.name ?? ''),
      value: String(item?.value ?? item?.input ?? ''),
    }));
  }
  if (value && typeof value === 'object') {
    return Object.entries(value as Record<string, unknown>).map(([name, item]) => ({
      name,
      value: typeof item === 'string' ? item : JSON.stringify(item ?? ''),
    }));
  }
  return [];
}

export function objectFromRows(rows: InputParameterRow[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const row of rows || []) {
    if (row?.name) out[row.name] = row.value ?? '';
  }
  return out;
}

export function ensureOutputs(config: Record<string, any>, fallback: OutputSchemaRow[] = []): OutputSchemaRow[] {
  return ensureArray<OutputSchemaRow>(config, 'outputs', fallback);
}

export function ensureInputParameters(config: Record<string, any>, fallback: InputParameterRow[] = []): InputParameterRow[] {
  return ensureArray<InputParameterRow>(config, 'inputParameters', fallback);
}
