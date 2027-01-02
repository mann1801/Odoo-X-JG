import './SearchField.css'

// The search box above a list. Odoo finds a phone number with or without spaces and +91.
function SearchField({ value, onChange, label = 'Search by phone number or name' }) {
  return (
    <label className="field search-field">
      {label}
      <input
        type="search"
        maxLength={60}
        placeholder="98765 43210"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  )
}

export default SearchField
