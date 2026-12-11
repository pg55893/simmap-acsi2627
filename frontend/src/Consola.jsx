import { useCallback, useEffect, useState } from 'react'
import { REDE, obter } from './api.js'

// Consola de gestão (P2, P6, P7; issue #19): cenários (ativar, criar, duplicar, editar, apagar: RF06, RF10),
// fonte de dados, registo de cada simulação (RNF18) e exportação do histórico (RF27), pelos endpoints /admin.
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

function mensagemErro(status, detalhe) {
  if (status === 401) return 'Chave inválida ou revogada.'
  if (status === 403) return 'Esta chave não é de administrador.'
  if (status === 503) return 'Serviço indisponível (base de dados em baixo?).'
  if (typeof detalhe === 'string') return detalhe
  if (Array.isArray(detalhe) && detalhe.length) return `Dados inválidos: ${detalhe.map((d) => d.loc?.slice(-1)[0]).join(', ')}.`
  return `A API respondeu ${status}.`
}

async function pedido(chave, caminho, metodo = 'GET', corpo) {
  const res = await fetch(`/admin/redes/${REDE}${caminho}`, {
    method: metodo,
    headers: { 'X-API-Key': chave, ...(corpo ? { 'Content-Type': 'application/json' } : {}) },
    body: corpo ? JSON.stringify(corpo) : undefined,
  })
  if (!res.ok) {
    let detalhe = null
    try { detalhe = (await res.json()).detail } catch { /* sem corpo */ }
    const erro = new Error(mensagemErro(res.status, detalhe))
    erro.status = res.status
    throw erro
  }
  return res
}

async function admin(chave, caminho, metodo = 'GET', corpo) {
  const res = await pedido(chave, caminho, metodo, corpo)
  return res.status === 204 ? null : res.json()
}

// RF27: descarrega o histórico (CSV ou JSON) com a chave no cabeçalho
async function descarregar(chave, parametros) {
  const res = await pedido(chave, `/historico?${new URLSearchParams(parametros)}`)
  const nome = /filename="([^"]+)"/.exec(res.headers.get('Content-Disposition') ?? '')?.[1] ?? 'historico.csv'
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = nome
  a.click()
  URL.revokeObjectURL(url)
}

function resumoParametros(p, curto = (id) => id) {
  const partes = []
  if (p.veiculos != null) partes.push(`${p.veiculos} veículos`)
  if (p.atrasoMedioS) partes.push(`atraso médio ${Math.round(p.atrasoMedioS / 60)} min`)
  if (p.velocidade != null && p.velocidade !== 1) partes.push(`velocidade ×${p.velocidade}`)
  if (p.linhasSuspensas?.length) partes.push(`suspensas: ${p.linhasSuspensas.map(curto).join(', ')}`)
  if (p.atrasoExtraLinhas && Object.keys(p.atrasoExtraLinhas).length) {
    partes.push(Object.entries(p.atrasoExtraLinhas).map(([l, s]) => `${curto(l)} +${Math.round(s / 60)} min`).join(', '))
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

// Formulário de um cenário: as linhas escrevem-se pelo número que o público conhece (003, 004)
function paraFormulario(c, curto) {
  const p = c?.parametros ?? {}
  return {
    descricao: c?.descricao ?? '',
    veiculos: p.veiculos ?? 30,
    atrasoMin: Math.round((p.atrasoMedioS ?? 0) / 60),
    variacaoS: p.variacaoAtrasoS ?? 12,
    velocidade: p.velocidade ?? 1,
    suspensas: (p.linhasSuspensas ?? []).map(curto).join(', '),
    atrasosExtra: Object.entries(p.atrasoExtraLinhas ?? {}).map(([l, s]) => `${curto(l)}=${Math.round(s / 60)}`).join(', '),
  }
}

function paraParametros(f) {
  const lista = (texto) => texto.split(',').map((x) => x.trim()).filter(Boolean)
  return {
    veiculos: Number(f.veiculos),
    atrasoMedioS: Math.round(Number(f.atrasoMin) * 60),
    variacaoAtrasoS: Number(f.variacaoS),
    velocidade: Number(f.velocidade),
    linhasSuspensas: lista(f.suspensas),
    atrasoExtraLinhas: Object.fromEntries(lista(f.atrasosExtra).map((par) => {
      const [linha, min] = par.split('=').map((x) => x.trim())
      return [linha, Math.round(Number(min) * 60)]
    })),
  }
}

function EditorCenario({ modo, inicial, aoGuardar, aoCancelar }) {
  const [f, setF] = useState(inicial)
  const [aGuardar, setAGuardar] = useState(false)
  const campo = (nome) => ({ id: `cen-${nome}`, value: f[nome], onChange: (e) => setF({ ...f, [nome]: e.target.value }) })
  async function submeter(e) {
    e.preventDefault()
    setAGuardar(true)
    try { await aoGuardar(f) } finally { setAGuardar(false) }
  }
  return (
    <form className="editor" onSubmit={submeter} aria-label={modo === 'editar' ? 'Editar cenário' : 'Novo cenário'}>
      <h3>{modo === 'editar' ? `Editar "${inicial.nome}"` : modo === 'duplicar' ? 'Duplicar cenário' : 'Novo cenário'}</h3>
      {modo !== 'editar' && (
        <><label htmlFor="cen-nome">Nome (minúsculas, números e hífenes)</label>
          <input {...campo('nome')} required pattern="[a-z0-9][a-z0-9-]{1,39}" autoFocus /></>
      )}
      <label htmlFor="cen-descricao">Descrição</label>
      <input {...campo('descricao')} maxLength={200} />
      <div className="campos">
        <div><label htmlFor="cen-veiculos">Veículos</label><input {...campo('veiculos')} type="number" min="0" max="500" required /></div>
        <div><label htmlFor="cen-atrasoMin">Atraso médio (min)</label><input {...campo('atrasoMin')} type="number" min="-10" max="60" step="0.5" required /></div>
        <div><label htmlFor="cen-variacaoS">Variação por ciclo (s)</label><input {...campo('variacaoS')} type="number" min="0" max="600" required /></div>
        <div><label htmlFor="cen-velocidade">Velocidade (×)</label><input {...campo('velocidade')} type="number" min="0.1" max="3" step="0.1" required /></div>
      </div>
      <label htmlFor="cen-suspensas">Linhas suspensas (ex.: 003, 011)</label>
      <input {...campo('suspensas')} />
      <label htmlFor="cen-atrasosExtra">Atraso extra por linha, em minutos (ex.: 004=10, 012=5)</label>
      <input {...campo('atrasosExtra')} />
      <div className="acoes">
        <button type="submit" disabled={aGuardar}>{aGuardar ? 'A guardar…' : 'Guardar'}</button>
        <button type="button" className="secundario" onClick={aoCancelar}>Cancelar</button>
      </div>
    </form>
  )
}

function Cenarios({ chave, aoErro, aoMudar }) {
  const [dados, setDados] = useState(null)
  const [aMudar, setAMudar] = useState(null)
  const [mensagem, setMensagem] = useState(null)
  const [editor, setEditor] = useState(null)      // { modo, cenario }
  const [linhas, setLinhas] = useState({})

  useEffect(() => {
    obter(`/api/redes/${REDE}/linhas`).then((j) => setLinhas(Object.fromEntries(j.linhas.map((l) => [l.id, l.nomeCurto])))).catch(() => {})
  }, [])
  const curto = (id) => linhas[id] ?? id

  const carregar = useCallback(() => admin(chave, '/cenario').then(setDados).catch(aoErro), [chave, aoErro])
  useEffect(() => { carregar() }, [carregar])

  async function executar(chaveAcao, acao, texto) {
    setAMudar(chaveAcao)
    setMensagem(null)
    try {
      await acao()
      await carregar()
      setMensagem(texto)
      aoMudar?.()
      return true
    } catch (err) {
      aoErro(err)
      return false
    } finally {
      setAMudar(null)
    }
  }

  const ativar = (nome) => executar(nome, () => admin(chave, '/cenario', 'PUT', { nome }),
    `Cenário "${nome}" ativo. O motor aplica-o no próximo ciclo (até 15 s).`)

  const apagar = (nome) => {
    if (!window.confirm(`Apagar o cenário "${nome}"?`)) return
    executar(nome, () => admin(chave, `/cenarios/${encodeURIComponent(nome)}`, 'DELETE'), `Cenário "${nome}" apagado.`)
  }

  async function guardar(f) {
    const { modo, cenario } = editor
    const corpo = { descricao: f.descricao, parametros: paraParametros(f) }
    const ok = modo === 'editar'
      ? await executar(cenario.nome, () => admin(chave, `/cenarios/${encodeURIComponent(cenario.nome)}`, 'PUT', corpo),
        `Cenário "${cenario.nome}" guardado${cenario.ativo ? ': está ativo, aplica-se no próximo ciclo' : ''}.`)
      : await executar(f.nome, () => admin(chave, '/cenarios', 'POST', { nome: f.nome, ...corpo }),
        `Cenário "${f.nome}" criado. Fica inativo até o ativar.`)
    if (ok) setEditor(null)
  }

  return (
    <section className="cartao">
      <h2>Cenário de simulação</h2>
      {!dados && <p className="nota">A carregar…</p>}
      {dados && !editor && (
        <>
          <ul className="cenarios">
            {dados.cenarios.map((c) => (
              <li key={c.nome} className={c.ativo ? 'ativo' : ''}>
                <div>
                  <b>{c.nome}</b>{c.ativo && <span className="etiqueta ok">ativo</span>}
                  <div className="nota">{c.descricao}</div>
                  <div className="parametros">{resumoParametros(c.parametros, curto)}</div>
                </div>
                <div className="botoes">
                  <button onClick={() => ativar(c.nome)} disabled={c.ativo || aMudar !== null}>
                    {aMudar === c.nome ? 'A ativar…' : c.ativo ? 'Ativo' : 'Ativar'}
                  </button>
                  <button className="secundario" aria-label={`Duplicar ${c.nome}`} disabled={aMudar !== null}
                    onClick={() => setEditor({ modo: 'duplicar', cenario: { ...c, nomeNovo: `${c.nome}-copia` } })}>Duplicar</button>
                  <button className="secundario" aria-label={`Editar ${c.nome}`} disabled={aMudar !== null}
                    onClick={() => setEditor({ modo: 'editar', cenario: c })}>Editar</button>
                  <button className="secundario perigo" aria-label={`Apagar ${c.nome}`} disabled={c.ativo || aMudar !== null}
                    title={c.ativo ? 'O cenário ativo não se apaga' : undefined} onClick={() => apagar(c.nome)}>Apagar</button>
                </div>
              </li>
            ))}
          </ul>
          <button className="novo" onClick={() => setEditor({ modo: 'novo', cenario: null })}>Novo cenário</button>
        </>
      )}
      {editor && (
        <EditorCenario modo={editor.modo} inicial={{ ...paraFormulario(editor.cenario, curto),
          nome: editor.modo === 'editar' ? editor.cenario.nome : editor.cenario?.nomeNovo ?? '' }}
          aoGuardar={guardar} aoCancelar={() => setEditor(null)} />
      )}
      {mensagem && <p className="sucesso" role="status">{mensagem}</p>}
    </section>
  )
}

// RNF18: registo de cada simulação (início e fim de cada cenário, trocas de fonte, erros e recuperações)
const TIPOS = {
  inicio: ['início', 'ok'], fim: ['fim', ''], fonte: ['fonte', 'aviso'], erro: ['erro', 'mau'],
  recuperacao: ['recuperação', 'ok'], 'cenario-criado': ['criado', ''], 'cenario-editado': ['editado', ''],
  'cenario-apagado': ['apagado', ''],
}

function Registo({ chave, aoErro, versao }) {
  const [registo, setRegisto] = useState(null)
  useEffect(() => {
    let ativo = true
    const atualizar = () => admin(chave, '/registo?limite=15').then((r) => ativo && setRegisto(r.registo)).catch((err) => ativo && aoErro(err))
    atualizar()
    const id = setInterval(atualizar, 10000)
    return () => { ativo = false; clearInterval(id) }
  }, [chave, aoErro, versao])

  return (
    <section className="cartao">
      <h2>Registo das simulações</h2>
      {!registo && <p className="nota">A carregar…</p>}
      {registo?.length === 0 && <p className="nota">Ainda sem registos.</p>}
      {registo?.length > 0 && (
        <ul className="registo">
          {registo.map((e) => {
            const [texto, classe] = TIPOS[e.tipo] ?? [e.tipo, '']
            return (
              <li key={e.id}>
                <time dateTime={e.instante}>{new Date(e.instante).toLocaleString('pt-PT', { dateStyle: 'short', timeStyle: 'medium' })}</time>
                <span className={`etiqueta ${classe}`}>{texto}</span>
                <span>{e.cenario && <b>{e.cenario}</b>} {e.detalhe}</span>
                {e.tipo === 'inicio' && (
                  <button className="secundario" aria-label={`CSV: histórico da simulação ${e.cenario} iniciada a ${new Date(e.instante).toLocaleString('pt-PT')}`}
                    onClick={() => descarregar(chave, { simulacao: e.id, formato: 'csv' }).catch(aoErro)}>CSV</button>
                )}
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}

// RF27: exportar o histórico de um intervalo (máximo 24 h)
function local(d) {
  const z = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}T${z(d.getHours())}:${z(d.getMinutes())}`
}

function Historico({ chave, aoErro }) {
  const [desde, setDesde] = useState(() => local(new Date(Date.now() - 30 * 60000)))
  const [ate, setAte] = useState(() => local(new Date()))
  const [formato, setFormato] = useState('csv')
  const [aExportar, setAExportar] = useState(false)
  async function exportar(e) {
    e.preventDefault()
    setAExportar(true)
    try {
      await descarregar(chave, { formato, desde: new Date(desde).toISOString(), ate: new Date(ate).toISOString() })
    } catch (err) {
      aoErro(err)
    } finally {
      setAExportar(false)
    }
  }
  return (
    <section className="cartao">
      <h2>Exportar histórico</h2>
      <form className="exportar" onSubmit={exportar}>
        <label htmlFor="hist-desde">Desde</label>
        <input id="hist-desde" type="datetime-local" value={desde} onChange={(e) => setDesde(e.target.value)} required />
        <label htmlFor="hist-ate">Até</label>
        <input id="hist-ate" type="datetime-local" value={ate} onChange={(e) => setAte(e.target.value)} required />
        <label htmlFor="hist-formato">Formato</label>
        <select id="hist-formato" value={formato} onChange={(e) => setFormato(e.target.value)}>
          <option value="csv">CSV</option>
          <option value="json">JSON (uma linha por estado)</option>
        </select>
        <button type="submit" disabled={aExportar}>{aExportar ? 'A exportar…' : 'Descarregar'}</button>
      </form>
      <p className="nota">Posição, atraso e origem de cada veículo em cada ciclo, até 24 h de cada vez. O histórico de uma simulação também se exporta a partir do registo.</p>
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
  const [versao, setVersao] = useState(0)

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
            {erro && (
              <p className="falha" role="alert">{erro}{' '}
                <button className="ligacao-texto" onClick={() => setErro(null)}>Fechar</button></p>
            )}
            <Rede />
            <div className="grelha">
              <Cenarios chave={chave} aoErro={aoErro} aoMudar={() => setVersao((v) => v + 1)} />
              <Fonte chave={chave} aoErro={aoErro} />
            </div>
            <div className="grelha">
              <Registo chave={chave} aoErro={aoErro} versao={versao} />
              <Historico chave={chave} aoErro={aoErro} />
            </div>
          </>
        )}
      </main>
    </div>
  )
}
