"""Comandos instantâneos e modelo mais leve. Rode `python3 rapido.py` uma vez, na pasta do app."""
import datetime
import glob
import json
import re
import shutil
import subprocess
import threading
from pathlib import Path

import extras
import memoria

SITES = {"youtube": "youtube.com", "github": "github.com", "gmail": "mail.google.com",
         "whatsapp": "web.whatsapp.com", "instagram": "instagram.com", "netflix": "netflix.com"}
AJUDA = ("Sem demora eu: abro e fecho programas e sites, toco música, pesquiso, mexo no volume, "
         "brilho, wifi, bluetooth, tema escuro ou claro, luz noturna, não perturbe, bloqueio ou "
         "suspendo o PC, digo hora, bateria, disco e memória, e marco timer.")


def rodar(*comando, ok="Feito."):
    if not shutil.which(comando[0]):
        return f"Falta o programa {comando[0]} no sistema."
    r = subprocess.run(comando, capture_output=True, text=True, timeout=15)
    return ok if r.returncode == 0 else f"Não consegui: {r.stderr.strip()[:200]}"


def limpar_pedido(pedido):
    texto = extras.limpar(pedido).replace(",", "").replace("!", "")
    texto = re.sub(r"\b(ai|rapidao|pra mim|para mim|pra me|para me|para jogar)\b", " ", texto)
    texto = " ".join(texto.split())
    enfeite = (r"^(jarvis|javis|cara|mano|ei|oi|por favor|tem como|voce pode|vc pode|pode|agora|"
               r"faz um favor( para mim| pra mim)?|um favor)\b\s*")
    while re.match(enfeite, texto):
        texto = re.sub(enfeite, "", texto, count=1)
    return re.sub(r"(\s+(por favor|favor|ai|pra mim|para mim|rapidao))+$", "", texto).strip()


def bateria():
    for pasta in glob.glob("/sys/class/power_supply/BAT*"):
        carga = Path(pasta, "capacity").read_text().strip()
        estado = Path(pasta, "status").read_text().strip()
        return f"Bateria em {carga}%{', carregando' if estado == 'Charging' else ''}."
    return "Não achei bateria."


def sistema(t, g):
    """Funções do sistema. Devolve None se o texto não for uma delas."""
    usar = g["usar"]
    liga = bool(re.match(r"(liga|ligar|ativa|ativar|coloca|bota)\b", t))
    if re.fullmatch(r"(que horas sao|que horas|horas|que dia e hoje|qual a data)", t):
        return datetime.datetime.now().strftime("São %H:%M de %d/%m/%Y.")
    if re.search(r"\bbateria\b", t) and len(t.split()) <= 6:
        return bateria()
    if re.search(r"\b(quanto|quanta|como).*(espaco|disco|armazenamento)\b", t):
        d = shutil.disk_usage(Path.home())
        return f"Você tem {d.free / 1e9:.0f} GB livres de {d.total / 1e9:.0f} GB."
    if re.search(r"\b(quanto|quanta|como).*(memoria|ram)\b", t):
        m = dict(l.split(":") for l in Path("/proc/meminfo").read_text().splitlines())
        return f"Memória disponível: {int(m['MemAvailable'].split()[0]) / 1048576:.1f} GB."
    if re.fullmatch(r"(pausa|pausar|para|pare)( a| o)?( musica| video| som)?", t):
        return usar("controlar_musica", {"acao": "pausar"})
    if re.fullmatch(r"(continua|continuar|despausa|volta a tocar)( a| o)?( musica| video)?", t):
        return usar("controlar_musica", {"acao": "continuar"})
    if re.fullmatch(r"(proxima|pula|passa)( a| de| essa| o)?( musica| video)?", t):
        return usar("controlar_musica", {"acao": "proxima"})
    volume = re.search(r"\bvolume\D{0,12}?(\d{1,3})\b", t)
    if volume:
        return usar("definir_volume", {"nivel": int(volume[1])})
    if re.fullmatch(r"(muta|mutar|mudo|silencia|desmuta|tira do mudo)( o)?( som| volume)?", t):
        return rodar("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle")
    if re.search(r"\bbrilho\b", t):
        n = re.search(r"\b(\d{1,3})\b", t)
        if n:
            valor = f"{max(5, min(100, int(n[1])))}%"
        elif re.match(r"(aumenta|sobe)", t):
            valor = "+10%"
        elif re.match(r"(diminui|abaixa|baixa)", t):
            valor = "10%-"
        else:
            return None
        return rodar("brightnessctl", "set", valor, ok="Brilho ajustado.")
    if re.match(r"(liga|ligar|ativa|ativar|desliga|desligar|desativa|desativar|coloca|bota|tira)\b", t):
        if re.search(r"\bwi ?-?fi\b", t):
            return rodar("nmcli", "radio", "wifi", "on" if liga else "off")
        if "bluetooth" in t:
            return rodar("rfkill", "unblock" if liga else "block", "bluetooth")
        if "luz noturna" in t:
            return rodar("gsettings", "set", "org.gnome.settings-daemon.plugins.color",
                         "night-light-enabled", "true" if liga else "false")
        if "nao perturbe" in t:
            return rodar("gsettings", "set", "org.gnome.desktop.notifications",
                         "show-banners", "false" if liga else "true")
    tema = re.fullmatch(r"(?:coloca|bota|ativa|muda)? ?(?:o |no |pro |para o )?(?:modo|tema) (escuro|claro) "
                        r"(?:do sistema|do computador|no computador|do pc)", t)
    if tema:
        return rodar("gsettings", "set", "org.gnome.desktop.interface", "color-scheme",
                     "prefer-dark" if tema[1] == "escuro" else "default")
    if re.fullmatch(r"(bloqueia|bloquear|trava)( a)?( tela| o (computador|pc|notebook))?", t):
        return rodar("loginctl", "lock-session", ok="Tela bloqueada.")
    if re.fullmatch(r"(suspende|suspender)( o)?( computador| pc| notebook)?", t):
        return rodar("systemctl", "suspend", ok="Suspendendo.")
    return None


def marcar_timer(t):
    m = re.search(r"\b(?:timer|alarme|me lembra|me avisa)\b.*?(\d+)\s*(segundo|minuto|hora)", t)
    if not m:
        return None
    segundos = int(m[1]) * {"segundo": 1, "minuto": 60, "hora": 3600}[m[2]]

    def tocar():
        import voz
        voz.falas.put("Ruren, o tempo acabou.")
        rodar("notify-send", "Jarvis", "O tempo acabou.")

    timer = threading.Timer(segundos, tocar)
    timer.daemon = True
    timer.start()
    return f"Timer de {m[1]} {m[2]}(s) marcado."


def midia_e_programas(t, g):
    if re.search(r"\b(tv|notebook|tela \d|monitor)\b", t):
        return None  # o telas.py cuida disso
    musica = (re.match(r"(?:toca|toque|tocar|play)\s+(.+)", t)
              or re.match(r"(?:coloca|bota|poe)\s+(?:so )?(?:uma |a )?musica\s+(?:d[oea] )?(.+)", t))
    if musica:
        nome = re.sub(r"^(uma |a )?(musica )?(d[oea] )?", "", musica[1])
        if not nome or re.match(r"(alguma|qualquer|musica)\b", nome):
            return "Qual música ou artista?"
        if shutil.which("playerctl"):
            subprocess.run(["playerctl", "-a", "pause"], capture_output=True, timeout=5)
        return g["usar"]("tocar_musica", {"nome": nome})
    busca = re.match(r"(?:pesquisa|pesquise|busca|busque|procura)\s+(.+?)(?:\s+no\s+(google|youtube))?$", t)
    if busca:
        ferramenta = "pesquisar_youtube" if busca[2] == "youtube" else "pesquisar_google"
        return g["usar"](ferramenta, {"termo": busca[1]})
    verbo = re.search(r"\b(abre|abra|abri|abrir|abria)\b\s*(.*)", t)
    if not verbo or re.search(r"\bnao (abr)", t):
        return None
    resto = verbo[2]
    nomes = set(extras.programas()) | set(extras.APELIDOS)
    achados = [n for n in nomes if len(n) > 3 and re.search(rf"\b{re.escape(n)}\b", resto) and extras.achar(n)]
    if achados:
        import telas
        nome = max(achados, key=len)
        if len(telas.telas()) > 1:
            return telas.perguntar("abrir", nome)
        return extras.abrir_programa(nome)
    for site, url in SITES.items():
        if re.search(rf"\b{site}\b", resto):
            return g["usar"]("abrir_site", {"url": url})
    nome = re.sub(r"^((o|a|um|uma|e o)\s+)+", "", resto)
    if nome and len(nome.split()) <= 2 and "." not in nome and "projeto" not in nome:
        return f"Não achei {nome} instalado neste computador."
    return None


# O modelo só recebe as ferramentas do assunto: menos texto para ler, resposta mais rápida.
GRUPOS = (
    (r"interface|tema|\bcor|fundo", ("mudar_aparencia",)),
    (r"music|toc[ae]|youtube|video|som|volume", ("tocar_musica", "controlar_musica", "definir_volume",
                                                 "musica_atual", "pesquisar_youtube")),
    (r"abr|fech|programa|app|site|pesquis|github|projeto", ("abrir_programa", "fechar_programa", "abrir_site",
                                                           "pesquisar_google", "ultimo_projeto_github")),
    (r"tela|monitor|janela|\btv\b|audio", ("listar_telas", "mover_janela", "trocar_audio")),
    (r"atalho|quando eu (falar|disser)", ("salvar_atalho", "apagar_atalho")),
    (r"arquivo|pasta|sistema|computador|processo|instal|terminal|comando|\brede\b|apag|cri[ae]|list",
     ("executar_comando",)),
)


def ferramentas_para(t, g):
    nomes = [n for padrao, grupo in GRUPOS if re.search(padrao, t) for n in grupo]
    return [g["FERRAMENTAS"][n] for n in dict.fromkeys(nomes) if n in g["FERRAMENTAS"]]


def ligar(g):
    anterior = g["atalho"]

    def atalho(pedido):
        anotado = memoria.direto(pedido)  # antes de tudo, para não virar timer ou outro comando
        if anotado:
            return anotado
        t = limpar_pedido(pedido)
        if t in ("ajuda", "o que voce faz", "o que voce pode fazer"):
            return AJUDA
        if extras.limpar(pedido) in extras.ler_atalhos():
            return anterior(pedido)
        return marcar_timer(t) or sistema(t, g) or midia_e_programas(t, g) or anterior(t)

    def responder(pedido):
        try:
            texto = atalho(pedido)
            if not texto:
                escolhidas = ferramentas_para(extras.limpar(pedido), g)
                regra = ("Para agir, chame uma ferramenta. Linux, nunca comandos do Windows." if escolhidas
                         else "Você ouve o Ruren pelo microfone: o texto que chega é o que ele falou ou digitou. "
                    "Converse normalmente, responda perguntas e dê sua opinião quando ele pedir. "
                    "Você não executou nada agora, então não diga que fez algo. Só se ele pedir uma ação "
                    "no computador, diga que não entendeu o comando.")
                base = g["SISTEMA"]["content"] if escolhidas else (
                    "Você é o Jarvis, assistente do Ruren. Responda em português, sem markdown. "
                    "Você ouve o Ruren pelo microfone: o texto que chega é o que ele falou ou digitou. "
                    "Converse normalmente, responda perguntas e dê sua opinião quando ele pedir. "
                    "Você não executou nada agora, então não diga que fez algo. Só se ele pedir uma ação "
                    "no computador, diga que não entendeu o comando.")
                sistema_ = {"role": "system", "content": base + " Seja breve." + memoria.contexto()}
                anteriores = [m for turno in g["historico"] for m in turno
                              if m["role"] in ("user", "assistant") and m.get("content")
                              and not m.get("tool_calls")]
                extra = {"tools": [g["descrever"](f) for f in escolhidas]} if escolhidas else {}
                cliente = g["OpenAI"](base_url="http://localhost:11434/v1", api_key="ollama", timeout=120)
                mensagens = [sistema_] + anteriores + [{"role": "user", "content": pedido}]
                # Só gasta mais idas ao modelo quando o pedido tem mais de um passo.
                varios = re.search(r"\b(e|depois|entao)\b", extras.limpar(pedido))
                resultados = []
                for _ in range(g["MAX_PASSOS"] if varios and escolhidas else 1):
                    msg = cliente.chat.completions.create(
                        model=g["MODELO"], reasoning_effort="none", max_tokens=300,
                        messages=mensagens, **extra,
                    ).choices[0].message
                    if not msg.tool_calls:
                        break
                    mensagens.append(msg.model_dump(exclude_none=True))
                    for chamada in msg.tool_calls:
                        try:
                            args = json.loads(chamada.function.arguments or "{}")
                            resultado = g["usar"](chamada.function.name, args)
                        except json.JSONDecodeError as erro:
                            resultado = f"Argumentos inválidos: {erro}"
                        resultados.append(resultado)
                        mensagens.append({"role": "tool", "tool_call_id": chamada.id,
                                          "name": chamada.function.name, "content": resultado})
                # O resultado real das ações vale mais que o texto do modelo.
                texto = "\n".join(resultados) or msg.content or "Não entendi. Pode repetir?"
            g["lembrar"](pedido, [{"role": "assistant", "content": texto}])
        except Exception as erro:
            texto = f"Falha: {erro}"
        g["respostas"].put(texto)

    def aquecer():  # carrega os modelos ao abrir, para o primeiro pedido não demorar
        try:
            g["OpenAI"](base_url="http://localhost:11434/v1", api_key="ollama", timeout=120
                        ).chat.completions.create(model=g["MODELO"], max_tokens=1, reasoning_effort="none",
                                                  messages=[{"role": "user", "content": "oi"}])
            import voz
            from faster_whisper import WhisperModel
            if voz.whisper is None:
                voz.whisper = WhisperModel(voz.OUVIR, device="cpu", compute_type="int8")
        except Exception:
            pass  # se falhar, carrega no primeiro uso

    g["atalho"], g["responder"] = atalho, responder
    threading.Thread(target=aquecer, daemon=True).start()


def instalar(app=Path("jarvis_app.py")):
    codigo = app.read_text(encoding="utf-8")
    if "import rapido" in codigo:
        return print("Já estava instalado.")
    linhas = codigo.split("\n")
    i = next(i for i, l in enumerate(linhas) if l.startswith('escrever("Olá'))
    linhas[i:i] = ["import rapido", "rapido.ligar(globals())"]
    shutil.copy(app, "jarvis_app.py.antes-do-rapido")
    app.write_text("\n".join(linhas), encoding="utf-8")
    print("Instalado.")


if __name__ == "__main__":
    instalar()