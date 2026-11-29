from pwdlib import PasswordHash


class ServicioPasswords:
    """Hash Argon2id; el texto plano nunca se persiste ni se devuelve."""

    def __init__(self, hasher: PasswordHash | None = None) -> None:
        self._hasher = hasher or PasswordHash.recommended()

    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verificar(self, password: str, password_hash: str) -> bool:
        try:
            return self._hasher.verify(password, password_hash)
        except Exception:
            return False


servicio_passwords = ServicioPasswords()
