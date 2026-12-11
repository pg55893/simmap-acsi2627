import { useCallback, useEffect, useState } from 'react'
import { REDE, obter } from './api.js'

// Consola de gestão (P2, P6, P7; issue #19): cenário ativo e fonte de dados da rede, pelos endpoints /admin (#17).
// Pede uma chave de administrador; fica guardada só neste separador do navegador.
const INTERVALO_MS = 5000
const GUARDAR = 'simmap-chave-admin'

const CIRCUITO = {
  CLOSED: { texto: 'fechado: o feed externo responde', classe: 'ok' },
  OPEN: { texto: 'aberto: feed externo indisponível, novas tentativas a cada 30 s', classe: 'mau' },
  HALF_OPEN: { texto: 'meio-aberto: a testar o feed externo', classe: 'aviso' },
}

function lerChave() {
  try { return sessionStorage.getItem(GUARDAR) ?? '' } catch { return '' }
}
function guardarChave(chave) {
  try { chave ? sessionStorage.setItem(GUARDAR, chave) : sessionStorage.removeItem(GUARDAR) } catch { /* sem armazenamento */ }
}

function mensagemErro(status) {
  if (status === 401) return 'Chave inválida ou revogada.'
  if (status === 403) return 'Esta chave não é de administrador.'
  if (status === 503) return 'Serviço indisponível (base de dados em baixo?).'
  return `A API respondeu ${status}.`
}

async function admin(chave, caminho, metodo = 'GET', corpo) {
  const res = await fetch(`/admin/redes/${REDE}${caminho}`, {
    method: metodo,
    headers: { 'X-API-Key': chave, ...(corpo ? { 'Content-Type': 'application/json' } : {}) },
    body: corpo ? JSON.stringify(corpo) : undefined,
  })
  if (!res.ok) {
    const erro = new Error(mensagemErro(res.status))
    erro.status = res.status
    throw erro
  }
  return res.json()
}

function resumoParametros(p) {
  const partes = []
  if (p.veiculos != null) partes.push(`${p.veiculos} veículos`)
  if (p.atrasoMedioS) partes.push(`atraso médio ${Math.round(p.atrasoMedioS / 60)} min`)
  if (p.velocidade != null && p.velocidade !== 1) partes.push(`velocidade ×${p.velocidade}`)
  if (p.linhasSuspensas?.length) partes.push(`suspensas: ${p.linhasSuspensas.join(', ')}`)
  if (p.atrasoExtraLinhas && Object.keys(p.atrasoExtraLinhas).length) {
    partes.push(Object.entries(p.atrasoExtraLinhas).map(([l, s]) => `${l} +${Math.round(s / 60)} min`).join(', '))
  }
  return partes.join(' · ')
}

function Entrada({ aoEntrar }) {
  const [chave, setChave] = useState('')
  const [erro, setErro] = useState(null)
  const [aEntrar, setAEntrar] = useState(false)

  async function entrar(e) {
    e.preventDefault()
    setAEntrar(true)
    try {
      await admin(chave.trim(), '/fonte')
      guardarChave(chave.trim())
      aoEntrar(chave.trim())
    } catch (err) {
      setErro(err.message)
    } finally {
      setAEntrar(false)
    }
  }

  return (
    <form className="cartao entrada" onSubmit={entrar}>
      <h2>Entrar na consola</h2>
      <p>As operações de gestão exigem uma chave de administrador.</p>
      <label htmlFor="chave">Chave de administrador</label>
      <input id="chave" type="password" autoComplete="off" value={chave} onChange={(e) => setChave(e.target.value)} />
      <p className="nota">Em desenvolvimento: <code>dev-admin-simmap</code>. Outra: <code>./scripts/chaves.sh criar consola --admin</code></p>
      {erro && <p className="falha">{erro}</p>}
      <button type="submit" disabled={!chave.trim() || aEntrar}>{aEntrar ? 'A verificar…' : 'Entrar'}</button>
    </form>
  )
}

function Cenarios({ chave, aoErro }) {
  const [dados, setDados] = useState(null)
  const [aMudar, setAMudar] = useState(null)
  const [mensagem, setMensagem] = useState(null)

  const carregar = useCallback(() => admin(chave, '/cenario').then(setDados).catch(aoErro), [chave, aoErro])
  useEffect(() => { carregar() }, [carregar])

  async function ativar(nome) {
    setAMudar(nome)
    setMensagem(null)
    try {
      await admin(chave, '/cenario', 'PUT', { nome })
      await carregar()
      setMensagem(`Cenário "${nome}" ativo. O motor aplica-o no próximo ciclo (até 15 s).`)
    } catch (err) {
      aoErro(err)
    } finally {
      setAMudar(null)
    }
  }

  return (
    <section className="cartao">
      <h2>Cenário de simulação</h2>
      {!dados && <p className="nota">A carregar…</p>}
      {dados && (
        <ul className="cenarios">
          {dados.cenarios.map((c) => (
            <li key={c.nome} className={c.ativo ? 'ativo' : ''}>
              <div>
                <b>{c.nome}</b>{c.ativo && <span className="etiqueta ok">ativo</span>}
                <div className="nota">{c.descricao}</div>
                <div className="parametros">{resumoParametros(c.parametros)}</div>
              </div>
              <button onClick={() => ativar(c.nome)} disabled={c.ativo || aMudar !== null}>
                {aMudar === c.nome ? 'A ativar…' : c.ativo ? 'Ativo' : 'Ativar'}
              </button>
            </li>
          ))}
        </ul>
      )}
      {mensagem && <p className="sucesso">{mensagem}</p>}
    </section>
  )
}

function Fonte({ chave, aoErro }) {
  const [estado, setEstado] = useState(null)
  const [aMudar, setAMudar] = useState(false)

  useEffect(() => {
    let ativo = true
    const atualizar = () => admin(chave, '/fonte').then((e) => ativo && setEstado(e)).catch((err) => ativo && aoErro(err))
    atualizar()
    const id = setInterval(atualizar, INTERVALO_MS)
    return () => { ativo = false; clearInterval(id) }
  }, [chave, aoErro])

  async function escolher(fonte) {
    setAMudar(true)
    try {
      setEstado(await admin(chave, '/fonte', 'PUT', { fonte }))
    } catch (err) {
      aoErro(err)
    } finally {
      setAMudar(false)
    }
  }

  const circuito = estado?.circuito ? CIRCUITO[estado.circuito] ?? { texto: estado.circuito, classe: 'aviso' } : null
  return (
    <section className="cartao">
      <h2>Fonte de dados</h2>
      {!estado && <p className="nota">A carregar…</p>}
      {estado && (
        <>
          <div className="seletor" role="radiogroup" aria-label="Fonte de dados">
            {[['simulado', 'Simulada', 'motor de simulação'], ['real', 'Real', 'feed GTFS-Realtime externo']].map(([valor, titulo, desc]) => (
              <button key={valor} role="radio" aria-checked={estado.fonte === valor}
                className={estado.fonte === valor ? 'escolhido' : ''} disabled={aMudar || estado.fonte === valor}
                onClick={() => escolher(valor)}>
                <b>{titulo}</b><span>{desc}</span>
              </button>
            ))}
          </div>
          <dl className="estado-fonte">
            <dt>Circuito do feed externo</dt>
            <dd>{circuito ? <span className={`etiqueta ${circuito.classe}`}>{circuito.texto}</span> : <span className="nota">sem registo</span>}</dd>
          </dl>
          {estado.alerta && <p className="falha" role="alert"><b>Alerta:</b> {estado.alerta}</p>}
          <p className="nota">A mudança vale a partir do ciclo seguinte. O publicador e a API não mudam (RNF17).</p>
        </>
      )}
    </section>
  )
}

function Rede() {
  const [dados, setDados] = useState(null)
  useEffect(() => {
    let ativo = true
    const atualizar = () => obter(`/api/redes/${REDE}/veiculos`).then((d) => ativo && setDados(d)).catch(() => {})
    atualizar()
    const id = setInterval(atualizar, INTERVALO_MS)
    return () => { ativo = false; clearInterval(id) }
  }, [])
  if (!dados) return null
  const origens = dados.veiculos.reduce((acc, v) => ({ ...acc, [v.origem]: (acc[v.origem] ?? 0) + 1 }), {})
  const ciclo = dados.ultimoCiclo ? new Date(dados.ultimoCiclo * 1000).toLocaleTimeString('pt-PT') : '—'
  return (
    <section className="cartao rede">
      <div><span className="numero">{dados.veiculos.length}</span> veículos no feed</div>
      <div>{Object.entries(origens).map(([o, n]) => `${n} ${o === 'real' ? 'reais' : 'simulados'}`).join(' · ') || '—'}</div>
      <div>último ciclo {ciclo}</div>
    </section>
  )
}

export default function Consola() {
  const [chave, setChave] = useState(lerChave)
  const [erro, setErro] = useState(null)

  const aoErro = useCallback((err) => {
    if (err.status === 401 || err.status === 403) {
      guardarChave('')
      setChave('')
    }
    setErro(err.message)
  }, [])

  function sair() {
    guardarChave('')
    setChave('')
  }

  return (
    <div className="consola">
      <header>
        <h1>SimMAP · consola de gestão · {REDE}</h1>
        <a href="/">Mapa</a>
        {chave && <button className="ligacao" onClick={sair}>Sair</button>}
      </header>
      <main>
        {!chave && <Entrada aoEntrar={(c) => { setChave(c); setErro(null) }} />}
        {chave && (
          <>
            {erro && <p className="falha" onClick={() => setErro(null)}>{erro}</p>}
            <Rede />
            <div className="grelha">
              <Cenarios chave={chave} aoErro={aoErro} />
              <Fonte chave={chave} aoErro={aoErro} />
            </div>
          </>
        )}
      </main>
    </div>
  )
}
