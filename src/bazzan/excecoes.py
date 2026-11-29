"""Exceções do domínio do sistema de contratos da Bazzan."""


class BazzanError(Exception):
    """Classe base de todas as exceções do sistema."""


class ValidacaoError(BazzanError):
    """Dado inválido informado para um atributo (encapsulamento)."""


class RegraNegocioError(BazzanError):
    """Operação que viola uma regra de negócio."""


class NaoEncontradoError(BazzanError):
    """Registro solicitado não existe."""


class PersistenciaError(BazzanError):
    """Falha ao ler ou gravar dados persistidos."""
