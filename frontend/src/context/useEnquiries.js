import { useContext } from 'react'
import { EnquiriesContext } from './EnquiriesContext.js'

export default function useEnquiries() {
  const context = useContext(EnquiriesContext)
  if (!context) {
    throw new Error('useEnquiries must be used within an EnquiriesProvider')
  }
  return context
}
