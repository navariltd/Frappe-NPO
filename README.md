# Frappe NPO

Frappe NPO is an ERPNext app for non-profit organisations. It replaces Frappe Non Profit (`non_profit`) and Frappe Changemakers (`changemakers`) with one app covering membership, donations, grants, volunteers, chapters, beneficiaries, cases and disbursements.

## Requirements

- Frappe and ERPNext, version-16
- Python 3.14

Optional:

- [Marley Healthcare](https://github.com/earthians/marley) or [Healthcare](https://github.com/frappe/health): adds Medical Officer, Symptoms, Diagnosis and Drug Prescription to Medical Case Sheet.
- [Education](https://github.com/frappe/education): adds Program to Case.

These fields are created when the app that provides their DocTypes is installed, and on every migrate.

## Installation

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app https://github.com/navariltd/frappe-npo --branch version-16
bench --site $SITE install-app frappe_npo
```

## Migrating from non_profit and changemakers

When `non_profit` or `changemakers` is installed on the site, `install-app frappe_npo` takes their data over in place:

- Records stay in their existing tables; Frappe NPO uses the same DocTypes.
- Changemakers User Profile is renamed to Beneficiary User Profile.
- Non Profit Settings and Changemakers Settings values are copied into Frappe NPO Settings.
- Designation goes back to ERPNext.
- `non_profit` and `changemakers` are removed from the site's installed apps.

No tables are dropped. On the next migrate, Frappe deletes the DocType records the old apps left behind; their tables and rows stay in the database.

Steps:

1. Back up the site: `bench --site $SITE backup --with-files`.
2. Move the site to a version-16 bench that has `frappe_npo`, with `non_profit` and `changemakers` still on the bench, and migrate it: `bench --site $SITE migrate`.
3. Install Frappe NPO: `bench --site $SITE install-app frappe_npo`.
4. Migrate again: `bench --site $SITE migrate`.

Never run `uninstall-app non_profit` or `uninstall-app changemakers` while they are still installed on the site: it deletes their DocTypes and the data in them. After step 3 they are no longer installed, and `bench --site $SITE uninstall-app non_profit --dry-run` reports that.

Not carried over:

- Salary Project Allocation and the project-wise payroll reports exist only in `non_profit` version-15. Their tables stay in the database, but there is no form or report for them.
- Allocate to Budget and the Donation Budget Allocation report were removed in 16.0.1. Rows in the old Donation Allocation Item table stay in the database but are not shown.

## Documentation

A user guide (for staff, not developers) is in [`frappe_npo/docs/user-guide`](frappe_npo/docs/user-guide/README.md).

## Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/frappe_npo
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier

## License

agpl-3.0
