"use strict";

document.addEventListener("DOMContentLoaded", () => {
    const tbody = document.getElementById("cow-rows");

    if (!tbody) {
        return;
    }

    const rows = Array.from(tbody.querySelectorAll(".cow-row"));
    const search = document.getElementById("cow-search");
    const health = document.getElementById("health-filter");
    const quality = document.getElementById("quality-filter");
    const sort = document.getElementById("sort-order");
    const count = document.getElementById("visible-count");
    const empty = document.getElementById("empty-results");

    function numericValue(row, field) {
        const value = row.dataset[field];
        return value === "" || value === undefined
            ? -Infinity
            : Number(value);
    }

    function compareRows(a, b) {
        const field = sort.value;

        if (field !== "name") {
            const first = numericValue(a, field);
            const second = numericValue(b, field);

            if (first !== second) {
                return first > second ? -1 : 1;
            }
        }

        return a.dataset.name.localeCompare(b.dataset.name)
            || a.dataset.id.localeCompare(b.dataset.id);
    }

    function updateTable() {
        const query = search.value.trim().toLowerCase();
        let visible = 0;

        rows.sort(compareRows);

        for (const row of rows) {
            const matchesSearch =
                row.dataset.name.toLowerCase().includes(query)
                || row.dataset.id.toLowerCase().includes(query);

            const matchesHealth =
                health.value === "all"
                || row.dataset.health === health.value;

            const matchesQuality =
                quality.value === "all"
                || row.dataset.quality === quality.value;

            const matches =
                matchesSearch && matchesHealth && matchesQuality;

            row.hidden = !matches;

            if (matches) {
                visible += 1;
            }

            tbody.appendChild(row);
        }

        count.textContent = `${visible} of ${rows.length} cows`;
        empty.hidden = visible !== 0;
    }

    search.addEventListener("input", updateTable);
    health.addEventListener("change", updateTable);
    quality.addEventListener("change", updateTable);
    sort.addEventListener("change", updateTable);

    updateTable();
});
