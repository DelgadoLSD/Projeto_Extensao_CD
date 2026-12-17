"""Os dados como o G3 os usa, seja qual for o formato de quem os produziu."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Noticia:
    id: str
    link: str | None = None
    titulo: str = ""
    texto: str = ""
    fonte: str | None = None
    data_publicacao: str | None = None
    extraida: bool = True  # False: a coleta não conseguiu o texto


@dataclass(frozen=True)
class Analise:
    """Resposta do LLM para uma notícia.

    `classificacao` é uma das classes do contrato, ou None se o LLM não deu
    uma resposta válida.
    """

    id_noticia: str
    classificacao: str | None = None
    categorias: tuple[str, ...] = ()
    evento: str | None = None
    evidencias: tuple[str, ...] = ()
    doenca_agravo: tuple[str, ...] = ()
    localidade: tuple[str, ...] = ()
    data_evento: str | None = None
    incertezas: tuple[str, ...] = ()
    justificativa: str | None = None
    modelo: str | None = None
    versao_prompt: str | None = None
    tempo_inferencia_s: float | None = None
    data_hora: str | None = None
    erro_formato: bool | None = None  # None: o G2 não informou
    erro_execucao: str | None = None
    problemas: tuple[str, ...] = ()  # o que veio fora do formato
    bruto: dict = field(default_factory=dict, repr=False, compare=False)

    @property
    def sem_resposta(self) -> bool:
        """O LLM não devolveu nada aproveitável (caiu ou saiu do formato por completo)."""
        return not (self.classificacao or self.evento or self.evidencias or self.doenca_agravo
                    or self.localidade or self.data_evento or self.categorias or self.justificativa)


@dataclass(frozen=True)
class Referencia:
    """Resposta certa para uma notícia, dada por uma pessoa.

    Em todos os campos, None quer dizer "não anotado" e fica fora da conta.
    Já () quer dizer "anotado: a notícia não traz essa informação".
    Em `data_evento` e `evento`, vários valores são alternativas aceitas.
    A notícia é identificada pelo id ou, na falta dele, pelo link.
    """

    id_noticia: str | None = None
    link: str | None = None
    classificacao: str | None = None
    categorias: tuple[str, ...] | None = None
    doenca_agravo: tuple[str, ...] | None = None
    localidade: tuple[str, ...] | None = None
    data_evento: tuple[str, ...] | None = None
    evento: tuple[str, ...] | None = None
