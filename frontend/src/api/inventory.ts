import { apiClient } from './client';

// ── Inventory Types ──────────────────────────────────────────

export interface Material {
  id: number;
  material_code: string;
  name: string;
  material_type?: string;
  specification?: string;
  current_quantity: number;
  minimum_quantity: number;
  unit?: string;
  status: string;
  storage_location?: string;
  description?: string;
  created_at?: string;
  updated_at?: string;
}

export interface MaterialLot {
  id: number;
  material_id: number;
  lot_number: string;
  supplier?: string;
  quantity: number;
  remaining_quantity: number;
  unit?: string;
  received_date?: string;
  expiry_date?: string;
  status: string;
  certificate_of_analysis?: string;
  created_at?: string;
  updated_at?: string;
}

export interface MaterialUsage {
  id: number;
  lot_id: number;
  material_name?: string;
  lot_number?: string;
  quantity_used: number;
  unit?: string;
  used_by?: string;
  purpose?: string;
  used_date?: string;
  created_at?: string;
}

export interface PurchaseRequest {
  id: number;
  request_number: string;
  material_id?: number;
  material_name?: string;
  quantity: number;
  unit?: string;
  estimated_cost?: number;
  status: string;
  required_date?: string;
  requested_by?: string;
  description?: string;
  created_at?: string;
  updated_at?: string;
}

export interface InventoryDashboard {
  total_materials: number;
  low_stock: number;
  expiring_soon: number;
  pending_purchases: number;
  materials_by_status: Record<string, number>;
  materials_by_type: Record<string, number>;
}

// ── Materials ──────────────────────────────────────────

export const listMaterials = (params?: { status?: string; material_type?: string; page?: number; page_size?: number }) =>
  apiClient.get<Material[]>('/api/inventory/materials', { params }).then((r) => r.data);

export const createMaterial = (data: Partial<Material>) =>
  apiClient.post<Material>('/api/inventory/materials', data).then((r) => r.data);

export const updateMaterial = (id: number, data: Partial<Material>) =>
  apiClient.put<Material>(`/api/inventory/materials/${id}`, data).then((r) => r.data);

// ── Lots ──────────────────────────────────────────

export const listLots = (materialId: number, params?: { status?: string; page?: number; page_size?: number }) =>
  apiClient.get<MaterialLot[]>(`/api/inventory/materials/${materialId}/lots`, { params }).then((r) => r.data);

// ── Usage ──────────────────────────────────────────

export const recordUsage = (lotId: number, data: Partial<MaterialUsage>) =>
  apiClient.post<MaterialUsage>(`/api/inventory/lots/${lotId}/usage`, data).then((r) => r.data);

// ── Purchase Requests ──────────────────────────────────────────

export const listPurchaseRequests = (params?: { status?: string; page?: number; page_size?: number }) =>
  apiClient.get<PurchaseRequest[]>('/api/inventory/purchase-requests', { params }).then((r) => r.data);

export const createPurchaseRequest = (data: Partial<PurchaseRequest>) =>
  apiClient.post<PurchaseRequest>('/api/inventory/purchase-requests', data).then((r) => r.data);

// ── Dashboard ──────────────────────────────────────────

export const getInventoryDashboard = () =>
  apiClient.get<InventoryDashboard>('/api/inventory/dashboard').then((r) => r.data);
