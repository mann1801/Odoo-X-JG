import useLoad from '../hooks/useLoad.js'
import { list } from '../odoo.js'

// A list of every pet with its owner. onChange gets the whole pet, or null.
function PetSelect({ value, onChange, label = 'Pet', disabled = false }) {
  const { data: pets = [], error } = useLoad(() =>
    list('pashu.pet', ['name', 'species', 'temperament', 'owner_id'], [], { order: 'name' }),
  )
  return (
    <label className="field">
      {label}
      <select
        value={value || ''}
        disabled={disabled}
        onChange={(event) => onChange(pets.find((pet) => pet.id === Number(event.target.value)) || null)}
      >
        <option value="">Choose a pet</option>
        {pets.map((pet) => (
          <option key={pet.id} value={pet.id}>
            {pet.name} ({pet.species}), {pet.owner_id[1]}
          </option>
        ))}
      </select>
      {error}
    </label>
  )
}

export default PetSelect
