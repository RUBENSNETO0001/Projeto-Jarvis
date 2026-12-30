import { useEffect, useRef, useState } from 'react'
import Esfera from './Esfera.jsx'

const api = () => window.pywebview?.api

export default function App() {
  const [dados, setDados] = useState({ estado: 'conectando', forca: 0, pergunta: null, cores: ['#000000', '#141414', '#dc2626'], sistema: null, modelo: '' })
  const [mensagens, setMensagens] = useState([])
  const [texto, setTexto] = useState('')
  const total = useRef(0)
  const fim = useRef(null)
  const [hora, setHora] = useState(new Date())

  useEffect(() => {
    const relogio = setInterval(() => setHora(new Date()), 1000)
    return () => clearInterval(relogio)
  }, [])

  useEffect(() => {
    let vivo = true
    async function atualizar() {
      if (api()?.estado) {
        const novo = await api().estado(total.current)
        total.current += novo.mensagens.length
        setDados(novo)
        if (novo.mensagens.length) setMensagens((antes) => [...antes, ...novo.mensagens])
      }
      if (vivo) setTimeout(atualizar, 80)
    }
    atualizar()
    const tecla = (e) => e.key === 'F2' && api()?.falar()
    window.addEventListener('keydown', tecla)
    return () => { vivo = false; window.removeEventListener('keydown', tecla) }
  }, [])

  useEffect(() => fim.current?.scrollIntoView({ behavior: 'smooth' }), [mensagens, dados.pergunta])

  const [fundo, cartao, destaque] = dados.cores

  async function enviar(e) {
    e.preventDefault()
    if (await api()?.enviar(texto)) setTexto('')
  }

  const s = dados.sistema

  return (
    <main style={{ '--fundo': fundo, '--cartao': cartao, '--destaque': destaque }}>
      <header>
        <div>
          <h1>J·A·R·V·I·S</h1>
          <small>INTERFACE NEURAL · {dados.estado === 'conectando' ? 'CONECTANDO' : 'ONLINE'}</small>
        </div>
        <div className="relogio">
          <strong>{hora.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}</strong>
          <small>{hora.toLocaleDateString('pt-BR', { weekday: 'short', day: '2-digit', month: 'short' })}</small>
        </div>
      </header>

      <section className="painel conversa">
        <h2>Transcrição</h2>
        <div className="rolagem">
          {mensagens.map((m, i) => <p key={i} className={m.meu ? 'meu' : ''}><b>{m.meu ? 'Você' : 'Jarvis'}</b>{m.texto}</p>)}
          {dados.pergunta && (
            <div className="pergunta">
              Quero executar:
              <code>{dados.pergunta}</code>
              <button onClick={() => api().decidir(true)}>Executar</button>
              <button onClick={() => api().decidir(false)}>Cancelar</button>
            </div>
          )}
          <div ref={fim} />
        </div>
      </section>

      <div className="centro">
        <Esfera estado={dados.estado} forca={dados.forca} cor={destaque} aoClicar={() => api()?.falar()} />
        <div className="estado">● {dados.estado === 'online' ? 'em espera' : dados.estado}</div>
      </div>

      <aside className="painel">
        <h2>Sistema</h2>
        {s && (
          <>
            <Barra nome="CPU" valor={s.cpu} texto={s.cpu + '%'} />
            <Barra nome="RAM" valor={s.ram} texto={s.ramTexto} />
            <Barra nome="Disco" valor={s.disco} texto={s.discoTexto} />
            {s.bateria !== null && <Barra nome="Bateria" valor={s.bateria} texto={s.bateria + '%'} />}
            <dl>
              <dt>Modelo</dt><dd>{dados.modelo}</dd>
              <dt>Ativação</dt><dd>hey Jarvis</dd>
              <dt>Ligado há</dt><dd>{s.ligado}</dd>
            </dl>
          </>
        )}
      </aside>

      <form onSubmit={enviar}>
        <input autoFocus value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Digite um comando..." />
        <button type="button" onClick={() => api()?.falar()}>
          {dados.estado === 'ouvindo' ? 'Enviar' : 'Falar'}
        </button>
      </form>
    </main>
  )
}

function Barra({ nome, valor, texto }) {
  return (
    <div className="barra">
      <span>{nome}</span><span>{texto}</span>
      <i><i style={{ width: valor + '%' }} /></i>
    </div>
  )
}
