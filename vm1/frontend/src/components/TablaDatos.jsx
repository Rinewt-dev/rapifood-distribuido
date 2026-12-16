// Muestra un resultado de reporte: números como tarjetas y listas como tablas.
import { bs } from '../api'

const esDinero = k => /total|ingresos|ticket/.test(k)
const fmt = (k, v) => (typeof v === 'number' && esDinero(k) ? bs(v) : String(v))

export default function TablaDatos({ datos }) {
  if (!datos) return null
  const { _meta, ...resto } = datos
  const simples = Object.entries(resto).filter(([, v]) => typeof v !== 'object')
  const objetos = Object.entries(resto).filter(([, v]) => v && typeof v === 'object' && !Array.isArray(v))
  const listas = Object.entries(resto).filter(([, v]) => Array.isArray(v))
  return (
    <div>
      {simples.length > 0 && (
        <div className="row g-2 mb-3">
          {simples.map(([k, v]) => (
            <div className="col-6 col-md-3" key={k}>
              <div className="border rounded p-2 bg-white h-100">
                <div className="small text-muted">{k.replaceAll('_', ' ')}</div>
                <div className="fs-5 fw-semibold">{fmt(k, v)}</div>
              </div>
            </div>
          ))}
        </div>
      )}
      {objetos.map(([k, obj]) => (
        <div key={k} className="mb-3">
          <h6>{k.replaceAll('_', ' ')}</h6>
          <table className="table table-sm table-bordered w-auto">
            <tbody>{Object.entries(obj).map(([a, b]) => <tr key={a}><td>{a}</td><td>{b}</td></tr>)}</tbody>
          </table>
        </div>
      ))}
      {listas.map(([k, filas]) => (
        <div key={k} className="mb-3">
          <h6>{k.replaceAll('_', ' ')}</h6>
          {filas.length === 0 ? <p className="text-muted">Sin datos</p> : (
            <table className="table table-sm table-striped table-bordered">
              <thead><tr>{Object.keys(filas[0]).map(c => <th key={c}>{c}</th>)}</tr></thead>
              <tbody>{filas.map((f, i) => (
                <tr key={i}>{Object.entries(f).map(([c, v]) => <td key={c}>{fmt(c, v)}</td>)}</tr>
              ))}</tbody>
            </table>
          )}
        </div>
      ))}
      {_meta && (
        <p className="small text-muted mb-0">
          Procesado por <b>{_meta.worker}</b> · {_meta.pedidos_analizados} pedidos analizados ·
          cálculo {_meta.segundos_calculo} s (incluye {_meta.carga_extra_segundos} s de carga simulada)
        </p>
      )}
    </div>
  )
}
