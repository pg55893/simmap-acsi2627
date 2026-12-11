import { useEffect, useState } from 'react'
import { CircleMarker, Popup, useMap, useMapEvents } from 'react-leaflet'
import { REDE, obter } from './api.js'

// Paragens da rede (P4, issue #10). Só aparecem com zoom suficiente e dentro da área visível,
// para o mapa continuar leve com as ~1500 paragens da Guimabus.
export const ZOOM_MINIMO = 15
const INTERVALO_MS = 15000

function hora(instante) {
  return new Date(instante * 1000).toLocaleTimeString('pt-PT', { hour: '2-digit', minute: '2-digit' })
}

function minutos(segundos) {
  const m = Math.round(segundos / 60)
  return m <= 0 ? 'a chegar' : `${m} min`
}

function ProximasChegadas({ paragem }) {
  const [dados, setDados] = useState(null)
  const [erro, setErro] = useState(null)
  const [agora, setAgora] = useState(Date.now() / 1000)

  useEffect(() => {
    let ativo = true
    async function atualizar() {
      try {
        const json = await obter(`/api/paragens/${encodeURIComponent(paragem.id)}/previsoes?rede=${REDE}`)
        if (ativo) { setDados(json.previsoes); setErro(null); setAgora(Date.now() / 1000) }
      } catch (e) {
        if (ativo) setErro(e.message)
      }
    }
    atualizar()
    const id = setInterval(atualizar, INTERVALO_MS)
    return () => { ativo = false; clearInterval(id) }
  }, [paragem.id])

  return (
    <div className="chegadas">
      <b>{paragem.nome}</b>
      <div className="paragem-id">{paragem.id}</div>
      {erro && <p className="vazio">{erro}</p>}
      {!erro && dados === null && <p className="vazio">A carregar…</p>}
      {!erro && dados?.length === 0 && <p className="vazio">Sem chegadas previstas para já.</p>}
      {dados?.length > 0 && (
        <ul>
          {dados.slice(0, 6).map((p) => (
            <li key={p.veiculo}>
              <span className="linha" style={{ background: p.cor ? `#${p.cor}` : '#5b6670' }}>{p.nomeCurto ?? p.linha}</span>
              <span className="destino" title={p.destino}>{p.destino || p.viagem}</span>
              <span className="quando">{minutos(p.chegadaPrevista - agora)}</span>
              {p.atraso > 60 && <span className="atraso">+{Math.round(p.atraso / 60)} min</span>}
              <span className="horas" title="hora prevista · hora planeada (sem atraso)">
                prevista {hora(p.chegadaPrevista)}
                {p.chegadaPlaneada != null && p.chegadaPlaneada !== p.chegadaPrevista && ` · planeada ${hora(p.chegadaPlaneada)}`}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export default function Paragens({ visivel, linha = '' }) {
  const mapa = useMap()
  const [paragens, setParagens] = useState([])
  const [vista, setVista] = useState({ zoom: mapa.getZoom(), limites: mapa.getBounds() })
  const [aberta, setAberta] = useState(null)

  useMapEvents({
    moveend: () => setVista({ zoom: mapa.getZoom(), limites: mapa.getBounds() }),
  })

  // RF21: com uma linha escolhida, só as paragens que ela serve
  useEffect(() => {
    const filtro = linha ? `?linha=${encodeURIComponent(linha)}` : ''
    obter(`/api/redes/${REDE}/paragens${filtro}`).then((json) => setParagens(json.paragens)).catch(() => setParagens([]))
  }, [linha])

  if (!visivel || vista.zoom < ZOOM_MINIMO) return null
  const area = vista.limites.pad(0.2)
  return paragens
    .filter((p) => area.contains([p.latitude, p.longitude]))
    .map((p) => (
      <CircleMarker key={p.id} center={[p.latitude, p.longitude]} radius={5}
        pathOptions={{ color: '#1f4e79', weight: 2, fillColor: '#ffffff', fillOpacity: 1 }}
        eventHandlers={{ popupopen: () => setAberta(p.id), popupclose: () => setAberta(null) }}>
        <Popup>{aberta === p.id ? <ProximasChegadas paragem={p} /> : null}</Popup>
      </CircleMarker>
    ))
}
