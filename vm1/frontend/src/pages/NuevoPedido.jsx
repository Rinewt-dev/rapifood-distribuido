import { useEffect, useState } from 'react'
import { api, bs } from '../api'
import Alerta from '../components/Alerta.jsx'

export default function NuevoPedido() {
  const [productos, setProductos] = useState([])
  const [cliente, setCliente] = useState('')
  const [tipo, setTipo] = useState('MESA')
  const [items, setItems] = useState([])
  const [sel, setSel] = useState({ producto_id: '', cantidad: 1 })
  const [msg, setMsg] = useState(null)

  useEffect(() => {
    api('/productos?solo_disponibles=true').then(r => setProductos(r.datos)).catch(e => setMsg({ tipo: 'danger', texto: e.message }))
  }, [])

  const prod = id => productos.find(p => p.id === Number(id))
  const total = items.reduce((s, it) => s + prod(it.producto_id).precio * it.cantidad, 0)

  function agregar() {
    if (!sel.producto_id || sel.cantidad < 1) return
    const existe = items.find(i => i.producto_id === Number(sel.producto_id))
    if (existe) setItems(items.map(i => i === existe ? { ...i, cantidad: i.cantidad + Number(sel.cantidad) } : i))
    else setItems([...items, { producto_id: Number(sel.producto_id), cantidad: Number(sel.cantidad) }])
    setSel({ producto_id: '', cantidad: 1 })
  }

  async function registrar(ev) {
    ev.preventDefault()
    if (items.length === 0) return setMsg({ tipo: 'warning', texto: 'Agregue al menos un producto' })
    try {
      const r = await api('/pedidos', { method: 'POST', body: { cliente, tipo, items } })
      setMsg({ tipo: 'success', texto: `Pedido #${r.datos.id} registrado por ${bs(r.datos.total)} (${r.atendidoPor})` })
      setCliente(''); setItems([])
    } catch (e) { setMsg({ tipo: 'danger', texto: e.message }) }
  }

  return (
    <>
      <h3>Registrar pedido</h3>
      <Alerta mensaje={msg} onClose={() => setMsg(null)} />
      <form className="card card-body shadow-sm" onSubmit={registrar}>
        <div className="row g-2 mb-3">
          <div className="col-md-6"><label className="form-label">Cliente</label>
            <input className="form-control" required minLength={2} value={cliente} onChange={e => setCliente(e.target.value)} /></div>
          <div className="col-md-3"><label className="form-label">Tipo</label>
            <select className="form-select" value={tipo} onChange={e => setTipo(e.target.value)}>
              <option>MESA</option><option>LLEVAR</option><option>DELIVERY</option></select></div>
        </div>
        <div className="row g-2 align-items-end mb-3">
          <div className="col-md-6"><label className="form-label">Producto</label>
            <select className="form-select" value={sel.producto_id} onChange={e => setSel({ ...sel, producto_id: e.target.value })}>
              <option value="">— elegir —</option>
              {productos.map(p => <option key={p.id} value={p.id}>{p.nombre} · {bs(p.precio)}</option>)}
            </select></div>
          <div className="col-md-2"><label className="form-label">Cantidad</label>
            <input type="number" min="1" max="50" className="form-control" value={sel.cantidad} onChange={e => setSel({ ...sel, cantidad: e.target.value })} /></div>
          <div className="col-md-2"><button type="button" className="btn btn-outline-danger w-100" onClick={agregar}>Agregar</button></div>
        </div>
        <table className="table table-sm">
          <thead><tr><th>Producto</th><th>Cant.</th><th>Precio</th><th>Subtotal</th><th></th></tr></thead>
          <tbody>{items.map(it => { const p = prod(it.producto_id); return (
            <tr key={it.producto_id}><td>{p.nombre}</td><td>{it.cantidad}</td><td>{bs(p.precio)}</td><td>{bs(p.precio * it.cantidad)}</td>
              <td><button type="button" className="btn btn-sm btn-link text-danger" onClick={() => setItems(items.filter(i => i !== it))}>quitar</button></td></tr>) })}
          </tbody>
          <tfoot><tr><th colSpan="3">Total</th><th>{bs(total)}</th><th></th></tr></tfoot>
        </table>
        <div><button className="btn btn-danger">Registrar pedido</button></div>
      </form>
    </>
  )
}
