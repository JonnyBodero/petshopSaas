import { apiClient } from './client'
import type { Paginated } from './types'
import type { PetSize } from './tutors'

export type AppointmentStatus = 'agendado' | 'em_atendimento' | 'concluido' | 'cancelado'

export interface Appointment {
  id: string
  tutor_id: string
  pet_id: string
  service_id: string
  professional_id: string
  start_at: string
  duration_minutes: number
  status: AppointmentStatus
  notes: string | null
  pet: {
    id: string
    name: string
    species: string
    breed: string | null
    size: PetSize
  }
  tutor: {
    id: string
    name: string
    phone: string | null
  }
  service: {
    id: string
    name: string
  }
  created_at: string
  updated_at: string
}

export interface AppointmentPayload {
  tutor_id: string
  pet_id: string
  service_id: string
  professional_id: string
  start_at: string
  notes?: string | null
}

export interface AppointmentListParams {
  data_inicial?: string
  data_final?: string
  professional_id?: string
  status?: AppointmentStatus
  limit?: number
  offset?: number
}

export interface AppointmentUpdatePayload {
  pet_id?: string
  professional_id?: string
  start_at?: string
  notes?: string | null
}

export async function listAppointments(
  params: AppointmentListParams = {},
): Promise<Paginated<Appointment>> {
  const { data } = await apiClient.get<Paginated<Appointment>>('/api/v1/appointments', { params })
  return data
}

export async function createAppointment(payload: AppointmentPayload): Promise<Appointment> {
  const { data } = await apiClient.post<Appointment>('/api/v1/appointments', payload)
  return data
}

export async function updateAppointment(
  appointmentId: string,
  payload: AppointmentUpdatePayload,
): Promise<Appointment> {
  const { data } = await apiClient.patch<Appointment>(
    `/api/v1/appointments/${appointmentId}`,
    payload,
  )
  return data
}

export async function updateAppointmentStatus(
  appointmentId: string,
  status: AppointmentStatus,
): Promise<Appointment> {
  const { data } = await apiClient.patch<Appointment>(
    `/api/v1/appointments/${appointmentId}/status`,
    { status },
  )
  return data
}

export const APPOINTMENT_STATUS_LABELS: Record<AppointmentStatus, string> = {
  agendado: 'Agendado',
  em_atendimento: 'Em atendimento',
  concluido: 'Concluído',
  cancelado: 'Cancelado',
}

export const APPOINTMENT_TRANSITIONS: Record<
  AppointmentStatus,
  Array<{ status: AppointmentStatus; label: string }>
> = {
  agendado: [
    { status: 'em_atendimento', label: 'Iniciar atendimento' },
    { status: 'cancelado', label: 'Cancelar' },
  ],
  em_atendimento: [
    { status: 'concluido', label: 'Concluir' },
    { status: 'cancelado', label: 'Cancelar' },
  ],
  concluido: [],
  cancelado: [],
}
