import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    PrimaryKeyConstraint,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Colons are escaped so SQLAlchemy does not read POSIX classes as bind parameters.
_NONBLANK = r"~ '[^[\:space\:]]'"


class Base(DeclarativeBase):
    pass


class AppUser(Base):
    __tablename__ = "app_user"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'disabled')", name="ck_app_user_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    email_verified: Mapped[bool] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OwnedEntity:
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("app_user.id", ondelete="RESTRICT"), nullable=False
    )


class CandidateProfile(OwnedEntity, Base):
    __tablename__ = "candidate_profile"
    __table_args__ = (
        UniqueConstraint("owner_user_id", name="uq_candidate_profile_owner_user_id"),
        UniqueConstraint("id", "owner_user_id", name="uq_candidate_profile_id_owner"),
        CheckConstraint(f"full_name {_NONBLANK}", name="ck_candidate_profile_full_name_nonblank"),
        CheckConstraint(f"headline {_NONBLANK}", name="ck_candidate_profile_headline_nonblank"),
        CheckConstraint(
            f"location_country {_NONBLANK}",
            name="ck_candidate_profile_location_country_nonblank",
        ),
        CheckConstraint(
            f"location_city {_NONBLANK}", name="ck_candidate_profile_location_city_nonblank"
        ),
    )

    full_name: Mapped[str | None] = mapped_column(String(160))
    headline: Mapped[str | None] = mapped_column(String(200))
    location_country: Mapped[str | None] = mapped_column(String(120))
    location_city: Mapped[str | None] = mapped_column(String(120))
    requires_visa_sponsorship: Mapped[bool | None] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CandidateFact(OwnedEntity, Base):
    __tablename__ = "candidate_fact"
    __table_args__ = (
        UniqueConstraint("id", "owner_user_id", name="uq_candidate_fact_id_owner"),
        ForeignKeyConstraint(
            ["profile_id", "owner_user_id"],
            ["candidate_profile.id", "candidate_profile.owner_user_id"],
            name="fk_candidate_fact_profile_owner",
            ondelete="RESTRICT",
        ),
        Index("ix_candidate_fact_owner_profile", "owner_user_id", "profile_id"),
        Index("ix_candidate_fact_owner_profile_type", "owner_user_id", "profile_id", "fact_type"),
        CheckConstraint(
            "fact_type IN ('skill', 'experience', 'education', 'certification', 'project', "
            "'work_authorization', 'language')",
            name="ck_candidate_fact_fact_type",
        ),
        CheckConstraint(f"label {_NONBLANK}", name="ck_candidate_fact_label_nonblank"),
        CheckConstraint(f"detail {_NONBLANK}", name="ck_candidate_fact_detail_nonblank"),
        CheckConstraint(
            "provenance IN ('candidate_entered', 'resume_import', 'profile_import')",
            name="ck_candidate_fact_provenance",
        ),
        CheckConstraint(
            "confirmation_state IN ('unconfirmed', 'candidate_confirmed')",
            name="ck_candidate_fact_confirmation_state",
        ),
        CheckConstraint(
            "(confirmation_state = 'candidate_confirmed') = (confirmed_at IS NOT NULL)",
            name="ck_candidate_fact_confirmed_at_matches_state",
        ),
    )

    profile_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    fact_type: Mapped[str] = mapped_column(String(32), nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    detail: Mapped[str | None] = mapped_column(String(4000))
    provenance: Mapped[str] = mapped_column(String(32), nullable=False)
    confirmation_state: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default=text("'unconfirmed'")
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class EvidenceRecord(OwnedEntity, Base):
    __tablename__ = "evidence_record"
    __table_args__ = (
        UniqueConstraint("id", "owner_user_id", name="uq_evidence_record_id_owner"),
        ForeignKeyConstraint(
            ["profile_id", "owner_user_id"],
            ["candidate_profile.id", "candidate_profile.owner_user_id"],
            name="fk_evidence_record_profile_owner",
            ondelete="RESTRICT",
        ),
        Index("ix_evidence_record_owner_profile", "owner_user_id", "profile_id"),
        Index(
            "ix_evidence_record_owner_profile_created",
            "owner_user_id",
            "profile_id",
            "created_at",
        ),
        CheckConstraint(
            "evidence_type IN ('resume_excerpt', 'certificate_ref', 'portfolio_url', "
            "'employment_record', 'project_ref', 'education_record')",
            name="ck_evidence_record_evidence_type",
        ),
        CheckConstraint(f"title {_NONBLANK}", name="ck_evidence_record_title_nonblank"),
        CheckConstraint(f"summary {_NONBLANK}", name="ck_evidence_record_summary_nonblank"),
        CheckConstraint(
            r"reference_url ~ '^https://[^[\:space\:][\:cntrl\:]]+$'",
            name="ck_evidence_record_reference_url",
        ),
    )

    profile_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str | None] = mapped_column(String(4000))
    reference_url: Mapped[str | None] = mapped_column(String(2048))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class FactEvidence(Base):
    __tablename__ = "fact_evidence"
    __table_args__ = (
        PrimaryKeyConstraint("fact_id", "evidence_id", name="pk_fact_evidence"),
        ForeignKeyConstraint(
            ["fact_id", "owner_user_id"],
            ["candidate_fact.id", "candidate_fact.owner_user_id"],
            name="fk_fact_evidence_fact_owner",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["evidence_id", "owner_user_id"],
            ["evidence_record.id", "evidence_record.owner_user_id"],
            name="fk_fact_evidence_evidence_owner",
            ondelete="RESTRICT",
        ),
    )

    fact_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    evidence_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ExternalIdentity(Base):
    __tablename__ = "external_identity"
    __table_args__ = (
        UniqueConstraint("issuer", "subject", name="uq_external_identity_issuer_subject"),
        Index("ix_external_identity_user_id", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("app_user.id", ondelete="RESTRICT"), nullable=False
    )
    issuer: Mapped[str] = mapped_column(Text, nullable=False)
    subject: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class AppSession(Base):
    __tablename__ = "app_session"
    __table_args__ = (
        CheckConstraint(
            "octet_length(token_digest) = 32", name="ck_app_session_token_digest_length"
        ),
        CheckConstraint("octet_length(csrf_digest) = 32", name="ck_app_session_csrf_digest_length"),
        CheckConstraint(
            "idle_expires_at <= absolute_expires_at",
            name="ck_app_session_idle_before_absolute",
        ),
        Index("ix_app_session_user_revoked", "user_id", "revoked_at"),
        Index("ix_app_session_expiry", "idle_expires_at", "absolute_expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("app_user.id", ondelete="RESTRICT"), nullable=False
    )
    token_digest: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False, unique=True)
    csrf_digest: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    idle_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    absolute_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OidcLoginTransaction(Base):
    __tablename__ = "oidc_login_transaction"
    __table_args__ = (
        CheckConstraint(
            "octet_length(state_digest) = 32", name="ck_oidc_transaction_state_digest_length"
        ),
        CheckConstraint(
            "octet_length(browser_binding_digest) = 32",
            name="ck_oidc_transaction_binding_digest_length",
        ),
        Index("ix_oidc_login_transaction_expires_at", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    state_digest: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False, unique=True)
    browser_binding_digest: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    encrypted_session_data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    return_path: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AuthRateLimitWindow(Base):
    __tablename__ = "auth_rate_limit_window"
    __table_args__ = (
        CheckConstraint("octet_length(key_digest) = 32", name="ck_auth_rate_limit_key_length"),
        CheckConstraint("request_count > 0", name="ck_auth_rate_limit_positive_count"),
        Index("ix_auth_rate_limit_window_expires_at", "expires_at"),
    )

    key_digest: Mapped[bytes] = mapped_column(LargeBinary(32), primary_key=True)
    window_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    request_count: Mapped[int] = mapped_column(Integer, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
