"""Repositórios: abstração (ABC) + implementação em arquivo JSON (Template Method)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Generic, TypeVar

from ..excecoes import BazzanError, NaoEncontradoError, PersistenciaError, RegraNegocioError
from ..models import Cliente, Contrato
from .arquivos import gravar_json, ler_json

T = TypeVar("T")


class Repositorio(ABC, Generic[T]):
    """Contrato de CRUD que qualquer mecanismo de persistência deve cumprir."""

    @abstractmethod
    def adicionar(self, entidade: T) -> None: ...

    @abstractmethod
    def obter(self, chave: str) -> T: ...

    @abstractmethod
    def listar(self) -> list[T]: ...

    @abstractmethod
    def atualizar(self, entidade: T) -> None: ...

    @abstractmethod
    def remover(self, chave: str) -> None: ...

    @abstractmethod
    def existe(self, chave: str) -> bool: ...


class RepositorioJSON(Repositorio[T]):
    """Guarda uma lista de registros em um arquivo JSON.

    Subclasses só dizem como obter a chave e como (des)serializar a entidade.
    """

    def __init__(self, caminho, backup: bool = True):
        self.caminho = Path(caminho)
        self.backup = backup

    @abstractmethod
    def _chave(self, entidade: T) -> str: ...

    @abstractmethod
    def _para_dict(self, entidade: T) -> dict: ...

    @abstractmethod
    def _de_dict(self, dados: dict) -> T: ...

    def _registros(self) -> list[dict]:
        dados = ler_json(self.caminho, padrao=[])
        if not isinstance(dados, list) or not all(isinstance(r, dict) for r in dados):
            raise PersistenciaError(f"'{self.caminho}' deve conter uma lista de objetos JSON.")
        return dados

    def _converter(self, registro: dict) -> T:
        try:
            return self._de_dict(registro)
        except PersistenciaError:
            raise
        except (BazzanError, KeyError, TypeError, ValueError) as exc:
            raise PersistenciaError(f"Registro inválido em '{self.caminho}': {exc!r}.") from exc

    def _gravar(self, registros: list[dict]) -> None:
        gravar_json(self.caminho, registros, backup=self.backup)

    def _indice(self, registros: list[dict], chave: str) -> int | None:
        for i, r in enumerate(registros):
            if self._chave(self._converter(r)) == chave:
                return i
        return None

    def adicionar(self, entidade: T) -> None:
        registros = self._registros()
        if self._indice(registros, self._chave(entidade)) is not None:
            raise RegraNegocioError(f"Já existe um registro com a chave {self._chave(entidade)!r}.")
        registros.append(self._para_dict(entidade))
        self._gravar(registros)

    def obter(self, chave: str) -> T:
        for r in self._registros():
            entidade = self._converter(r)
            if self._chave(entidade) == chave:
                return entidade
        raise NaoEncontradoError(f"Registro {chave!r} não encontrado.")

    def listar(self) -> list[T]:
        return [self._converter(r) for r in self._registros()]

    def atualizar(self, entidade: T) -> None:
        registros = self._registros()
        i = self._indice(registros, self._chave(entidade))
        if i is None:
            raise NaoEncontradoError(f"Registro {self._chave(entidade)!r} não encontrado.")
        registros[i] = self._para_dict(entidade)
        self._gravar(registros)

    def remover(self, chave: str) -> None:
        registros = self._registros()
        i = self._indice(registros, chave)
        if i is None:
            raise NaoEncontradoError(f"Registro {chave!r} não encontrado.")
        del registros[i]
        self._gravar(registros)

    def existe(self, chave: str) -> bool:
        return self._indice(self._registros(), chave) is not None

    def __len__(self) -> int:
        return len(self._registros())


class RepositorioClientes(RepositorioJSON[Cliente]):
    def _chave(self, cliente: Cliente) -> str:
        return cliente.documento

    def _para_dict(self, cliente: Cliente) -> dict:
        return cliente.to_dict()

    def _de_dict(self, dados: dict) -> Cliente:
        return Cliente.from_dict(dados)


class RepositorioContratos(RepositorioJSON[Contrato]):
    """O contrato guarda só o documento do cliente (associação por referência)."""

    def __init__(self, caminho, repo_clientes: Repositorio[Cliente], backup: bool = True):
        super().__init__(caminho, backup)
        self.repo_clientes = repo_clientes

    def _chave(self, contrato: Contrato) -> str:
        return contrato.codigo

    def _para_dict(self, contrato: Contrato) -> dict:
        return contrato.to_dict()

    def _de_dict(self, dados: dict) -> Contrato:
        try:
            cliente = self.repo_clientes.obter(dados["cliente"])
        except NaoEncontradoError as exc:
            raise PersistenciaError(
                f"O contrato {dados.get('codigo')!r} referencia um cliente inexistente."
            ) from exc
        return Contrato.from_dict(dados, cliente)
