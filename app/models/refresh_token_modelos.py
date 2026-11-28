from sqlalchemy import Column, DateTime, ForeignKey, Index, String, UniqueConstraint
from app.base_datos import Base


class RefreshTokenBD(Base):
    __tablename__ = "refresh_tokens"

    id_refresh_token = Column(String, primary_key=True, index=True)
    id_usuario = Column(
        String,
        ForeignKey("usuarios.id_usuario", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash = Column(String(64), nullable=False)
    id_familia = Column(String, nullable=False, index=True)
    fecha_expiracion = Column(DateTime(timezone=True), nullable=False)
    fecha_revocacion = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_refresh_tokens_token_hash"),
        Index("ix_refresh_tokens_id_usuario_id_familia", "id_usuario", "id_familia"),
    )
