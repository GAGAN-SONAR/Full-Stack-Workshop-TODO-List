(function () {
    const root = document.documentElement;
    const storedTheme = localStorage.getItem("flowlist-theme");
    if (storedTheme) root.dataset.theme = storedTheme;

    const themeToggle = document.getElementById("themeToggle");
    if (themeToggle) {
        themeToggle.addEventListener("click", function () {
            const theme = root.dataset.theme === "dark" ? "light" : "dark";
            root.dataset.theme = theme;
            localStorage.setItem("flowlist-theme", theme);
            themeToggle.innerHTML = theme === "dark" ? '<i class="bi bi-sun"></i>' : '<i class="bi bi-moon-stars"></i>';
        });
    }

    const mobileMenu = document.getElementById("mobileMenu");
    const sidebar = document.getElementById("sidebar");
    if (mobileMenu && sidebar) {
        mobileMenu.addEventListener("click", () => sidebar.classList.toggle("open"));
    }

    const subtaskFields = document.getElementById("subtaskFields");
    const addSubtask = document.getElementById("addSubtaskField");
    if (addSubtask && subtaskFields) {
        addSubtask.addEventListener("click", function () {
            const row = document.createElement("div");
            row.className = "subtask-row";
            row.innerHTML = '<input name="subtask" maxlength="200" placeholder="Subtask title"><button type="button" class="icon-button remove-subtask"><i class="bi bi-x"></i></button>';
            subtaskFields.appendChild(row);
        });
        subtaskFields.addEventListener("click", function (event) {
            const button = event.target.closest(".remove-subtask");
            if (button) button.closest(".subtask-row").remove();
        });
    }

    document.querySelectorAll(".edit-task").forEach(function (button) {
        button.addEventListener("click", function () {
            const form = document.getElementById("taskForm");
            form.action = "/tasks/" + button.dataset.taskId;
            form.querySelector("input[name='title']").value = button.dataset.title || "";
            form.querySelector("textarea[name='description']").value = button.dataset.description || "";
            form.querySelector("input[name='due_at']").value = button.dataset.due || "";
            form.querySelector("select[name='priority']").value = button.dataset.priority || "Medium";
            form.querySelector("select[name='status']").value = button.dataset.status || "Pending";
            form.querySelector("select[name='project_id']").value = button.dataset.project || "";
            form.querySelector("select[name='category_id']").value = button.dataset.category || "";
            form.querySelector("input[name='estimated_minutes']").value = button.dataset.estimate || "0";
            form.querySelector("input[name='tags']").value = button.dataset.tags || "";
            form.querySelector("input[name='is_important']").checked = button.dataset.important === "1";
            document.getElementById("taskModalLabel").textContent = "Edit task";
            form.querySelector(".modal-footer button[type='submit']").innerHTML = '<i class="bi bi-check-lg"></i>Save changes';
            subtaskFields.innerHTML = "";
            new bootstrap.Modal(document.getElementById("taskModal")).show();
        });
    });

    const taskModal = document.getElementById("taskModal");
    if (taskModal) {
        taskModal.addEventListener("hidden.bs.modal", function () {
            const form = document.getElementById("taskForm");
            form.action = "/tasks";
            form.reset();
            subtaskFields.innerHTML = "";
            document.getElementById("taskModalLabel").textContent = "Create a task";
            form.querySelector(".modal-footer button[type='submit']").innerHTML = '<i class="bi bi-plus-lg"></i>Create task';
        });
    }

    const selectAll = document.getElementById("selectAll");
    if (selectAll) {
        selectAll.addEventListener("change", function () {
            document.querySelectorAll(".bulk-check").forEach(check => { check.checked = selectAll.checked; });
        });
    }

    document.querySelectorAll(".delete-form").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            event.preventDefault();
            const modal = new bootstrap.Modal(document.getElementById("confirmModal"));
            document.getElementById("confirmDelete").onclick = function () {
                form.submit();
            };
            modal.show();
        });
    });
    document.querySelectorAll(".confirm-delete").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            event.preventDefault();
            const modal = new bootstrap.Modal(document.getElementById("confirmModal"));
            document.getElementById("confirmDelete").onclick = function () { form.submit(); };
            modal.show();
        });
    });
    document.querySelectorAll(".edit-category-form").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            event.preventDefault();
            const nameInput = form.querySelector("input[name='name']");
            const name = window.prompt("Category name", nameInput.value);
            if (name && name.trim()) {
                nameInput.value = name.trim();
                form.submit();
            }
        });
    });
    document.querySelectorAll(".edit-project-form").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            event.preventDefault();
            const nameInput = form.querySelector("input[name='name']");
            const name = window.prompt("Project name", nameInput.value);
            if (name && name.trim()) {
                nameInput.value = name.trim();
                form.submit();
            }
        });
    });

    const chart = document.getElementById("barChart");
    if (chart) {
        const values = JSON.parse(chart.dataset.values || "[]");
        const labels = JSON.parse(chart.dataset.labels || "[]");
        const max = Math.max(...values, 1);
        chart.innerHTML = values.map(function (value, index) {
            const height = Math.max(5, Math.round((value / max) * 120));
            return '<div class="bar-column"><div class="bar" style="height:' + height + 'px"></div><span>' + labels[index] + '</span></div>';
        }).join("");
    }
})();
