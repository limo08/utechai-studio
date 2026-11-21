import { apiClient } from '@utech-admin-web/api/client'

export type ResourceType = 'directory' | 'document'
export type SubjectType = 'everyone' | 'user' | 'department' | 'role' | 'admin' | 'admin_role'
export type AclPermission = 'view' | 'download' | 'manage'
export type AclEffect = 'allow' | 'deny'

export interface AclBinding {
  id: string
  resourceType: ResourceType
  resourceId: string
  subjectType: SubjectType
  subjectId: string
  permission: AclPermission
  effect: AclEffect
  inherited: boolean
  sourceResourceId: string
  sourceResourceName: string
}

export interface AclSubjectOption {
  id: string
  name?: string
  loginName?: string
  email?: string
  orgName?: string
  pathNames?: string[]
  systemKey?: string
}

export interface AclSubjects {
  departments: AclSubjectOption[]
  roles: AclSubjectOption[]
  users: AclSubjectOption[]
  adminRoles: string[]
}

export interface FieldPolicy {
  id: string
  name: string
  enabled: boolean
  resourceType: 'all' | ResourceType
  resourceId: string
  patterns: Array<{ name: string; regex: string }>
  replacement: string
  visibleTo: Array<{ subjectType: SubjectType; subjectId: string }>
}

export interface BindingInput {
  resourceType: ResourceType
  resourceId: string
  subjectType: SubjectType
  subjectId: string
  permission: AclPermission
  effect: AclEffect
}

export interface EffectivePermissionResult {
  allowed: boolean
  protected: boolean
  reason: string
  action: AclPermission
  matchedBindingIds: string[]
  bindings: AclBinding[]
}

export async function fetchBindings(
  resourceType: ResourceType,
  resourceId: string,
  includeInherited = true,
): Promise<AclBinding[]> {
  const { data } = await apiClient.get<AclBinding[]>('/api/enterprise/knowledge-acl/bindings', {
    params: { resourceType, resourceId, includeInherited },
  })
  return data
}

export async function createBinding(payload: BindingInput): Promise<AclBinding> {
  const { data } = await apiClient.post<AclBinding>('/api/enterprise/knowledge-acl/bindings', payload)
  return data
}

export async function deleteBinding(bindingId: string): Promise<void> {
  await apiClient.delete(`/api/enterprise/knowledge-acl/bindings/${bindingId}`)
}

export async function fetchSubjects(keyword = ''): Promise<AclSubjects> {
  const { data } = await apiClient.get<AclSubjects>('/api/enterprise/knowledge-acl/subjects', {
    params: { keyword },
  })
  return data
}

export async function previewEffectivePermission(payload: {
  resourceType: ResourceType
  resourceId: string
  subjectType: SubjectType
  subjectId: string
  action: AclPermission
}): Promise<EffectivePermissionResult> {
  const { data } = await apiClient.post<EffectivePermissionResult>(
    '/api/enterprise/knowledge-acl/effective-permission',
    payload,
  )
  return data
}

export async function fetchFieldPolicies(): Promise<FieldPolicy[]> {
  const { data } = await apiClient.get<FieldPolicy[]>('/api/enterprise/knowledge-acl/field-policies')
  return data
}

export async function createFieldPolicy(payload: {
  name: string
  enabled: boolean
  resourceType: 'all' | ResourceType
  resourceId: string
  patterns: Array<{ name: string; regex: string }>
  replacement: string
  visibleTo: Array<{ subjectType: SubjectType; subjectId: string }>
}): Promise<FieldPolicy> {
  const { data } = await apiClient.post<FieldPolicy>(
    '/api/enterprise/knowledge-acl/field-policies',
    payload,
  )
  return data
}

export async function deleteFieldPolicy(policyId: string): Promise<void> {
  await apiClient.delete(`/api/enterprise/knowledge-acl/field-policies/${policyId}`)
}
