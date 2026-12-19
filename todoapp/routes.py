import csv
import io
import json
import os
import shutil
import sqlite3
from datetime import date, datetime, timedelta
from calendar import monthrange

from flask import (
    Blueprint, Response, flash, jsonify, redirect, render_template,
    request, send_file, url_for,
)
from sqlalchemy import case, or_

from . import db
from .models import Category, Project, RecurringRule, Setting, Subtask, Tag, Task


main_bp = Blueprint("main", __name__)
tasks_bp = Blueprint("tasks", __name__, url_prefix="/tasks")
projects_bp = Blueprint("projects", __name__)
settings_bp = Blueprint("settings", __name__)

VALID_PRIORITIES = {"Low", "Medium", "High", "Urgent"}
VALID_STATUSES = {"Pending", "In Progress", "Completed"}


def setting_value(key, default=""):
    setting = db.session.get(Setting, key)
    return setting.value if setting else default


def time_greeting(now=None):
    current = now or datetime.now()
    if current.hour < 12:
        return "Good morning"
    if current.hour < 18:
        return "Good afternoon"
    return "Good evening"


def parse_due(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def apply_task_filters(query):
    search = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    priority = request.args.get("priority", "").strip()
    category_id = request.args.get("category", "").strip()
    project_id = request.args.get("project", "").strip()
    date_filter = request.args.get("date", "").strip()
    sort = request.args.get("sort", "due")

    if search:
        query = query.outerjoin(Task.tags).filter(
            or_(Task.title.ilike(f"%{search}%"), Task.description.ilike(f"%{search}%"), Tag.name.ilike(f"%{search}%"))
        )
    if status:
        query = query.filter(Task.status == status)
    if priority:
        query = query.filter(Task.priority == priority)
    if category_id:
        query = query.filter(Task.category_id == int(category_id))
    if project_id:
        query = query.filter(Task.project_id == int(project_id))
    if date_filter == "today":
        today = date.today()
        query = query.filter(Task.due_at >= datetime.combine(today, datetime.min.time()),
                             Task.due_at < datetime.combine(today + timedelta(days=1), datetime.min.time()))
    elif date_filter == "upcoming":
        query = query.filter(Task.due_at >= datetime.now(), Task.status != "Completed")
    elif date_filter == "overdue":
        query = query.filter(Task.due_at < datetime.now(), Task.status != "Completed")
    elif date_filter == "completed":
        query = query.filter(Task.status == "Completed")
    elif date_filter == "important":
        query = query.filter(Task.is_important.is_(True))

    if sort == "priority":
        priority_order = case(
            (Task.priority == "Urgent", 1),
            (Task.priority == "High", 2),
            (Task.priority == "Medium", 3),
            (Task.priority == "Low", 4),
            else_=5,
        )
        query = query.order_by(priority_order, Task.due_at.asc())
    elif sort == "created":
        query = query.order_by(Task.created_at.desc())
    else:
        query = query.order_by(Task.due_at.asc().nulls_last(), Task.created_at.desc())
    return query.distinct()


def dashboard_context(view="dashboard"):
    now = datetime.now()
    today = date.today()
    all_tasks = Task.query
    today_tasks = all_tasks.filter(
        Task.due_at >= datetime.combine(today, datetime.min.time()),
        Task.due_at < datetime.combine(today + timedelta(days=1), datetime.min.time()),
    ).count()
    overdue = all_tasks.filter(Task.due_at < now, Task.status != "Completed").count()
    total = Task.query.count()
    completed = Task.query.filter_by(status="Completed").count()
    in_progress = Task.query.filter_by(status="In Progress").count()
    pending = Task.query.filter_by(status="Pending").count()
    percentage = round((completed / total * 100) if total else 0)

    stats = {
        "total": total, "completed": completed, "pending": pending,
        "in_progress": in_progress, "overdue": overdue,
        "today": today_tasks, "percentage": percentage,
    }

    week_labels = []
    week_values = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        start = datetime.combine(day, datetime.min.time())
        end = start + timedelta(days=1)
        count = Task.query.filter(Task.completed_at >= start, Task.completed_at < end).count()
        week_labels.append(day.strftime("%a"))
        week_values.append(count)

    today_label = today.strftime(setting_value("date_format", "%b %d, %Y"))
    return {
        "stats": stats,
        "greeting": time_greeting(now),
        "profile_name": "Gagan G Sonar",
        "profile_initials": "GS",
        "projects": Project.query.order_by(Project.name).all(),
        "categories": Category.query.order_by(Category.name).all(),
        "tags": Tag.query.order_by(Tag.name).all(),
        "week_labels": week_labels,
        "week_values": week_values,
        "today_label": today_label,
        "active_view": view,
        "theme": setting_value("theme", "light"),
        "date_format": setting_value("date_format", "%b %d, %Y"),
    }


@main_bp.route("/")
def dashboard():
    context = dashboard_context()
    context.update({
        "tasks": Task.query.filter(Task.status != "Completed").order_by(Task.due_at.asc().nulls_last()).limit(8).all(),
        "today_tasks": Task.query.filter(
            Task.due_at >= datetime.combine(date.today(), datetime.min.time()),
            Task.due_at < datetime.combine(date.today() + timedelta(days=1), datetime.min.time()),
        ).order_by(Task.priority).all(),
        "overdue_tasks": Task.query.filter(Task.due_at < datetime.now(), Task.status != "Completed").order_by(Task.due_at).limit(5).all(),
        "recent_completed": Task.query.filter_by(status="Completed").order_by(Task.completed_at.desc()).limit(5).all(),
    })
    return render_template("dashboard.html", **context)


@main_bp.route("/tasks")
def task_list():
    query = apply_task_filters(Task.query)
    context = dashboard_context(request.args.get("date", "all"))
    context["tasks"] = query.all()
    context["active_view"] = "tasks"
    return render_template("tasks.html", **context)


@main_bp.route("/today")
def today():
    today = date.today()
    context = dashboard_context("today")
    context["tasks"] = Task.query.filter(
        Task.due_at >= datetime.combine(today, datetime.min.time()),
        Task.due_at < datetime.combine(today + timedelta(days=1), datetime.min.time()),
    ).order_by(Task.due_at).all()
    context["page_title"] = "Today"
    return render_template("tasks.html", **context)


@main_bp.route("/upcoming")
def upcoming():
    context = dashboard_context("upcoming")
    context["tasks"] = Task.query.filter(Task.due_at >= datetime.now(), Task.status != "Completed").order_by(Task.due_at).all()
    context["page_title"] = "Upcoming"
    return render_template("tasks.html", **context)


@main_bp.route("/completed")
def completed():
    context = dashboard_context("completed")
    context["tasks"] = Task.query.filter_by(status="Completed").order_by(Task.completed_at.desc()).all()
    context["page_title"] = "Completed"
    return render_template("tasks.html", **context)


@main_bp.route("/important")
def important():
    context = dashboard_context("important")
    context["tasks"] = Task.query.filter_by(is_important=True).order_by(Task.due_at.asc().nulls_last()).all()
    context["page_title"] = "Important"
    return render_template("tasks.html", **context)


@main_bp.route("/calendar")
def calendar():
    year = request.args.get("year", type=int, default=date.today().year)
    month = request.args.get("month", type=int, default=date.today().month)
    if month < 1:
        month = 12
        year -= 1
    if month > 12:
        month = 1
        year += 1
    context = dashboard_context("calendar")
    start = datetime(year, month, 1)
    next_month = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    end = next_month
    tasks = Task.query.filter(Task.due_at >= start, Task.due_at < end).all()
    by_day = {}
    for task in tasks:
        by_day.setdefault(task.due_at.day, []).append(task)
    first_weekday = start.weekday()
    context.update({
        "calendar_year": year, "calendar_month": month,
        "calendar_month_name": start.strftime("%B %Y"),
        "month_days": monthrange(year, month)[1],
        "first_weekday": first_weekday,
        "calendar_tasks": by_day,
    })
    return render_template("calendar.html", **context)


@tasks_bp.route("", methods=["GET", "POST"])
def create_task():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        if not title:
            flash("Task title is required.", "danger")
            return redirect(request.referrer or url_for("main.dashboard"))
        priority = request.form.get("priority", "Medium")
        status = request.form.get("status", "Pending")
        if priority not in VALID_PRIORITIES:
            priority = "Medium"
        if status not in VALID_STATUSES:
            status = "Pending"
        task = Task(
            title=title[:200],
            description=request.form.get("description", "").strip(),
            due_at=parse_due(request.form.get("due_at")),
            priority=priority,
            status=status,
            is_important=request.form.get("is_important") == "on",
            estimated_minutes=max(0, int(request.form.get("estimated_minutes") or 0)),
            project_id=request.form.get("project_id", type=int),
            category_id=request.form.get("category_id", type=int),
        )
        if status == "Completed":
            task.completed_at = datetime.now()
        db.session.add(task)
        db.session.flush()
        tag_names = [name.strip() for name in request.form.get("tags", "").split(",") if name.strip()]
        for name in tag_names:
            tag = Tag.query.filter(db.func.lower(Tag.name) == name.lower()).first()
            if not tag:
                tag = Tag(name=name[:50])
                db.session.add(tag)
            task.tags.append(tag)
        subtask_titles = request.form.getlist("subtask")
        for position, title_value in enumerate(subtask_titles):
            if title_value.strip():
                db.session.add(Subtask(task_id=task.id, title=title_value.strip()[:200], position=position))
        recurrence = request.form.get("recurrence")
        if recurrence in {"daily", "weekly", "monthly"} and task.due_at:
            db.session.add(RecurringRule(task_id=task.id, frequency=recurrence, next_due_at=task.due_at))
        db.session.commit()
        flash("Task created.", "success")
    return redirect(request.referrer or url_for("main.dashboard"))


@tasks_bp.route("/<int:task_id>", methods=["POST"])
def update_task(task_id):
    task = db.session.get(Task, task_id)
    if not task:
        return "Task not found", 404
    previous_status = task.status
    task.title = request.form.get("title", task.title).strip()[:200] or task.title
    task.description = request.form.get("description", task.description).strip()
    task.due_at = parse_due(request.form.get("due_at")) if request.form.get("due_at") else task.due_at
    priority = request.form.get("priority")
    if priority in VALID_PRIORITIES:
        task.priority = priority
    status = request.form.get("status")
    if status in VALID_STATUSES:
        task.status = status
        task.completed_at = datetime.now() if status == "Completed" else None
        if status == "Completed" and previous_status != "Completed":
            generate_next_occurrence(task)
    task.is_important = request.form.get("is_important") == "on"
    task.estimated_minutes = max(0, int(request.form.get("estimated_minutes") or 0))
    task.project_id = request.form.get("project_id", type=int)
    task.category_id = request.form.get("category_id", type=int)

    tag_names = [name.strip() for name in request.form.get("tags", "").split(",") if name.strip()]
    task.tags.clear()
    for name in tag_names:
        tag = Tag.query.filter(db.func.lower(Tag.name) == name.lower()).first()
        if not tag:
            tag = Tag(name=name[:50])
            db.session.add(tag)
        task.tags.append(tag)
    db.session.commit()
    flash("Task updated.", "success")
    return redirect(request.referrer or url_for("main.dashboard"))


@tasks_bp.route("/<int:task_id>/delete", methods=["POST", "DELETE"])
def delete_task(task_id):
    task = db.session.get(Task, task_id)
    if not task:
        return jsonify({"error": "Task not found"}), 404
    db.session.delete(task)
    db.session.commit()
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"success": True})
    flash("Task deleted.", "success")
    return redirect(request.referrer or url_for("main.dashboard"))


@tasks_bp.route("/<int:task_id>/toggle", methods=["POST"])
def toggle_task(task_id):
    task = db.session.get(Task, task_id)
    if not task:
        return jsonify({"error": "Task not found"}), 404
    if task.status == "Completed":
        task.status = "Pending"
        task.completed_at = None
    else:
        task.status = "Completed"
        task.completed_at = datetime.now()
        generate_next_occurrence(task)
    db.session.commit()
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"success": True, "status": task.status})
    return redirect(request.referrer or url_for("main.dashboard"))


def generate_next_occurrence(task):
    rule = task.recurring_rule
    if not rule or not task.due_at:
        return
    base = rule.next_due_at or task.due_at
    if rule.frequency == "daily":
        next_due = base + timedelta(days=rule.interval)
    elif rule.frequency == "weekly":
        next_due = base + timedelta(weeks=rule.interval)
    else:
        month = base.month - 1 + rule.interval
        year = base.year + month // 12
        month = month % 12 + 1
        day = min(base.day, monthrange(year, month)[1])
        next_due = base.replace(year=year, month=month, day=day)

    duplicate = Task.query.filter(
        Task.title == task.title,
        Task.due_at == next_due,
        Task.id != task.id,
    ).first()
    if duplicate:
        rule.next_due_at = next_due
        return
    next_task = Task(
        title=task.title,
        description=task.description,
        due_at=next_due,
        priority=task.priority,
        status="Pending",
        is_important=task.is_important,
        estimated_minutes=task.estimated_minutes,
        project_id=task.project_id,
        category_id=task.category_id,
    )
    next_task.tags = list(task.tags)
    db.session.add(next_task)
    db.session.flush()
    db.session.add(RecurringRule(
        task_id=next_task.id,
        frequency=rule.frequency,
        interval=rule.interval,
        next_due_at=next_due,
    ))
    rule.next_due_at = next_due


@tasks_bp.route("/<int:task_id>/subtasks", methods=["POST"])
def add_subtask(task_id):
    task = db.session.get(Task, task_id)
    if not task:
        return jsonify({"error": "Task not found"}), 404
    title = request.form.get("title", "").strip()
    if title:
        db.session.add(Subtask(task_id=task.id, title=title[:200],
                               position=len(task.subtasks)))
        db.session.commit()
    return redirect(request.referrer or url_for("main.dashboard"))


@tasks_bp.route("/subtasks/<int:subtask_id>/toggle", methods=["POST"])
def toggle_subtask(subtask_id):
    subtask = db.session.get(Subtask, subtask_id)
    if not subtask:
        return jsonify({"error": "Subtask not found"}), 404
    subtask.is_completed = not subtask.is_completed
    db.session.commit()
    return jsonify({"success": True, "completed": subtask.is_completed})


@tasks_bp.route("/bulk", methods=["POST"])
def bulk_tasks():
    ids = request.form.getlist("task_ids")
    action = request.form.get("action")
    tasks = Task.query.filter(Task.id.in_([int(value) for value in ids if value.isdigit()])).all()
    for task in tasks:
        if action == "delete":
            db.session.delete(task)
        elif action == "complete":
            task.status = "Completed"
            task.completed_at = datetime.now()
            generate_next_occurrence(task)
        elif action == "reopen":
            task.status = "Pending"
            task.completed_at = None
    db.session.commit()
    flash(f"{len(tasks)} tasks updated.", "success")
    return redirect(request.referrer or url_for("main.dashboard"))


@projects_bp.route("/projects")
def projects():
    context = dashboard_context("projects")
    return render_template("projects.html", **context)


@projects_bp.route("/projects", methods=["POST"])
def create_project():
    name = request.form.get("name", "").strip()
    if name:
        if not Project.query.filter(db.func.lower(Project.name) == name.lower()).first():
            db.session.add(Project(
                name=name[:100],
                description=request.form.get("description", "").strip(),
                color=request.form.get("color", "#6c63ff"),
            ))
            db.session.commit()
            flash("Project created.", "success")
    return redirect(request.referrer or url_for("projects.projects"))


@projects_bp.route("/projects/<int:project_id>/delete", methods=["POST"])
def delete_project(project_id):
    project = db.session.get(Project, project_id)
    if project:
        db.session.delete(project)
        db.session.commit()
    return redirect(url_for("projects.projects"))


@projects_bp.route("/projects/<int:project_id>/edit", methods=["POST"])
def edit_project(project_id):
    project = db.session.get(Project, project_id)
    if not project:
        return "Project not found", 404
    name = request.form.get("name", "").strip()
    if name:
        project.name = name[:100]
        project.description = request.form.get("description", "").strip()
        project.color = request.form.get("color", project.color)
        db.session.commit()
        flash("Project updated.", "success")
    return redirect(url_for("projects.project_detail", project_id=project.id))


@projects_bp.route("/projects/<int:project_id>")
def project_detail(project_id):
    project = db.session.get(Project, project_id)
    if not project:
        return "Project not found", 404
    context = dashboard_context("projects")
    context["project"] = project
    context["tasks"] = Task.query.filter_by(project_id=project_id).order_by(Task.due_at.asc().nulls_last()).all()
    context["page_title"] = project.name
    return render_template("tasks.html", **context)


@projects_bp.route("/categories")
def categories():
    context = dashboard_context("categories")
    return render_template("categories.html", **context)


@projects_bp.route("/categories", methods=["POST"])
def create_category():
    name = request.form.get("name", "").strip()
    if name:
        if not Category.query.filter(db.func.lower(Category.name) == name.lower()).first():
            db.session.add(Category(name=name[:100], color=request.form.get("color", "#20c997")))
            db.session.commit()
            flash("Category created.", "success")
    return redirect(url_for("projects.categories"))


@projects_bp.route("/categories/<int:category_id>/delete", methods=["POST"])
def delete_category(category_id):
    category = db.session.get(Category, category_id)
    if category:
        db.session.delete(category)
        db.session.commit()
    return redirect(url_for("projects.categories"))


@projects_bp.route("/categories/<int:category_id>/edit", methods=["POST"])
def edit_category(category_id):
    category = db.session.get(Category, category_id)
    if not category:
        return "Category not found", 404
    name = request.form.get("name", "").strip()
    if name:
        category.name = name[:100]
        category.color = request.form.get("color", category.color)
        db.session.commit()
        flash("Category updated.", "success")
    return redirect(url_for("projects.categories"))


@settings_bp.route("/settings", methods=["GET", "POST"])
def settings():
    if request.method == "POST":
        for key in ("theme", "date_format", "time_format"):
            value = request.form.get(key)
            if value is not None:
                setting = db.session.get(Setting, key) or Setting(key=key)
                setting.value = value
                db.session.add(setting)
        db.session.commit()
        flash("Settings saved.", "success")
        return redirect(url_for("settings.settings"))
    context = dashboard_context("settings")
    return render_template("settings.html", **context)


@settings_bp.route("/settings/export/<format>")
def export_tasks(format):
    tasks = Task.query.all()
    payload = [{
        "id": task.id, "title": task.title, "description": task.description,
        "due_at": task.due_at.isoformat() if task.due_at else None,
        "priority": task.priority, "status": task.status,
        "important": task.is_important, "estimated_minutes": task.estimated_minutes,
        "project": task.project.name if task.project else None,
        "category": task.category.name if task.category else None,
        "tags": [tag.name for tag in task.tags],
        "created_at": task.created_at.isoformat(),
    } for task in tasks]
    if format == "json":
        output = io.BytesIO(json.dumps(payload, indent=2).encode("utf-8"))
        return send_file(output, mimetype="application/json",
                         as_attachment=True, download_name="tasks.json")
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=payload[0].keys() if payload else [
        "id", "title", "description", "due_at", "priority", "status",
        "important", "estimated_minutes", "project", "category", "tags", "created_at",
    ])
    writer.writeheader()
    for item in payload:
        item["tags"] = ",".join(item["tags"])
        writer.writerow(item)
    output_bytes = io.BytesIO(output.getvalue().encode("utf-8"))
    return send_file(output_bytes, mimetype="text/csv",
                     as_attachment=True, download_name="tasks.csv")


@settings_bp.route("/settings/backup")
def backup_database():
    database_uri = db.engine.url.database
    if not database_uri:
        return "Database backup unavailable", 500
    backup_name = f"todo-backup-{datetime.now().strftime('%Y%m%d-%H%M%S')}.db"
    backup_path = os.path.join(db.engine.url.get_backend_name() and os.getcwd(), backup_name)
    db.session.remove()
    source = os.path.abspath(database_uri)
    if database_uri.startswith("file:"):
        source = database_uri[5:].split("?")[0]
    shutil.copy2(source, backup_path)
    return send_file(backup_path, mimetype="application/x-sqlite3",
                     as_attachment=True, download_name=backup_name)
