import { useCallback, useEffect, useState } from 'react'

/**
 * Load data on mount (and when `dependencies` change).
 * `reload()` refetches without blanking the screen; `setData` allows
 * replacing the data with a fresh server response after an action.
 */
export function useAsync(loadData, dependencies) {
  const [state, setState] = useState({ data: null, error: null, isLoading: true })

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const reload = useCallback(async () => {
    setState((previous) => ({ ...previous, isLoading: previous.data === null }))
    try {
      const data = await loadData()
      setState({ data, error: null, isLoading: false })
    } catch (error) {
      setState({ data: null, error, isLoading: false })
    }
  }, dependencies)

  useEffect(() => {
    reload()
  }, [reload])

  const setData = useCallback((data) => setState({ data, error: null, isLoading: false }), [])

  return { ...state, reload, setData }
}
