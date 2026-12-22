// Show a Bootstrap toast notification at the bottom-right corner
function showToast(message, type) {
    const toastEl = document.getElementById("appToast");
    const toastBody = document.getElementById("appToastBody");
    if (!toastEl || !toastBody || typeof bootstrap === "undefined") {
        return;
    }

    toastEl.className = "toast align-items-center border-0 text-white";
    if (type === "info") {
        toastEl.classList.add("bg-secondary");
    } else if (type === "danger") {
        toastEl.classList.add("bg-danger");
    } else {
        toastEl.classList.add("bg-success");
    }

    toastBody.textContent = message;
    const toast = bootstrap.Toast.getOrCreateInstance(toastEl, { delay: 3200 });
    toast.show();
}

// Recompute dashboard overdue/due-today summary badges from visible task rows
function refreshPlantFilterFlags() {
    document.querySelectorAll(".plant-col").forEach(function (cardCol) {
        const statuses = Array.from(cardCol.querySelectorAll(".task-status-badge")).map(function (b) {
            return b.getAttribute("data-status");
        });
        cardCol.setAttribute("data-has-overdue", statuses.includes("overdue") ? "true" : "false");
        cardCol.setAttribute("data-has-due-today", statuses.includes("due_today") ? "true" : "false");
    });
}

document.addEventListener("DOMContentLoaded", function () {
    // 1. Dark mode toggle saved in localStorage
    const darkToggle = document.getElementById("darkModeToggle");
    function updateDarkButtonLabel() {
        if (!darkToggle) return;
        const isDark = document.documentElement.getAttribute("data-theme") === "dark";
        darkToggle.textContent = isDark ? "Light Mode" : "Dark Mode";
    }
    updateDarkButtonLabel();

    if (darkToggle) {
        darkToggle.addEventListener("click", function () {
            const isDark = document.documentElement.getAttribute("data-theme") === "dark";
            if (isDark) {
                document.documentElement.removeAttribute("data-theme");
                localStorage.setItem("plant_theme", "light");
            } else {
                document.documentElement.setAttribute("data-theme", "dark");
                localStorage.setItem("plant_theme", "dark");
            }
            updateDarkButtonLabel();
        });
    }

    // 2. Ask for confirmation before submitting delete forms
    document.querySelectorAll("form[data-confirm]").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            const message = form.getAttribute("data-confirm");
            if (!confirm(message)) {
                event.preventDefault();
            }
        });
    });

    // 3. Password match check on the register form
    const registerForm = document.getElementById("registerForm");
    if (registerForm) {
        const passwordInput = document.getElementById("password");
        const confirmInput = document.getElementById("confirm_password");

        function checkPasswordMatch() {
            if (passwordInput.value !== confirmInput.value) {
                confirmInput.setCustomValidity("Passwords do not match.");
            } else {
                confirmInput.setCustomValidity("");
            }
        }
        passwordInput.addEventListener("input", checkPasswordMatch);
        confirmInput.addEventListener("input", checkPasswordMatch);
    }

    // 4. Prevent submitting required text inputs that only contain spaces
    document.querySelectorAll("input[type='text'][required]").forEach(function (input) {
        input.addEventListener("input", function () {
            if (input.value.trim() === "") {
                input.setCustomValidity("This field cannot be blank.");
            } else {
                input.setCustomValidity("");
            }
        });
    });

    // 5. Smart Care Guide auto-fill on plant_form.html
    const guidesDataEl = document.getElementById("plantGuidesData");
    const presetSelect = document.getElementById("plantPreset");
    if (guidesDataEl && presetSelect) {
        const guides = JSON.parse(guidesDataEl.textContent);
        const plantTypeInput = document.getElementById("plant_type");
        const outdoorCheckbox = document.getElementById("is_outdoor");
        const tipBox = document.getElementById("guideTipBox");
        const tipText = document.getElementById("guideTipText");
        const autoAddCheckbox = document.getElementById("auto_add_tasks");
        const wateringInput = document.getElementById("watering_days");
        const fertilizingInput = document.getElementById("fertilizing_days");
        const pruningInput = document.getElementById("pruning_days");

        function applyGuide(guideName) {
            const guide = guides[guideName];
            if (!guide) {
                tipBox.classList.add("d-none");
                return;
            }
            if (plantTypeInput) plantTypeInput.value = guideName;
            if (outdoorCheckbox) outdoorCheckbox.checked = Boolean(guide.is_outdoor);
            if (tipText && tipBox) {
                tipText.textContent = guide.sunlight_tip;
                tipBox.classList.remove("d-none");
            }
            if (wateringInput) wateringInput.value = guide.watering_days;
            if (fertilizingInput) fertilizingInput.value = guide.fertilizing_days;
            if (pruningInput) pruningInput.value = guide.pruning_days;
            if (autoAddCheckbox) autoAddCheckbox.checked = true;
        }

        presetSelect.addEventListener("change", function () {
            applyGuide(presetSelect.value);
        });

        // Show tip immediately if editing a plant whose type matches a guide
        if (presetSelect.value && guides[presetSelect.value]) {
            if (tipText && tipBox) {
                tipText.textContent = guides[presetSelect.value].sunlight_tip;
                tipBox.classList.remove("d-none");
            }
        }
    }

    // 6. Auto-fill interval_days on task_form.html when switching task type
    const taskGuideEl = document.getElementById("taskGuideData");
    const taskTypeSelect = document.getElementById("task_type");
    const intervalInput = document.getElementById("interval_days");
    if (taskGuideEl && taskTypeSelect && intervalInput) {
        const guide = JSON.parse(taskGuideEl.textContent);
        taskTypeSelect.addEventListener("change", function () {
            const selected = taskTypeSelect.value;
            if (selected === "watering") intervalInput.value = guide.watering_days;
            else if (selected === "fertilizing") intervalInput.value = guide.fertilizing_days;
            else if (selected === "pruning") intervalInput.value = guide.pruning_days;
        });
    }

    // 7. Search and filter plants on dashboard without page reload
    const searchInput = document.getElementById("plantSearch");
    const filterButtons = document.querySelectorAll(".filter-btn");
    const plantCols = document.querySelectorAll(".plant-col");
    const noResultsBox = document.getElementById("noSearchResults");
    let activeFilter = "all";

    function applySearchAndFilter() {
        if (!plantCols.length) return;
        const query = searchInput ? searchInput.value.trim().toLowerCase() : "";
        let visibleCount = 0;

        plantCols.forEach(function (col) {
            const name = col.getAttribute("data-name") || "";
            const ptype = col.getAttribute("data-type") || "";
            const location = col.getAttribute("data-location") || "";
            const isOutdoor = col.getAttribute("data-outdoor") === "true";
            const hasOverdue = col.getAttribute("data-has-overdue") === "true";
            const hasDueToday = col.getAttribute("data-has-due-today") === "true";

            const matchesText = !query || name.includes(query) || ptype.includes(query) || location.includes(query);
            let matchesFilter = true;
            if (activeFilter === "overdue") matchesFilter = hasOverdue;
            else if (activeFilter === "due_today") matchesFilter = hasDueToday;
            else if (activeFilter === "outdoor") matchesFilter = isOutdoor;
            else if (activeFilter === "indoor") matchesFilter = !isOutdoor;

            if (matchesText && matchesFilter) {
                col.classList.remove("d-none");
                visibleCount += 1;
            } else {
                col.classList.add("d-none");
            }
        });

        if (noResultsBox) {
            noResultsBox.classList.toggle("d-none", visibleCount > 0);
        }
    }

    if (searchInput) {
        searchInput.addEventListener("input", applySearchAndFilter);
    }

    filterButtons.forEach(function (btn) {
        btn.addEventListener("click", function () {
            activeFilter = btn.getAttribute("data-filter");
            filterButtons.forEach(function (b) {
                b.classList.remove("active");
            });
            btn.classList.add("active");
            applySearchAndFilter();
        });
    });

    // 8. Interactive Mark Done button without page reload
    document.querySelectorAll(".mark-done-form").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            event.preventDefault();
            const taskId = form.getAttribute("data-task-id");
            const interval = form.getAttribute("data-interval");

            fetch(form.action, {
                method: "POST",
                headers: { "X-Requested-With": "XMLHttpRequest" },
            })
                .then(function (resp) { return resp.json(); })
                .then(function (data) {
                    if (!data.ok) return;

                    // Update task badge and dates
                    const badge = document.getElementById("task-badge-" + taskId);
                    if (badge) {
                        badge.className = "badge rounded-pill task-status-badge badge-upcoming";
                        badge.setAttribute("data-status", "upcoming");
                        badge.textContent = "Upcoming";
                    }

                    const datesEl = document.getElementById("task-dates-" + taskId);
                    if (datesEl) {
                        const dayWord = interval === "1" ? "day" : "days";
                        datesEl.innerHTML =
                            "Every " + interval + " " + dayWord +
                            " &middot; Next due: <strong>" + data.next_due + "</strong>" +
                            " &middot; Last done: " + data.last_done;
                    }

                    const row = document.getElementById("task-row-" + taskId);
                    if (row) {
                        row.classList.add("task-done-flash");
                        setTimeout(function () { row.classList.remove("task-done-flash"); }, 900);
                    }

                    // Update summary counts & progress bars
                    const overdueBadge = document.getElementById("overdueBadge");
                    const overdueNum = document.getElementById("overdueCountNum");
                    if (overdueBadge && overdueNum) {
                        overdueNum.textContent = data.stats.overdue_count;
                        overdueBadge.classList.toggle("d-none", data.stats.overdue_count === 0);
                    }

                    const dueBadge = document.getElementById("dueTodayBadge");
                    const dueNum = document.getElementById("dueTodayCountNum");
                    if (dueBadge && dueNum) {
                        dueNum.textContent = data.stats.due_today_count;
                        dueBadge.classList.toggle("d-none", data.stats.due_today_count === 0);
                    }

                    const careBar = document.getElementById("careProgressBar");
                    const careLabel = document.getElementById("careProgressLabel");
                    if (careBar && careLabel) {
                        careBar.style.width = data.stats.progress_percent + "%";
                        careLabel.textContent =
                            data.stats.up_to_date_tasks + " / " + data.stats.total_tasks +
                            " (" + data.stats.progress_percent + "%)";
                    }

                    // Update rewards & virtual plant growth stage
                    const ptsEl = document.getElementById("rewardsPointsNum");
                    const streakEl = document.getElementById("rewardsStreakNum");
                    const levelBadge = document.getElementById("rewardsLevelBadge");
                    const levelBar = document.getElementById("levelProgressBar");
                    const levelLabel = document.getElementById("levelProgressLabel");
                    const stageEl = document.getElementById("virtualPlantStage");
                    const stageTip = document.getElementById("virtualPlantTip");

                    if (ptsEl) ptsEl.textContent = data.rewards.points;
                    if (streakEl) streakEl.textContent = data.rewards.streak;
                    if (levelBadge) levelBadge.textContent = "Level " + data.rewards.level + " · " + data.rewards.level_name;
                    if (levelBar) levelBar.style.width = data.rewards.level_progress + "%";
                    if (levelLabel) levelLabel.textContent = data.rewards.level_progress + "%";
                    if (stageEl) stageEl.textContent = data.rewards.stage_name;
                    if (stageTip) stageTip.textContent = data.rewards.stage_tip;

                    ["seed", "sprout", "young", "budding", "blooming"].forEach(function (key) {
                        const group = document.getElementById("stage-" + key);
                        if (group) {
                            group.classList.toggle("d-none", key !== data.rewards.stage_key);
                        }
                    });

                    refreshPlantFilterFlags();
                    applySearchAndFilter();
                    showToast(data.message, data.points_gained > 0 ? "success" : "info");
                })
                .catch(function () {
                    form.submit();
                });
        });
    });
});
