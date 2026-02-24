"""
WebSocket Connection Manager — Real-time notifications via WebSocket
"""

import asyncio
from typing import Dict, Set
from collections import defaultdict

import structlog
from fastapi import WebSocket, WebSocketDisconnect

logger = structlog.get_logger(__name__)


class ConnectionManager:
    """
    Manages WebSocket connections per user and workspace.
    Supports broadcasting to individual users or entire workspaces.
    """

    def __init__(self):
        # user_id -> set of active WebSocket connections
        self._user_connections: Dict[str, Set[WebSocket]] = defaultdict(set)
        # workspace_id -> set of connected user_ids
        self._workspace_members: Dict[str, Set[str]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, user_id: str, workspace_id: str) -> None:
        """Accept and register a new WebSocket connection."""
        await websocket.accept()
        async with self._lock:
            self._user_connections[user_id].add(websocket)
            self._workspace_members[workspace_id].add(user_id)
        logger.info("WebSocket connected", user_id=user_id, workspace_id=workspace_id)

    async def disconnect(self, websocket: WebSocket, user_id: str, workspace_id: str) -> None:
        """Remove a WebSocket connection."""
        async with self._lock:
            self._user_connections[user_id].discard(websocket)
            if not self._user_connections[user_id]:
                del self._user_connections[user_id]
                self._workspace_members[workspace_id].discard(user_id)
        logger.info("WebSocket disconnected", user_id=user_id, workspace_id=workspace_id)

    async def send_to_user(self, user_id: str, message: dict) -> None:
        """Send a JSON message to all connections of a specific user."""
        connections = self._user_connections.get(user_id, set()).copy()
        dead_connections = set()

        for ws in connections:
            try:
                await ws.send_json(message)
            except Exception:
                dead_connections.add(ws)

        # Clean up dead connections
        if dead_connections:
            async with self._lock:
                self._user_connections[user_id] -= dead_connections

    async def broadcast_to_workspace(self, workspace_id: str, message: dict) -> None:
        """Broadcast a message to all users in a workspace."""
        user_ids = self._workspace_members.get(workspace_id, set()).copy()
        tasks = [self.send_to_user(uid, message) for uid in user_ids]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def broadcast_all(self, message: dict) -> None:
        """Broadcast a message to every connected user (admin use)."""
        all_user_ids = list(self._user_connections.keys())
        tasks = [self.send_to_user(uid, message) for uid in all_user_ids]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    def get_online_users_in_workspace(self, workspace_id: str) -> list[str]:
        """Return list of currently connected user IDs in a workspace."""
        return list(self._workspace_members.get(workspace_id, set()))

    @property
    def total_connections(self) -> int:
        return sum(len(conns) for conns in self._user_connections.values())


# ── Singleton ─────────────────────────────────────────────────────────────────
ws_manager = ConnectionManager()
