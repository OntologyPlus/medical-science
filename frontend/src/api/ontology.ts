import { apiClient } from './client';

export interface LinkTypeDefinition {
  name: string;
  source_type: string;
  target_type: string;
  description: string;
  is_bidirectional: boolean;
  properties_schema: Record<string, unknown> | null;
}

export interface LinkInfo {
  id: number;
  link_type: string;
  source_type: string;
  source_id: number;
  target_type: string;
  target_id: number;
  properties: Record<string, unknown> | null;
  created_by: number | null;
  created_at: string;
  direction: 'outgoing' | 'incoming';
}

export interface LinkedObject {
  object_type: string;
  object_id: number;
  link_type: string;
  link_id: number;
  direction: 'outgoing' | 'incoming';
  properties: Record<string, unknown> | null;
}

export interface ObjectTypeDefinition {
  name: string;
  display_name: string;
  icon: string;
  key_fields: string[];
  searchable_fields: string[];
  api_prefix: string;
  description: string;
}

export async function listObjectTypes(): Promise<ObjectTypeDefinition[]> {
  const res = await apiClient.get('/api/ontology/types');
  return res.data;
}

export async function getObjectType(typeName: string): Promise<ObjectTypeDefinition> {
  const res = await apiClient.get(`/api/ontology/types/${typeName}`);
  return res.data;
}

export async function getObjectLinks(
  typeName: string,
  objectId: number,
  direction: string = 'both',
  linkType?: string,
): Promise<LinkInfo[]> {
  const params: Record<string, string> = { direction };
  if (linkType) params.link_type = linkType;
  const res = await apiClient.get(`/api/ontology/types/${typeName}/${objectId}/links`, { params });
  return res.data;
}

export async function getLinkedObjects(
  typeName: string,
  objectId: number,
  linkType?: string,
  direction: string = 'both',
): Promise<LinkedObject[]> {
  const params: Record<string, string> = { direction };
  if (linkType) params.link_type = linkType;
  const res = await apiClient.get(`/api/ontology/types/${typeName}/${objectId}/linked-objects`, { params });
  return res.data;
}

export async function listLinkTypes(): Promise<LinkTypeDefinition[]> {
  const res = await apiClient.get('/api/links/types');
  return res.data;
}

export async function createLink(data: {
  link_type: string;
  source_type: string;
  source_id: number;
  target_type: string;
  target_id: number;
  properties?: Record<string, unknown>;
}): Promise<{ id: number; link_type: string }> {
  const res = await apiClient.post('/api/links', data);
  return res.data;
}

export async function deleteLink(linkId: number): Promise<void> {
  await apiClient.delete(`/api/links/${linkId}`);
}
