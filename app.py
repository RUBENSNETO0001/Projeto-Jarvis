#!/usr/bin/env python3
"""Abre a janela do Jarvis com a interface em React."""
import sys
import time
from pathlib import Path

import webview

import nucleo
import sistema
import tema
import voz


class Api:
    """O que o React pode chamar, em window.pywebview.api."""

    def estado(self, desde):
        forca = 0
        if voz.estado == "falando":
            i = int((time.time() - voz.inicio) * 30)
            forca = voz.volumes[i] if i < len(voz.volumes) else 0
        estado = voz.estado if voz.estado != "parado" else "pensando" if nucleo.pensando else "online"
        return {"estado": estado, "forca": forca, "mensagens": nucleo.mensagens[int(desde):],
                "pergunta": nucleo.pergunta[0] if nucleo.pergunta else None, "cores": tema.cores(),
                "sistema": sistema.ler(), "modelo": nucleo.MODELO}

    def enviar(self, texto):
        return nucleo.enviar(str(texto))

    def falar(self):
        voz.alternar()

    def decidir(self, sim):
        if nucleo.pergunta:
            comando, pronto, escolha = nucleo.pergunta
            escolha["sim"] = sim is True
            nucleo.pergunta = None
            nucleo.escrever(f"{'Aprovado' if sim is True else 'Cancelado'}: {comando}")
            pronto.set()


if __name__ == "__main__":
    pagina = Path(__file__).parent / "interface" / "dist" / "index.html"
    if not pagina.exists():
        sys.exit("Falta montar a interface: cd interface && npm install && npm run build")
    nucleo.ligar()
    webview.create_window("Jarvis", "interface/dist/index.html", js_api=Api(), width=1200,
                          height=760, min_size=(420, 560), background_color=tema.cores()[0])
    from PyQt6.QtGui import QGuiApplication
    QGuiApplication.setApplicationName("jarvis")
    QGuiApplication.setDesktopFileName("jarvis")  # mesmo nome do jarvis.desktop
    webview.start(gui="qt")
