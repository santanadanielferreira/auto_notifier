from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class WatcherChannel(Base):
    """Tabela associativa N:N entre watchers e canais de notificacao."""

    __tablename__ = "watcher_channels"

    watcher_id: Mapped[int] = mapped_column(
        ForeignKey("watchers.id", ondelete="CASCADE"),
        primary_key=True,
    )
    channel_id: Mapped[int] = mapped_column(
        ForeignKey("notification_channels.id", ondelete="CASCADE"),
        primary_key=True,
    )


class Watcher(Base):
    """Configuracao de um monitoramento agendado."""

    __tablename__ = "watchers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    module_slug: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    config_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    schedule_type: Mapped[str] = mapped_column(String(20), nullable=False, default="interval")
    schedule_value: Mapped[str] = mapped_column(String(64), nullable=False, default="60")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    allow_public_signup: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="IDLE")
    last_state_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    last_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    session_data_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_match_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    channels: Mapped[List["NotificationChannel"]] = relationship(
        secondary="watcher_channels",
        back_populates="watchers",
        lazy="selectin",
    )
    subscriptions: Mapped[List["WatcherSubscription"]] = relationship(
        back_populates="watcher",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    runs: Mapped[List["CheckRun"]] = relationship(
        back_populates="watcher",
        cascade="all, delete-orphan",
        lazy="raise",
    )


class Subscriber(Base):
    """Usuario cadastrado para receber alertas em batch de watchers."""

    __tablename__ = "subscribers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    subscriptions: Mapped[List["WatcherSubscription"]] = relationship(
        back_populates="subscriber",
        cascade="all, delete-orphan",
        lazy="raise",
    )


class WatcherSubscription(Base):
    """Vinculo entre um assinante e um watcher com filtros e deduplicacao proprios."""

    __tablename__ = "watcher_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    watcher_id: Mapped[int] = mapped_column(
        ForeignKey("watchers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subscriber_id: Mapped[int] = mapped_column(
        ForeignKey("subscribers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    preferred_posts: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_notified_value: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    watcher: Mapped[Watcher] = relationship(back_populates="subscriptions")
    subscriber: Mapped[Subscriber] = relationship(back_populates="subscriptions", lazy="selectin")


class NotificationChannel(Base):
    """Canal de notificacao cadastrado (WhatsApp, Webhook, futuros)."""

    __tablename__ = "notification_channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    channel_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    config_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    watchers: Mapped[List[Watcher]] = relationship(
        secondary="watcher_channels",
        back_populates="channels",
        lazy="raise",
    )


class CheckRun(Base):
    """Historico de execucao de checagens."""

    __tablename__ = "check_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    watcher_id: Mapped[int] = mapped_column(
        ForeignKey("watchers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    notified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    payload_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    watcher: Mapped[Watcher] = relationship(back_populates="runs")
