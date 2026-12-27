import { apiClient } from './client'
import type { Paginated } from './types'

export type FinancialEntryType = 'revenue' | 'reversal' | 'expense'

export interface FinancialEntry {
  id: string
  entry_type: FinancialEntryType
  description_id: string | null
  description: string
  category_id: string | null
  category: string | null
  amount: string
  occurred_at: string
  source_sale_id: string | null
  created_by_user_id: string
  created_at: string
}

export interface FinancialSummary {
  start_date: string
  end_date: string
  total_revenue: string
  total_expense: string
  balance: string
}

export interface ExpensePayload {
  description_id: string
  category_id: string
  amount: string
  date: string
}

export async function getFinancialSummary(
  startDate: string,
  endDate: string,
): Promise<FinancialSummary> {
  const { data } = await apiClient.get<FinancialSummary>('/api/v1/financial/summary', {
    params: { start_date: startDate, end_date: endDate },
  })
  return data
}

export async function listFinancialEntries(params: {
  start_date: string
  end_date: string
  entry_type?: FinancialEntryType
  limit?: number
  offset?: number
}): Promise<Paginated<FinancialEntry>> {
  const { data } = await apiClient.get<Paginated<FinancialEntry>>('/api/v1/financial/entries', {
    params,
  })
  return data
}

export async function createExpense(payload: ExpensePayload): Promise<FinancialEntry> {
  const { data } = await apiClient.post<FinancialEntry>('/api/v1/financial/expenses', payload)
  return data
}

export const ENTRY_TYPE_LABELS: Record<FinancialEntryType, string> = {
  revenue: 'Receita',
  reversal: 'Estorno',
  expense: 'Despesa',
}
