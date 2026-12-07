import React from 'react'
import ReactDOM from 'react-dom/client'
import 'leaflet/dist/leaflet.css'
import './estilo.css'
import App from './App.jsx'
import Consola from './Consola.jsx'

// Duas páginas: o mapa (/) e a consola de gestão (/consola). O nginx serve o index.html em qualquer caminho.
const pagina = window.location.pathname.startsWith('/consola') ? <Consola /> : <App />

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    {pagina}
  </React.StrictMode>,
)
