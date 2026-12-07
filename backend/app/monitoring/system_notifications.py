"""
Component: SystemNotifications  (monitoring/system_notifications)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  In-app notifications (task finished, health alerts).

To be developed in this file:
  - Notification table
  - Delivery to UI

Inputs:  Events
Outputs: Notifications
Connects to: core.event_management
Dependencies: structlog, psutil, app.core.events

Tests required (tests/unit/monitoring/test_system_notifications.py):
  - test_system_notifications: notification table
  - test_system_notifications: delivery to ui
"""
from __future__ import annotations


class SystemNotifications:
    """Implementation target for monitoring/system_notifications. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("monitoring/system_notifications is not implemented yet (phase 1 skeleton)")
