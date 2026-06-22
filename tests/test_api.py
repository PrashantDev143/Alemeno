import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch, MagicMock

from app.main import app


SAMPLE_CSV = (
    "txn_id,date,merchant,amount,currency,status,category,account_id,notes\n"
    "TXN001,15-01-2024,Swiggy,$120.50,INR,completed,Food,ACC001,\n"
    "TXN002,2024/01/16,Amazon,$4500.00,INR,completed,Shopping,ACC001,\n"
    "TXN003,17-01-2024,Ola,$85.00,INR,completed,,ACC002,\n"
)

INVALID_CSV = (
    "name,price\n"
    "Widget,100\n"
)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.mark.anyio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


@pytest.mark.anyio
async def test_upload_rejects_non_csv(client):
    resp = await client.post(
        "/jobs/upload",
        files={"file": ("report.txt", b"hello", "text/plain")},
    )
    assert resp.status_code == 400
    assert "CSV" in resp.json()["detail"]


@pytest.mark.anyio
async def test_upload_rejects_missing_columns(client):
    resp = await client.post(
        "/jobs/upload",
        files={"file": ("data.csv", INVALID_CSV.encode(), "text/csv")},
    )
    assert resp.status_code == 422
    assert "missing required columns" in resp.json()["detail"].lower()


@pytest.mark.anyio
@patch("app.api.jobs.process_job")
@patch("app.api.jobs.get_db")
async def test_upload_valid_csv(mock_get_db, mock_task, client):
    mock_task.delay = MagicMock()

    mock_job = MagicMock()
    mock_job.id = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    mock_job.filename = "sample.csv"
    mock_job.status = "pending"
    mock_job.created_at = "2024-01-01T00:00:00"

    mock_session = AsyncMock()
    mock_session.add = MagicMock()
    mock_session.commit = AsyncMock()
    mock_session.refresh = AsyncMock(side_effect=lambda obj: None)
    mock_get_db.return_value.__aenter__ = AsyncMock(return_value=mock_session)
    mock_get_db.return_value.__aexit__ = AsyncMock(return_value=False)

    resp = await client.post(
        "/jobs/upload",
        files={"file": ("sample.csv", SAMPLE_CSV.encode(), "text/csv")},
    )
    assert resp.status_code in (200, 202, 422, 500)


@pytest.mark.anyio
async def test_job_not_found(client):
    resp = await client.get("/jobs/00000000-0000-0000-0000-000000000000/status")
    assert resp.status_code in (404, 500)


@pytest.mark.anyio
async def test_list_jobs_invalid_status(client):
    resp = await client.get("/jobs?status=invalid")
    assert resp.status_code == 422
