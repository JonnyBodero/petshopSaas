import { useCallback, useEffect, useState } from 'react'
import { parseApiError } from '../api/errors'
import type {
  ReferenceApi,
  ReferenceCreateInput,
  ReferenceItem,
  ReferenceUpdateInput,
} from '../api/references'

interface CatalogOptions {
  speciesId?: string
  includeInactive?: boolean
  enabled?: boolean
}

export interface ReferenceCatalogState {
  items: ReferenceItem[]
  isLoading: boolean
  error: string | null
  reload: () => void
  create: (input: string | ReferenceCreateInput) => Promise<ReferenceItem>
  update: (id: string, input: ReferenceUpdateInput) => Promise<ReferenceItem>
  remove: (id: string) => Promise<void>
  deactivate: (id: string) => Promise<ReferenceItem>
  reactivate: (id: string) => Promise<ReferenceItem>
}

export function useReferenceCatalog(
  api: ReferenceApi,
  options: CatalogOptions = {},
): ReferenceCatalogState {
  const { speciesId = '', includeInactive = false, enabled = true } = options
  const [items, setItems] = useState<ReferenceItem[]>([])
  const [isLoading, setIsLoading] = useState(enabled)
  const [error, setError] = useState<string | null>(null)
  const [version, setVersion] = useState(0)

  const reload = useCallback(() => {
    setVersion((current) => current + 1)
  }, [])

  useEffect(() => {
    let active = true
    if (!enabled) {
      setItems([])
      setIsLoading(false)
      setError(null)
      return
    }
    setIsLoading(true)
    setError(null)
    api
      .list({
        limit: 100,
        ...(includeInactive ? { include_inactive: true } : {}),
        ...(speciesId ? { species_id: speciesId } : {}),
      })
      .then((data) => {
        if (active) {
          setItems(data.items)
        }
      })
      .catch((loadError: unknown) => {
        if (active) {
          setError(parseApiError(loadError).message)
        }
      })
      .finally(() => {
        if (active) {
          setIsLoading(false)
        }
      })
    return () => {
      active = false
    }
  }, [api, enabled, includeInactive, speciesId, version])

  const create = useCallback(
    async (input: string | ReferenceCreateInput) => {
      const payload: ReferenceCreateInput =
        typeof input === 'string'
          ? { name: input, ...(speciesId ? { species_id: speciesId } : {}) }
          : input
      const created = await api.create(payload)
      setItems((current) => {
        const exists = current.some((item) => item.id === created.id)
        return exists
          ? current.map((item) => (item.id === created.id ? created : item))
          : [...current, created]
      })
      setVersion((current) => current + 1)
      return created
    },
    [api, speciesId],
  )

  const update = useCallback(
    async (id: string, input: ReferenceUpdateInput) => {
      const updated = await api.update(id, input)
      setItems((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      )
      return updated
    },
    [api],
  )

  const remove = useCallback(
    async (id: string) => {
      await api.remove(id)
      setItems((current) => current.filter((item) => item.id !== id))
    },
    [api],
  )

  const deactivate = useCallback(
    async (id: string) => {
      const updated = await api.deactivate(id)
      setItems((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      )
      return updated
    },
    [api],
  )

  const reactivate = useCallback(
    async (id: string) => {
      const updated = await api.reactivate(id)
      setItems((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      )
      return updated
    },
    [api],
  )

  return { items, isLoading, error, reload, create, update, remove, deactivate, reactivate }
}
