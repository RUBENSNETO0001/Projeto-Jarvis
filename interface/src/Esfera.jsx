import { useEffect, useRef } from 'react'

const LINHAS = 34
const COLUNAS = 56

export default function Esfera({ estado, forca, cor, aoClicar }) {
  const tela = useRef(null)
  const agora = useRef({})
  agora.current = { estado, forca, cor }

  useEffect(() => {
    const c = tela.current
    const ctx = c.getContext('2d')
    let tempo = 0
    let antes = 0
    let quadro

    function desenhar(ms) {
      const { estado, forca, cor } = agora.current
      const passo = Math.min(0.05, (ms - antes) / 1000)
      antes = ms
      const ritmo = { pensando: 3, entendendo: 3, ouvindo: 1.8, falando: 1.5 }[estado] || 0.7
      tempo += passo * ritmo
      const amp = estado === 'falando' ? 0.1 + forca * 0.4 : estado === 'ouvindo' ? 0.2 : 0.13

      const escala = window.devicePixelRatio || 1
      const w = c.clientWidth
      const h = c.clientHeight
      if (c.width !== Math.round(w * escala) || c.height !== Math.round(h * escala)) {
        c.width = Math.round(w * escala)
        c.height = Math.round(h * escala)
      }
      ctx.setTransform(escala, 0, 0, escala, 0, 0)
      ctx.clearRect(0, 0, w, h)
      const cx = w / 2
      const cy = h / 2
      const R = Math.min(w, h) * 0.25

      const brilho = ctx.createRadialGradient(cx, cy, 0, cx, cy, R * 2)
      brilho.addColorStop(0, cor + '66')
      brilho.addColorStop(1, cor + '00')
      ctx.fillStyle = brilho
      ctx.fillRect(0, 0, w, h)

      // Anéis e marcas em volta do núcleo
      ctx.strokeStyle = cor
      for (const [fator, giro, arco, linha, alfa, fase = 0] of [[1.5, 0.3, 1.6, 2, 0.9], [1.5, 0.3, 1.6, 2, 0.9, Math.PI], [1.68, -0.2, 4.6, 1, 0.35], [1.9, 0.1, 6.29, 1, 0.12]]) {
        ctx.globalAlpha = alfa
        ctx.lineWidth = linha
        ctx.beginPath()
        ctx.arc(cx, cy, R * fator, tempo * giro + fase, tempo * giro + fase + arco)
        ctx.stroke()
      }
      ctx.globalAlpha = 0.45
      ctx.lineWidth = 1
      ctx.beginPath()
      for (let i = 0; i < 90; i++) {
        const a = (i / 90) * 6.2832 - tempo * 0.05
        const fora = R * (i % 5 ? 1.82 : 1.86)
        ctx.moveTo(cx + Math.cos(a) * R * 1.77, cy + Math.sin(a) * R * 1.77)
        ctx.lineTo(cx + Math.cos(a) * fora, cy + Math.sin(a) * fora)
      }
      ctx.stroke()

      // Núcleo: malha de esfera que se deforma
      const gira = tempo * 0.35
      const pontos = []
      for (let i = 0; i <= LINHAS; i++) {
        const v = (i / LINHAS) * Math.PI
        const linha = []
        for (let j = 0; j <= COLUNAS; j++) {
          const u = (j / COLUNAS) * 6.2832
          const x = Math.sin(v) * Math.cos(u)
          const y = Math.cos(v)
          const z = Math.sin(v) * Math.sin(u)
          const d = 1 + amp * (Math.sin(3 * x + tempo * 1.3) * Math.cos(3 * y - tempo) + 0.6 * Math.sin(4 * z + 2 * y + tempo * 1.7))
          const rx = x * Math.cos(gira) - z * Math.sin(gira)
          const rz = x * Math.sin(gira) + z * Math.cos(gira)
          const p = 3 / (3 - rz * 0.6)
          linha.push([cx + rx * d * R * p, cy + y * d * R * p, rz])
        }
        pontos.push(linha)
      }
      ctx.globalCompositeOperation = 'lighter'
      ctx.lineWidth = 0.7
      for (const frente of [false, true]) {
        ctx.globalAlpha = frente ? 0.55 : 0.18
        ctx.beginPath()
        for (let i = 0; i < LINHAS; i++) {
          for (let j = 0; j < COLUNAS; j++) {
            const [x, y, z] = pontos[i][j]
            if (z > 0 !== frente) continue
            ctx.moveTo(x, y)
            ctx.lineTo(pontos[i][j + 1][0], pontos[i][j + 1][1])
            ctx.moveTo(x, y)
            ctx.lineTo(pontos[i + 1][j][0], pontos[i + 1][j][1])
          }
        }
        ctx.stroke()
      }
      ctx.globalCompositeOperation = 'source-over'
      ctx.globalAlpha = 1
      quadro = requestAnimationFrame(desenhar)
    }

    quadro = requestAnimationFrame(desenhar)
    return () => cancelAnimationFrame(quadro)
  }, [])

  return <canvas ref={tela} className="nucleo" onClick={aoClicar} title="Clique para falar" />
}
