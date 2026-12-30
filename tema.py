"""Aparência do Jarvis. Rode `python3 tema.py` uma vez, na pasta do app, para instalar."""
import json
import re
import shutil
import unicodedata
from difflib import get_close_matches
from pathlib import Path

ARQUIVO = Path.home() / ".jarvis_tema.json"
DESTAQUES = {
    "ciano": ("#0891b2", "#0e7490"), "turquesa": ("#0d9488", "#0f766e"),
    "amarelo": ("#a16207", "#854d0e"), "dourado": ("#b45309", "#92400e"),
    "magenta": ("#c026d3", "#a21caf"), "violeta": ("#7c3aed", "#6d28d9"),
    "coral": ("#e11d48", "#be123c"), "grafite": ("#52525b", "#3f3f46"),
    "roxo": ("#6366f1", "#4f46e5"), "azul": ("#2563eb", "#1d4ed8"),
    "verde": ("#059669", "#047857"), "vermelho": ("#dc2626", "#b91c1c"),
    "rosa": ("#db2777", "#be185d"), "laranja": ("#ea580c", "#c2410c"),
}
FUNDOS = {
    "azul": ("#06142e", "#0d2352"), "vermelho": ("#1f0709", "#3a0d12"),
    "verde": ("#04180f", "#0a2e1d"), "rosa": ("#210a17", "#3d122b"),
    "marrom": ("#160f0a", "#2b1d13"), "ciano": ("#03161b", "#082c35"),
    "grafite": ("#111113", "#1f1f23"),
    "roxo": ("#120a24", "#221540"),
    "azul escuro": ("#0a0e17", "#141b2b"), "preto": ("#000000", "#141414"),
    "cinza": ("#18181b", "#27272a"), "vinho": ("#17090d", "#2a1219"),
    "verde escuro": ("#07120e", "#10231b"),
}


def ler():
    try:
        dados = json.loads(ARQUIVO.read_text())
        return dados if isinstance(dados, dict) else {}
    except (FileNotFoundError, ValueError):
        return {}


def cores():
    """Devolve FUNDO, CARTAO, DESTAQUE, DESTAQUE2 escolhidos."""
    t = ler()
    return (FUNDOS.get(t.get("fundo"), FUNDOS["azul escuro"])
            + DESTAQUES.get(t.get("destaque"), DESTAQUES["roxo"]))


def mudar_aparencia(destaque: str, fundo: str) -> str:
    """Muda as cores da interface do próprio Jarvis. Deixe vazio o que não for mudar.

    Args:
        destaque: cor dos botões, como roxo, azul, ciano, verde, dourado ou coral
        fundo: cor do fundo, como preto, cinza, azul, vinho, marrom ou roxo
    """
    t = ler()
    for chave, valor, opcoes in (("destaque", destaque, DESTAQUES), ("fundo", fundo, FUNDOS)):
        valor = valor.lower().strip()
        if not valor:
            continue
        if valor not in opcoes:
            return f"Opções de {chave}: {', '.join(opcoes)}."
        t[chave] = valor
    ARQUIVO.write_text(json.dumps(t))
    reiniciar()
    return "Cores salvas. Reiniciando..."


def reiniciar():
    """Reinicia o próprio Jarvis (fecha e abre a janela)."""
    import os, subprocess, sys, threading
    def agora():
        subprocess.Popen([sys.executable] + sys.argv)
        os._exit(0)  # encerra o app inteiro, não só esta thread
    threading.Timer(1.5, agora).start()
    return "Reiniciando..."


# como se fala (com acento tirado) -> nome da cor
FEMININO = {"vermelha": "vermelho", "amarela": "amarelo", "roxa": "roxo", "preta": "preto",
            "dourada": "dourado", "rosada": "rosa", "lilas": "violeta"}


def sem_acento(texto):
    return unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()


def achar_cores(texto):
    """Troca femininos e erros de digitação pelo nome certo da cor."""
    conhecidas = {n: n for n in set(DESTAQUES) | set(FUNDOS) if " " not in n}
    conhecidas.update(FEMININO)
    palavras = []
    for p in re.findall(r"\w+", texto):
        perto = get_close_matches(p, conhecidas, 1, 0.8) if len(p) >= 4 else []
        palavras.append(conhecidas[perto[0]] if perto else p)
    return " ".join(palavras)


def pedido_de_cor(pedido):
    """Devolve a resposta se o pedido for sobre as cores do Jarvis, senão None."""
    texto = sem_acento(pedido)
    if re.search(r"\b(do|no) (sistema|computador|pc|windows)\b", texto):
        return None
    lista = (f"Botões: {', '.join(sorted(DESTAQUES))}.\n"
             f"Fundos: {', '.join(sorted(FUNDOS))}.")
    if re.search(r"\b(quais|opcoes|lista)\b.*\b(cores|temas)\b", texto):
        return lista
    texto = achar_cores(texto)
    nomes = "|".join(sorted(set(DESTAQUES) | set(FUNDOS), key=len, reverse=True))
    assunto = re.search(r"\b(interface|tema|fundo|botao|botoes|sua cor|de cor)\b", texto)
    verbo = re.search(r"\b(mud\w+|troc\w+|troqu\w+|coloc\w+|bota\w*|deix\w+|fic\w+|fiqu\w+|vir[ae]|quero|poe)\b", texto)
    direto = re.match(r"(jarvis )?(fica|fique|vira|vire|tema|fundo|interface)\b", texto)
    cor = re.search(rf"\b({nomes})\b", texto)
    if not (direto or (verbo and assunto)):
        return None
    if not cor:
        return f"Qual cor você quer?\n{lista}" if assunto and verbo else None
    f = re.search(rf"\bfundo\b(?: \w+){{0,3}}? ({nomes})\b", texto)
    d = re.search(rf"\b(?:cor|botao|botoes)\b(?: \w+){{0,3}}? ({nomes})\b", texto)
    fundo, destaque = f[1] if f else "", d[1] if d else ""
    if not (fundo or destaque):  # "tema vermelho": muda os dois
        fundo, destaque = cor[1], cor[1]
    fundo = fundo if fundo in FUNDOS else ""
    destaque = destaque if destaque in DESTAQUES else ""
    if not (fundo or destaque):
        return f"Essa cor não serve para essa parte.\n{lista}"
    return mudar_aparencia(destaque, fundo)


def com_atalho(anterior):
    """Pedidos de cor e de reinício vão direto, sem passar pelo modelo."""
    def atalho(pedido):
        if re.search(r"\b(reinici\w*|se fech\w+ e (se )?abr\w+)", pedido.lower()) and not re.search(
                r"computador|\bpc\b|notebook", pedido.lower()):
            return reiniciar()
        return pedido_de_cor(pedido) or anterior(pedido)
    return atalho


def instalar(app=Path("jarvis_app.py")):
    codigo = app.read_text(encoding="utf-8")
    linhas = codigo.split("\n")
    if "import tema" not in codigo:
        i = next(i for i, l in enumerate(linhas) if l.startswith("TEXTO, APAGADO"))
        linhas[i + 1:i + 1] = [
            "import tema",
            "FUNDO, CARTAO, DESTAQUE, DESTAQUE2 = tema.cores()",
            'FERRAMENTAS["mudar_aparencia"] = tema.mudar_aparencia',
        ]
    if "tema.com_atalho" not in codigo:
        i = next(i for i, l in enumerate(linhas) if l.startswith("def responder("))
        linhas[i:i] = ["atalho = tema.com_atalho(atalho)", "", ""]
    if not Path("jarvis_app.py.antes-do-tema").exists():
        shutil.copy(app, "jarvis_app.py.antes-do-tema")
    app.write_text("\n".join(linhas), encoding="utf-8")
    print("Instalado.")


if __name__ == "__main__":
    instalar()