import { apiClient } from './client';

// ── Equipment Types ──────────────────────────────────────────

export interface Equipment {
  id: number;
  equipment_id: string;
  name: string;
  category?: string;
  manufacturer?: string;
  model?: string;
  serial_number?: string;
  location?: string;
  status: string;
  calibration_status?: string;
  last_calibration_date?: string;
  next_calibration_date?: string;
  description?: string;
  created_at?: string;
  updated_at?: string;
}

export interface EquipmentReservation {
  id: number;
  equipment_id: number;
  equipment_name?: string;
  title: string;
  reserved_by?: string;
  start_time: string;
  end_time: string;
  status: string;
  purpose?: string;
  created_at?: string;
  updated_at?: string;
}

export interface MaintenanceRecord {
  id: number;
  equipment_id: number;
  maintenance_type: string;
  description: string;
  performed_by?: string;
  start_date?: string;
  end_date?: string;
  cost?: number;
  status: string;
  notes?: string;
  created_at?: string;
  updated_at?: string;
}

export interface EquipmentUsageLog {
  id: number;
  equipment_id: number;
  user_name?: string;
  start_time: string;
  end_time?: string;
  purpose?: string;
  notes?: string;
  created_at?: string;
}

export interface EquipmentDashboard {
  total_equipment: number;
  active_equipment: number;
  under_maintenance: number;
  calibration_due: number;
  equipment_by_status: Record<string, number>;
  equipment_by_category: Record<string, number>;
}

// ── Equipment ──────────────────────────────────────────

export const listEquipment = (params?: { status?: string; category?: string; page?: number; page_size?: number }) =>
  apiClient.get<Equipment[]>('/api/equipment/equipment', { params }).then((r) => r.data);

export const createEquipment = (data: Partial<Equipment>) =>
  apiClient.post<Equipment>('/api/equipment/equipment', data).then((r) => r.data);

export const updateEquipment = (id: number, data: Partial<Equipment>) =>
  apiClient.put<Equipment>(`/api/equipment/equipment/${id}`, data).then((r) => r.data);

// ── Reservations ──────────────────────────────────────────

export const listReservations = (equipmentId: number, params?: { status?: string; page?: number; page_size?: number }) =>
  apiClient.get<EquipmentReservation[]>(`/api/equipment/equipment/${equipmentId}/reservations`, { params }).then((r) => r.data);

export const createReservation = (equipmentId: number, data: Partial<EquipmentReservation>) =>
  apiClient.post<EquipmentReservation>(`/api/equipment/equipment/${equipmentId}/reservations`, data).then((r) => r.data);

// ── Maintenance ──────────────────────────────────────────

export const listMaintenance = (equipmentId: number, params?: { status?: string; page?: number; page_size?: number }) =>
  apiClient.get<MaintenanceRecord[]>(`/api/equipment/equipment/${equipmentId}/maintenance`, { params }).then((r) => r.data);

export const createMaintenance = (equipmentId: number, data: Partial<MaintenanceRecord>) =>
  apiClient.post<MaintenanceRecord>(`/api/equipment/equipment/${equipmentId}/maintenance`, data).then((r) => r.data);

// ── Usage Logs ──────────────────────────────────────────

export const listUsageLogs = (equipmentId: number, params?: { page?: number; page_size?: number }) =>
  apiClient.get<EquipmentUsageLog[]>(`/api/equipment/equipment/${equipmentId}/usage-logs`, { params }).then((r) => r.data);

export const createUsageLog = (equipmentId: number, data: Partial<EquipmentUsageLog>) =>
  apiClient.post<EquipmentUsageLog>(`/api/equipment/equipment/${equipmentId}/usage-logs`, data).then((r) => r.data);

// ── Dashboard ──────────────────────────────────────────

export const getEquipmentDashboard = () =>
  apiClient.get<EquipmentDashboard>('/api/equipment/dashboard').then((r) => r.data);
