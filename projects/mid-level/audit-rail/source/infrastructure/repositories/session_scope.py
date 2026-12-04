from contextlib import contextmanager


@contextmanager
def session_scope(repository, commit=False):
    owns_session = repository._session is None
    session = repository._session_factory() if owns_session else repository._session
    try:
        yield session
        if owns_session and commit:
            session.commit()
    except Exception:
        if owns_session:
            session.rollback()
        raise
    finally:
        if owns_session:
            session.close()
