import { useState } from 'react'
import { EnquiriesContext } from './EnquiriesContext.js'

const initialEnquiries = [
  {
    id: 1,
    owner: 'Yash Solanki',
    phone: '90000 00099',
    pet: 'Chiku',
    breed: 'Indie',
    wants: 'Vet consultation',
    source: 'Call',
    status: 'New',
    age: '2 months',
    weight: '3.2 kg',
    temperament: 'Calm',
    allergies: 'None known',
    notes: 'Newly adopted, asking about first vaccinations.',
  },
  {
    id: 2,
    owner: 'Arjun Desai',
    phone: '90000 00002',
    pet: 'Goldie',
    breed: 'Golden Retriever',
    wants: 'Boarding',
    source: 'Walk-in',
    status: 'Converted',
    age: '',
    weight: '',
    temperament: '',
    allergies: '',
    notes: '',
  },
  {
    id: 3,
    owner: 'Sneha Rao',
    phone: '90000 00007',
    pet: 'Coco',
    breed: 'Pug',
    wants: 'Full grooming',
    source: 'WhatsApp',
    status: 'Converted',
    age: '',
    weight: '',
    temperament: '',
    allergies: '',
    notes: '',
  },
  {
    id: 4,
    owner: 'Priya Nair',
    phone: '90000 00005',
    pet: 'Misty',
    breed: 'Persian',
    wants: 'Boarding',
    source: 'Call',
    status: 'Converted',
    age: '',
    weight: '',
    temperament: '',
    allergies: '',
    notes: '',
  },
  {
    id: 5,
    owner: 'Caller 3',
    phone: '91000 00003',
    pet: 'Not given',
    breed: '',
    wants: 'Full grooming',
    source: 'Call',
    status: 'Lost',
    age: '',
    weight: '',
    temperament: '',
    allergies: '',
    notes: '',
  },
]

function EnquiriesProvider({ children }) {
  const [enquiries, setEnquiries] = useState(initialEnquiries)

  return (
    <EnquiriesContext.Provider value={{ enquiries, setEnquiries }}>
      {children}
    </EnquiriesContext.Provider>
  )
}

export default EnquiriesProvider
