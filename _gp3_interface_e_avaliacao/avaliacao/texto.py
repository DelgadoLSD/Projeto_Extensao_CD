"""Padronização de texto para comparar o que o LLM e as pessoas escreveram."""

from __future__ import annotations

import re
import unicodedata


def limpar(s: str) -> str:
    """Desfaz diferenças que não mudam as palavras: maiúsculas, espaços, aspas, travessões."""
    s = unicodedata.normalize("NFC", s).lower()
    s = re.sub(r"[​-‍﻿­]", "", s)
    s = re.sub(r"[“”„«»]", '"', s)
    s = re.sub(r"[‘’]", "'", s)
    s = re.sub(r"[‐‑–—]", "-", s)
    s = s.replace("…", "...")
    return re.sub(r"\s+", " ", s).strip()


def sem_acento(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")


def so_palavras(s: str) -> str:
    """Minúsculas, sem acento e sem pontuação."""
    return " ".join(re.findall(r"\w+", sem_acento(limpar(s))))
