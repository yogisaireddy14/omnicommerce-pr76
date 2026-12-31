"""Immutable, retry-safe OTLP batch storage in Cosmos DB for NoSQL."""
import hashlib
import json


MAX_BODY_BYTES = 1_500_000  # Leave space below Cosmos's 2 MB item limit.


def _encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _split(value):
    """Split a JSON tree at list boundaries while preserving its enclosing structure."""
    if len(_encoded(value)) <= MAX_BODY_BYTES:
        return [value]

    splittable = {"resourceSpans", "scopeSpans", "spans", "resourceLogs", "scopeLogs",
                  "logRecords", "resourceMetrics", "scopeMetrics", "metrics", "dataPoints"}

    def find_list(node, path=()):
        if isinstance(node, list):
            if len(node) > 1 and path and path[-1] in splittable:
                yield path
            for index, child in enumerate(node):
                yield from find_list(child, path + (index,))
        elif isinstance(node, dict):
            for key, child in node.items():
                yield from find_list(child, path + (key,))

    paths = list(find_list(value))
    if not paths:
        raise ValueError("A single OTLP record exceeds the Cosmos item size limit")
    path = min(paths, key=len)
    import copy
    node = value
    for key in path:
        node = node[key]
    middle = len(node) // 2
    pieces = []
    for section in (node[:middle], node[middle:]):
        part = copy.deepcopy(value)
        if not path:
            part = section
        else:
            parent = part
            for key in path[:-1]:
                parent = parent[key]
            parent[path[-1]] = section
        pieces.extend(_split(part))
    return pieces


def make_items(kind, application_id, body):
    if kind not in ("traces", "logs", "metrics") or not application_id:
        raise ValueError("A supported telemetry kind and application ID are required")
    # A content-addressed request makes partial-write and upstream retries safe.
    # Identical requests are indistinguishable from retries and are deduplicated.
    request_id = hashlib.sha256(_encoded([kind, application_id, body])).hexdigest()
    for index, part in enumerate(_split(body)):
        part_id = hashlib.sha256(_encoded(part)).hexdigest()[:16]
        yield {"id": f"{request_id}-{index}-{part_id}", "partitionKey": application_id,
               "schemaVersion": 1, "applicationId": application_id,
               "kind": kind, "payload": part}


def store(container, kind, application_id, body):
    from azure.core.exceptions import ResourceExistsError

    # Check the complete request for oversized individual records before writing any chunks.
    for item in list(make_items(kind, application_id, body)):
        try:
            container.create_item(body=item)
        except ResourceExistsError:
            pass  # A previous attempt already stored this immutable chunk.
