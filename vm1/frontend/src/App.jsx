import { useState } from 'react'
import Inicio from './pages/Inicio.jsx'
import Menu from './pages/Menu.jsx'
import NuevoPedido from './pages/NuevoPedido.jsx'
import Pedidos from './pages/Pedidos.jsx'
import Reportes from './pages/Reportes.jsx'

const PAGINAS = [
  ['inicio', 'Inicio', Inicio],
  ['menu', 'Menú', Menu],
  ['nuevo', 'Nuevo pedido', NuevoPedido],
  ['pedidos', 'Pedidos', Pedidos],
  ['reportes', 'Reportes', Reportes],
]

export default function App() {
  const [actual, setActual] = useState('inicio')
  const Pagina = PAGINAS.find(p => p[0] === actual)[2]
  return (
    <>
      <nav className="navbar navbar-expand navbar-dark bg-danger mb-4">
        <div className="container">
          <span className="navbar-brand fw-bold">🍔 RapiFood</span>
          <ul className="navbar-nav">
            {PAGINAS.map(([id, nombre]) => (
              <li className="nav-item" key={id}>
                <button className={`nav-link btn btn-link ${actual === id ? 'active fw-semibold' : ''}`}
                        onClick={() => setActual(id)}>{nombre}</button>
              </li>
            ))}
          </ul>
        </div>
      </nav>
      <main className="container pb-5"><Pagina irA={setActual} /></main>
    </>
  )
}
