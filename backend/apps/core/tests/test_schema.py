import json

from django.core.management import call_command


def test_openapi_schema_builds_without_warnings(tmp_path):
    target = tmp_path / "openapi.json"
    call_command(
        "spectacular",
        "--file",
        str(target),
        "--format",
        "openapi-json",
        "--validate",
        "--fail-on-warn",
    )

    schema = json.loads(target.read_text())
    assert "/api/v1/health" in schema["paths"]
