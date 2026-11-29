"""Hierarquia de clientes: abstração, herança e polimorfismo."""
from __future__ import annotations

import re
from abc import ABC, abstractmethod

from ..excecoes import ValidacaoError


def somente_digitos(texto) -> str:
    return re.sub(r"\D", "", str(texto or ""))


def validar_cpf(cpf: str) -> bool:
    d = somente_digitos(cpf)
    if len(d) != 11 or len(set(d)) == 1:
        return False

    def digito(base: str) -> int:
        soma = sum(int(n) * p for n, p in zip(base, range(len(base) + 1, 1, -1)))
        resto = (soma * 10) % 11
        return 0 if resto == 10 else resto

    return int(d[9]) == digito(d[:9]) and int(d[10]) == digito(d[:10])


def validar_cnpj(cnpj: str) -> bool:
    d = somente_digitos(cnpj)
    if len(d) != 14 or len(set(d)) == 1:
        return False
    pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]

    def digito(base: str, ps: list[int]) -> int:
        resto = sum(int(n) * p for n, p in zip(base, ps)) % 11
        return 0 if resto < 2 else 11 - resto

    return int(d[12]) == digito(d[:12], pesos) and int(d[13]) == digito(d[:13], [6] + pesos)


class Cliente(ABC):
    """Cliente contratante (classe abstrata).

    Define o contrato comum: nome, documento e e-mail validados por
    propriedades (encapsulamento). Subclasses decidem como validar e
    formatar o documento (polimorfismo).
    """

    TIPO = ""

    def __init__(self, nome: str, documento: str, email: str = ""):
        self.nome = nome
        self.documento = documento
        self.email = email

    # --- encapsulamento -------------------------------------------------
    @property
    def nome(self) -> str:
        return self._nome

    @nome.setter
    def nome(self, valor: str) -> None:
        valor = (valor or "").strip()
        if not valor:
            raise ValidacaoError("O nome do cliente não pode ser vazio.")
        self._nome = valor

    @property
    def documento(self) -> str:
        """Somente dígitos; é a identidade do cliente."""
        return self._documento

    @documento.setter
    def documento(self, valor: str) -> None:
        digitos = somente_digitos(valor)
        if not self._documento_valido(digitos):
            raise ValidacaoError(f"{self.rotulo_documento} inválido: {valor!r}.")
        self._documento = digitos

    @property
    def email(self) -> str:
        return self._email

    @email.setter
    def email(self, valor: str) -> None:
        valor = (valor or "").strip()
        if valor and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", valor):
            raise ValidacaoError(f"E-mail inválido: {valor!r}.")
        self._email = valor

    # --- contrato abstrato (implementado pelas subclasses) ----------------
    @property
    @abstractmethod
    def rotulo_documento(self) -> str:
        """'CPF' ou 'CNPJ'."""

    @abstractmethod
    def _documento_valido(self, digitos: str) -> bool:
        """Regra de validação do documento."""

    @abstractmethod
    def documento_formatado(self) -> str:
        """Documento com máscara."""

    # --- métodos especiais -------------------------------------------------
    def __str__(self) -> str:
        return f"{self.nome} ({self.rotulo_documento} {self.documento_formatado()})"

    def __repr__(self) -> str:
        return f"{type(self).__name__}(nome={self.nome!r}, documento={self.documento!r})"

    def __eq__(self, outro) -> bool:
        if not isinstance(outro, Cliente):
            return NotImplemented
        return (self.TIPO, self.documento) == (outro.TIPO, outro.documento)

    def __hash__(self) -> int:
        return hash((self.TIPO, self.documento))

    # --- serialização ------------------------------------------------------
    def to_dict(self) -> dict:
        return {"tipo": self.TIPO, "nome": self.nome, "documento": self.documento, "email": self.email}

    @classmethod
    def from_dict(cls, dados: dict) -> "Cliente":
        """Fábrica polimórfica: escolhe a subclasse pelo campo 'tipo'."""
        for sub in cls.__subclasses__():
            if sub.TIPO == dados.get("tipo"):
                return sub(dados["nome"], dados["documento"], dados.get("email", ""))
        raise ValidacaoError(f"Tipo de cliente desconhecido: {dados.get('tipo')!r}.")


class ClientePF(Cliente):
    """Cliente pessoa física (CPF)."""

    TIPO = "PF"

    @property
    def rotulo_documento(self) -> str:
        return "CPF"

    def _documento_valido(self, digitos: str) -> bool:
        return validar_cpf(digitos)

    def documento_formatado(self) -> str:
        d = self.documento
        return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"


class ClientePJ(Cliente):
    """Cliente pessoa jurídica (CNPJ)."""

    TIPO = "PJ"

    @property
    def rotulo_documento(self) -> str:
        return "CNPJ"

    def _documento_valido(self, digitos: str) -> bool:
        return validar_cnpj(digitos)

    def documento_formatado(self) -> str:
        d = self.documento
        return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"
