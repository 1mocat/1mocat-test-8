#!/usr/bin/env python3
"""Build organization.json from the department, employee, and project CSVs.

The organization name and founded date are not present in the CSV inputs.
They are required by orgjson/schema.json, so this processor fills the values
used for this dataset. Averages are rounded to two decimal places.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORGANIZATION_NAME = "Siu Industries"
ORGANIZATION_FOUNDED = "2005-06-15"
GENERATOR_NAME = "OrganizationDataGenerator"
GENERATOR_VERSION = "1.0"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def split_list(value: str) -> list[str]:
    if not value or not value.strip():
        return []
    return [item.strip() for item in value.split(";") if item.strip()]


def build_organization(data_dir: Path) -> tuple[dict, list[str]]:
    departments = read_csv(data_dir / "departments.csv")
    employees = read_csv(data_dir / "employees.csv")
    projects = read_csv(data_dir / "projects.csv")

    organization = {
        "name": ORGANIZATION_NAME,
        "founded": ORGANIZATION_FOUNDED,
        "departments": [],
    }
    all_skills: list[str] = []

    for dept in departments:
        department = {
            "id": dept["id"].strip(),
            "name": dept["name"].strip(),
            "budget": float(dept["budget"]),
            "employees": [],
            "projects": [],
        }

        for emp in employees:
            if emp["department_id"].strip() != department["id"]:
                continue
            skills = split_list(emp["skills"])
            all_skills.extend(skills)
            department["employees"].append(
                {
                    "id": emp["id"].strip(),
                    "name": emp["name"].strip(),
                    "position": emp["position"].strip(),
                    "skills": skills,
                    "years_of_service": int(emp["years_of_service"]),
                }
            )

        for proj in projects:
            if proj["department_id"].strip() != department["id"]:
                continue
            department["projects"].append(
                {
                    "name": proj["name"].strip(),
                    "status": proj["status"].strip(),
                    "members": split_list(proj["member_ids"]),
                    "deadline": proj["deadline"].strip(),
                }
            )

        organization["departments"].append(department)

    return organization, all_skills


def calculate_statistics(organization: dict, all_skills: list[str]) -> dict:
    departments = organization["departments"]
    budgets = [dept["budget"] for dept in departments]
    years = [
        emp["years_of_service"] for dept in departments for emp in dept["employees"]
    ]
    statuses = [
        proj["status"] for dept in departments for proj in dept["projects"]
    ]

    average_budget = sum(budgets) / len(budgets) if budgets else 0.0
    average_years = sum(years) / len(years) if years else 0.0

    return {
        "averageDepartmentBudget": round(average_budget, 2),
        "totalEmployees": sum(len(dept["employees"]) for dept in departments),
        "skillDistribution": dict(Counter(all_skills)),
        "departmentSizes": {
            dept["name"]: len(dept["employees"]) for dept in departments
        },
        "projectStatusDistribution": dict(Counter(statuses)),
        "averageYearsOfService": round(average_years, 2),
    }


def validate(instance: dict, schema_path: Path) -> None:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    try:
        import jsonschema
    except ImportError as exc:
        raise SystemExit(
            "jsonschema is required to validate organization.json. "
            "Install it with: python3 -m pip install jsonschema"
        ) from exc

    validator = jsonschema.Draft7Validator(
        schema, format_checker=jsonschema.FormatChecker()
    )
    errors = sorted(validator.iter_errors(instance), key=lambda err: list(err.path))
    if errors:
        details = "\n".join(f"- {err.json_path}: {err.message}" for err in errors)
        raise SystemExit(f"Generated data does not match schema:\n{details}")


def build_document(data_dir: Path) -> dict:
    organization, all_skills = build_organization(data_dir)
    return {
        "metadata": {
            "version": GENERATOR_VERSION,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "generator": GENERATOR_NAME,
        },
        "organization": organization,
        "statistics": calculate_statistics(organization, all_skills),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Transform organization CSVs into schema-valid JSON."
    )
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--schema", type=Path, default=ROOT / "schema.json")
    parser.add_argument("--output", type=Path, default=ROOT / "organization.json")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    document = build_document(args.data_dir)
    validate(document, args.schema)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(document, indent=2) + "\n", encoding="utf-8"
    )
    stats = document["statistics"]
    print(
        f"Wrote {args.output} with "
        f"{len(document['organization']['departments'])} departments and "
        f"{stats['totalEmployees']} employees."
    )


if __name__ == "__main__":
    main()
