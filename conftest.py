import subprocess
from uuid import uuid4

import pytest


@pytest.fixture(scope="session")
def services():
    project = "elibrary_test_" + uuid4().hex[:8]
    compose = ["docker", "compose", "-p", project, "-f", "compose.test.yaml"]

    def address(service, port):
        return subprocess.check_output(
            [*compose, "port", service, port], text=True
        ).strip()

    try:
        subprocess.run([*compose, "up", "-d", "--wait"], check=True)
        yield {
            "postgres": "postgresql+asyncpg://postgres:test@"
            + address("postgres", "5432"),
            "redis": "redis://" + address("redis", "6379") + "/0",
        }
    finally:
        subprocess.run([*compose, "down", "--volumes"], check=True)
