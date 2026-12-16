import { Fragment, useEffect, useState } from 'react'
import { api, bs } from '../api'
import Alerta from '../components/Alerta.jsx'
import EstadoBadge from '../components/EstadoBadge.jsx'

const ESTADOS = ['PENDIENTE', 'PREPARANDO', 'LISTO', 'ENTREGADO', 'CANCELADO']

export default function Pedidos() {
  const [pedidos, setPedidos] = useState([])
  const [abierto, setAbierto] = useState(null)
  const [filtro, setFiltro] = useState('')
  const [msg, setMsg] = useState(null)

  const cargar = async () => {
    try { setPedidos((await api(`/pedidos?incluir_items=true&limite=200${filtro ? '&estado=' + filtro : ''}`)).datos) }
    catch (e) { setMsg({ tipo: 'danger', texto: e.message }) }
  }
  useEffect(() => { cargar() }, [filtro])

  async function cambiar(p, estado) {
    try { await api(`/pedidos/${p.id}/estado`, { method: 'PUT', body: { estado } }); setMsg({ tipo: 'success', texto: `Pedido #${p.id} → ${estado}` }); cargar() }
    catch (e) { setMsg({ tipo: 'danger', texto: e.message }) }
  }
  async function eliminar(p) {
    if (!confirm(`¿Eliminar el pedido #${p.id}?`)) return
    try { await api(`/pedidos/${p.id}`, { method: 'DELETE' }); setMsg({ tipo: 'success', texto: `Pedido #${p.id} eliminado` }); cargar() }
    catch (e) { setMsg({ tipo: 'danger', texto: e.message }) }
  }

  return (
    <>
      <div className="d-flex justify-content-between align-items-center mb-2">
        <h3 className="mb-0">Pedidos registrados</h3>
        <div className="d-flex gap-2">
          <select className="form-select form-select-sm" value={filtro} onChange={e => setFiltro(e.target.value)}>
            <option value="">Todos los estados</option>{ESTADOS.map(e => <option key={e}>{e}</option>)}</select>
          <button className="btn btn-sm btn-outline-secondary" onClick={cargar}>Actualizar</button>
        </div>
      </div>
      <Alerta mensaje={msg} onClose={() => setMsg(null)} />
      <table className="table table-hover bg-white shadow-sm">
        <thead><tr><th>#</th><th>Cliente</th><th>Tipo</th><th>Fecha</th><th>Total</th><th>Estado</th><th></th></tr></thead>
        <tbody>{pedidos.map(p => (
          <Fragment key={p.id}>
            <tr>
              <td>{p.id}</td><td>{p.cliente}</td><td>{p.tipo}</td><td className="small">{p.creado_en.replace('T', ' ')}</td>
              <td>{bs(p.total)}</td><td><EstadoBadge estado={p.estado} /></td>
              <td className="text-end text-nowrap">
                <select className="form-select form-select-sm d-inline-block w-auto me-1" value={p.estado} onChange={e => cambiar(p, e.target.value)}>
                  {ESTADOS.map(e => <option key={e}>{e}</option>)}</select>
                <button className="btn btn-sm btn-outline-secondary me-1" onClick={() => setAbierto(abierto === p.id ? null : p.id)}>Detalle</button>
                <button className="btn btn-sm btn-outline-danger" onClick={() => eliminar(p)}>Eliminar</button>
              </td>
            </tr>
            {abierto === p.id && (
              <tr><td colSpan="7" className="bg-light">
                <ul className="mb-0">{p.items.map(it => <li key={it.id}>{it.cantidad} × {it.nombre_producto} ({bs(it.precio_unitario)}) = {bs(it.subtotal)}</li>)}</ul>
              </td></tr>)}
          </Fragment>))}
        </tbody>
      </table>
      {pedidos.length === 0 && <p className="text-muted">No hay pedidos.</p>}
    </>
  )
}
