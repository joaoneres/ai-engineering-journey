from enum import StrEnum

MAX_MESSAGE_LENGTH = 2000


class SenderType(StrEnum):
    CUSTOMER = "customer"
    OPERATOR = "operator"
    PARTNER = "partner"


class RequestType(StrEnum):
    PICKUP = "pickup"
    DELIVERY = "delivery"
    INCIDENT = "incident"
    OTHER = "other"


class Urgency(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RequestStatus(StrEnum):
    RECEIVED = "received"
    PROCESSING = "processing"
    DONE = "done"
    ERROR = "error"


class EventType(StrEnum):
    RECEIVED = "received"
    QUEUED = "queued"
    PROCESSING_STARTED = "processing_started"
    INFERENCE_COMPLETED = "inference_completed"
    ANSWER_SERVED_FROM_CACHE = "answer_served_from_cache"
    DONE = "done"
    ERROR = "error"
    WEBHOOK_QUEUED = "webhook_queued"
    WEBHOOK_DELIVERED = "webhook_delivered"
    WEBHOOK_FAILED = "webhook_failed"
    WEBHOOK_EXHAUSTED = "webhook_exhausted"
    WEBHOOK_RETRY_REQUESTED = "webhook_retry_requested"


class Actor(StrEnum):
    API = "api"
    WORKER = "worker"


class InferenceStep(StrEnum):
    CLASSIFY = "classify"
    EMBED_QUERY = "embed_query"
    ANSWER = "answer"
    # Embeddings made while indexing the documents. They belong to no request,
    # but they cost money, so they are recorded too.
    EMBED_DOCUMENTS = "embed_documents"


class InferenceStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class DeliveryStatus(StrEnum):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    EXHAUSTED = "exhausted"


class AttemptTrigger(StrEnum):
    AUTO = "auto"
    MANUAL = "manual"


class RetryFilter(StrEnum):
    FAILED = "failed"
    PENDING = "pending"


class DocType(StrEnum):
    PICKUP_RULES = "pickup_rules"
    DELIVERY_POLICY = "delivery_policy"
    INCIDENT_TYPES = "incident_types"
    OPERATIONAL_INSTRUCTIONS = "operational_instructions"


# Which documents to search for each request type. `other` searches everything.
DOC_TYPES_BY_REQUEST_TYPE: dict[RequestType, tuple[DocType, ...]] = {
    RequestType.PICKUP: (DocType.PICKUP_RULES, DocType.OPERATIONAL_INSTRUCTIONS),
    RequestType.DELIVERY: (DocType.DELIVERY_POLICY, DocType.OPERATIONAL_INSTRUCTIONS),
    RequestType.INCIDENT: (DocType.INCIDENT_TYPES, DocType.OPERATIONAL_INSTRUCTIONS),
    RequestType.OTHER: (),
}
