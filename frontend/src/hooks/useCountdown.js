import { useEffect, useState } from 'react'

/** Seconds remaining until `targetIso` (0 once passed), updated every second. */
export function useCountdown(targetIso) {
  const targetTime = targetIso ? new Date(targetIso).getTime() : null
  const [now, setNow] = useState(() => Date.now())

  useEffect(() => {
    if (targetTime === null) return undefined
    const intervalId = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(intervalId)
  }, [targetTime])

  if (targetTime === null) return 0
  return Math.max(0, Math.floor((targetTime - now) / 1000))
}
