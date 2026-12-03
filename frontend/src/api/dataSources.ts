import { apiFetch } from './client';

export type DeSchemaFieldType =
  | 'string'
  | 'text'
  | 'number'
  | 'decimal'
  | 'boolean'
  | 'datetime'
  | 'json'
  | 'enum';

export interface DeSchemaField {
  key: string;
  type: DeSchemaFieldType;
  required?: boolean;
  enumValues?: string[];
  description?: string;
}

export interface DeSchemaTable {
  key: string;
  displayName: string;
  fields: DeSchemaField[];
}

export interface DeDataSourceSchemaCreate {
  tables: DeSchemaTable[];
}

export interface DeDataSourceSchemaView extends DeDataSourceSchemaCreate {}

export interface DeDataSourceSummary {
  id: string;
  name: string;
  description?: string;
  kind: 'managed' | 'external';
  tableCount: number;
  connectionMode: 'shared' | 'dedicated';
  status: string;
}

export interface DeDataSourceCreatePayload {
  name: string;
  description?: string;
  schema: DeDataSourceSchemaCreate;
  connectionMode?: 'shared' | 'dedicated';
  kind?: 'managed' | 'external';
}

export function listDataSources() {
  return apiFetch<DeDataSourceSummary[]>('/data-sources');
}

export function createDataSource(payload: DeDataSourceCreatePayload) {
  return apiFetch<DeDataSourceSummary>('/data-sources', {
    method: 'POST',
    body: JSON.stringify(payload)
  });
}

export function getDataSource(id: string) {
  return apiFetch<DeDataSourceSummary>(`/data-sources/${id}`);
}

export function getDataSourceSchema(id: string) {
  return apiFetch<DeDataSourceSchemaView>(`/data-sources/${id}/schema`);
}

export interface DeDataSourceDeleteImpact {
  boundEventCount: number;
}

export function getDataSourceDeleteImpact(id: string) {
  return apiFetch<DeDataSourceDeleteImpact>(`/data-sources/${id}/delete-impact`);
}

export function deleteDataSource(id: string) {
  return apiFetch<void>(`/data-sources/${id}`, {
    method: 'DELETE'
  });
}
