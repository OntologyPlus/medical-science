import { apiClient } from './client';

export type DictionaryAttribute = {
  name: string;
  title: string;
  description?: string;
  comments?: string;
  examples?: string[];
  required?: boolean;
  recommended?: boolean;
  range?: string;
  pattern?: string;
};

export type ClassDictionary = {
  class_name: string;
  description?: string;
  schema_version?: string;
  validator_version?: string;
  attributes: DictionaryAttribute[];
};

export const getDictionaryOverview = () =>
  apiClient.get<{
    validator_version: string;
    template_version: string;
    classes: { name: string; description?: string; slot_count: number }[];
  }>('/api/clinical-dictionary').then((r) => r.data);

export const getClassDictionary = (className: string) =>
  apiClient.get<ClassDictionary>(`/api/clinical-dictionary/classes/${className}`).then((r) => r.data);
