import asyncio
import unittest
from unittest.mock import patch

from fastapi import HTTPException

import server


class QueueLoggingTests(unittest.IsolatedAsyncioTestCase):
    async def test_acquire_logs_when_a_slot_is_granted(self):
        fake_queue = asyncio.Queue(maxsize=5)
        fake_semaphore = asyncio.Semaphore(1)

        with (
            patch.object(server, "request_queue", fake_queue),
            patch.object(server, "request_semaphore", fake_semaphore),
            patch.object(server.logger, "info") as mock_info,
        ):
            await server.acquire_tagging_slot()

        self.assertTrue(
            any("slot acquired" in str(call.args[0]).lower() for call in mock_info.call_args_list)
        )

        await server.release_tagging_slot()

    async def test_release_logs_when_a_slot_is_released(self):
        fake_queue = asyncio.Queue(maxsize=5)
        fake_semaphore = asyncio.Semaphore(1)

        with (
            patch.object(server, "request_queue", fake_queue),
            patch.object(server, "request_semaphore", fake_semaphore),
        ):
            await server.acquire_tagging_slot()

            with patch.object(server.logger, "info") as mock_info:
                await server.release_tagging_slot()

        self.assertTrue(
            any("slot released" in str(call.args[0]).lower() for call in mock_info.call_args_list)
        )

    async def test_acquire_logs_when_queue_is_saturated(self):
        fake_queue = asyncio.Queue(maxsize=1)
        fake_queue.put_nowait(object())
        fake_semaphore = asyncio.Semaphore(0)

        with (
            patch.object(server, "request_queue", fake_queue),
            patch.object(server, "request_semaphore", fake_semaphore),
            patch.object(server.logger, "warning") as mock_warning,
        ):
            with self.assertRaises(HTTPException) as ctx:
                await server.acquire_tagging_slot()

        self.assertEqual(ctx.exception.status_code, 429)
        self.assertTrue(
            any("saturated" in str(call.args[0]).lower() for call in mock_warning.call_args_list)
        )


if __name__ == "__main__":
    unittest.main()
