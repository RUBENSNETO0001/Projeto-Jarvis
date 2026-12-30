"""Voz e esfera animada do Jarvis. Rode `python3 voz.py` uma vez, na pasta do app, para instalar."""
import array
import math
import queue
import random
import re
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import tkinter as tk
import wave
from pathlib import Path

VOZ = Path.home() / ".jarvis_vozes" / "pt_BR-faber-medium.onnx"
ENTRADA = Path(tempfile.gettempdir()) / "jarvis_entrada.wav"
SAIDA = Path(tempfile.gettempdir()) / "jarvis_fala.wav"
OUVIR = "base"  # use "base" se a transcrição demorar muito

estado = "parado"  # parado, ouvindo, entendendo, falando
gravador = player = whisper = piper = None
volumes, inicio = [], 0.0
textos, falas, avisos = queue.Queue(), queue.Queue(), queue.Queue()


def limpar_fala(texto):
    """Tira símbolos e emojis e encurta, para não ler saídas enormes."""
    texto = re.sub(r"https?://\S+", "o link", str(texto))
    texto = re.sub(r"[^\w\s.,;:!?%()'-]", " ", texto)
    texto = " ".join(texto.split())
    return texto if len(texto) <= 400 else texto[:400].rsplit(" ", 1)[0] + ". O resto está na tela."


def envelope(arquivo):
    """Volume do áudio a cada 1/30 s, para a esfera pulsar junto."""
    with wave.open(str(arquivo)) as w:
        passo = w.getframerate() // 30
        saida = []
        while bloco := w.readframes(passo):
            amostras = array.array("h", bloco)
            saida.append(min(1.0, sum(map(abs, amostras)) / len(amostras) / 6000))
    return saida


def carregar_audio():
    """Lê o WAV gravado (16 kHz, mono) sem depender do PyAV."""
    import numpy as np
    with wave.open(str(ENTRADA)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def falar_sempre():
    global piper, player, estado, volumes, inicio
    while True:
        texto = limpar_fala(falas.get())
        if not texto:
            continue
        try:
            if piper is None:
                try:
                    from piper_tts import PiperVoice
                except ImportError:
                    from piper import PiperVoice
                piper = PiperVoice.load(VOZ)
            with wave.open(str(SAIDA), "wb") as w:
                piper.synthesize_wav(texto, w)
            if estado == "ouvindo":
                continue
            volumes, inicio = envelope(SAIDA), time.time()
            player = subprocess.Popen(["pw-play", str(SAIDA)])
            estado = "falando"
            player.wait()
        except Exception as erro:
            avisos.put(f"Não consegui falar: {erro}")
        if estado == "falando":
            estado = "parado"


def transcrever():
    global whisper, estado
    try:
        if whisper is None:
            from faster_whisper import WhisperModel
            whisper = WhisperModel(OUVIR, device="cpu", compute_type="int8")
        partes, _ = whisper.transcribe(carregar_audio(), language="pt", vad_filter=True)
        texto = " ".join(p.text.strip() for p in partes).strip()
        if texto:
            textos.put(texto)
        else:
            avisos.put("Não ouvi nada. Confira o microfone.")
    except Exception as erro:
        avisos.put(f"Não consegui ouvir: {erro}")
    estado = "parado"


def alternar(evento=None):
    """Primeiro toque começa a gravar, o segundo envia."""
    global gravador, estado
    if estado == "entendendo":
        return
    if estado == "ouvindo":
        gravador.send_signal(signal.SIGINT)
        gravador.wait(timeout=5)
        estado = "entendendo"
        threading.Thread(target=transcrever, daemon=True).start()
        return
    if player and player.poll() is None:
        player.terminate()  # interrompe a fala
    ENTRADA.unlink(missing_ok=True)
    try:
        gravador = subprocess.Popen(["pw-record", "--rate", "16000", "--channels", "1", str(ENTRADA)])
        estado = "ouvindo"
    except OSError as erro:
        avisos.put(f"Não consegui gravar: {erro}")


def ligar(g):
    """Encaixa a esfera e o botão na janela do jarvis_app."""
    import customtkinter as ctk

    janela, cor = g["janela"], g["DESTAQUE"]
    tela = tk.Canvas(janela, bg=g["FUNDO"], highlightthickness=0)

    def trocar_aba(aba):
        if aba == "Visual":
            g["conversa"].pack_forget()
            g["atalhos"].pack_forget()
            tela.pack(fill="both", expand=True, padx=16)
        else:
            tela.pack_forget()
            g["atalhos"].pack(after=g["barra"], side="bottom", fill="x", padx=16)
            g["conversa"].pack(fill="both", expand=True, padx=8)

    abas = ctk.CTkSegmentedButton(janela, values=["Conversa", "Visual"], command=trocar_aba,
                                  selected_color=cor, selected_hover_color=g["DESTAQUE2"])
    abas.pack(after=g["topo"], pady=(0, 6))
    abas.set("Conversa")
    legenda = tela.create_text(0, 0, fill=g["TEXTO"], font=("Ubuntu", 15), justify="center")
    ultima = [""]

    botao = ctk.CTkButton(g["barra"], text="Falar", width=70, height=44, corner_radius=22,
                          fg_color=cor, hover_color=g["DESTAQUE2"], command=alternar)
    botao.pack(side="right", padx=(0, 8), pady=6, before=g["campo"])
    janela.bind_all("<F2>", alternar)

    pontos = []
    for i in range(320):  # pontos espalhados por igual na esfera
        y = 1 - 2 * (i + 0.5) / 320
        r, a = math.sqrt(1 - y * y), i * 2.39996
        pontos.append((r * math.cos(a), y, r * math.sin(a), random.random() * 6.28,
                       tela.create_oval(0, 0, 0, 0, outline="")))

    rgb = [c // 256 for c in janela.winfo_rgb(cor)]
    fundo = [c // 256 for c in janela.winfo_rgb(g["FUNDO"])]
    tons = ["#%02x%02x%02x" % tuple(int(f + (min(255, c + 70) - f) * (n / 11)) for c, f in zip(rgb, fundo))
            for n in range(12)]
    angulo = [0.0]

    # Fala toda resposta que chega na janela.
    colocar = g["respostas"].put

    def responder_e_falar(texto):
        colocar(texto)
        ultima[0] = limpar_fala(texto)
        falas.put(texto)

    g["respostas"].put = responder_e_falar

    def animar():
        t = time.time()
        forca, giro = 0.03 * math.sin(t * 2), 0.008
        if estado == "ouvindo":
            forca, giro = 0.12 + 0.08 * math.sin(t * 9), 0.015
        elif estado == "entendendo" or g["pensando"]:
            giro = 0.07
        elif estado == "falando":
            i = int((t - inicio) * 30)
            forca, giro = (volumes[i] * 0.35 if i < len(volumes) else 0), 0.02
        angulo[0] += giro
        largura, altura = tela.winfo_width(), tela.winfo_height()
        cx, cy = largura / 2, altura * 0.42
        raio = min(largura, altura) * 0.3
        frase = {"ouvindo": "Ouvindo...", "entendendo": "Entendendo..."}.get(
            estado, "Pensando..." if g["pensando"] else ultima[0] or "Toque em Falar ou aperte F2")
        tela.coords(legenda, cx, altura * 0.86)
        tela.itemconfigure(legenda, text=frase, width=max(200, largura - 60))
        cos, sen = math.cos(angulo[0]), math.sin(angulo[0])
        for x, y, z, fase, item in pontos:
            x, z = x * cos - z * sen, x * sen + z * cos
            onda = 1 + forca * (1 + math.sin(t * 6 + fase))
            perto = (z + 1) / 2
            px, py = cx + x * raio * onda, cy + y * raio * onda
            s = (0.6 + 2 * perto) * max(1, raio / 140)
            tela.coords(item, px - s, py - s, px + s, py + s)
            tela.itemconfigure(item, fill=tons[3 + int(perto * 8)])
        botao.configure(text={"ouvindo": "Enviar", "entendendo": "..."}.get(estado, "Falar"))
        if not textos.empty() and not g["pensando"]:
            g["enviar"](pedido=textos.get())
        if not avisos.empty():
            g["escrever"](avisos.get())
        janela.after(33, animar)

    threading.Thread(target=falar_sempre, daemon=True).start()
    animar()


def instalar(app=Path("jarvis_app.py")):
    codigo = app.read_text(encoding="utf-8")
    if "import voz" in codigo:
        return print("Já estava instalado.")
    linhas = codigo.split("\n")
    i = next(i for i, l in enumerate(linhas) if l.startswith('escrever("Olá'))
    linhas[i:i] = ["import voz", "voz.ligar(globals())"]
    shutil.copy(app, "jarvis_app.py.antes-da-voz")
    app.write_text("\n".join(linhas), encoding="utf-8")
    print("Instalado.")


if __name__ == "__main__":
    instalar()