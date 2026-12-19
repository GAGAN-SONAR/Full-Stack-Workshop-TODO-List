import os
import tempfile
import unittest
from datetime import datetime

from todoapp import create_app, db
from todoapp.models import RecurringRule, Task
from todoapp.routes import time_greeting


class FlowlistTestCase(unittest.TestCase):
    def test_time_greeting_changes_by_hour(self):
        self.assertEqual(time_greeting(datetime(2026, 12, 18, 9)), "Good morning")
        self.assertEqual(time_greeting(datetime(2026, 12, 18, 14)), "Good afternoon")
        self.assertEqual(time_greeting(datetime(2026, 12, 18, 19)), "Good evening")
    def setUp(self):
        handle, self.database_path = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        self.app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///" + self.database_path,
            "SECRET_KEY": "test",
        })
        self.client = self.app.test_client()
        self.context = self.app.app_context()
        self.context.push()

    def tearDown(self):
        db.session.remove()
        db.engine.dispose()
        self.context.pop()
        if os.path.exists(self.database_path):
            os.remove(self.database_path)

    def test_dashboard_and_task_crud(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)

        response = self.client.post("/tasks", data={
            "title": "Write tests",
            "description": "Cover task creation",
            "due_at": "2026-12-18T10:30",
            "priority": "High",
            "status": "Pending",
            "estimated_minutes": "45",
            "tags": "testing,work",
        })
        self.assertEqual(response.status_code, 302)
        task = Task.query.filter_by(title="Write tests").first()
        self.assertIsNotNone(task)
        self.assertEqual(task.description, "Cover task creation")

        response = self.client.post("/tasks/%d" % task.id, data={
            "title": "Write better tests",
            "description": "Updated",
            "due_at": "2026-12-19T10:30",
            "priority": "Urgent",
            "status": "In Progress",
            "estimated_minutes": "60",
            "tags": "testing",
        })
        self.assertEqual(response.status_code, 302)
        db.session.refresh(task)
        self.assertEqual(task.title, "Write better tests")
        self.assertEqual(task.priority, "Urgent")

        response = self.client.post("/tasks/%d/delete" % task.id)
        self.assertEqual(response.status_code, 302)
        self.assertIsNone(db.session.get(Task, task.id))

    def test_recurring_task_generates_next_occurrence_once(self):
        response = self.client.post("/tasks", data={
            "title": "Daily review",
            "description": "",
            "due_at": "2026-12-18T09:00",
            "priority": "Medium",
            "status": "Pending",
            "recurrence": "daily",
        })
        self.assertEqual(response.status_code, 302)
        task = Task.query.filter_by(title="Daily review").first()
        self.assertIsNotNone(task.recurring_rule)

        self.client.post("/tasks/%d/toggle" % task.id)
        next_task = Task.query.filter(Task.id != task.id, Task.title == "Daily review").first()
        self.assertIsNotNone(next_task)
        self.assertEqual(next_task.status, "Pending")
        self.assertEqual(next_task.due_at.day, 19)

        self.client.post("/tasks/%d/toggle" % task.id)
        count = Task.query.filter_by(title="Daily review").count()
        self.assertEqual(count, 2)

    def test_calendar_filters_and_exports(self):
        self.assertEqual(self.client.get("/calendar").status_code, 200)
        self.assertEqual(self.client.get("/tasks?q=missing").status_code, 200)
        self.assertEqual(self.client.get("/settings/export/csv").status_code, 200)
        self.assertEqual(self.client.get("/settings/export/json").status_code, 200)

    def test_projects_categories_and_subtasks(self):
        response = self.client.post("/projects", data={"name": "Website", "color": "#6c63ff"})
        self.assertEqual(response.status_code, 302)
        response = self.client.post("/categories", data={"name": "Work", "color": "#20c997"})
        self.assertEqual(response.status_code, 302)
        response = self.client.post("/tasks", data={"title": "Build page", "status": "Pending", "subtask": "Header"})
        self.assertEqual(response.status_code, 302)
        task = Task.query.filter_by(title="Build page").first()
        self.assertEqual(len(task.subtasks), 1)


if __name__ == "__main__":
    unittest.main()
