document.addEventListener("DOMContentLoaded", function () {

    // 1. FORM VALIDATION
    const forms = document.querySelectorAll("form");

    forms.forEach(function (form) {

        form.addEventListener("submit", function (event) {

            const inputs = form.querySelectorAll(
                "input[required], select[required], textarea[required]"
            );

            let isValid = true;

            inputs.forEach(function (input) {

                if (!input.value.trim()) {
                    isValid = false;
                    input.style.border = "1px solid red";
                } else {
                    input.style.border = "";
                }

            });

            if (!isValid) {
                event.preventDefault();
                alert("Please fill all required fields!");
            }

        });

    });


    // 2. SEARCH TABLE
    const searchInputs = document.querySelectorAll(".table-search");

    searchInputs.forEach(function (searchInput) {

        searchInput.addEventListener("input", function () {

            const table = document.querySelector(
                searchInput.dataset.table || "table"
            );

            if (!table) return;

            const rows = table.querySelectorAll("tbody tr");
            const searchText = searchInput.value.toLowerCase();

            rows.forEach(function (row) {

                row.style.display = row.textContent
                    .toLowerCase()
                    .includes(searchText) ? "" : "none";

            });

        });

    });


    // 3. CONFIRM DELETE
    const deleteLinks = document.querySelectorAll(".delete-confirm");

    deleteLinks.forEach(function (link) {

        link.addEventListener("click", function (event) {

            const confirmed = confirm(
                "Are you sure you want to delete this record?"
            );

            if (!confirmed) {
                event.preventDefault();
            }

        });

    });

});
