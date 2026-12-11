import { useEffect, useState } from 'react'
import { CircleMarker, MapContainer, Popup, TileLayer, useMapEvents } from 'react-leaflet'
import { REDE, CHAVE_API, obter } from './api.js'
import Indicadores from './Indicadores.jsx'
import Paragens, { ZOOM_MINIMO } from './Paragens.jsx'

// App de demonstração (P4): veículos no mapa (último estado publicado), paragens com as próximas
// chegadas e indicadores de pontualidade. Tudo pela API REST com chave.
const INTERVALO_MS = 5000
const GUIMARAES = [41.4425, -8.2918]

// Cores do atraso (as mesmas da legenda)
const NIVEIS = [
  { ate: 60, cor: '#27ae60', texto: 'a horas (até 1 min)' },
  { ate: 180, cor: '#e67e22', texto: '1 a 3 min de atraso' },
  { ate: Infinity, cor: '#c0392b', texto: 'mais de 3 min' },
]
function cor(atraso) {
  return NIVEIS.find((n) => atraso <= n.ate).cor
}

function Legenda({ zoom, paragensVisiveis }) {
  return (
    <aside className="legenda-mapa">
      {NIVEIS.map((n) => (
        <div key={n.cor}><span className="ponto" style={{ background: n.cor }} />{n.texto}</div>
      ))}
      <div><span className="ponto paragem" />paragem</div>
      {paragensVisiveis && zoom < ZOOM_MINIMO && <div className="dica">Aproxime o mapa para ver as paragens</div>}
    </aside>
  )
}

// RF24: indicação permanente da origem dos dados (DC02: campo origem de cada mensagem)
function SeloOrigem({ veiculos }) {
  const simulados = veiculos.some((v) => v.origem === 'simulado')
  const reais = veiculos.some((v) => v.origem === 'real')
  if (reais && simulados) return <span className="selo misto">dados simulados e reais</span>
  if (reais) return <span className="selo real">dados reais · feed externo</span>
  return <span className="selo">dados simulados</span>
}

function SeguirZoom({ aoMudar }) {
  useMapEvents({ zoomend: (e) => aoMudar(e.target.getZoom()) })
  return null
}

export default function App() {
  const [dados, setDados] = useState({ veiculos: [], ultimoCiclo: null })
  const [linhas, setLinhas] = useState({})
  const [erro, setErro] = useState(null)
  const [mostrarParagens, setMostrarParagens] = useState(true)
  const [zoom, setZoom] = useState(13)

  useEffect(() => {
    obter(`/api/redes/${REDE}/linhas`)
      .then((json) => setLinhas(Object.fromEntries(json.linhas.map((l) => [l.id, l]))))
      .catch(() => setLinhas({}))
  }, [])

  useEffect(() => {
    let ativo = true
    async function atualizar() {
      try {
        const json = await obter(`/api/redes/${REDE}/veiculos`)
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
        <SeloOrigem veiculos={dados.veiculos} />
        <span>{dados.veiculos.length} veículos</span>
        <span>último ciclo: {ciclo}</span>
        <label className="interruptor">
          <input type="checkbox" checked={mostrarParagens} onChange={(e) => setMostrarParagens(e.target.checked)} />
          Paragens
        </label>
        <a className="ligacao-consola" href="/consola">Consola</a>
        {erro && <span className="erro">{erro}</span>}
      </header>
      <MapContainer center={GUIMARAES} zoom={13} style={{ height: '100%' }} preferCanvas>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <SeguirZoom aoMudar={setZoom} />
        <Paragens visivel={mostrarParagens} />
        {dados.veiculos.map((v) => {
          const linha = linhas[v.linha]
          return (
            <CircleMarker key={v.veiculo} center={[v.latitude, v.longitude]} radius={7}
              pathOptions={{ color: cor(v.atraso), fillOpacity: 0.85 }}>
              <Popup>
                <b>{v.veiculo}</b> · linha {linha ? linha.nomeCurto : v.linha}
                {linha?.nome && <div className="paragem-id">{linha.nome}</div>}
                viagem {v.viagem}<br />
                atraso {Math.round(v.atraso / 60)} min · {v.origem}
              </Popup>
            </CircleMarker>
          )
        })}
      </MapContainer>
      <Legenda zoom={zoom} paragensVisiveis={mostrarParagens} />
      <Indicadores rede={REDE} chave={CHAVE_API} />
    </div>
  )
}
