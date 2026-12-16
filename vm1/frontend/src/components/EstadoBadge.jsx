const COLORES = {
  PENDIENTE: 'secondary', PROCESANDO: 'warning', FINALIZADO: 'success', ERROR: 'danger',
  PREPARANDO: 'warning', LISTO: 'info', ENTREGADO: 'success', CANCELADO: 'danger',
}
export default function EstadoBadge({ estado }) {
  return <span className={`badge text-bg-${COLORES[estado] || 'secondary'}`}>{estado}</span>
}
