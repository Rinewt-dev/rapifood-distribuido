export default function Alerta({ mensaje, onClose }) {
  if (!mensaje) return null
  return (
    <div className={`alert alert-${mensaje.tipo} alert-dismissible py-2`} role="alert">
      {mensaje.texto}
      <button type="button" className="btn-close" onClick={onClose}></button>
    </div>
  )
}
