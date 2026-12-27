import type { AppointmentStatus } from '../api/appointments'
import type { FinancialEntryType } from '../api/financial'
import type { BadgeTone } from '../components/ui/Badge'
import type { UserRole } from '../api/auth'

export function pad2(value: number): string {
  return String(value).padStart(2, '0')
}

export function toLocalDateString(date: Date = new Date()): string {
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`
}

export function toLocalDateTimeInputValue(date: Date = new Date()): string {
  return `${toLocalDateString(date)}T${pad2(date.getHours())}:${pad2(date.getMinutes())}`
}

export function dateInputToIso(value: string): string {
  return new Date(value).toISOString()
}

export function isoToLocalDateTimeInputValue(value: string): string {
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) {
    return ''
  }
  return toLocalDateTimeInputValue(parsed)
}

export function parseLocalDate(value: string): Date | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value)
  if (!match) {
    return null
  }
  const year = Number(match[1])
  const month = Number(match[2])
  const day = Number(match[3])
  const date = new Date(year, month - 1, day)
  if (
    date.getFullYear() !== year ||
    date.getMonth() !== month - 1 ||
    date.getDate() !== day
  ) {
    return null
  }
  return date
}

export function formatDate(value: string): string {
  const local = parseLocalDate(value)
  if (local) {
    return new Intl.DateTimeFormat('pt-BR', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
    }).format(local)
  }
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) {
    return value
  }
  return new Intl.DateTimeFormat('pt-BR', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(parsed)
}

export function formatDateTime(value: string): string {
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) {
    return value
  }
  return new Intl.DateTimeFormat('pt-BR', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(parsed)
}

export function formatTime(value: string): string {
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) {
    return value
  }
  return new Intl.DateTimeFormat('pt-BR', {
    hour: '2-digit',
    minute: '2-digit',
  }).format(parsed)
}

export function formatCurrency(value: string | null | undefined): string {
  if (value === null || value === undefined || value === '') {
    return '—'
  }
  const numeric = Number(value)
  if (Number.isNaN(numeric)) {
    return value
  }
  return new Intl.NumberFormat('pt-BR', {
    style: 'currency',
    currency: 'BRL',
  }).format(numeric)
}

export function formatDateOnlyLong(date: Date = new Date()): string {
  return new Intl.DateTimeFormat('pt-BR', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  }).format(date)
}

export function monthRange(reference: Date = new Date()): { start: string; end: string } {
  const start = new Date(reference.getFullYear(), reference.getMonth(), 1)
  return { start: toLocalDateString(start), end: toLocalDateString(reference) }
}

export function formatDecimal(value: string | null | undefined): string {
  if (value === null || value === undefined || value === '') {
    return '—'
  }
  const trimmed = value.trim()
  if (!/^-?\d+(?:\.\d+)?$/.test(trimmed)) {
    return value
  }
  const [whole, decimals = '00'] = trimmed.split('.')
  const padded = decimals.padEnd(2, '0').slice(0, 2)
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return `${grouped},${padded}`
}

export function formatDecimalInput(value: string | null | undefined): string {
  if (value === null || value === undefined || value === '') {
    return ''
  }
  return value.trim().replace('.', ',')
}

export function normalizeMoneyInput(value: string): string | null {
  const raw = value.trim().replace(/\s+/g, '')
  if (!raw) {
    return null
  }
  let normalized: string
  if (raw.includes(',')) {
    if (!/^(?:\d+|\d{1,3}(?:\.\d{3})+),\d{1,2}$/.test(raw)) {
      return null
    }
    normalized = raw.replace(/\./g, '').replace(',', '.')
  } else {
    if (!/^\d+(?:\.\d{1,2})?$/.test(raw)) {
      return null
    }
    normalized = raw
  }
  const [whole, decimals = ''] = normalized.split('.')
  return `${whole}.${decimals.padEnd(2, '0').slice(0, 2)}`
}

export const ROLE_LABELS: Record<UserRole, string> = {
  admin: 'Admin',
  attendant: 'Atendente',
  professional: 'Profissional',
}

export const APPOINTMENT_STATUS_TONES: Record<AppointmentStatus, BadgeTone> = {
  agendado: 'accent',
  em_atendimento: 'warning',
  concluido: 'success',
  cancelado: 'danger',
}

export const ENTRY_TYPE_TONES: Record<FinancialEntryType, BadgeTone> = {
  revenue: 'success',
  reversal: 'warning',
  expense: 'danger',
}
