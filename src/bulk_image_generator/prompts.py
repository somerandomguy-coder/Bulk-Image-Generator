from __future__ import annotations

import csv
import io


def parse_prompt_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def parse_csv_columns(content: str) -> list[str]:
    reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")))
    if not reader.fieldnames:
        raise ValueError("CSV needs a header row.")
    columns = [column.strip() for column in reader.fieldnames if column and column.strip()]
    if not columns:
        raise ValueError("CSV needs at least one column.")
    return columns


def parse_csv_prompts(content: str, column: str) -> list[str]:
    clean_content = content.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(clean_content))
    if not reader.fieldnames:
        raise ValueError("CSV needs a header row.")

    fieldnames = [name.strip() if name else "" for name in reader.fieldnames]
    if column not in fieldnames:
        raise ValueError("Choose a valid prompt column.")

    prompts: list[str] = []
    for row in reader:
        value = row.get(column)
        if value is None:
            # csv.DictReader keeps the original header object, so try the raw match too.
            for raw_name in reader.fieldnames:
                if raw_name and raw_name.strip() == column:
                    value = row.get(raw_name)
                    break
        if value and value.strip():
            prompts.append(value.strip())
    return prompts


def preview_prompts(prompts: list[str], limit: int = 8) -> list[str]:
    return prompts[:limit]
