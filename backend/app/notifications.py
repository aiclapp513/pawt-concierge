"""The client's Notifications tab: how they want to hear from PAWT, and what was sent."""

from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.accounts import DB, Me
from app.auth import CurrentUser
from app.models import Channel, Notification, NotificationSettings

router = APIRouter(tags=["notifications"])

FIELDS = [
    "trip_sms",
    "trip_email",
    "reminder_sms",
    "reminder_email",
    "billing_sms",
    "billing_email",
    "sms_to_alt_phone",
    "email_to_alt_email",
]


class SettingsOut(BaseModel):
    trip_sms: bool
    trip_email: bool
    reminder_sms: bool
    reminder_email: bool
    billing_sms: bool
    billing_email: bool
    sms_to_alt_phone: bool
    email_to_alt_email: bool


class SettingsUpdate(BaseModel):
    trip_sms: bool | None = None
    trip_email: bool | None = None
    reminder_sms: bool | None = None
    reminder_email: bool | None = None
    billing_sms: bool | None = None
    billing_email: bool | None = None
    sms_to_alt_phone: bool | None = None
    email_to_alt_email: bool | None = None


class NotificationOut(BaseModel):
    id: str
    channel: Channel
    body: str
    status: str
    sent_at: datetime | None
    created_at: datetime


def settings_of(me: CurrentUser, session: Session) -> NotificationSettings:
    """The client's settings row, or an unsaved one holding the defaults."""
    row = session.scalar(
        select(NotificationSettings).where(NotificationSettings.user_id == me.user.id)
    )
    if row is None:
        row = NotificationSettings(location_id=me.location_id, user_id=me.user.id)
        for field in FIELDS:
            setattr(row, field, NotificationSettings.__table__.c[field].default.arg)
    return row


def settings_out(row: NotificationSettings) -> SettingsOut:
    return SettingsOut(**{field: getattr(row, field) for field in FIELDS})


@router.get("/me/notification-settings", response_model=SettingsOut)
def get_settings(me: Me, session: DB) -> SettingsOut:
    return settings_out(settings_of(me, session))


@router.patch("/me/notification-settings", response_model=SettingsOut)
def update_settings(body: SettingsUpdate, me: Me, session: DB) -> SettingsOut:
    row = settings_of(me, session)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(row, field, value)
    session.add(row)
    session.commit()
    return settings_out(row)


@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(me: Me, session: DB) -> list[NotificationOut]:
    rows = session.scalars(
        select(Notification)
        .where(Notification.user_id == me.user.id, Notification.location_id == me.location_id)
        .order_by(Notification.created_at.desc())
        .limit(50)
    )
    return [
        NotificationOut(
            id=str(n.id),
            channel=n.channel,
            body=n.body,
            status=n.status,
            sent_at=n.sent_at,
            created_at=n.created_at,
        )
        for n in rows
    ]
