import './FileButton.css'

// A button that asks for a file. onPick gets the file.
function FileButton({ label, accept, disabled, onPick }) {
  return (
    <label className={`btn-secondary file-button${disabled ? ' is-disabled' : ''}`}>
      {label}
      <input
        type="file"
        accept={accept}
        disabled={disabled}
        onChange={(event) => {
          const [file] = event.target.files
          event.target.value = '' // so the same file can be chosen again
          if (file) onPick(file)
        }}
      />
    </label>
  )
}

export default FileButton
