import pytest


@pytest.mark.xfail(
    reason=(
        "BLOCKED: Streamlit end-to-end tests require a running browser "
        "session and are not safely reproducible in this backend pytest run."
    ),
    strict=True
)
def test_ab1_streamlit_fastapi_agent_flow():
    pytest.fail("Streamlit integration was not executed in this backend run.")


@pytest.mark.xfail(
    reason=(
        "NOT IMPLEMENTED: Streamlit has no automated restart/persistence "
        "integration harness in the current project."
    ),
    strict=True
)
def test_ab5_ab6_restart_persistence():
    pytest.fail("Restart persistence integration is not implemented.")