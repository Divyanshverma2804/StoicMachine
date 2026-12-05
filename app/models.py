"""
models.py — SQLAlchemy models + DB init
"""
from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String,
    Text, DateTime, Boolean, Enum as SAEnum
)
from sqlalchemy.orm import declarative_base, sessionmaker
import enum, os, logging

DB_PATH = os.environ.get("DB_PATH", "data/reelforge.db")
engine  = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
Session = sessionmaker(bind=engine)
Base    = declarative_base()


class JobStatus(str, enum.Enum):
    pending   = "pending"
    rendering = "rendering"
    rendered  = "rendered"
    uploading = "uploading"
    done      = "done"
    failed    = "failed"


class ReelJob(Base):
    __tablename__ = "reel_jobs"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    batch_id      = Column(String(64), nullable=False, index=True)
    reel_name     = Column(String(256), nullable=False)
    script        = Column(Text, nullable=False)
    sections_json = Column(Text, nullable=True)   # JSON string of sections dict

    status        = Column(SAEnum(JobStatus), default=JobStatus.pending, nullable=False)
    upload_time   = Column(DateTime, nullable=True)   # scheduled YT upload time
    output_path   = Column(String(512), nullable=True)

    yt_video_id   = Column(String(64), nullable=True)
    error_msg     = Column(Text, nullable=True)
    retry_count   = Column(Integer, default=0)

    category      = Column(String(64), nullable=True, default="uncategorized")
    views         = Column(Integer, nullable=True, default=0)
    series_id     = Column(Integer, nullable=True, default=None)      # Series.id (recurring format)
    series_no     = Column(Integer, nullable=True, default=None)      # number inside the series, set at render
    likes         = Column(Integer, nullable=True, default=None)
    comments      = Column(Integer, nullable=True, default=None)
    privacy       = Column(String(16), nullable=True, default=None)  # None = use YT_PRIVACY env
    voice         = Column(String(128), nullable=True, default=None)  # voice filename e.g. voice_ref_cilian_murphy.wav
    source        = Column(String(16), nullable=True, default="manual")  # "manual" | "autopilot" (LLM-generated, needs review)
    template_id   = Column(Integer, nullable=True, default=None)      # ReelTemplate.id; None = the default template
    render_meta   = Column(Text, nullable=True)                       # JSON: what the last render used (template, images, timings)
    ab_group      = Column(String(16), nullable=True, index=True)     # versions of one script waiting for a winner
    variant       = Column(String(1), nullable=True)                  # "A", "B", … inside ab_group

    created_at    = Column(DateTime, default=datetime.utcnow)
    updated_at    = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    @property
    def needs_review(self) -> bool:
        """Autopilot reels wait for a human decision: scheduling one (or uploading
        it now) approves it, deleting it rejects it."""
        return (
            (self.source or "manual") == "autopilot"
            and self.upload_time is None
            and self.status not in (JobStatus.uploading, JobStatus.done)
        )

    def as_dict(self):
        return {
            "id":           self.id,
            "batch_id":     self.batch_id,
            "reel_name":    self.reel_name,
            "script":       self.script,
            "status":       self.status.value,   # emit plain string e.g. 'rendered', not 'JobStatus.rendered'
            "upload_time":  self.upload_time.isoformat() if self.upload_time else None,
            "output_path":  self.output_path,
            "yt_video_id":  self.yt_video_id,
            "error_msg":    self.error_msg,
            "retry_count":  self.retry_count,
            "category":     self.category or "uncategorized",
            "views":        self.views or 0,
            "series_id":    self.series_id,
            "series_no":    self.series_no,
            "likes":        self.likes,
            "comments":     self.comments,
            "privacy":      self.privacy or None,
            "voice":        self.voice or None,
            "source":       self.source or "manual",
            "needs_review": self.needs_review,
            "template_id":  self.template_id,
            "render_meta":  _json_or_none(self.render_meta),
            "ab_group":     self.ab_group,
            "variant":      self.variant,
            "created_at":   self.created_at.isoformat() if self.created_at else None,
        }


def _json_or_none(raw):
    import json
    try:
        return json.loads(raw) if raw else None
    except ValueError:
        return None


class ReelTemplate(Base):
    """A named set of render settings (voice, music, captions, visuals, outro).
    settings_json holds only what differs from the defaults in reel_templates.py."""
    __tablename__ = "reel_templates"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    name          = Column(String(80), nullable=False, unique=True)
    settings_json = Column(Text, nullable=False, default="{}")
    notes         = Column(Text, nullable=True)
    is_default    = Column(Boolean, nullable=False, default=False)
    created_at    = Column(DateTime, default=datetime.utcnow)
    updated_at    = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def as_dict(self):
        return {
            "id":         self.id,
            "name":       self.name,
            "overrides":  _json_or_none(self.settings_json) or {},
            "notes":      self.notes or "",
            "is_default": bool(self.is_default),
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Series(Base):
    """A recurring format, e.g. "The Silenor Code": numbered reels viewers come back for."""
    __tablename__ = "series"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    name         = Column(String(80), nullable=False, unique=True)
    about        = Column(Text, nullable=True)                 # what each reel in it is (for autopilot)
    title_format = Column(String(120), nullable=False, default="{series} No. {n}: {hook}")
    label        = Column(String(60), nullable=True)           # on-screen tag; empty = no label
    start_at     = Column(Integer, nullable=False, default=1)  # first number (continue an older series)
    autopilot    = Column(Boolean, nullable=False, default=True)
    active       = Column(Boolean, nullable=False, default=True)
    created_at   = Column(DateTime, default=datetime.utcnow)

    def as_dict(self):
        return {
            "id": self.id, "name": self.name, "about": self.about or "",
            "title_format": self.title_format, "label": self.label or "",
            "start_at": self.start_at, "autopilot": bool(self.autopilot), "active": bool(self.active),
        }


class AppSetting(Base):
    """Small key → JSON value store for settings edited in the portal (e.g. channel)."""
    __tablename__ = "app_settings"

    key        = Column(String(64), primary_key=True)
    value_json = Column(Text, nullable=False, default="{}")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Digest(Base):
    """A weekly digest: what worked on the channel and what to do next (see digest.py)."""
    __tablename__ = "digests"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    data_json  = Column(Text, nullable=False, default="{}")


class ViewerComment(Base):
    """A top-level YouTube comment on one of our videos (see audience.py). No author is kept."""
    __tablename__ = "viewer_comments"

    id           = Column(String(64), primary_key=True)      # YouTube comment thread id
    video_id     = Column(String(64), nullable=False, index=True)
    video_title  = Column(String(256), nullable=True)
    job_id       = Column(Integer, nullable=True)
    text         = Column(Text, nullable=False)
    likes        = Column(Integer, nullable=False, default=0)
    replies      = Column(Integer, nullable=False, default=0)
    published_at = Column(DateTime, nullable=True, index=True)
    kind         = Column(String(16), nullable=False, default="other")   # question|struggle|request|resonance|other|spam
    status       = Column(String(16), nullable=False, default="new")     # new|used|hidden
    fetched_at   = Column(DateTime, default=datetime.utcnow)

    def as_dict(self) -> dict:
        return {"id": self.id, "video_id": self.video_id, "video_title": self.video_title, "job_id": self.job_id,
                "text": self.text, "likes": self.likes, "replies": self.replies,
                "published_at": self.published_at.isoformat() + "Z" if self.published_at else None,
                "kind": self.kind, "status": self.status}


class ReelDraft(Base):
    """Reel Diary — stores scripts as persistent notes (drafts or auto-saved posted reels)."""
    __tablename__ = "diary_drafts"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    title       = Column(String(256), nullable=False)           # reel name / user-given title
    content     = Column(Text, nullable=False)                  # the full content.md script text
    source      = Column(String(16), default="draft")           # "draft" | "posted"
    reel_job_id = Column(Integer, nullable=True)                # links to ReelJob.id if source=posted
    tag         = Column(String(64), nullable=True)             # optional colour tag / category

    created_at  = Column(DateTime, default=datetime.utcnow)
    updated_at  = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def as_dict(self):
        return {
            "id":          self.id,
            "title":       self.title,
            "content":     self.content,
            "source":      self.source,
            "reel_job_id": self.reel_job_id,
            "tag":         self.tag,
            "created_at":  self.created_at.isoformat() if self.created_at else None,
            "updated_at":  self.updated_at.isoformat() if self.updated_at else None,
        }


class PushSubscription(Base):
    """A browser/PWA that asked for push notifications (one row per device)."""
    __tablename__ = "push_subscriptions"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    endpoint    = Column(String(1024), nullable=False, unique=True)
    p256dh      = Column(String(256), nullable=False)
    auth        = Column(String(256), nullable=False)
    user_agent  = Column(String(256), nullable=True)
    created_at  = Column(DateTime, default=datetime.utcnow)

    def info(self) -> dict:
        return {"endpoint": self.endpoint, "keys": {"p256dh": self.p256dh, "auth": self.auth}}


def init_db():
    Base.metadata.create_all(engine)
    # Safe migration: add new columns to existing databases that lack them
    _log = logging.getLogger("models")
    try:
        with engine.connect() as conn:
            from sqlalchemy import text
            result    = conn.execute(text("PRAGMA table_info(reel_jobs)"))
            col_names = [row[1] for row in result]
            for col_def in [
                ("category", "VARCHAR(64) DEFAULT 'uncategorized'"),
                ("views",    "INTEGER DEFAULT 0"),
                ("privacy",  "VARCHAR(16) DEFAULT NULL"),
                ("voice",    "VARCHAR(128) DEFAULT NULL"),
                ("source",   "VARCHAR(16) DEFAULT 'manual'"),
                ("template_id", "INTEGER DEFAULT NULL"),
                ("render_meta", "TEXT DEFAULT NULL"),
                ("ab_group", "VARCHAR(16) DEFAULT NULL"),
                ("variant", "VARCHAR(1) DEFAULT NULL"),
                ("likes", "INTEGER DEFAULT NULL"),
                ("series_id", "INTEGER DEFAULT NULL"),
                ("series_no", "INTEGER DEFAULT NULL"),
                ("comments", "INTEGER DEFAULT NULL"),
            ]:
                col_name, col_spec = col_def
                if col_name not in col_names:
                    conn.execute(
                        text(f"ALTER TABLE reel_jobs ADD COLUMN {col_name} {col_spec}")
                    )
                    conn.commit()
                    _log.info(f"Migration: added '{col_name}' column to reel_jobs")
    except Exception as exc:
        _log.warning(f"Column migration skipped: {exc}")
