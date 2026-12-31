# Cancel work after a client disconnects

Render this module as `project/infrastructure/utils/disconnect.py` for approved
non-streaming FastAPI routes with expensive cancellable work. Use the asyncio
backend. The helper requires Starlette and AnyIO, both FastAPI dependencies.

Finish reading the body first. Give the helper exclusive access to the receive
channel. Never run it in global middleware or alongside another reader.
Pass a factory such as `lambda: model.generate(prompt)` to
`await cancel_on_disconnect(request, ...)`. The operation must support cancellation.
Keep commits and required side effects outside the cancellable operation.

```python
import asyncio
from collections.abc import Callable, Coroutine
from typing import Any, TypeVar

import anyio
from starlette.requests import ClientDisconnect, Request

T = TypeVar("T")


async def _wait_for_disconnect(request: Request) -> None:
    while True:
        message = await request.receive()
        if message["type"] == "http.disconnect":
            return
        if message.get("body") or message.get("more_body"):
            raise RuntimeError("Read the request body before starting cancellable work")


async def cancel_on_disconnect(
    request: Request, start: Callable[[], Coroutine[Any, Any, T]],
) -> T:
    work = asyncio.create_task(start())
    listener = asyncio.create_task(_wait_for_disconnect(request))
    try:
        done, _ = await asyncio.wait(
            (work, listener), return_when=asyncio.FIRST_COMPLETED,
        )
        if work in done:
            return work.result()
        listener.result()
        raise ClientDisconnect()
    finally:
        work.cancel()
        listener.cancel()
        with anyio.CancelScope(shield=True):
            await asyncio.gather(work, listener, return_exceptions=True)
```

A completed operation wins a simultaneous disconnect. Otherwise the helper
raises `ClientDisconnect` and waits for cleanup before control returns to the caller.
Handle this exception separately at the HTTP boundary. Do not retry the operation
or attempt to send an error body to a disconnected client.
