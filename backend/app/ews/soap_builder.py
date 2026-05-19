"""
Build EWS SOAP request envelopes.
"""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
from xml.sax.saxutils import escape


_ENVELOPE_OPEN = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<soap:Envelope'
    ' xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"'
    ' xmlns:t="http://schemas.microsoft.com/exchange/services/2006/types"'
    ' xmlns:m="http://schemas.microsoft.com/exchange/services/2006/messages">'
    '<soap:Header>'
    '<t:RequestServerVersion Version="Exchange2010_SP2"/>'
    '</soap:Header>'
    '<soap:Body>'
)
_ENVELOPE_CLOSE = "</soap:Body></soap:Envelope>"


def _wrap(body: str) -> str:
    return _ENVELOPE_OPEN + body + _ENVELOPE_CLOSE


def _x(value: str | None) -> str:
    return escape(str(value)) if value is not None else ""


# ── Contacts ──────────────────────────────────────────────────────────────────

def find_contacts() -> str:
    return _wrap(
        '<m:FindItem Traversal="Shallow">'
        "<m:ItemShape><t:BaseShape>AllProperties</t:BaseShape></m:ItemShape>"
        '<m:IndexedPageItemView MaxEntriesReturned="500" Offset="0" BasePoint="Beginning"/>'
        "<m:ParentFolderIds>"
        '<t:DistinguishedFolderId Id="contacts"/>'
        "</m:ParentFolderIds>"
        "</m:FindItem>"
    )


def create_contact(c: dict) -> str:
    fields = ""
    if c.get("first_name"):
        fields += f"<t:GivenName>{_x(c['first_name'])}</t:GivenName>"
    if c.get("last_name"):
        fields += f"<t:Surname>{_x(c['last_name'])}</t:Surname>"
    if c.get("display_name"):
        fields += f"<t:DisplayName>{_x(c['display_name'])}</t:DisplayName>"
        fields += f"<t:FileAs>{_x(c['display_name'])}</t:FileAs>"
    if c.get("company"):
        fields += f"<t:CompanyName>{_x(c['company'])}</t:CompanyName>"
    if c.get("job_title"):
        fields += f"<t:JobTitle>{_x(c['job_title'])}</t:JobTitle>"
    if c.get("email"):
        fields += (
            "<t:EmailAddresses>"
            f'<t:Entry Key="EmailAddress1">{_x(c["email"])}</t:Entry>'
            "</t:EmailAddresses>"
        )
    if c.get("phone"):
        fields += (
            "<t:PhoneNumbers>"
            f'<t:Entry Key="MobilePhone">{_x(c["phone"])}</t:Entry>'
            "</t:PhoneNumbers>"
        )
    return _wrap(
        "<m:CreateItem>"
        "<m:SavedItemFolderId>"
        '<t:DistinguishedFolderId Id="contacts"/>'
        "</m:SavedItemFolderId>"
        "<m:Items>"
        f"<t:Contact>{fields}</t:Contact>"
        "</m:Items>"
        "</m:CreateItem>"
    )


def update_contact(item_id: str, change_key: str, c: dict) -> str:
    updates = ""

    def _set(field_uri: str, element: str) -> str:
        return (
            "<t:SetItemField>"
            f'<t:FieldURI FieldURI="{field_uri}"/>'
            f"<t:Contact>{element}</t:Contact>"
            "</t:SetItemField>"
        )

    def _set_indexed(field_uri: str, field_index: str, element: str) -> str:
        return (
            "<t:SetItemField>"
            f'<t:IndexedFieldURI FieldURI="{field_uri}" FieldIndex="{field_index}"/>'
            f"<t:Contact>{element}</t:Contact>"
            "</t:SetItemField>"
        )

    if c.get("first_name") is not None:
        updates += _set("contacts:GivenName", f"<t:GivenName>{_x(c['first_name'])}</t:GivenName>")
    if c.get("last_name") is not None:
        updates += _set("contacts:Surname", f"<t:Surname>{_x(c['last_name'])}</t:Surname>")
    if c.get("display_name") is not None:
        updates += _set("contacts:DisplayName", f"<t:DisplayName>{_x(c['display_name'])}</t:DisplayName>")
        updates += _set("contacts:FileAs", f"<t:FileAs>{_x(c['display_name'])}</t:FileAs>")
    if c.get("company") is not None:
        updates += _set("contacts:CompanyName", f"<t:CompanyName>{_x(c['company'])}</t:CompanyName>")
    if c.get("job_title") is not None:
        updates += _set("contacts:JobTitle", f"<t:JobTitle>{_x(c['job_title'])}</t:JobTitle>")
    if c.get("email") is not None:
        updates += _set_indexed(
            "contacts:EmailAddress", "EmailAddress1",
            f'<t:EmailAddresses><t:Entry Key="EmailAddress1">{_x(c["email"])}</t:Entry></t:EmailAddresses>',
        )
    if c.get("phone") is not None:
        updates += _set_indexed(
            "contacts:PhoneNumber", "MobilePhone",
            f'<t:PhoneNumbers><t:Entry Key="MobilePhone">{_x(c["phone"])}</t:Entry></t:PhoneNumbers>',
        )

    return _wrap(
        '<m:UpdateItem ConflictResolution="AlwaysOverwrite">'
        "<m:ItemChanges>"
        "<t:ItemChange>"
        f'<t:ItemId Id="{_x(item_id)}" ChangeKey="{_x(change_key)}"/>'
        f"<t:Updates>{updates}</t:Updates>"
        "</t:ItemChange>"
        "</m:ItemChanges>"
        "</m:UpdateItem>"
    )


# ── Calendar ──────────────────────────────────────────────────────────────────

def find_calendar_events() -> str:
    now = datetime.now(timezone.utc)
    end = now + timedelta(days=90)
    start_str = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    end_str   = end.strftime("%Y-%m-%dT%H:%M:%SZ")
    return _wrap(
        '<m:FindItem Traversal="Shallow">'
        "<m:ItemShape><t:BaseShape>AllProperties</t:BaseShape></m:ItemShape>"
        f'<m:CalendarView MaxEntriesReturned="200" StartDate="{start_str}" EndDate="{end_str}"/>'
        "<m:ParentFolderIds>"
        '<t:DistinguishedFolderId Id="calendar"/>'
        "</m:ParentFolderIds>"
        "</m:FindItem>"
    )


def create_calendar_event(e: dict) -> str:
    fields = ""
    if e.get("subject"):
        fields += f"<t:Subject>{_x(e['subject'])}</t:Subject>"
    if e.get("start"):
        fields += f"<t:Start>{_x(_to_ews_dt(e['start']))}</t:Start>"
    if e.get("end"):
        fields += f"<t:End>{_x(_to_ews_dt(e['end']))}</t:End>"
    if e.get("location"):
        fields += f"<t:Location>{_x(e['location'])}</t:Location>"
    if e.get("body"):
        fields += f'<t:Body BodyType="Text">{_x(e["body"])}</t:Body>'
    fields += f"<t:IsAllDayEvent>{'true' if e.get('all_day') else 'false'}</t:IsAllDayEvent>"
    return _wrap(
        '<m:CreateItem SendMeetingInvitations="SendToNone">'
        "<m:SavedItemFolderId>"
        '<t:DistinguishedFolderId Id="calendar"/>'
        "</m:SavedItemFolderId>"
        "<m:Items>"
        f"<t:CalendarItem>{fields}</t:CalendarItem>"
        "</m:Items>"
        "</m:CreateItem>"
    )


def update_calendar_event(item_id: str, change_key: str, e: dict) -> str:
    updates = ""

    def _set(field_uri: str, element: str) -> str:
        return (
            "<t:SetItemField>"
            f'<t:FieldURI FieldURI="{field_uri}"/>'
            f"<t:CalendarItem>{element}</t:CalendarItem>"
            "</t:SetItemField>"
        )

    if e.get("subject") is not None:
        updates += _set("item:Subject", f"<t:Subject>{_x(e['subject'])}</t:Subject>")
    if e.get("start") is not None:
        updates += _set("calendar:Start", f"<t:Start>{_x(_to_ews_dt(e['start']))}</t:Start>")
    if e.get("end") is not None:
        updates += _set("calendar:End", f"<t:End>{_x(_to_ews_dt(e['end']))}</t:End>")
    if e.get("location") is not None:
        updates += _set("calendar:Location", f"<t:Location>{_x(e['location'])}</t:Location>")
    if e.get("body") is not None:
        updates += _set("item:Body", f'<t:Body BodyType="Text">{_x(e["body"])}</t:Body>')

    return _wrap(
        '<m:UpdateItem ConflictResolution="AlwaysOverwrite"'
        ' SendMeetingInvitationsOrCancellations="SendToNone">'
        "<m:ItemChanges>"
        "<t:ItemChange>"
        f'<t:ItemId Id="{_x(item_id)}" ChangeKey="{_x(change_key)}"/>'
        f"<t:Updates>{updates}</t:Updates>"
        "</t:ItemChange>"
        "</m:ItemChanges>"
        "</m:UpdateItem>"
    )


# ── Shared ────────────────────────────────────────────────────────────────────

def delete_item(item_id: str, is_calendar: bool = False) -> str:
    extra = ' SendMeetingCancellations="SendToNone"' if is_calendar else ""
    return _wrap(
        f'<m:DeleteItem DeleteType="MoveToDeletedItems"{extra}>'
        "<m:ItemIds>"
        f'<t:ItemId Id="{_x(item_id)}"/>'
        "</m:ItemIds>"
        "</m:DeleteItem>"
    )


def get_item_change_key(item_id: str) -> str:
    return _wrap(
        "<m:GetItem>"
        "<m:ItemShape><t:BaseShape>IdOnly</t:BaseShape></m:ItemShape>"
        "<m:ItemIds>"
        f'<t:ItemId Id="{_x(item_id)}"/>'
        "</m:ItemIds>"
        "</m:GetItem>"
    )


# ── Helpers ───────────────────────────────────────────────────────────────────

def _to_ews_dt(iso: str | None) -> str | None:
    if not iso:
        return None
    try:
        from datetime import datetime, timezone
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        dt = dt.astimezone(timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return iso
