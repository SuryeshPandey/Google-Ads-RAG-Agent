import json
from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel


class SafeJSONEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, BaseModel):
            return obj.model_dump()
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        if isinstance(obj, Decimal):
            return float(obj)
        if isinstance(obj, set):
            return list(obj)
        return super().default(obj)


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, cls=SafeJSONEncoder, indent=2)
