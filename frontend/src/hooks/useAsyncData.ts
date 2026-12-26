import { useCallback, useEffect, useRef, useState } from 'react'
import { parseApiError } from '../api/errors'

export interface AsyncDataState<T> {
  data: T | null
  error: string | null
  isLoading: boolean
  reload: () => void
  setData: (data: T | null) => void
}

export function useAsyncData<T>(loader: () => Promise<T>, depsKey = ''): AsyncDataState<T> {
  const loaderRef = useRef(loader)
  loaderRef.current = loader
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [version, setVersion] = useState(0)

  const reload = useCallback(() => {
    setVersion((current) => current + 1)
  }, [])

  useEffect(() => {
    let active = true
    setIsLoading(true)
    setError(null)

    loaderRef
      .current()
      .then((result) => {
        if (active) {
          setData(result)
        }
      })
      .catch((err: unknown) => {
        if (active) {
          setError(parseApiError(err).message)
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
  }, [depsKey, version])

  return { data, error, isLoading, reload, setData }
}
