"""Rode uma vez dentro de ~/Documentos/Jarvis: python3 ligar.py"""
from pathlib import Path

TROCAS = {
    "jarvis.py": [
        ('f"ytsearch1:{nome}"', 'f"ytsearch10:{nome}"'),
        ("video = r.stdout.strip()",
         "# IDs de vídeo têm 11 caracteres; canais e playlists são maiores\n"
         "    video = next((i for i in r.stdout.split() if len(i) == 11), None)"),
    ],
    "jarvis_app.py": [
        ("import extras\n", "import extras\nimport jarvis_sistema\n"),
        ("direto = atalho(pedido)",
         "direto = jarvis_sistema.responder(pedido) or atalho(pedido)"),
    ],
}

novos = {}
for nome, trocas in TROCAS.items():
    texto = Path(nome).read_text(encoding="utf-8")
    for antes, depois in trocas:
        if depois in texto:
            continue  # já aplicado
        if texto.count(antes) != 1:
            raise SystemExit(f"Não mudei nada: trecho não encontrado em {nome}: {antes!r}")
        texto = texto.replace(antes, depois)
    novos[nome] = texto

for nome, texto in novos.items():
    copia = Path(nome + ".bak")
    if not copia.exists():
        copia.write_text(Path(nome).read_text(encoding="utf-8"), encoding="utf-8")
    Path(nome).write_text(texto, encoding="utf-8")
print("Pronto. Feche e abra o Jarvis.")
