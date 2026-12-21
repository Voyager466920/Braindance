"""Validate external ratings before computing any averages."""


def validate_sheet(sheet, tags, *, audit=False):
    if not isinstance(sheet, dict) or set(sheet) != set(tags):
        raise ValueError("Incomplete review")
    fields = {"N", "F", "why"}
    if audit:
        fields.add("valid")
    for rating in sheet.values():
        if not isinstance(rating, dict) or set(rating) != fields:
            raise ValueError("Invalid rating fields")
        if not isinstance(rating["why"], str) or not rating["why"].strip():
            raise ValueError("Missing rationale")
        if audit and type(rating["valid"]) is not bool:
            raise ValueError("Invalid ablation verdict")
        if not all(
            type(rating[k]) in (int, float) and 0 <= rating[k] <= 100 for k in "NF"
        ):
            raise ValueError("Invalid score")
