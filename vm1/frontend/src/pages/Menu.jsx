import { useEffect, useState } from 'react'
import { api, bs } from '../api'
import Alerta from '../components/Alerta.jsx'

const CATEGORIAS = ['HAMBURGUESAS', 'POLLO', 'PAPAS', 'BEBIDAS', 'POSTRES', 'COMBOS']
const VACIO = { nombre: '', categoria: 'HAMBURGUESAS', precio: '', disponible: true }

export default function Menu() {
  const [productos, setProductos] = useState([])
  const [form, setForm] = useState(VACIO)
  const [editando, setEditando] = useState(null)
  const [msg, setMsg] = useState(null)

  const cargar = async () => {
    try { setProductos((await api('/productos')).datos) } catch (e) { setMsg({ tipo: 'danger', texto: e.message }) }
  }
  useEffect(() => { cargar() }, [])

  async function guardar(ev) {
    ev.preventDefault()
    const body = { ...form, precio: Number(form.precio) }
    try {
      const r = editando
        ? await api(`/productos/${editando}`, { method: 'PUT', body })
        : await api('/productos', { method: 'POST', body })
      setMsg({ tipo: 'success', texto: `Producto "${r.datos.nombre}" ${editando ? 'actualizado' : 'registrado'} (${r.atendidoPor})` })
      setForm(VACIO); setEditando(null); cargar()
    } catch (e) { setMsg({ tipo: 'danger', texto: e.message }) }
  }

  async function eliminar(p) {
    if (!confirm(`¿Eliminar "${p.nombre}"?`)) return
    try {
      await api(`/productos/${p.id}`, { method: 'DELETE' })
      setMsg({ tipo: 'success', texto: `Producto "${p.nombre}" eliminado` }); cargar()
    } catch (e) { setMsg({ tipo: 'danger', texto: e.message }) }
  }

  const editar = p => { setEditando(p.id); setForm({ nombre: p.nombre, categoria: p.categoria, precio: p.precio, disponible: p.disponible }) }

  return (
    <>
      <h3>Menú de productos</h3>
      <Alerta mensaje={msg} onClose={() => setMsg(null)} />
      <form className="card card-body shadow-sm mb-4" onSubmit={guardar}>
        <h6>{editando ? `Editar producto #${editando}` : 'Nuevo producto'}</h6>
        <div className="row g-2 align-items-end">
          <div className="col-md-4"><label className="form-label">Nombre</label>
            <input className="form-control" required minLength={2} value={form.nombre} onChange={e => setForm({ ...form, nombre: e.target.value })} /></div>
          <div className="col-md-3"><label className="form-label">Categoría</label>
            <select className="form-select" value={form.categoria} onChange={e => setForm({ ...form, categoria: e.target.value })}>
              {CATEGORIAS.map(c => <option key={c}>{c}</option>)}</select></div>
          <div className="col-md-2"><label className="form-label">Precio (Bs)</label>
            <input type="number" step="0.5" min="0.5" className="form-control" required value={form.precio} onChange={e => setForm({ ...form, precio: e.target.value })} /></div>
          <div className="col-md-1 form-check ms-2 mb-2">
            <input type="checkbox" className="form-check-input" id="disp" checked={form.disponible} onChange={e => setForm({ ...form, disponible: e.target.checked })} />
            <label htmlFor="disp" className="form-check-label">Disp.</label></div>
          <div className="col-md-2 d-flex gap-1">
            <button className="btn btn-danger">{editando ? 'Guardar' : 'Agregar'}</button>
            {editando && <button type="button" className="btn btn-outline-secondary" onClick={() => { setEditando(null); setForm(VACIO) }}>Cancelar</button>}
          </div>
        </div>
      </form>
      <table className="table table-striped table-hover bg-white shadow-sm">
        <thead><tr><th>#</th><th>Nombre</th><th>Categoría</th><th>Precio</th><th>Disponible</th><th></th></tr></thead>
        <tbody>{productos.map(p => (
          <tr key={p.id}>
            <td>{p.id}</td><td>{p.nombre}</td><td>{p.categoria}</td><td>{bs(p.precio)}</td>
            <td>{p.disponible ? 'Sí' : 'No'}</td>
            <td className="text-end">
              <button className="btn btn-sm btn-outline-primary me-1" onClick={() => editar(p)}>Editar</button>
              <button className="btn btn-sm btn-outline-danger" onClick={() => eliminar(p)}>Eliminar</button>
            </td>
          </tr>))}
        </tbody>
      </table>
      {productos.length === 0 && <p className="text-muted">No hay productos. Agregue el primero con el formulario.</p>}
    </>
  )
}
