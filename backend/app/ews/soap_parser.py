"""
Parse EWS SOAP responses into plain Python dicts.
"""
from __future__ import annotations

import base64
import xml.etree.ElementTree as ET
from typing import Any

_T  = "http://schemas.microsoft.com/exchange/services/2006/types"
_M  = "http://schemas.microsoft.com/exchange/services/2006/messages"
_S  = "http://schemas.xmlsoap.org/soap/envelope/"


def _tag(ns: str, local: str) -> str:
    return f"{{{ns}}}{local}"


def _text(el: ET.Element | None) -> str | None:
    if el is None:
        return None
    return (el.text or "").strip() or None


def _check_fault(root: ET.Element) -> None:
    fault = root.find(f".//{{{_S}}}Fault")
    if fault is not None:
        fstr = _text(fault.find("faultstring")) or "Unknown SOAP fault"
        raise ValueError(f"EWS SOAP fault: {fstr}")


def _check_response_class(root: ET.Element) -> None:
    for msg in root.iter():
        rc = msg.get("ResponseClass")
        if rc == "Error":
            code = _text(msg.find(_tag(_M, "ResponseCode"))) or ""
            desc = _text(msg.find(_tag(_M, "MessageText"))) or ""
            raise ValueError(f"EWS error {code}: {desc}")


def parse_find_contacts(xml: str) -> list[dict[str, Any]]:
    root = ET.fromstring(xml)
    _check_fault(root)
    _check_response_class(root)
    contacts = []
    for contact in root.iter(_tag(_T, "Contact")):
        item_id_el = contact.find(_tag(_T, "ItemId"))
        if item_id_el is None:
            continue
        item_id = item_id_el.get("Id", "")
        change_key = item_id_el.get("ChangeKey", "")

        def _f(local: str) -> str | None:
            return _text(contact.find(_tag(_T, local)))

        email = None
        for entry in contact.findall(f".//{_tag(_T, 'Entry')}"):
            if entry.get("Key") == "EmailAddress1":
                email = _text(entry)
                break

        phone = None
        for entry in contact.findall(f".//{_tag(_T, 'Entry')}"):
            if entry.get("Key") in ("MobilePhone", "BusinessPhone", "HomePhone"):
                phone = _text(entry)
                if phone:
                    break

        contacts.append({
            "id": _encode_id(item_id, change_key),
            "display_name": _f("DisplayName"),
            "first_name": _f("GivenName"),
            "last_name": _f("Surname"),
            "email": email,
            "phone": phone,
            "company": _f("CompanyName"),
            "job_title": _f("JobTitle"),
        })
    return contacts


def parse_create_contact(xml: str) -> str:
    """Returns 'item_id|change_key'."""
    root = ET.fromstring(xml)
    _check_fault(root)
    _check_response_class(root)
    item_id_el = root.find(f".//{_tag(_T, 'ItemId')}")
    if item_id_el is None:
        raise ValueError("No ItemId in CreateItem response")
    return _encode_id(item_id_el.get("Id", ""), item_id_el.get("ChangeKey", ""))


def parse_find_calendar(xml: str) -> list[dict[str, Any]]:
    root = ET.fromstring(xml)
    _check_fault(root)
    _check_response_class(root)
    events = []
    for item in root.iter(_tag(_T, "CalendarItem")):
        item_id_el = item.find(_tag(_T, "ItemId"))
        if item_id_el is None:
            continue
        item_id = item_id_el.get("Id", "")
        change_key = item_id_el.get("ChangeKey", "")

        def _f(local: str) -> str | None:
            return _text(item.find(_tag(_T, local)))

        start = _f("Start")
        end   = _f("End")
        all_day_str = _f("IsAllDayEvent") or "false"

        events.append({
            "id": _encode_id(item_id, change_key),
            "subject": _f("Subject"),
            "start": start,
            "end": end,
            "location": _f("Location"),
            "body": None,
            "all_day": all_day_str.lower() == "true",
        })
    return events


def parse_create_calendar(xml: str) -> str:
    """Returns 'item_id|change_key'."""
    root = ET.fromstring(xml)
    _check_fault(root)
    _check_response_class(root)
    item_id_el = root.find(f".//{_tag(_T, 'ItemId')}")
    if item_id_el is None:
        raise ValueError("No ItemId in CreateItem response")
    return _encode_id(item_id_el.get("Id", ""), item_id_el.get("ChangeKey", ""))


def parse_find_folders(xml: str) -> list[dict[str, Any]]:
    """Mail folders from a FindFolder response (IPF.Note class only, plus classless)."""
    root = ET.fromstring(xml)
    _check_fault(root)
    _check_response_class(root)
    folders = []
    for folder in root.iter(_tag(_T, "Folder")):
        folder_id_el = folder.find(_tag(_T, "FolderId"))
        if folder_id_el is None:
            continue
        folder_class = _text(folder.find(_tag(_T, "FolderClass")))
        if folder_class and not folder_class.startswith("IPF.Note"):
            continue
        folders.append({
            "id": folder_id_el.get("Id", ""),
            "name": _text(folder.find(_tag(_T, "DisplayName"))) or "",
            "total_count": int(_text(folder.find(_tag(_T, "TotalCount"))) or 0),
            "unread_count": int(_text(folder.find(_tag(_T, "UnreadCount"))) or 0),
        })
    return folders


def _parse_message_el(msg: ET.Element) -> dict[str, Any] | None:
    item_id_el = msg.find(_tag(_T, "ItemId"))
    if item_id_el is None:
        return None

    sender = None
    from_el = msg.find(_tag(_T, "From"))
    if from_el is not None:
        mailbox = from_el.find(_tag(_T, "Mailbox"))
        if mailbox is not None:
            sender = _text(mailbox.find(_tag(_T, "EmailAddress"))) \
                or _text(mailbox.find(_tag(_T, "Name")))

    is_read_str = _text(msg.find(_tag(_T, "IsRead"))) or "true"
    return {
        "id": item_id_el.get("Id", ""),
        "subject": _text(msg.find(_tag(_T, "Subject"))),
        "sender": sender,
        "received": _text(msg.find(_tag(_T, "DateTimeReceived"))),
        "is_read": is_read_str.lower() == "true",
    }


def parse_find_messages(xml: str) -> list[dict[str, Any]]:
    root = ET.fromstring(xml)
    _check_fault(root)
    _check_response_class(root)
    messages = []
    for msg in root.iter(_tag(_T, "Message")):
        parsed = _parse_message_el(msg)
        if parsed:
            messages.append(parsed)
    return messages


def parse_get_message(xml: str) -> dict[str, Any]:
    root = ET.fromstring(xml)
    _check_fault(root)
    _check_response_class(root)
    for msg in root.iter(_tag(_T, "Message")):
        parsed = _parse_message_el(msg)
        if parsed:
            parsed["body"] = _text(msg.find(_tag(_T, "Body")))
            return parsed
    raise ValueError("No Message in GetItem response")


def parse_move_items(xml: str) -> list[str]:
    """New ItemIds after a MoveItem (order matches the request)."""
    root = ET.fromstring(xml)
    _check_fault(root)
    _check_response_class(root)
    return [el.get("Id", "") for el in root.iter(_tag(_T, "ItemId"))]


def parse_create_folder(xml: str) -> str:
    root = ET.fromstring(xml)
    _check_fault(root)
    _check_response_class(root)
    folder_id_el = root.find(f".//{_tag(_T, 'FolderId')}")
    if folder_id_el is None:
        raise ValueError("No FolderId in CreateFolder response")
    return folder_id_el.get("Id", "")


def parse_get_change_key(xml: str) -> str:
    """Returns the ChangeKey for a single item from GetItem IdOnly response."""
    root = ET.fromstring(xml)
    _check_fault(root)
    _check_response_class(root)
    item_id_el = root.find(f".//{_tag(_T, 'ItemId')}")
    if item_id_el is None:
        raise ValueError("No ItemId in GetItem response")
    return item_id_el.get("ChangeKey", "")


def _encode_id(item_id: str, change_key: str) -> str:
    """Base64url-encode 'item_id|change_key' so it's safe in URL path segments."""
    raw = f"{item_id}|{change_key}"
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def split_server_id(server_id: str) -> tuple[str, str]:
    """Decode a base64url server_id back to (item_id, change_key)."""
    try:
        padded = server_id + "=" * ((4 - len(server_id) % 4) % 4)
        raw = base64.urlsafe_b64decode(padded).decode()
        if "|" in raw:
            idx = raw.index("|")
            return raw[:idx], raw[idx + 1:]
        return raw, ""
    except Exception:
        # Fallback for legacy plain IDs
        if "|" in server_id:
            idx = server_id.index("|")
            return server_id[:idx], server_id[idx + 1:]
        return server_id, ""
