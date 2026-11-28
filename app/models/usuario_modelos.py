from sqlalchemy import Boolean, Column, DateTime, Integer, String, UniqueConstraint, false, text
from app.base_datos import Base


class UsuarioBD(Base):
    __tablename__ = "usuarios"

    id_usuario = Column(String, primary_key=True, index=True)
    email = Column(String(320), nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    activo = Column(Boolean, nullable=False, default=False, server_default=false())
    es_admin = Column(Boolean, nullable=False, default=False, server_default=false())
    token_version = Column(Integer, nullable=False, default=0, server_default=text("0"))
    intentos_fallidos = Column(Integer, nullable=False, default=0, server_default=text("0"))
    bloqueado_hasta = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (UniqueConstraint("email", name="uq_usuarios_email"),)
