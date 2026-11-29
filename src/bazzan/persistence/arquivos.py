"""Leitura/gravação segura de JSON: backup prévio, gravação atômica e erros traduzidos."""
from __future__ import annotations

import json
import os
import shutil
from contextlib import contextmanager, suppress
from datetime import datetime
from pathlib import Path

from ..excecoes import PersistenciaError

CODIFICACAO = "utf-8"


@contextmanager
def traduzir_erros(caminho, operacao: str):
    """Converte exceções técnicas de E/S em PersistenciaError com mensagem clara."""
    try:
        yield
    except PersistenciaError:
        raise
    except FileNotFoundError as exc:
        raise PersistenciaError(f"Arquivo não encontrado: '{caminho}'.") from exc
    except PermissionError as exc:
        raise PersistenciaError(f"Sem permissão para {operacao} o arquivo '{caminho}'.") from exc
    except IsADirectoryError as exc:
        raise PersistenciaError(f"'{caminho}' é uma pasta, não um arquivo.") from exc
    except UnicodeError as exc:
        raise PersistenciaError(f"Erro de codificação ao {operacao} '{caminho}': use UTF-8.") from exc
    except json.JSONDecodeError as exc:
        raise PersistenciaError(
            f"JSON inválido em '{caminho}': {exc.msg} (linha {exc.lineno}, coluna {exc.colno})."
        ) from exc
    except OSError as exc:
        raise PersistenciaError(f"Falha de E/S ao {operacao} '{caminho}': {exc.strerror or exc}.") from exc


def ler_json(caminho, padrao=None):
    """Lê um JSON. Se o arquivo não existir e `padrao` for dado, devolve `padrao`."""
    caminho = Path(caminho)
    if not caminho.exists() and padrao is not None:
        return padrao
    with traduzir_erros(caminho, "ler"):
        with open(caminho, "r", encoding=CODIFICACAO) as arquivo:
            return json.load(arquivo)


def criar_backup(caminho, pasta_backup=None):
    """Copia o arquivo para backups/ com data e hora. Devolve o caminho (ou None se novo)."""
    origem = Path(caminho)
    if not origem.exists():
        return None
    pasta = Path(pasta_backup) if pasta_backup else origem.parent / "backups"
    carimbo = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    destino = pasta / f"{origem.name}.{carimbo}.bak"
    criado = False
    try:
        with traduzir_erros(destino, "criar backup em"):
            pasta.mkdir(parents=True, exist_ok=True)
            with open(origem, "rb") as src, open(destino, "xb") as dst:  # "xb": nunca sobrescreve
                criado = True
                shutil.copyfileobj(src, dst)
            if destino.stat().st_size != origem.stat().st_size:
                raise PersistenciaError("o backup gerado difere do original.")
    except PersistenciaError as exc:
        if criado:
            destino.unlink(missing_ok=True)
        raise PersistenciaError(
            f"Não foi possível criar o backup de '{origem}'. {exc} A gravação foi cancelada "
            "para proteger os dados originais."
        ) from exc
    return destino


def gravar_json(caminho, dados, backup: bool = True):
    """Grava JSON de forma atômica. Devolve o caminho do backup criado (ou None)."""
    caminho = Path(caminho)
    destino_backup = criar_backup(caminho) if backup else None  # se falhar, nada é gravado
    temporario = caminho.with_name(caminho.name + ".tmp")
    try:
        with traduzir_erros(caminho, "gravar"):
            caminho.parent.mkdir(parents=True, exist_ok=True)
            with open(temporario, "w", encoding=CODIFICACAO) as arquivo:
                json.dump(dados, arquivo, ensure_ascii=False, indent=2)
            os.replace(temporario, caminho)
    finally:
        with suppress(OSError):
            temporario.unlink(missing_ok=True)
    return destino_backup
