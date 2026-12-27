import { apiClient } from './client'
import type { Paginated } from './types'

export type PetSize = 'small' | 'medium' | 'large'

export interface Tutor {
  id: string
  name: string
  phone: string | null
  email: string | null
  notes: string | null
  is_active: boolean
}

export interface Pet {
  id: string
  tutor_id: string
  name: string
  species: string
  species_id: string
  breed: string | null
  breed_id: string | null
  size: PetSize
  birth_date: string | null
  weight_kg: string | null
  health_notes: string | null
  is_active: boolean
}

export interface HistoryItem {
  type: 'appointment' | 'sale'
  id: string
  occurred_at: string
  description: string
  status: string
  amount: string | null
}

export interface TutorPayload {
  name: string
  phone?: string | null
  email?: string | null
  notes?: string | null
}

export interface PetPayload {
  name: string
  species_id: string
  breed_id?: string | null
  size: PetSize
  birth_date?: string | null
  weight_kg?: string | null
  health_notes?: string | null
}

export interface TutorListParams {
  q?: string
  include_inactive?: boolean
  limit?: number
  offset?: number
}

export async function listTutors(params: TutorListParams = {}): Promise<Paginated<Tutor>> {
  const { data } = await apiClient.get<Paginated<Tutor>>('/api/v1/tutors', { params })
  return data
}

export async function createTutor(payload: TutorPayload): Promise<Tutor> {
  const { data } = await apiClient.post<Tutor>('/api/v1/tutors', payload)
  return data
}

export async function updateTutor(tutorId: string, payload: TutorPayload): Promise<Tutor> {
  const { data } = await apiClient.patch<Tutor>(`/api/v1/tutors/${tutorId}`, payload)
  return data
}

export async function deactivateTutor(tutorId: string): Promise<Tutor> {
  const { data } = await apiClient.post<Tutor>(`/api/v1/tutors/${tutorId}/deactivate`)
  return data
}

export async function reactivateTutor(tutorId: string): Promise<Tutor> {
  const { data } = await apiClient.post<Tutor>(`/api/v1/tutors/${tutorId}/reactivate`)
  return data
}

export async function getTutorHistory(
  tutorId: string,
  params: { limit?: number; offset?: number } = {},
): Promise<Paginated<HistoryItem>> {
  const { data } = await apiClient.get<Paginated<HistoryItem>>(
    `/api/v1/tutors/${tutorId}/history`,
    { params },
  )
  return data
}

export async function listTutorPets(
  tutorId: string,
  params: { include_inactive?: boolean; limit?: number; offset?: number } = {},
): Promise<Paginated<Pet>> {
  const { data } = await apiClient.get<Paginated<Pet>>(`/api/v1/tutors/${tutorId}/pets`, {
    params,
  })
  return data
}

export async function createPet(tutorId: string, payload: PetPayload): Promise<Pet> {
  const { data } = await apiClient.post<Pet>(`/api/v1/tutors/${tutorId}/pets`, payload)
  return data
}

export async function updatePet(petId: string, payload: PetPayload): Promise<Pet> {
  const { data } = await apiClient.patch<Pet>(`/api/v1/pets/${petId}`, payload)
  return data
}

export async function deactivatePet(petId: string): Promise<Pet> {
  const { data } = await apiClient.post<Pet>(`/api/v1/pets/${petId}/deactivate`)
  return data
}

export async function reactivatePet(petId: string): Promise<Pet> {
  const { data } = await apiClient.post<Pet>(`/api/v1/pets/${petId}/reactivate`)
  return data
}

export async function getPetHistory(
  petId: string,
  params: { limit?: number; offset?: number } = {},
): Promise<Paginated<HistoryItem>> {
  const { data } = await apiClient.get<Paginated<HistoryItem>>(`/api/v1/pets/${petId}/history`, {
    params,
  })
  return data
}

export const PET_SIZE_LABELS: Record<PetSize, string> = {
  small: 'Pequeno',
  medium: 'Médio',
  large: 'Grande',
}
