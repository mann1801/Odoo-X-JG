import { useContext } from 'react'
import { SessionContext } from './SessionContext.js'

// const { user, can } = useSession()
// can('front_desk', 'vet') is true if the user has one of these roles. A manager has every role.
export default function useSession() {
  return useContext(SessionContext)
}
