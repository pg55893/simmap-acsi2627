import { useEffect, useMemo, useState } from 'react'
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

// A vista (zoom, centro) e os filtros ficam no endereço da página: o mesmo link abre a mesma vista.
function lerEndereco() {
  const q = new URLSearchParams(window.location.search)
  const [z, lat, lng] = window.location.hash.slice(1).split('/').map(Number)
  const vista = Number.isFinite(z) && Number.isFinite(lat) && Number.isFinite(lng) ? { zoom: z, centro: [lat, lng] } : null
  return { linha: q.get('linha') ?? '', municipio: q.get('municipio') ?? '', vista }
}

function escreverEndereco({ linha, municipio }, vista) {
  const q = new URLSearchParams()
  if (municipio) q.set('municipio', municipio)
  if (linha) q.set('linha', linha)
  const hash = vista ? `#${vista.zoom}/${vista.centro[0].toFixed(5)}/${vista.centro[1].toFixed(5)}` : window.location.hash
  window.history.replaceState(null, '', `${window.location.pathname}${q.toString() ? `?${q}` : ''}${hash}`)
}

function SeguirVista({ aoMudar }) {
  useMapEvents({
    moveend: (e) => {
      const c = e.target.getCenter()
      aoMudar({ zoom: e.target.getZoom(), centro: [c.lat, c.lng] })
    },
  })
  return null
}

// RF21: filtrar o mapa por município e por linha
function Filtros({ redes, linhas, filtro, aoMudar }) {
  const municipios = [...new Set(redes.map((r) => r.municipio).filter(Boolean))].sort()
  const ordenadas = Object.values(linhas).sort((a, b) => a.nomeCurto.localeCompare(b.nomeCurto, 'pt', { numeric: true }))
  return (
    <div className="filtros">
      <label>Município
        <select value={filtro.municipio} onChange={(e) => aoMudar({ ...filtro, municipio: e.target.value })}>
          <option value="">Todos</option>
          {municipios.map((m) => <option key={m} value={m}>{m}</option>)}
        </select>
      </label>
      <label>Linha
        <select value={filtro.linha} onChange={(e) => aoMudar({ ...filtro, linha: e.target.value })}>
          <option value="">Todas</option>
          {ordenadas.map((l) => <option key={l.id} value={l.nomeCurto}>{l.nomeCurto}{l.nome ? ` · ${l.nome}` : ''}</option>)}
        </select>
      </label>
    </div>
  )
}

export default function App() {
  const [dados, setDados] = useState({ veiculos: [], ultimoCiclo: null })
  const [linhas, setLinhas] = useState({})
  const [erro, setErro] = useState(null)
  const [mostrarParagens, setMostrarParagens] = useState(true)
  const inicial = useMemo(lerEndereco, [])
  const [vista, setVista] = useState(inicial.vista ?? { zoom: 13, centro: GUIMARAES })
  const [filtro, setFiltro] = useState({ linha: inicial.linha, municipio: inicial.municipio })
  const [redes, setRedes] = useState([])

  useEffect(() => {
    obter(`/api/redes/${REDE}/linhas`)
      .then((json) => setLinhas(Object.fromEntries(json.linhas.map((l) => [l.id, l]))))
      .catch(() => setLinhas({}))
    obter('/api/redes').then((json) => setRedes(json.redes)).catch(() => setRedes([]))
  }, [])

  useEffect(() => { escreverEndereco(filtro, vista) }, [filtro, vista])

  // Linha escolhida pelo nome curto (003); o estado dos veículos traz o route_id (GUI1)
  const linhaEscolhida = Object.values(linhas).find((l) => l.nomeCurto === filtro.linha)
  const municipioDaRede = redes.find((r) => r.id === REDE)?.municipio
  const foraDoMunicipio = Boolean(filtro.municipio && municipioDaRede && filtro.municipio !== municipioDaRede)
  const visiveis = foraDoMunicipio ? []
    : dados.veiculos.filter((v) => !filtro.linha || (linhaEscolhida ? v.linha === linhaEscolhida.id : v.linha === filtro.linha))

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
        <span>{visiveis.length} veículos{filtro.linha || filtro.municipio ? ` (de ${dados.veiculos.length})` : ''}</span>
        <span>último ciclo: {ciclo}</span>
        <Filtros redes={redes} linhas={linhas} filtro={filtro} aoMudar={setFiltro} />
        <label className="interruptor">
          <input type="checkbox" checked={mostrarParagens} onChange={(e) => setMostrarParagens(e.target.checked)} />
          Paragens
        </label>
        <a className="ligacao-consola" href="/consola">Consola</a>
        {erro && <span className="erro">{erro}</span>}
      </header>
      <MapContainer center={vista.centro} zoom={vista.zoom} style={{ height: '100%' }} preferCanvas>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <SeguirVista aoMudar={setVista} />
        <Paragens visivel={mostrarParagens && !foraDoMunicipio} linha={filtro.linha} />
        {visiveis.map((v) => {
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
      <Legenda zoom={vista.zoom} paragensVisiveis={mostrarParagens} />
      <Indicadores rede={REDE} chave={CHAVE_API} />
    </div>
  )
}
