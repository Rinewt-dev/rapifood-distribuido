import { useEffect, useState } from 'react'
import { api, bs, API_URL } from '../api'

export default function Inicio({ irA }) {
  const [salud, setSalud] = useState(null)
  const [resumen, setResumen] = useState(null)
  const [error, setError] = useState('')

  async function cargar() {
    try {
      setSalud((await api('/salud')).datos)
      setResumen((await api('/resumen')).datos)
      setError('')
    } catch (e) { setError(e.message) }
  }
  useEffect(() => { cargar() }, [])

  return (
    <>
      <h3>Sistema de pedidos de comida rápida</h3>
      <p className="text-muted">Aplicación distribuida: VM1 (frontend, gateway, gestión, PostgreSQL) y VM2 (reportes, RabbitMQ, 2 workers).</p>
      {error && <div className="alert alert-danger">No se pudo contactar al API Gateway ({API_URL}): {error}</div>}
      <div className="row g-3 mb-4">
        {[['Productos en el menú', resumen?.productos], ['Pedidos registrados', resumen?.pedidos], ['Total vendido', resumen && bs(resumen.vendido)]].map(([t, v]) => (
          <div className="col-md-4" key={t}>
            <div className="card shadow-sm"><div className="card-body">
              <div className="text-muted small">{t}</div><div className="fs-3 fw-bold">{v ?? '—'}</div>
            </div></div>
          </div>
        ))}
      </div>
      <div className="card shadow-sm">
        <div className="card-header d-flex justify-content-between">
          <span>Estado de los servicios (consultado a través del API Gateway)</span>
          <button className="btn btn-sm btn-outline-secondary" onClick={cargar}>Actualizar</button>
        </div>
        <ul className="list-group list-group-flush">
          {salud && Object.entries(salud).map(([s, e]) => (
            <li key={s} className="list-group-item d-flex justify-content-between">
              <span>{s}</span>
              <span className={`badge text-bg-${e === 'disponible' ? 'success' : 'danger'}`}>{e}</span>
            </li>
          ))}
        </ul>
      </div>
      <div className="mt-4 d-flex gap-2">
        <button className="btn btn-danger" onClick={() => irA('nuevo')}>Registrar pedido</button>
        <button className="btn btn-outline-danger" onClick={() => irA('reportes')}>Ir a reportes</button>
      </div>
    </>
  )
}
