"""Loopback WSGI listener for the standalone launcher."""

import socket
from contextlib import contextmanager


@contextmanager
def loopback_server(application, shutdown, *, port=0):
    """Reserve a port directly and keep the same socket through startup."""
    from waitress import create_server, wasyncore

    channels = {}
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        listener.bind(("127.0.0.1", port))
        server = create_server(
            application,
            map=channels,
            sockets=[listener],
            clear_untrusted_proxy_headers=True,
            expose_tracebacks=False,
            connection_limit=48,
            max_request_header_size=32 * 1024,
            max_request_body_size=128 * 1024**2,
            channel_timeout=30,
            cleanup_interval=5,
        )

        def serve():
            while not shutdown.is_set():
                if not channels:
                    raise RuntimeError("The desktop web listener closed unexpectedly")
                wasyncore.loop(timeout=0.1, count=1, map=channels)

        try:
            yield int(server.effective_port), serve
        finally:
            try:
                server.task_dispatcher.shutdown(timeout=10)
            finally:
                wasyncore.close_all(channels)
