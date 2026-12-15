"""Camada entre o G3 e o que vem de fora (G1, G2 e referências).

Cada fornecedor tem um arquivo, o único que conhece o formato dele:

    grupo1.py       notícias coletadas        -> Noticia
    grupo2.py       análises do LLM           -> Analise
    referencias.py  gabarito (professor, G2)  -> Referencia

A interface e a avaliação usam só as classes de `modelos.py`. Se um
fornecedor mudar o formato, muda-se o arquivo dele e mais nada.
"""

from .leitura import ErroDeFormato
from .modelos import Analise, Noticia, Referencia

__all__ = ["Analise", "ErroDeFormato", "Noticia", "Referencia"]
