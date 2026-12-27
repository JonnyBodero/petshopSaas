import { apiClient } from './client'
import type { Paginated } from './types'

export interface ReferenceItem {
  id: string
  name: string
  is_active: boolean
  species_id?: string
}

export interface ReferenceListParams {
  include_inactive?: boolean
  limit?: number
  offset?: number
  species_id?: string
}

export interface ReferenceCreateInput {
  name: string
  species_id?: string
}

export interface ReferenceUpdateInput {
  name: string
  species_id?: string
}

export interface ReferenceApi {
  list: (params?: ReferenceListParams) => Promise<Paginated<ReferenceItem>>
  create: (input: ReferenceCreateInput) => Promise<ReferenceItem>
  update: (id: string, input: ReferenceUpdateInput) => Promise<ReferenceItem>
  remove: (id: string) => Promise<void>
  deactivate: (id: string) => Promise<ReferenceItem>
  reactivate: (id: string) => Promise<ReferenceItem>
}

function createReferenceApi(resource: string): ReferenceApi {
  const basePath = `/api/v1/${resource}`
  return {
    async list(params = {}) {
      const { data } = await apiClient.get<Paginated<ReferenceItem>>(basePath, { params })
      return data
    },
    async create(input) {
      const { data } = await apiClient.post<ReferenceItem>(basePath, input)
      return data
    },
    async update(id, input) {
      const { data } = await apiClient.patch<ReferenceItem>(`${basePath}/${id}`, input)
      return data
    },
    async remove(id) {
      await apiClient.delete(`${basePath}/${id}`)
    },
    async deactivate(id) {
      const { data } = await apiClient.post<ReferenceItem>(`${basePath}/${id}/deactivate`)
      return data
    },
    async reactivate(id) {
      const { data } = await apiClient.post<ReferenceItem>(`${basePath}/${id}/reactivate`)
      return data
    },
  }
}

export const AUXILIARY_APIS = {
  productNames: createReferenceApi('product-names'),
  productCategories: createReferenceApi('product-categories'),
  productUnits: createReferenceApi('product-units'),
  petSpecies: createReferenceApi('pet-species'),
  petBreeds: createReferenceApi('pet-breeds'),
  expenseDescriptions: createReferenceApi('expense-descriptions'),
  expenseCategories: createReferenceApi('expense-categories'),
} as const

export type AuxiliaryApiKey = keyof typeof AUXILIARY_APIS
