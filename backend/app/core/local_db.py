import copy
import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_LOCK = threading.RLock()
_DB_PATH = Path(__file__).resolve().parents[2] / "local_demo_db.json"


def _serialize_value(val: Any) -> Any:
    if isinstance(val, datetime):
        return {"__dt__": val.isoformat()}
    if isinstance(val, dict):
        return {k: _serialize_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_serialize_value(v) for v in val]
    return val


def _deserialize_value(val: Any) -> Any:
    if isinstance(val, dict):
        if len(val) == 1 and "__dt__" in val:
            return datetime.fromisoformat(val["__dt__"])
        return {k: _deserialize_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_deserialize_value(v) for v in val]
    return val


class LocalDocumentSnapshot:
    def __init__(self, doc_id: str, data: Optional[Dict[str, Any]]):
        self.id = doc_id
        self._data = copy.deepcopy(data) if data is not None else None

    @property
    def exists(self) -> bool:
        return self._data is not None

    def to_dict(self) -> Optional[Dict[str, Any]]:
        return copy.deepcopy(self._data) if self._data is not None else None


class LocalDocumentReference:
    def __init__(self, store: "LocalFirestoreClient", collection_name: str, doc_id: str):
        self._store = store
        self._collection = collection_name
        self.id = doc_id

    def get(self) -> LocalDocumentSnapshot:
        data = self._store._get_doc(self._collection, self.id)
        return LocalDocumentSnapshot(self.id, data)

    def set(self, data: Dict[str, Any]) -> None:
        self._store._set_doc(self._collection, self.id, data)

    def update(self, updates: Dict[str, Any]) -> None:
        self._store._update_doc(self._collection, self.id, updates)


class LocalQuery:
    def __init__(
        self,
        store: "LocalFirestoreClient",
        collection_name: str,
        filters: Optional[List[Tuple[str, str, Any]]] = None,
    ):
        self._store = store
        self._collection = collection_name
        self._filters = filters or []

    def where(self, field: str, op: str, value: Any) -> "LocalQuery":
        return LocalQuery(self._store, self._collection, [*self._filters, (field, op, value)])

    def stream(self):
        docs = self._store._list_docs(self._collection)
        results = []
        for doc_id, data in docs.items():
            matched = True
            for field, op, value in self._filters:
                actual = data.get(field)
                if op == "==" and actual != value:
                    matched = False
                    break
            if matched:
                results.append(LocalDocumentSnapshot(doc_id, data))
        return results


class LocalCollectionReference(LocalQuery):
    def document(self, doc_id: str) -> LocalDocumentReference:
        return LocalDocumentReference(self._store, self._collection, doc_id)


class LocalFirestoreClient:
    """Lightweight JSON-backed Firestore-compatible store for local development/demo."""

    def __init__(self, path: Path = _DB_PATH):
        self._path = path
        self._data: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self._load()

    def _load(self) -> None:
        with _LOCK:
            if self._path.exists():
                try:
                    raw = json.loads(self._path.read_text(encoding="utf-8"))
                    self._data = _deserialize_value(raw)
                except Exception:
                    self._data = {}
            else:
                self._data = {}

    def _save(self) -> None:
        with _LOCK:
            serialized = _serialize_value(self._data)
            self._path.write_text(json.dumps(serialized, indent=2), encoding="utf-8")

    def collection(self, name: str) -> LocalCollectionReference:
        return LocalCollectionReference(self, name)

    def _get_doc(self, collection_name: str, doc_id: str) -> Optional[Dict[str, Any]]:
        with _LOCK:
            return copy.deepcopy(self._data.get(collection_name, {}).get(doc_id))

    def _set_doc(self, collection_name: str, doc_id: str, data: Dict[str, Any]) -> None:
        with _LOCK:
            col = self._data.setdefault(collection_name, {})
            col[doc_id] = copy.deepcopy(data)
            self._save()

    def _update_doc(self, collection_name: str, doc_id: str, updates: Dict[str, Any]) -> None:
        with _LOCK:
            col = self._data.setdefault(collection_name, {})
            existing = col.setdefault(doc_id, {})
            existing.update(copy.deepcopy(updates))
            self._save()

    def _list_docs(self, collection_name: str) -> Dict[str, Dict[str, Any]]:
        with _LOCK:
            return copy.deepcopy(self._data.get(collection_name, {}))


_local_client: Optional[LocalFirestoreClient] = None


def get_local_firestore_client() -> LocalFirestoreClient:
    global _local_client
    if _local_client is None:
        _local_client = LocalFirestoreClient()
    return _local_client
