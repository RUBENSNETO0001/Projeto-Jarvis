"""Deixa o Jarvis conversar normalmente. Rode uma vez, na pasta do Jarvis."""
import re
from pathlib import Path

rapido = Path("rapido.py")
codigo = rapido.read_text(encoding="utf-8")
novo = '''"Você ouve o Ruren pelo microfone: o texto que chega é o que ele falou ou digitou. "
                    "Converse normalmente, responda perguntas e dê sua opinião quando ele pedir. "
                    "Você não executou nada agora, então não diga que fez algo. Só se ele pedir uma ação "
                    "no computador, diga que não entendeu o comando.")'''
codigo, n = re.subn(r'"Você não executou nada agora, então.*?o que você faz\."\)', lambda m: novo, codigo, flags=re.S)
if n:
    rapido.write_text(codigo, encoding="utf-8")

jarvis = Path("jarvis.py")
texto = jarvis.read_text(encoding="utf-8")
velho = 'return r.stdout.strip() or "Não encontrei nada tocando."'
if velho in texto:  # "Playing: ..." vira "Tocando: ..."
    jarvis.write_text(texto.replace(velho, 'return r.stdout.strip().replace("Playing:", "Tocando:")'
                      '.replace("Paused:", "Pausado:") or "Não encontrei nada tocando."'), encoding="utf-8")

print("Corrigido." if n else "Não achei o trecho no rapido.py (já foi corrigido?).")
