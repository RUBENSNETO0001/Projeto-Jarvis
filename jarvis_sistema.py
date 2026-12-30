"""Comandos de sistema do Jarvis com dados reais. Requer: pip install psutil"""
import os, re, shutil, signal, subprocess, sys, threading, unicodedata
import psutil

# nome falado -> (executáveis para abrir, nomes de processo)
APPS = {
    "vscode":   (["code"], ["code"]),
    "terminal": (["gnome-terminal", "konsole", "xfce4-terminal", "x-terminal-emulator"],
                 ["gnome-terminal-server", "konsole", "xfce4-terminal"]),
    "chrome":   (["google-chrome", "chromium", "chromium-browser"], ["chrome", "chromium"]),
    "firefox":  (["firefox"], ["firefox", "firefox-bin"]),
    "spotify":  (["spotify"], ["spotify"]),
}
APELIDOS = {"vs": "vscode", "vs code": "vscode", "visual studio code": "vscode",
            "code": "vscode", "navegador": "chrome"}
ultimo_app = None  # para "fecha ele"

def _limpar(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^\w\s-]", " ", t)
    t = " ".join(t.split())
    return re.sub(r"^((oi|hey|ei) )?jarvis ", "", t)

def _processos(nomes):
    return [p for p in psutil.process_iter(["name"]) if p.info["name"] in nomes]

def status_ram(top=6):
    m = psutil.virtual_memory()
    eu = psutil.Process().username()
    uso = {}
    for p in psutil.process_iter(["name", "username", "memory_info"]):
        i = p.info
        if i["username"] == eu and i["memory_info"]:
            uso[i["name"]] = uso.get(i["name"], 0) + i["memory_info"].rss
    linhas = [f"- {n}: {v / 2**20:.0f} MB" for n, v in
              sorted(uso.items(), key=lambda x: -x[1])[:top]]
    return (f"RAM: {m.available / 2**30:.1f} GB disponíveis de {m.total / 2**30:.1f} GB.\n"
            "Maiores consumidores (aprox.):\n" + "\n".join(linhas))

def abrir(app):
    global ultimo_app
    for exe in APPS[app][0]:
        if shutil.which(exe):
            subprocess.Popen([exe], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            ultimo_app = app
            return f"Abrindo {app}."
    return f"Não achei {app} instalado."

def fechar(app):
    procs = _processos(APPS[app][1])
    if not procs:
        return f"{app} não está aberto."
    for p in procs:
        try:
            p.terminate()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    _, vivos = psutil.wait_procs(procs, timeout=4)
    return f"{app} ainda está rodando." if vivos else f"Fechei o {app}."

artista = None    # para "outra" e "próximo"
tocados = set()

def tocar(nome):
    """Toca um vídeo ainda não tocado nesta sessão."""
    global artista
    from jarvis import abrir_site, controlar_musica
    try:
        r = subprocess.run(
            [sys.executable, "-m", "yt_dlp", "--flat-playlist", "--print", "id",
             f"ytsearch15:{nome} musica"], capture_output=True, text=True, timeout=40)
    except subprocess.TimeoutExpired:
        return "A busca no YouTube demorou demais."
    video = next((i for i in r.stdout.split() if len(i) == 11 and i not in tocados), None)
    if not video:
        return f"Não achei outra de {nome}."
    artista = nome
    tocados.add(video)
    controlar_musica("pausar")  # evita duas músicas ao mesmo tempo
    return abrir_site(f"https://www.youtube.com/watch?v={video}")

def musica_e_volume(t):
    volume = re.search(r"\bv\w*lume\b.*?\b(\d{1,3})\b", t)
    if volume:
        from jarvis import definir_volume
        return definir_volume(min(int(volume[1]), 100))
    t = re.sub(r"( (ai|agora|para mim|pra mim|por favor))+$", "", t)
    t = re.sub(r"^quero que (vc|voce) ", "", t)
    verbo = r"(?:toca|toque|coloca|coloque|bota|poe)"
    outra = re.fullmatch(
        rf"(?:{verbo} )?(?:outra|proxima|proximo)(?: musica)?(?: (?:do|da|de) (.+))?", t)
    if outra and (outra[1] or artista):
        return tocar(outra[1] or artista)
    pedido = re.fullmatch(
        r"(?:toca|toque) (?:(?:uma |a )?musica (?:do |da |de )?)?(.+)", t)
    if pedido and pedido[1] not in ("musica", "uma musica", "a musica"):
        return tocar(pedido[1])
    return None

def responder(texto):
    """Devolve a resposta, ou None para o texto seguir para o resto do Jarvis."""
    t = _limpar(texto)
    feito = musica_e_volume(t)
    if feito:
        return feito
    if re.fullmatch(r"(se (fecha|feche|desliga|desligue)|(fecha|feche|desliga|desligue) "
                    r"(voce|vc|o jarvis))( ai| agora)?", t):
        # espera um pouco para a resposta aparecer antes de encerrar
        threading.Timer(1.5, os.kill, (os.getpid(), signal.SIGTERM)).start()
        return "Até mais, Ruren."
    if re.search(r"\b(ram|memoria|programas?|processos?)\b", t) and \
       re.search(r"\b(ver|ve|quanto|quanta|quais|mostr\w+|abertos?|tem|livre|ta|esta|esvazi\w+|limp\w+|usando|consum\w+)\b", t):
        return status_ram()
    m = re.fullmatch(
        r"(?:quero que (?:vc|voce) )?(?:(abr[aei]r?|fech[ae]r?) )?(?:[oa] )?(.+)", t)
    if not m:
        return None
    verbo, nome = m.groups()
    if nome in ("ele", "ela", "isso") and verbo:
        nome = ultimo_app
    nome = APELIDOS.get(nome, nome)
    if nome not in APPS:
        return None
    return fechar(nome) if verbo and verbo.startswith("fech") else abrir(nome)
