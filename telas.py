"""Telas e saída de som do Jarvis. Rode `python3 telas.py` uma vez, na pasta do app, para instalar."""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import extras

pendente = None  # ("abrir" ou "mover", programa) esperando o usuário escolher a tela
TV = ("tv", "televisao", "hdmi", "displayport", "display port")
NOTE = ("notebook", "note")


def rodar(*comando):
    r = subprocess.run(comando, capture_output=True, text=True, timeout=10,
                       env={**os.environ, "LC_ALL": "C.UTF-8"})
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or f"{comando[0]} falhou")
    return r.stdout


# ---------- Telas ----------
def telas():
    saida = rodar("xrandr", "--listmonitors")
    achadas = re.findall(r"(\d+)/\d+x(\d+)/\d+\+(\d+)\+(\d+)\s+(\S+)", saida)
    return [{"nome": n, "x": int(x), "y": int(y)} for _, _, x, y, n in achadas]


def apelido(tela):
    return "notebook" if tela["nome"].startswith(("eDP", "LVDS")) else f"TV/monitor {tela['nome']}"


def listar_telas() -> str:
    """Diz quantas telas estão ligadas no computador."""
    lista = telas()
    nomes = "; ".join(f"{i}: {apelido(t)}" for i, t in enumerate(lista, 1))
    return f"Você tem {len(lista)} tela(s). {nomes}."


def escolher(texto):
    """Converte 'tv', 'notebook' ou 'tela 2' no índice da tela."""
    lista = telas()
    texto = extras.limpar(str(texto))
    numero = re.search(r"\b([1-9])\b", texto)
    if numero and int(numero[1]) <= len(lista):
        return lista[int(numero[1]) - 1]
    for t in lista:
        do_note = apelido(t) == "notebook"
        if (do_note and any(p in texto for p in NOTE)) or (not do_note and any(p in texto for p in TV)):
            return t
    return None


# ---------- Janelas (precisa da extensão Window Calls) ----------
def janelas(metodo, *args):
    saida = rodar("busctl", "--user", "--json=short", "--", "call", "org.gnome.Shell",
                  "/org/gnome/Shell/Extensions/Windows", "org.gnome.Shell.Extensions.Windows",
                  metodo, *args)
    return json.loads(json.loads(saida)["data"][0]) if saida.strip() and metodo in ("List", "Details") else None


def simples(texto):
    return re.sub(r"[^a-z0-9]", "", extras.limpar(str(texto)))


def achar_janela(programa, lista):
    nomes = {programa, extras.APELIDOS.get(extras.limpar(programa), programa)}
    app = extras.achar(programa)
    if app:
        nomes |= {app[0].stem, Path(app[1][0]).name}
    nomes = [s for s in map(simples, nomes) if s]
    for j in lista:
        classe = simples(j.get("wm_class"))
        if classe and any(n in classe or classe in n for n in nomes):
            return j["id"]
    for j in lista:  # pelo título, por exemplo "youtube"
        titulo = j.get("title") or janelas("Details", "u", str(j["id"])).get("title", "")
        if any(n in simples(titulo) for n in nomes):
            return j["id"]
    return None


def levar(janela, tela):
    ident = str(janela)
    janelas("Unmaximize", "u", ident)
    janelas("Move", "uii", ident, str(tela["x"] + 40), str(tela["y"] + 40))
    janelas("Maximize", "u", ident)
    janelas("Activate", "u", ident)


def perguntar(acao, programa):
    global pendente
    pendente = (acao, programa)
    return f"Em qual tela? {listar_telas()}"


def mover_janela(programa: str, tela: str) -> str:
    """Move a janela de um programa aberto para outra tela.

    Args:
        programa: nome do programa ou parte do título da janela
        tela: tv, notebook ou o número da tela. Deixe vazio se o usuário não disse
    """
    destino = escolher(tela)
    if not destino:
        return perguntar("mover", programa)
    janela = achar_janela(programa, janelas("List"))
    if janela is None:
        return f"Não achei uma janela de {programa}."
    levar(janela, destino)
    return f"Movi {programa} para {apelido(destino)}."


def abrir_na_tela(programa: str, tela: str) -> str:
    """Abre um programa em uma tela específica.

    Args:
        programa: nome do programa
        tela: tv, notebook ou o número da tela. Deixe vazio se o usuário não disse
    """
    destino = escolher(tela)
    if not destino and len(telas()) > 1:
        return perguntar("abrir", programa)
    if not destino:
        return extras.abrir_programa(programa)
    antes = {j["id"] for j in janelas("List")}
    resposta = extras.abrir_programa(programa)
    if resposta.startswith("Não achei"):
        return resposta
    for _ in range(30):
        time.sleep(0.3)
        novas = [j for j in janelas("List") if j["id"] not in antes]
        if novas:
            levar(novas[-1]["id"], destino)
            return f"Abri {programa} em {apelido(destino)}."
    return mover_janela(programa, tela)  # já estava aberto


# ---------- Fechar ----------
# como a pessoa fala -> pedaço do nome interno da janela
FALADOS = {"google chrome": "chrome", "chrome": "chrome", "navegador": "chrome", "firefox": "firefox",
           "vs code": "code", "vscode": "code", "arquivos": "nautilus", "terminal": "ptyxis",
           "calculadora": "calculator", "spotify": "spotify", "configuracoes": "settings"}


def abertas():
    """Janelas normais, sem contar o próprio Jarvis."""
    return [j for j in janelas("List")
            if j.get("window_type", 0) == 0 and j.get("pid") != os.getpid()
            and "jarvis" not in simples(j.get("wm_class"))]


def eh_terminal(j):
    return any(t in simples(j.get("wm_class")) for t in ("ptyxis", "terminal"))


def fechar(texto):
    """Entende "fecha o chrome e o vs code" e "fecha tudo"."""
    tudo = re.search(r"\btudo\b|\b(todos|outros) (os )?programas\b|\bos programas\b", texto)
    ditos = {falado: classe for falado, classe in FALADOS.items() if re.search(rf"\b{falado}\b", texto)}
    try:
        lista = abertas()
    except RuntimeError:
        if tudo or not ditos:
            return "Para fechar tudo, instale e ative a extensão Window Calls do GNOME."
        return "\n".join(extras.fechar_programa(n) for n in ditos if n not in ("navegador", "google chrome"))
    for j in lista:  # outros programas abertos, pelo próprio nome
        nome = extras.limpar(str(j.get("wm_class", "")).split(".")[-1])
        if nome and re.search(rf"\b{re.escape(nome)}\b", texto):
            ditos[nome] = simples(nome)
    if not tudo and not ditos:
        return None
    menos = re.search(r"\b(menos|exceto) (.+)", texto)
    fechadas, poupou = [], False
    for j in lista:
        classe = simples(j.get("wm_class"))
        nomeada = any(c in classe for c in ditos.values())
        if menos:
            poupada = any(f in menos[2] and c in classe for f, c in FALADOS.items())
            if poupada or not tudo:
                continue
        if not (tudo or nomeada):
            continue
        if eh_terminal(j) and sys.stdin and sys.stdin.isatty():
            poupou = True  # fechar o terminal que abriu o Jarvis mataria o Jarvis
            continue
        janelas("Close", "u", str(j["id"]))
        fechadas.append(str(j.get("wm_class", "janela")).split(".")[-1])
    resposta = f"Pedi para fechar: {', '.join(fechadas)}." if fechadas else "Não achei janelas para fechar."
    if poupou:
        resposta += " Deixei o terminal aberto, porque o Jarvis foi iniciado por um."
    return resposta


# ---------- Som ----------
def trocar_audio(destino: str) -> str:
    """Muda a saída de som do computador entre a TV (HDMI) e o notebook.

    Args:
        destino: tv ou notebook
    """
    if not shutil.which("pactl"):
        return "Falta o pactl. Instale com: sudo apt install pulseaudio-utils"
    quer_tv = any(p in extras.limpar(destino) for p in TV)

    def serve():
        for s in json.loads(rodar("pactl", "-f", "json", "list", "sinks")):
            hdmi = re.search(r"hdmi|display ?port", f"{s['name']} {s.get('description', '')}", re.I) is not None
            if hdmi == quer_tv:
                return s["name"]

    saida = serve()
    if not saida:  # ativa o perfil certo da placa de som
        for placa in json.loads(rodar("pactl", "-f", "json", "list", "cards")):
            for nome, info in placa.get("profiles", {}).items():
                if info.get("available", True) and nome.startswith("output:") and ("hdmi" in nome) == quer_tv:
                    rodar("pactl", "set-card-profile", placa["name"], nome)
                    time.sleep(1)
                    saida = serve()
                    break
            if saida:
                break
    if not saida:
        return "Não achei essa saída de som. Confira se a TV está ligada no HDMI."
    rodar("pactl", "set-default-sink", saida)
    for linha in rodar("pactl", "list", "short", "sink-inputs").splitlines():
        rodar("pactl", "move-sink-input", linha.split()[0], saida)
    return f"Som na {'TV' if quer_tv else 'saída do notebook'}."


# ---------- Pedidos diretos ----------
DESTINO = r"(tv|televisao|hdmi|notebook|note|tela \d|monitor \d)"


def direto(pedido):
    """Entende os pedidos comuns sem depender do modelo."""
    global pendente
    texto = extras.limpar(pedido).replace(",", "")
    texto = re.sub(r"^((jarvis|por favor|ei)\s+)+|(\s+por favor)+$", "", texto)
    if pendente:
        acao, programa = pendente
        pendente = None
        if len(texto.split()) <= 5 and escolher(texto):
            return (abrir_na_tela if acao == "abrir" else mover_janela)(programa, texto)
    volume = re.fullmatch(r"(diminu\w*|abaix\w*|baix[ae]|aument\w*)( (ai|o volume|o som|um pouco|mais))*", texto)
    if volume:
        from jarvis import ajustar_volume
        return ajustar_volume("aumentar" if volume[1].startswith("aument") else "diminuir")
    if (re.search(r"\b(fecha|feche|fechar|encerra|encerrar|encerre)\b", texto)
            and not re.search(r"\bse fech|\bnao (fech|encerr)", texto)):
        resposta = fechar(texto)
        if resposta:
            return resposta
    if re.search(r"\b(quantas|quais) telas\b|\b(mais|outras) telas\b", texto):
        return listar_telas()
    if re.search(r"\b(audio|som)\b", texto):
        alvos = re.findall(r"\b(?:para|pra|pro|na|no)\s+(?:a |o )?(tv|televisao|hdmi|display ?port ?\d?|notebook|note)\b", texto)
        if alvos:
            return trocar_audio(alvos[-1])
    mover = re.match(rf"(?:move|mova|mover|coloca|coloque|joga|manda|passa|leva)\s+(?:o |a )?(.+?)\s+"
                     rf"(?:para|pra|pro|na|no)\s+(?:a |o )?{DESTINO}$", texto)
    if mover:
        return mover_janela(mover[1], mover[2])
    abrir = re.match(rf"(?:abre|abra|abrir)\s+(?:o |a )?(.+?)(?:\s+(?:na|no)\s+(?:a |o )?{DESTINO})?$", texto)
    if abrir and extras.achar(abrir[1]):
        if abrir[2] or len(telas()) > 1:
            return abrir_na_tela(abrir[1], abrir[2] or "")
    return None


def ligar(g):
    for f in (listar_telas, mover_janela, abrir_na_tela, trocar_audio):
        g["FERRAMENTAS"][f.__name__] = f
    g["SISTEMA"]["content"] += (
        " O computador é Linux (Ubuntu, GNOME, PipeWire): nunca use comandos do Windows."
        " Para telas, janelas e som da TV use as ferramentas próprias.")
    anterior = g["atalho"]

    def atalho(pedido):
        try:
            resposta = direto(pedido)
        except Exception as erro:
            if "Extensions" in str(erro) or "UnknownObject" in str(erro) or "Unknown object" in str(erro):
                return "Para mover janelas, instale e ative a extensão Window Calls do GNOME."
            return f"Falha com telas ou som: {erro}"
        return resposta or anterior(pedido)

    g["atalho"] = atalho


def instalar(app=Path("jarvis_app.py")):
    codigo = app.read_text(encoding="utf-8")
    if "import telas" in codigo:
        return print("Já estava instalado.")
    linhas = codigo.split("\n")
    i = next(i for i, l in enumerate(linhas) if l.startswith('escrever("Olá'))
    linhas[i:i] = ["import telas", "telas.ligar(globals())"]
    shutil.copy(app, "jarvis_app.py.antes-das-telas")
    app.write_text("\n".join(linhas), encoding="utf-8")
    print("Instalado.")


if __name__ == "__main__":
    instalar()