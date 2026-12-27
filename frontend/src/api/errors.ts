import axios from 'axios'
import type { ApiErrorEnvelope } from './auth'

export interface ParsedApiError {
  message: string
  fields: Record<string, string>
  code?: string
  status?: number
}

export function parseApiError(error: unknown): ParsedApiError {
  if (axios.isAxiosError<ApiErrorEnvelope>(error)) {
    const data = error.response?.data
    const fields: Record<string, string> = {}

    if (Array.isArray(data?.errors)) {
      for (const detail of data.errors) {
        if (
          detail &&
          typeof detail === 'object' &&
          typeof detail.field === 'string' &&
          typeof detail.message === 'string'
        ) {
          fields[detail.field] = detail.message
        }
      }
    }

    if (error.code === 'ECONNABORTED') {
      return {
        message: 'O servidor demorou para responder. Tente novamente.',
        fields,
        code: data?.code,
      }
    }

    if (!error.response) {
      return {
        message: 'Não foi possível conectar à API. Verifique sua conexão e tente novamente.',
        fields,
      }
    }

    if (typeof data?.message === 'string' && data.message.trim().length > 0) {
      return {
        message: data.message,
        fields,
        code: data.code,
        status: error.response.status,
      }
    }

    return {
      message: 'Não foi possível concluir a operação. Tente novamente.',
      fields,
      code: data?.code,
      status: error.response.status,
    }
  }

  if (error instanceof Error && error.message.trim().length > 0) {
    return { message: error.message, fields: {} }
  }

  return { message: 'Não foi possível concluir a operação. Tente novamente.', fields: {} }
}

export function getFieldError(fields: Record<string, string>, ...names: string[]): string | undefined {
  for (const name of names) {
    if (fields[name]) {
      return fields[name]
    }
  }
  return undefined
}
