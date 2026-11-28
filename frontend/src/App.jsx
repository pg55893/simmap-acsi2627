import { useEffect, useState } from 'react'
import { CircleMarker, MapContainer, Popup, TileLayer } from 'react-leaflet'
import Indicadores from './Indicadores.jsx'

// App de demonstração (P4): mostra no mapa o último estado publicado (API REST com chave).
const REDE = import.meta.env.VITE_REDE ?? 'guimabus'
const CHAVE = import.meta.env.VITE_API_KEY ?? 'dev-key-simmap'
const INTERVALO_MS = 5000
const GUIMARAES = [41.4425, -8.2918]

function cor(atraso) {
  if (atraso > 180) return '#c0392b'
  if (atraso > 60) return '#e67e22'
  return '#27ae60'
}

export default function App() {
  const [dados, setDados] = useState({ veiculos: [], ultimoCiclo: null })
  const [erro, setErro] = useState(null)

  useEffect(() => {
    let ativo = true
    async function atualizar() {
      try {
        const res = await fetch(`/api/redes/${REDE}/veiculos`, { headers: { 'X-API-Key': CHAVE } })
        if (!res.ok) throw new Error(`API respondeu ${res.status}`)
        const json = await res.json()
        if (ativo) { setDados(json); setErro(null) }
      } catch (e) {
        if (ativo) setErro(e.message)
      }
    }
    atualizar()
    const id = setInterval(atualizar, INTERVALO_MS)
    return () => { ativo = false; clearInterval(id) }
  }, [])

  const ciclo = dados.ultimoCiclo ? new Date(dados.ultimoCiclo * 1000).toLocaleTimeString('pt-PT') : '—'

  return (
    <div className="app">
      <header>
        <h1>SimMAP · {REDE}</h1>
        <span>{dados.veiculos.length} veículos</span>
        <span>último ciclo: {ciclo}</span>
        {erro && <span className="erro">{erro}</span>}
      </header>
      <MapContainer center={GUIMARAES} zoom={13} style={{ height: '100%' }}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {dados.veiculos.map((v) => (
          <CircleMarker key={v.veiculo} center={[v.latitude, v.longitude]} radius={7}
            pathOptions={{ color: cor(v.atraso), fillOpacity: 0.85 }}>
            <Popup>
              <b>{v.veiculo}</b> · linha {v.linha}<br />
              viagem {v.viagem}<br />
              atraso {Math.round(v.atraso / 60)} min · {v.origem}
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
      <Indicadores rede={REDE} chave={CHAVE} />
    </div>
  )
}
