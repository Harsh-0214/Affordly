"""Write the API schema so the frontend can generate its types: python -m runway.openapi"""

import json
from pathlib import Path

from runway.main import create_app

SCHEMA_PATH = Path(__file__).parents[2] / "openapi.json"

if __name__ == "__main__":
    SCHEMA_PATH.write_text(json.dumps(create_app().openapi(), indent=2) + "\n")
