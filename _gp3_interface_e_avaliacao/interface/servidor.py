"""Servidor web da interface, só com a biblioteca padrão."""

from __future__ import annotations

import ipaddress
import json
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from ..integracao import ErroDeFormato
from ..integracao.coleta import ColetaFalhou
from .coletas import COLETAS
from .dados import Dados, NaoEncontrado

ESTATICO = Path(__file__).parent / "estatico"
ARQUIVOS = {  # só estes são servidos
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/periodo.js": ("periodo.js", "text/javascript; charset=utf-8"),
    "/noticias.js": ("noticias.js", "text/javascript; charset=utf-8"),
    "/noticia.js": ("noticia.js", "text/javascript; charset=utf-8"),
    "/desempenho.js": ("desempenho.js", "text/javascript; charset=utf-8"),
    "/coletas.js": ("coletas.js", "text/javascript; charset=utf-8"),
    "/estilo.css": ("estilo.css", "text/css; charset=utf-8"),
    "/coletas.css": ("coletas.css", "text/css; charset=utf-8"),
}
CORPO_MAXIMO = 1_000_000  # bytes
CSP = ("default-src 'self'; style-src 'self' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data:; frame-ancestors 'none'")


class Pedido(BaseHTTPRequestHandler):
    dados: Dados  # posto por criar_servidor

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path in ARQUIVOS:
            if self._host_permitido():
                nome, tipo = ARQUIVOS[url.path]
                self._enviar(200, (ESTATICO / nome).read_bytes(), tipo)
            return
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        d = self.dados
        if url.path == "/api/planilhas":
            self._responder(lambda: d.planilhas(q["rodada"]), arquivo="avaliacao.zip")
            return
        if url.path == "/api/gabarito":
            self._responder(d.arquivo_anotacoes, arquivo="anotacoes.csv", tipo="text/csv; charset=utf-8")
            return
        rotas = {
            "/api/rodadas": lambda: d.rodadas(),
            "/api/noticias": lambda: d.lista(q.get("rodada")),
            "/api/noticia": lambda: d.noticia(q["rodada"], q["id"]),
            "/api/desempenho": lambda: d.desempenho(),
            "/api/coletas": lambda: COLETAS.estado(),
            "/api/coletas/dias": lambda: COLETAS.dias(d.lista()["noticias"]),
            "/api/coleta": lambda: COLETAS.uma(q["id"], d.lista()["noticias"]),
            "/api/avaliacao": lambda: d.avaliacao(q["rodada"]),
            "/api/eventos": lambda: d.eventos(q["rodada"]),
            "/api/anotacoes": lambda: d.anotacoes(),
            "/api/anotacao": lambda: d.anotacao(q["id"]),
            "/api/comparacao": lambda: d.comparacao(q["a"], q["b"]),
        }
        self._responder(rotas.get(url.path))

    def do_POST(self):
        # Outro site aberto no navegador não consegue mandar JSON para cá sem permissão.
        if self.headers.get_content_type() != "application/json":
            self._erro(415, "Envie JSON.")
            return
        try:
            tamanho = int(self.headers.get("Content-Length", 0))
            if not 0 <= tamanho <= CORPO_MAXIMO:
                self._erro(413, "Texto grande demais.")
                return
            corpo = json.loads(self.rfile.read(tamanho))
            if not isinstance(corpo, dict) or not all(isinstance(v, str) for v in corpo.values()):
                raise ValueError
        except ValueError:
            self._erro(400, "Pedido inválido.")
            return
        d = self.dados

        def julgar():
            d.julgar(corpo["rodada"], corpo["id"], corpo.get("valor", ""), corpo.get("comentario", ""))
            return {"ok": True}

        def desfazer_revisao():
            d.desfazer_revisao(corpo["id"])
            return {"ok": True}

        def julgar_evento():
            d.julgar_evento(corpo["rodada"], corpo["id"], corpo["referencia"], corpo["llm"], corpo["valor"])
            return {"ok": True}

        def analisar():
            return d.analisar(corpo.get("link", "").strip(), corpo.get("texto", ""),
                              corpo.get("titulo", ""))

        rotas = {"/api/julgamento": julgar, "/api/analisar": analisar,
                 "/api/evento": julgar_evento,
                 "/api/revisao": lambda: {"revisao": d.revisar(corpo["rodada"], corpo["id"], corpo)},
                 "/api/revisao/desfazer": desfazer_revisao,
                 "/api/anotacao": lambda: d.anotar(corpo["id"], corpo)}
        self._responder(rotas.get(urlsplit(self.path).path))

    # --- Respostas ---------------------------------------------------------

    def _host_permitido(self) -> bool:
        """Recusa nomes de site: evita que uma página de fora se passe por esta (DNS rebinding)."""
        try:
            host = urlsplit("//" + self.headers.get("Host", "")).hostname or ""
            if host != "localhost":
                ipaddress.ip_address(host)
            return True
        except ValueError:
            self._erro(403, "Abra a interface pelo endereço que o programa mostrou.")
            return False

    def _responder(self, funcao, arquivo: str | None = None, tipo: str = "application/zip") -> None:
        if not self._host_permitido():
            return
        if funcao is None:
            self._erro(404, "Endereço não encontrado.")
            return
        try:
            saida = funcao()
        except KeyError as erro:
            # Parâmetro que faltou no pedido; qualquer outro KeyError é defeito nosso.
            traceback.print_exc()
            self._erro(400, f"Pedido incompleto: {erro}.")
        except NaoEncontrado as erro:
            self._erro(404, str(erro))
        except ColetaFalhou as erro:
            self._erro(422, str(erro), coleta=True)
        except ErroDeFormato as erro:
            self._erro(400, str(erro))
        except PermissionError as erro:  # no Windows, o Excel não deixa trocar um arquivo que ele abriu
            nome = Path(erro.filename2 or erro.filename or "").name
            self._erro(409, f"O arquivo {nome} está aberto em outro programa. Feche-o e tente de novo.")
        except Exception:  # noqa: BLE001 - o servidor não pode cair por causa de um pedido
            traceback.print_exc()
            self._erro(500, "Algo deu errado. Veja a mensagem no terminal.")
        else:
            if arquivo:
                self._enviar(200, saida, tipo,
                             **{"Content-Disposition": f'attachment; filename="{arquivo}"'})
            else:
                self._json(200, saida)

    def _erro(self, codigo: int, mensagem: str, **extra) -> None:
        self.close_connection = True
        self._json(codigo, {"erro": mensagem, **extra})

    def _json(self, codigo: int, dado) -> None:
        self._enviar(codigo, json.dumps(dado, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _enviar(self, codigo: int, corpo: bytes, tipo: str, **cabecalhos) -> None:
        self.send_response(codigo)
        for k, v in {"Content-Type": tipo, "Content-Length": str(len(corpo)), "Cache-Control": "no-store",
                     "Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff",
                     "Referrer-Policy": "no-referrer", **cabecalhos}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, formato, *args):
        pass  # o terminal fica só com erros


def criar_servidor(dados: Dados, host: str = "127.0.0.1", porta: int = 8000) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, porta), type("PedidoComDados", (Pedido,), {"dados": dados}))
