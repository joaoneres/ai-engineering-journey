from app.audit.observer import AuditObserver
from app.delivery.repository import DeliveryRepository
from app.refund.errors import AuditWriteError
from app.refund.repository import RefundRepository


class UnitOfWork:
    """One refund approval. Commit on success, rollback on any exception.

    After a successful commit it runs staged callbacks, then tells the observer.
    """

    def __init__(self, session_factory, observer: AuditObserver) -> None:
        self._session_factory = session_factory
        self._observer = observer
        self.session = None
        self.refunds = None
        self.deliveries = None
        self._event = None
        self._on_commit = []

    def stage(self, event, *on_commit) -> None:
        self._event = event
        self._on_commit.extend(on_commit)

    def __enter__(self) -> "UnitOfWork":
        self.session = self._session_factory()
        self.refunds = RefundRepository(self.session)
        self.deliveries = DeliveryRepository(self.session)
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        committed = False
        try:
            if exc_type is None:
                self.session.commit()
                committed = True
            else:
                self.session.rollback()
        finally:
            self.session.close()
            self.session = None
        if committed:
            for callback in self._on_commit:
                callback()
            if self._event is not None:
                try:
                    self._observer.on_approved(self._event)
                except AuditWriteError:
                    raise
                except Exception as exc:
                    raise AuditWriteError(f"refund approved; audit write failed: {exc}") from exc
        return False
