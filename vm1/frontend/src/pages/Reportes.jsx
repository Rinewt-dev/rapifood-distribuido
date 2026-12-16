import { useEffect, useState } from 'react'
import { api } from '../api'
import Alerta from '../components/Alerta.jsx'
import EstadoBadge from '../components/EstadoBadge.jsx'
import TablaDatos from '../components/TablaDatos.jsx'

export default function Reportes() {
  const [tipos, setTipos] = useState([])
  const [tipo, setTipo] = useState('ventas_resumen')
  const [reportes, setReportes] = useState([])
  const [lotes, setLotes] = useState([])
  const [detalle, setDetalle] = useState(null)
  const [msg, setMsg] = useState(null)

  async function cargar() {
    try {
      setReportes((await api('/reportes?limite=60')).datos)
      setLotes((await api('/reportes/lotes')).datos)
    } catch (e) { setMsg({ tipo: 'danger', texto: e.message }) }
  }
  useEffect(() => {
    api('/reportes/tipos').then(r => setTipos(r.datos)).catch(() => {})
    cargar()
    const t = setInterval(cargar, 2000)   // seguimiento automático del estado
    return () => clearInterval(t)
  }, [])

  async function solicitar() {
    try {
      const r = await api('/reportes', { method: 'POST', body: { tipo } })
      setMsg({ tipo: 'success', texto: `Reporte ${r.datos.reporte.id.slice(0, 8)} publicado en RabbitMQ (${r.atendidoPor}). Puede seguir usando la aplicación.` })
      cargar()
    } catch (e) { setMsg({ tipo: 'danger', texto: e.message }) }
  }
  async function lote(cantidad) {
    try {
      const r = await api('/reportes/lote', { method: 'POST', body: { cantidad } })
      setMsg({ tipo: 'success', texto: `${r.datos.lote}: ${cantidad} tareas publicadas en la cola` }); cargar()
    } catch (e) { setMsg({ tipo: 'danger', texto: e.message }) }
  }
  async function ver(id) {
    try { setDetalle((await api(`/reportes/${id}`)).datos) } catch (e) { setMsg({ tipo: 'danger', texto: e.message }) }
  }

  const tiempo = r => (r.duracion_ms != null ? (r.duracion_ms / 1000).toFixed(2) + ' s' : '—')

  return (
    <>
      <h3>Reportes (procesamiento asíncrono con RabbitMQ)</h3>
      <Alerta mensaje={msg} onClose={() => setMsg(null)} />
      <div className="card card-body shadow-sm mb-3">
        <div className="row g-2 align-items-end">
          <div className="col-md-6"><label className="form-label">Tipo de reporte</label>
            <select className="form-select" value={tipo} onChange={e => setTipo(e.target.value)}>
              {tipos.map(t => <option key={t.tipo} value={t.tipo}>{t.descripcion}</option>)}</select></div>
          <div className="col-md-2"><button className="btn btn-danger w-100" onClick={solicitar}>Solicitar</button></div>
          <div className="col-md-4 d-flex gap-2">
            <button className="btn btn-outline-danger flex-fill" onClick={() => lote(10)}>Lote de 10 tareas</button>
            <button className="btn btn-outline-danger flex-fill" onClick={() => lote(20)}>Lote de 20</button>
          </div>
        </div>
      </div>

      {lotes.length > 0 && (
        <div className="card shadow-sm mb-3">
          <div className="card-header">Comparación de lotes (1 Worker vs 2 Workers)</div>
          <table className="table table-sm mb-0">
            <thead><tr><th>Lote</th><th>Tareas</th><th>Finalizadas</th><th>Tiempo total</th><th>Tareas por Worker</th></tr></thead>
            <tbody>{lotes.map(l => (
              <tr key={l.lote}><td>{l.lote}</td><td>{l.tareas}</td><td>{l.finalizadas}</td>
                <td>{l.finalizadas === l.tareas && l.segundos != null ? l.segundos + ' s' : 'en curso…'}</td>
                <td>{Object.entries(l.por_worker).map(([w, n]) => `${w}: ${n}`).join(' · ') || '—'}</td></tr>))}
            </tbody>
          </table>
        </div>
      )}

      <div className="row g-3">
        <div className="col-lg-7">
          <table className="table table-sm table-hover bg-white shadow-sm">
            <thead><tr><th>ID</th><th>Tipo</th><th>Estado</th><th>Worker</th><th>Duración</th><th></th></tr></thead>
            <tbody>{reportes.map(r => (
              <tr key={r.id} className={detalle?.id === r.id ? 'table-active' : ''}>
                <td className="font-monospace small">{r.id.slice(0, 8)}</td><td className="small">{r.tipo}</td>
                <td><EstadoBadge estado={r.estado} /></td><td>{r.worker || '—'}</td><td>{tiempo(r)}</td>
                <td>{r.estado === 'FINALIZADO' && <button className="btn btn-sm btn-link" onClick={() => ver(r.id)}>Ver</button>}</td>
              </tr>))}
            </tbody>
          </table>
          {reportes.length === 0 && <p className="text-muted">Aún no se solicitaron reportes.</p>}
        </div>
        <div className="col-lg-5">
          {detalle ? (
            <div className="card shadow-sm"><div className="card-header">
              Resultado {detalle.id.slice(0, 8)} · {detalle.tipo} · <b>{detalle.worker}</b></div>
              <div className="card-body"><TablaDatos datos={detalle.resultado} /></div></div>
          ) : <div className="text-muted">Seleccione un reporte FINALIZADO para ver su resultado.</div>}
        </div>
      </div>
    </>
  )
}
