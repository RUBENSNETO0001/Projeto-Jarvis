"""Chame "hey Jarvis" sem apertar nada. Rode `python3 acordar.py` uma vez, na pasta do app."""
import array
import math
import shutil
import subprocess
import threading
import wave
from pathlib import Path

import voz

BLOCO = 1280        # 80 ms a 16 kHz, o tamanho que o detector espera
SENSIBILIDADE = 0.5  # disparou sozinho? aumente. Não atende? diminua (ex.: 0.35)
_LOCK_GRAVACAO = threading.Lock()


def volume(dados):
    if not dados:
        return 0.0
    a = array.array("h", dados)
    return math.sqrt(sum(x * x for x in a) / len(a))


def _esta_pensando(app):
    if isinstance(app, dict):
        return bool(app.get("pensando", False))
    return bool(getattr(app, "pensando", False))


class Gravacao:
    """Faz o botão Enviar (e o F2) encerrarem a gravação feita por aqui."""

    def __init__(self):
        self.parar, self.pronto = threading.Event(), threading.Event()

    def send_signal(self, _):
        self.parar.set()

    def wait(self, timeout=None):
        self.pronto.wait(timeout)


def gravar_pedido(ler, ruido):
    """Grava até você parar de falar."""
    with _LOCK_GRAVACAO:
        g = voz.gravador = Gravacao()
        voz.estado = "ouvindo"
        limite = max(500, ruido * 3)
        blocos, falou, silencio = [], False, 0
        while not g.parar.is_set() and len(blocos) < 190:  # no máximo 15 s
            dados = ler()
            blocos.append(dados)
            if volume(dados) > limite:
                falou, silencio = True, 0
            else:
                silencio += 1
            if falou and silencio > 15:      # 1,2 s calado: terminou
                break
            if not falou and silencio > 60:  # 5 s sem falar nada: desiste
                break
        with wave.open(str(voz.ENTRADA), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b"".join(blocos))
        g.pronto.set()
        if not g.parar.is_set():
            if falou:
                voz.alternar()  # manda transcrever
            else:
                voz.estado = "parado"


def escutar(app):
    mic = None
    try:
        import numpy as np
        from openwakeword.model import Model
        detector = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
        mic = subprocess.Popen(
            ["parec", "--raw", "--rate=16000", "--channels=1",
             "--format=s16le", "--latency-msec=80"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )

        def ler():
            dados = mic.stdout.read(BLOCO * 2) if mic and mic.stdout else b""
            if len(dados) < BLOCO * 2:
                raise RuntimeError("o microfone parou")
            return dados

        ruido, ocupado = 200.0, False
        while True:
            dados = ler()
            if voz.estado != "parado" or _esta_pensando(app) or not voz.falas.empty():
                ocupado = True   # não escuta a própria voz
                continue
            if ocupado:
                detector.reset()
                ocupado = False
            amostras = np.frombuffer(dados, np.int16)
            if detector.predict(amostras)["hey_jarvis"] >= SENSIBILIDADE:
                gravar_pedido(ler, ruido)
                detector.reset()
            else:
                rms = float(np.sqrt(np.mean(amostras.astype(np.float32) ** 2)))
                ruido = 0.98 * ruido + 0.02 * rms
    except Exception as erro:
        voz.avisos.put(f'O "hey Jarvis" está desligado: {erro}')
    finally:
        if mic:
            mic.terminate()
            try:
                mic.wait(timeout=2)
            except subprocess.TimeoutExpired:
                mic.kill()


def ligar(g):
    threading.Thread(target=escutar, args=(g,), daemon=True).start()


def instalar(app=Path("jarvis_app.py")):
    if not shutil.which("parec"):
        return print("Falta o parec: sudo apt install pulseaudio-utils")
    import openwakeword.utils
    openwakeword.utils.download_models(["hey_jarvis"])
    codigo = app.read_text(encoding="utf-8")
    if "import acordar" in codigo:
        return print("Já estava instalado.")
    linhas = codigo.split("\n")
    i = next((i for i, l in enumerate(linhas) if l.startswith('escrever("Olá')), None)
    if i is None:
        return print("Não encontrei a linha inicial para instalar.")
    linhas[i:i] = ["import acordar", "acordar.ligar(globals())"]
    shutil.copy(app, f"{app}.antes-do-acordar")
    app.write_text("\n".join(linhas), encoding="utf-8")
    print("Instalado.")


if __name__ == "__main__":
    instalar()
