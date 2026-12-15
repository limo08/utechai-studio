import { apiClient } from './client';

export interface DataSourceFieldDefinition {
  key: string;
  required: boolean;
  secret: boolean;
  default: string;
  maxLength: number;
}

export interface DataSourceProviderDefinition {
  key: string;
  label: string;
  fields: DataSourceFieldDefinition[];
}

export interface DataSourceItem {
  id: string;
  name: string;
  provider: string;
  providerLabel: string;
  enabled: boolean;
  config: Record<string, string>;
  secrets: Record<string, string>;
  createdAt: string;
  updatedAt: string;
  createdBy: string;
  updatedBy: string;
}

export interface DataSourcePayload {
  name: string;
  provider: string;
  enabled: boolean;
  config: Record<string, string>;
}

export interface DataSourceTestPayload {
  provider: string;
  config: Record<string, string>;
  dataSourceId?: string;
}

export interface DataSourceTestResult {
  ok: boolean;
  message: string;
  provider: string;
}

export async function fetchDataSources(): Promise<DataSourceItem[]> {
  const { data } = await apiClient.get<DataSourceItem[]>('/api/settings/data-sources');
  return data;
}

export async function fetchDataSourceProviders(): Promise<DataSourceProviderDefinition[]> {
  const { data } = await apiClient.get<DataSourceProviderDefinition[]>('/api/settings/data-sources/providers');
  return data;
}

export async function createDataSource(payload: DataSourcePayload): Promise<DataSourceItem> {
  const { data } = await apiClient.post<DataSourceItem>('/api/settings/data-sources', payload);
  return data;
}

export async function updateDataSource(id: string, payload: DataSourcePayload): Promise<DataSourceItem> {
  const { data } = await apiClient.put<DataSourceItem>(`/api/settings/data-sources/${id}`, payload);
  return data;
}

export async function updateDataSourceStatus(id: string, enabled: boolean): Promise<DataSourceItem> {
  const { data } = await apiClient.patch<DataSourceItem>(`/api/settings/data-sources/${id}/status`, { enabled });
  return data;
}

export async function deleteDataSource(id: string): Promise<{ id: string }> {
  const { data } = await apiClient.delete<{ id: string }>(`/api/settings/data-sources/${id}`);
  return data;
}

export async function testDataSourceConnection(payload: DataSourceTestPayload): Promise<DataSourceTestResult> {
  const { data } = await apiClient.post<DataSourceTestResult>('/api/settings/data-sources/test', payload, { timeout: 30000 });
  return data;
}

export type DataSourceResourceKind = 'table' | 'bucket' | '';

export interface DataSourceResource {
  id: string;
  name: string;
  description: string;
}

export interface DataSourceResourceList {
  kind: DataSourceResourceKind;
  items: DataSourceResource[];
}

export async function fetchDataSourceResources(id: string): Promise<DataSourceResourceList> {
  const { data } = await apiClient.get<DataSourceResourceList>(
    `/api/settings/data-sources/${encodeURIComponent(id)}/resources`,
    { timeout: 30000 },
  );
  return {
    kind: data?.kind === 'bucket' || data?.kind === 'table' ? data.kind : '',
    items: Array.isArray(data?.items) ? data.items : [],
  };
}
