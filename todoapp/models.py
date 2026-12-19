from datetime import datetime, date

from sqlalchemy import event
from sqlalchemy.engine import Engine

from . import db


@event.listens_for(Engine, "connect")
def enable_sqlite_foreign_keys(connection, _connection_record):
    if connection.__class__.__module__.startswith("sqlite3"):
        connection.execute("PRAGMA foreign_keys=ON")


task_tags = db.Table(
    "task_tags",
    db.Column("task_id", db.Integer, db.ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True),
    db.Column("tag_id", db.Integer, db.ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class Project(db.Model):
    __tablename__ = "projects"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.String(500), default="")
    color = db.Column(db.String(7), default="#6c63ff")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    tasks = db.relationship("Task", back_populates="project", cascade="save-update")


class Category(db.Model):
    __tablename__ = "categories"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    color = db.Column(db.String(7), default="#20c997")
    tasks = db.relationship("Task", back_populates="category")


class Tag(db.Model):
    __tablename__ = "tags"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)
    color = db.Column(db.String(7), default="#5c7cfa")
    tasks = db.relationship("Task", secondary=task_tags, back_populates="tags")


class Task(db.Model):
    __tablename__ = "tasks"
    __table_args__ = (
        db.Index("ix_tasks_status", "status"),
        db.Index("ix_tasks_due_at", "due_at"),
        db.Index("ix_tasks_priority", "priority"),
    )
    id = db.Column(db.Integer, primary_key=True)
    legacy_source_id = db.Column(db.Integer, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    due_at = db.Column(db.DateTime)
    priority = db.Column(db.String(20), nullable=False, default="Medium")
    status = db.Column(db.String(20), nullable=False, default="Pending")
    is_important = db.Column(db.Boolean, nullable=False, default=False)
    estimated_minutes = db.Column(db.Integer, default=0)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id", ondelete="SET NULL"), index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id", ondelete="SET NULL"), index=True)
    completed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    project = db.relationship("Project", back_populates="tasks")
    category = db.relationship("Category", back_populates="tasks")
    tags = db.relationship("Tag", secondary=task_tags, back_populates="tasks")
    subtasks = db.relationship("Subtask", back_populates="task", cascade="all, delete-orphan")
    recurring_rule = db.relationship("RecurringRule", back_populates="task", uselist=False, cascade="all, delete-orphan")


class Subtask(db.Model):
    __tablename__ = "subtasks"
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    is_completed = db.Column(db.Boolean, nullable=False, default=False)
    position = db.Column(db.Integer, nullable=False, default=0)
    task = db.relationship("Task", back_populates="subtasks")


class RecurringRule(db.Model):
    __tablename__ = "recurring_rules"
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, unique=True)
    frequency = db.Column(db.String(20), nullable=False)
    interval = db.Column(db.Integer, nullable=False, default=1)
    next_due_at = db.Column(db.DateTime)
    task = db.relationship("Task", back_populates="recurring_rule")


class Setting(db.Model):
    __tablename__ = "settings"
    key = db.Column(db.String(100), primary_key=True)
    value = db.Column(db.String(500), nullable=False, default="")


def migrate_legacy_todo(db):
    """Safely copy legacy todo rows into the new tasks table and keep the source table."""
    inspector = db.inspect(db.engine)
    if "todo" not in inspector.get_table_names():
        return
    task_columns = {column["name"] for column in inspector.get_columns("tasks")}
    if "legacy_source_id" not in task_columns:
        db.session.execute(db.text("ALTER TABLE tasks ADD COLUMN legacy_source_id INTEGER"))
        db.session.commit()
    db.session.execute(db.text(
        "DELETE FROM tasks WHERE description = '__legacy_migrated__' "
        "AND legacy_source_id IS NULL"
    ))
    db.session.commit()
    legacy_count = db.session.execute(db.text("SELECT COUNT(*) FROM todo")).scalar()
    if legacy_count == 0:
        return
    rows = db.session.execute(db.text("SELECT id, title, task, due FROM todo")).fetchall()
    for row in rows:
        existing = db.session.execute(
            db.text("SELECT id FROM tasks WHERE legacy_source_id = :source_id"),
            {"source_id": row.id},
        ).first()
        if existing:
            continue
        due_at = None
        if row.due:
            try:
                due_at = datetime.strptime(str(row.due), "%Y-%m-%dT%H:%M")
            except ValueError:
                try:
                    due_at = datetime.strptime(str(row.due), "%Y-%m-%d")
                except ValueError:
                    due_at = None
        db.session.add(Task(
            title=row.title[:200],
            description=row.task or "",
            due_at=due_at,
            priority="Medium",
            status="Pending",
            legacy_source_id=row.id,
        ))
    db.session.commit()
