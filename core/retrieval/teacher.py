import json
from collections.abc import Sequence


def allowed_teacher_ids(output: str, candidates: Sequence[str]) -> tuple[list[str], int]:
    text = output.strip()
    if text.startswith("```") and text.endswith("```"):
        text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    result = json.loads(text)
    if not isinstance(result, list) or not all(isinstance(value, str) for value in result):
        raise ValueError("Teacher output must be a JSON array of source IDs")
    allowed = set(candidates)
    seen = list(dict.fromkeys(result))
    return [key for key in seen if key in allowed], sum(key not in allowed for key in seen)
