// El frontend SOLO habla con el API Gateway.
export const API_URL = (import.meta.env.VITE_API_URL || 'http://192.168.56.10:8000') + '/api'

export async function api(ruta, opciones = {}) {
  const resp = await fetch(API_URL + ruta, {
    headers: { 'Content-Type': 'application/json' },
    ...opciones,
    body: opciones.body ? JSON.stringify(opciones.body) : undefined,
  })
  let datos = null
  try { datos = await resp.json() } catch { datos = null }
  if (!resp.ok) {
    let detalle = datos?.detail
    if (Array.isArray(detalle)) detalle = detalle.map(d => `${d.loc?.slice(-1)[0]}: ${d.msg}`).join(' · ')
    throw new Error(detalle || `Error HTTP ${resp.status}`)
  }
  return { datos, atendidoPor: resp.headers.get('X-Atendido-Por') }
}

export const bs = n => 'Bs ' + Number(n || 0).toLocaleString('es-BO', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
