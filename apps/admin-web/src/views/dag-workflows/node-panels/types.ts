import type { ComputedRef, InjectionKey } from 'vue';
import type { DagGraph } from '@/api/dag-workflows';
import type { DataSourceResourceKind } from '@/api/data-sources';

export interface VariableOption {
  label: string;
  ref: string;
  group: string;
}

export interface NodePanelContext {
  variables: ComputedRef<VariableOption[]>;
}

export const NODE_PANEL_CONTEXT: InjectionKey<NodePanelContext> = Symbol('dag-node-panel-context');

export interface InputParameterRow {
  name: string;
  value: string;
  type?: string;
}

export interface OutputSchemaRow {
  name: string;
  type?: string;
  typeLabel?: string;
  children?: any[];
  description?: string;
  required?: boolean;
  default?: unknown;
}

export interface ConditionRow {
  left: string;
  operator: string;
  right: string;
}

export interface ConditionBranch {
  logic: 'AND' | 'OR';
  conditions: ConditionRow[];
}

export interface SettingOnErrorValue {
  settingOnErrorIsOpen?: boolean;
  json?: string;
  timeout?: number;
  retryTimes?: string | number;
  handleType?: string;
  firstResponseTimeout?: boolean;
  defaultContent?: string;
}

export interface DagPanelProps {
  node: {
    id: string;
    type: string;
    title: string;
    config: Record<string, any>;
  };
  graph: DagGraph;
}

export interface DatabasePickerSelection {
  id: string;
  name: string;
  description: string;
  kind: DataSourceResourceKind;
  dataSourceId: string;
  dataSourceName: string;
  provider: string;
}
