// Pedidos à API do SimMAP (sempre com a chave da app de demonstração).
export const REDE = import.meta.env.VITE_REDE ?? 'guimabus'
const CHAVE = import.meta.env.VITE_API_KEY ?? 'dev-key-simmap'

export async function obter(caminho) {
  const res = await fetch(caminho, { headers: { 'X-API-Key': CHAVE } })
  if (!res.ok) throw new Error(`API respondeu ${res.status}`)
  return res.json()
}

export const CHAVE_API = CHAVE
