export default function FormField({ label, id, error, ...inputProps }) {
  return (
    <label className="form-field" htmlFor={id}>
      <span>{label}</span>
      <input id={id} className={error ? 'input-error' : ''} {...inputProps} />
      {error && <small role="alert">{error}</small>}
    </label>
  )
}
