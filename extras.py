"""Ferramentas genéricas do Jarvis. Deixe na mesma pasta do jarvis.py."""
import configparser
import json
import os
import re
import shlex
import subprocess
import time
import unicodedata
from pathlib import Path

ATALHOS = Path.home() / ".jarvis_atalhos.json"
PASTAS = [Path(p) / "applications" for p in (
    os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"),
    "/usr/local/share", "/usr/share",
    Path.home() / ".local/share/flatpak/exports/share",
    "/var/lib/flatpak/exports/share", "/var/lib/snapd/desktop")]
APELIDOS = {"vscode": "code", "vs code": "code", "arquivos": "nautilus",
            "chrome": "google chrome", "calculadora": "gnome-calculator",
            "terminal": "ptyxis"}
BLOQUEADOS = re.compile(r"\b(rm\s+-rf\s+/|mkfs\.|dd\s+if=|shutdown|reboot|poweroff|:(){|sudo\s+su)\b", re.I)

confirmar = lambda comando: False
_CACHE_APPS = {"ts": 0.0, "dados": {}}


def limpar(texto):
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sem_acento.lower().split()).strip(" .!?")


def programas(ttl=60.0):
    """Lê os arquivos .desktop com cache curto para economizar I/O e RAM."""
    agora = time.monotonic()
    if _CACHE_APPS["dados"] and (agora - _CACHE_APPS["ts"]) < ttl:
        return _CACHE_APPS["dados"]
    achados = {}
    for pasta in PASTAS:
        if not pasta.exists():
            continue
        for arquivo in sorted(pasta.glob("*.desktop")):
            ini = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                ini.read(arquivo, encoding="utf-8")
                app = ini["Desktop Entry"]
                partes = shlex.split(app["Exec"])
            except Exception:
                continue
            if app.get("NoDisplay") == "true" or app.get("Hidden") == "true":
                continue
            while partes and (Path(partes[0]).name == "env" or "=" in partes[0]):
                partes = partes[1:]
            if not partes:
                continue
            nomes = [app.get("Name[pt_BR]"), app.get("Name"), arquivo.stem]
            if Path(partes[0]).name != "flatpak":
                nomes.append(Path(partes[0]).name)
            for nome in filter(None, nomes):
                achados.setdefault(limpar(nome), (arquivo, partes))
    _CACHE_APPS["ts"] = agora
    _CACHE_APPS["dados"] = achados
    return achados


def achar(nome):
    todos = programas()
    chave = limpar(nome)
    for tentativa in (chave, APELIDOS.get(chave, chave)):
        if tentativa in todos:
            return todos[tentativa]
    parecidos = {v[0]: v for k, v in todos.items() if chave and chave in k}
    return next(iter(parecidos.values())) if len(parecidos) == 1 else None


def abrir_programa_extra(nome: str) -> str:
    """Abre qualquer programa instalado no computador via .desktop.

    Args:
        nome: nome do programa, como aparece no menu
    """
    app = achar(nome)
    if not app:
        return f"Não achei o programa: {nome}"
    subprocess.Popen(["gio", "launch", str(app[0])], stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
    return f"Abrindo {nome}."


def fechar_programa(nome: str) -> str:
    """Fecha um programa que está aberto.

    Args:
        nome: nome do programa, como aparece no menu
    """
    app = achar(nome)
    if not app:
        return f"Não achei o programa: {nome}"
    partes = app[1]
    processo = Path(partes[0]).name
    if processo == "flatpak":
        ids = [p for p in partes[2:] if not p.startswith("-") and p.count(".") >= 2]
        if not ids:
            return f"Não sei fechar: {nome}"
        comando = ["flatpak", "kill", ids[0]]
    else:
        if processo.startswith("google-chrome"):
            processo = "chrome"
        if processo in ("ptyxis", "gnome-terminal", "bash", "sh", "python3"):
            return f"Por segurança, não fecho {nome}."
        comando = ["pkill", "-x", processo[:15]]
    r = subprocess.run(comando, timeout=5)
    return f"Pedi para fechar: {nome}." if r.returncode == 0 else f"{nome} não está aberto."


def executar_comando(comando: str) -> str:
    """Executa um comando bash no Linux e devolve a saída. O usuário precisa aprovar antes.

    Args:
        comando: o comando completo
    """
    if BLOQUEADOS.search(comando):
        return "Comando bloqueado por segurança."
    if not confirmar(comando):
        return "Comando cancelado pelo usuário."
    try:
        r = subprocess.run(["bash", "-c", comando], capture_output=True, text=True,
                           errors="replace", timeout=60, cwd=Path.home(),
                           stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "O comando passou de 60 segundos e foi interrompido."
    saida = (r.stdout + r.stderr).strip()[:2000]
    if r.returncode:
        return f"Falhou (código {r.returncode}). {saida}"
    return saida or "Comando executado."


def ler_atalhos():
    try:
        return json.loads(ATALHOS.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def gravar(atalhos):
    ATALHOS.write_text(json.dumps(atalhos, ensure_ascii=False, indent=2), encoding="utf-8")


def salvar_atalho(frase: str, passos: str) -> str:
    """Ensina um atalho: quando o usuário disser a frase, os passos rodam direto.

    Args:
        frase: o que o usuário vai dizer, por exemplo modo estudo
        passos: lista JSON, por exemplo [{"ferramenta": "definir_volume", "argumentos": {"nivel": 30}}]
    """
    try:
        lista = json.loads(passos)
    except json.JSONDecodeError:
        return "JSON inválido, não salvei."
    if not lista or not all(isinstance(p, dict) and p.get("ferramenta") for p in lista):
        return "Passos inválidos, não salvei."
    atalhos = ler_atalhos()
    atalhos[limpar(frase)] = lista
    gravar(atalhos)
    nomes = ", ".join(f"{p['ferramenta']} {p.get('argumentos', {})}" for p in lista)
    return f"Atalho '{frase}' salvo: {nomes}"


def apagar_atalho(frase: str) -> str:
    """Apaga um atalho aprendido.

    Args:
        frase: a frase do atalho
    """
    atalhos = ler_atalhos()
    if atalhos.pop(limpar(frase), None) is None:
        return f"Não existe atalho '{frase}'."
    gravar(atalhos)
    return f"Atalho '{frase}' apagado."


NOVAS = (abrir_programa_extra, fechar_programa, executar_comando, salvar_atalho, apagar_atalho)
