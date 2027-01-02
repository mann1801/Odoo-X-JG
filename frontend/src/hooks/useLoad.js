import { useCallback, useEffect, useRef, useState } from 'react'

// Loads something from Odoo when the screen opens, and again when `key` changes.
//
//   const { data, error, reload } = useLoad(() => call('sale.order', 'get_bill', [[id]]), id)
//
// `data` is undefined until it arrives. With { keep: true } the old data stays on screen while
// the new data loads, and `isLoading` is true.
export default function useLoad(load, key = '', { keep = false } = {}) {
  const [answer, setAnswer] = useState({})
  const [turn, setTurn] = useState(0)
  const latest = useRef(load)

  useEffect(() => {
    latest.current = load
  })

  useEffect(() => {
    let isOld = false // a slow answer for an earlier key must not replace a newer one
    Promise.resolve(latest.current()).then(
      (data) => !isOld && setAnswer({ key, data }),
      (error) => !isOld && setAnswer({ key, error: error.message }),
    )
    return () => {
      isOld = true
    }
  }, [key, turn])

  const isLoading = answer.key !== key
  return {
    data: isLoading && !keep ? undefined : answer.data,
    error: isLoading ? '' : answer.error,
    isLoading,
    reload: useCallback(() => setTurn((number) => number + 1), []),
    setData: (data) => setAnswer({ key, data }),
  }
}
