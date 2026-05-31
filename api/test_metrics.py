from api.metrics import get_all_metrics
import json

data = get_all_metrics()
print(json.dumps(data, indent=2))