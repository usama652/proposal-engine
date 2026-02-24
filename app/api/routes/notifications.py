"""
Notifications Routes — WebSocket + in-app notification center
"""

import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from sqlalchemy import select
from uuid import UUID

from app.api.deps import CurrentUser, DBSession, verify_access_token
from app.core.websocket_manager import ws_manager

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.websocket("/ws/{workspace_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    workspace_id: UUID,
    token: str,
):
    """
    WebSocket endpoint for real-time notifications.

    Connect with a valid JWT token as a query param:
    ```
    ws://api/notifications/ws/{workspace_id}?token=<access_token>
    ```

    Events pushed to the client:
    - `proposal.viewed` — Client opened the proposal
    - `proposal.signed` — Proposal has been signed
    - `proposal.expired` — Proposal link has expired
    - `lead.stage_changed` — Lead moved to a new pipeline stage
    - `notification.new` — New in-app notification
    """
    user_id = verify_access_token(token)
    if not user_id:
        await websocket.close(code=4001, reason="Invalid authentication token")
        return

    await ws_manager.connect(websocket, user_id, str(workspace_id))
    logger.info("WebSocket connected", user_id=user_id, workspace_id=str(workspace_id))

    try:
        await websocket.send_json({
            "type": "connection.established",
            "message": "Connected to Proposal Engine real-time notifications",
        })

        while True:
            data = await websocket.receive_json()
            # Handle client-side ping/pong for keep-alive
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket, user_id, str(workspace_id))
        logger.info("WebSocket disconnected", user_id=user_id)

    except Exception as e:
        logger.error("WebSocket error", error=str(e), user_id=user_id)
        await ws_manager.disconnect(websocket, user_id, str(workspace_id))


@router.get(
    "/online/{workspace_id}",
    summary="Get online users in a workspace",
)
async def get_online_users(
    workspace_id: UUID,
    current_user: CurrentUser,
):
    """Returns the list of currently connected user IDs in a workspace."""
    online = ws_manager.get_online_users_in_workspace(str(workspace_id))
    return {
        "workspace_id": str(workspace_id),
        "online_users": online,
        "count": len(online),
        "total_connections": ws_manager.total_connections,
    }
