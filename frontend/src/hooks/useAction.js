import { useRef, useState } from 'react'

// Runs a button's action once at a time, and keeps its error message to show.
//
//   const { run, isBusy, error } = useAction()
//   <button disabled={isBusy} onClick={() => run(() => call(...))}>
export default function useAction() {
  const [isBusy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const running = useRef(false) // a fast double click arrives before the button is disabled

  async function run(action) {
    if (running.current) return
    running.current = true
    setBusy(true)
    setError('')
    try {
      await action()
    } catch (problem) {
      setError(problem.message)
    } finally {
      running.current = false
      setBusy(false)
    }
  }

  return { run, isBusy, error, setError }
}
