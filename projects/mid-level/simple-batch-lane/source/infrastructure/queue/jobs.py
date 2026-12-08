"""Job the RQ worker runs. It calls the intake pass and does not own the rule."""


def run_queue_pass(database_path):
    """Run one intake queue pass against the given database."""
    # Import inside the job so the worker loads application code after it boots.
    from application.use_cases.run_job import run_job

    return run_job(database_path)
