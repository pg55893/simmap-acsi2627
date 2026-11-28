import { useEffect, useState } from 'react'

// Painel de indicadores (P4): pontualidade e atraso médio nos últimos 5 min, por linha.
const INTERVALO_MS = 15000
const LINHAS_VISIVEIS = 6

function minutos(segundos) {
  return (segundos / 60).toLocaleString('pt-PT', { maximumFractionDigits: 1 })
}

function corPontualidade(pct) {
  if (pct >= 85) return '#27ae60'
  if (pct >= 60) return '#e67e22'
  return '#c0392b'
}

export default function Indicadores({ rede, chave }) {
  const [dados, setDados] = useState(null)
  const [aberto, setAberto] = useState(true)

  useEffect(() => {
    let ativo = true
    async function atualizar() {
      try {
        const res = await fetch(`/api/redes/${rede}/indicadores`, { headers: { 'X-API-Key': chave } })
        if (res.ok && ativo) setDados(await res.json())
      } catch {
        // sem indicadores ainda: o painel mostra "a calcular"
      }
    }
    atualizar()
    const id = setInterval(atualizar, INTERVALO_MS)
    return () => { ativo = false; clearInterval(id) }
  }, [rede, chave])

  const g = dados?.global
  return (
    <aside className="indicadores">
      <button className="titulo" onClick={() => setAberto(!aberto)}>
        Pontualidade · últimos {dados ? dados.janelaS / 60 : 5} min {aberto ? '▾' : '▸'}
      </button>
      {aberto && (!g || g.observacoes === 0) && <p className="vazio">A calcular…</p>}
      {aberto && g && g.observacoes > 0 && (
        <>
          <div className="global">
            <span className="pct" style={{ color: corPontualidade(g.pontualidadePct) }}>
              {Math.round(g.pontualidadePct)}%
            </span>
            <span>a horas · atraso médio {minutos(g.atrasoMedioS)} min · {g.veiculos} veículos</span>
          </div>
          <p className="legenda">Linhas menos pontuais (a horas = de −1 a +5 min)</p>
          <ul>
            {dados.linhas.slice(0, LINHAS_VISIVEIS).map((l) => (
              <li key={l.linha}>
                <span className="linha" style={{ background: l.cor ? `#${l.cor}` : '#5b6670' }}>{l.nomeCurto}</span>
                <span className="barra">
                  <span style={{ width: `${l.pontualidadePct}%`, background: corPontualidade(l.pontualidadePct) }} />
                </span>
                <span className="valor">{Math.round(l.pontualidadePct)}%</span>
                <span className="valor">{minutos(l.atrasoMedioS)} min</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </aside>
  )
}
