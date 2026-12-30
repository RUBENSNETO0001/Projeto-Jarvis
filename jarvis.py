#!/usr/bin/env python3
"""Mini Jarvis: abre abas e programas a partir de pedidos em português."""
import json
import shutil
import subprocess
import sys
import webbrowser
from urllib.parse import quote_plus
from urllib.request import urlopen

import ollama

MODELO = "qwen3.5:4b"

# Programas que o Jarvis pode abrir. Adicione os seus aqui.
# Cada nome tem uma lista de comandos; vale o primeiro que estiver instalado.

PROGRAMAS = {
    "chrome": ["google-chrome", "flatpak", "run", "com.google.Chrome"],
    "vscode": ["code"],
    "arquivos": ["nautilus", "flatpak", "run", "org.gnome.Nautilus"],
    "calculadora": ["gnome-calculator"],
    "terminal": ["ptyxis", "flatpak", "run", "org.gnome.Ptyxis", "gnome-terminal", "x-terminal-emulator"],
    "obs": ["flatpak", "run", "com.obsproject.Studio"],
    "steam": ["flatpak", "run", "com.valvesoftware.Steam"],
    "github": ["github-desktop"],
    "vlc": ["vlc"],
    "torrent": ["flatpak", "run", "org.qbittorrent.qBittorrent"],
    "mine": ["flatpak", "run", "io.mrarm.mcpelauncher"],
    "minecraft": ["flatpak", "run", "io.mrarm.mcpelauncher"],
    "bedrock": ["flatpak", "run", "io.mrarm.mcpelauncher"],
    "recursos": ["flatpak", "run", "net.nokyan.Resources"],
    "editor": ["gnome-text-editor", "flatpak", "run", "org.gnome.TextEditor", "vim"],
    "configuracoes": ["gnome-control-center", "flatpak", "run", "org.gnome.Settings"],
    "discos": ["gnome-disks", "flatpak", "run", "org.gnome.DiskUtility"],
    "wine": ["wine"],
    "lampp": ["lampp-control"],
    "extensoes": ["flatpak", "run", "com.mattjakeman.ExtensionManager"],

   }

def abrir_site(url: str) -> str:
    """Abre um site em uma nova aba do navegador.

    Args:
        url: endereço do site, por exemplo github.com
    """
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    ok = webbrowser.open_new_tab(url)
    return f"Aba aberta: {url}" if ok else "Não consegui abrir o navegador."


def pesquisar_youtube(termo: str) -> str:
    """Abre a busca do YouTube, para músicas e vídeos.

    Args:
        termo: o que procurar
    """
    return abrir_site("https://www.youtube.com/results?search_query=" + quote_plus(termo))


def pesquisar_google(termo: str) -> str:
    """Abre uma pesquisa no Google.

    Args:
        termo: o que procurar
    """
    return abrir_site("https://www.google.com/search?q=" + quote_plus(termo))


def abrir_programa(nome: str) -> str:
    """Abre um programa do computador."""
    opcoes = PROGRAMAS.get(nome.lower().strip())
    if not opcoes:
        return f"Programa indisponível: {nome}"

    if isinstance(opcoes, str):
        opcoes = [opcoes]

    if opcoes[0] == "flatpak":
        if not shutil.which("flatpak"):
            return f"Flatpak indisponível para: {nome}"
        cmd = opcoes
    else:
        cmd = next(([c] for c in opcoes if shutil.which(c)), None)
        if not cmd:
            return f"Programa indisponível: {nome}"

    try:
        subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as erro:
        return f"Falha ao abrir {nome}: {erro}"
    return f"{nome} aberto."

def musica_atual() -> str:
    """Diz qual música ou vídeo está tocando agora no computador."""
    r = subprocess.run(
        ["playerctl", "metadata", "--format", "{{status}}: {{artist}} - {{title}}"],
        capture_output=True, text=True, timeout=5,
    )
    return r.stdout.strip().replace("Playing:", "Tocando:").replace("Paused:", "Pausado:") or "Não encontrei nada tocando."


def controlar_musica(acao: str) -> str:
    """Pausa, continua ou troca a música ou vídeo que está tocando.

    Args:
        acao: "pausar", "continuar", "proxima" ou "anterior"
    """
    comandos = {"pausar": "pause", "continuar": "play",
                "proxima": "next", "anterior": "previous"}
    if acao not in comandos:
        return "Posso pausar, continuar, ir para a próxima ou voltar."
    r = subprocess.run(["playerctl", comandos[acao]],
                       capture_output=True, text=True, timeout=5)
    return "Feito." if r.returncode == 0 else "Nenhum player aceitou o comando."


def ajustar_volume(direcao: str) -> str:
    """Aumenta ou diminui o volume do som do computador.

    Args:
        direcao: "aumentar" ou "diminuir"
    """
    passos = {"aumentar": "10%+", "diminuir": "10%-"}
    if direcao not in passos:
        return "Diga se é para aumentar ou diminuir."
    subprocess.run(
        ["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", passos[direcao]],
        check=True, timeout=5,
    )
    r = subprocess.run(
        ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"],
        capture_output=True, text=True, timeout=5,
    )
    nivel = round(float(r.stdout.split()[1]) * 100)
    return f"Volume em {nivel}%."


def definir_volume(nivel: int) -> str:
    """Coloca o volume em um valor exato. Use quando o pedido tiver um número.

    Args:
        nivel: volume desejado, de 0 a 100
    """
    nivel = max(0, min(100, int(nivel)))
    subprocess.run(
        ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{nivel}%"],
        check=True, timeout=5,
    )
    return f"Volume em {nivel}%."


def tocar_musica(nome: str) -> str:
    """Toca uma música no YouTube. Use quando pedirem para tocar ou colocar uma música.

    Args:
        nome: só o nome da música e do artista, sem palavras como "aí" ou "coloca"
    """
    r = subprocess.run(
        [sys.executable, "-m", "yt_dlp", "--flat-playlist", "--print", "id",
        f"ytsearch3:{nome}"],
        capture_output=True, text=True, timeout=30,
    )
    # IDs de vídeo têm 11 caracteres; canais e playlists são maiores
    video = next((i for i in r.stdout.split() if len(i) == 11), None)
    if not video:
        return f"Não encontrei: {nome}"
    return abrir_site(f"https://www.youtube.com/watch?v={video}")


def ultimo_projeto_github() -> str:
    """Mostra e abre o projeto do GitHub do Ruren atualizado mais recentemente."""
    from urllib.request import Request, urlopen
    req = Request(
        "https://api.github.com/users/RUBENSNETO0001/repos?sort=pushed&per_page=1",
        headers={"User-Agent": "Jarvis/1.0"},
    )
    with urlopen(req, timeout=10) as resposta:
        repos = json.load(resposta)
    if not repos:
        return "Não encontrei projetos públicos."
    p = repos[0]
    abrir_site(p["html_url"])
    return (f"Último projeto: {p['name']} ({p['language'] or 'sem linguagem'}), "
            f"atualizado em {p['pushed_at'][:10]}. {p['description'] or ''}")


FERRAMENTAS = {
    f.__name__: f
    for f in (
        abrir_site, ultimo_projeto_github, pesquisar_youtube, tocar_musica, pesquisar_google, abrir_programa,
        musica_atual, controlar_musica, ajustar_volume, definir_volume,
    )
}


def main():
    historico = [{
        "role": "system",
        "content": "Você é o Jarvis, assistente do Ruren. Responda em português, "
                   "em poucas palavras. Converse e dê ideias normalmente. "
                   "Use as ferramentas quando ele pedir uma ação. "
                   "Se pedir uma ação sem ferramenta, diga que não consegue."
                   "Se não souber, diga que não sabe. Não invente respostas.",
    }]
    print("Jarvis pronto. Digite 'sair' para encerrar.")

    while True:
        try:
            pedido = input("\nVocê> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if pedido.lower() == "sair":
            break
        if not pedido:
            continue

        historico.append({"role": "user", "content": pedido})
        try:
            resposta = ollama.chat(
                model=MODELO, messages=historico[:1] + historico[1:][-20:],
                tools=list(FERRAMENTAS.values()), think=False,
            )
        except Exception as erro:
            print("Jarvis> Falha ao falar com o Ollama:", erro)
            continue
        historico.append(resposta.message)

        chamadas = resposta.message.tool_calls
        if not chamadas:
            print("Jarvis>", resposta.message.content)
            continue

        # Mostra o resultado real da ação, sem deixar o modelo inventar.
        for chamada in chamadas:
            nome = chamada.function.name
            try:
                resultado = FERRAMENTAS[nome](**chamada.function.arguments)
            except Exception as erro:
                resultado = f"Erro em {nome}: {erro}"
            print("Jarvis>", resultado)
            historico.append({"role": "tool", "tool_name": nome, "content": resultado})


if __name__ == "__main__":
    main()
