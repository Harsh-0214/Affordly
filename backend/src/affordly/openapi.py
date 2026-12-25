"""Write the API schema so the frontend can generate its types: python -m affordly.openapi"""

import json
from pathlib import Path

from affordly.main import create_app

SCHEMA_PATH = Path(__file__).parents[2] / "openapi.json"

if __name__ == "__main__":
    schema = create_app().openapi()
    # The cookie name depends on settings, and this file must be the same everywhere.
    del schema["components"]["securitySchemes"]
    SCHEMA_PATH.write_text(json.dumps(schema, indent=2) + "\n")
