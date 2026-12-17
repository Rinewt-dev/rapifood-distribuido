// El frontend SOLO habla con el API Gateway.
// El Gateway está en la misma máquina que sirve esta página, puerto 8000.
// Así funciona igual desde http://192.168.56.10 o desde otra dirección (por ejemplo, un celular).
export const API_URL = `${window.location.protocol}//${window.location.hostname}:8000/api`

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
