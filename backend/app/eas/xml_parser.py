"""
Parse EAS XML responses into Python dicts.
Uses ElementTree with namespace-aware tag matching.
"""
import xml.etree.ElementTree as ET
from typing import Any


# EAS namespace URIs
NS = {
    "airsync": "AirSync:",
    "fh": "FolderHierarchy:",
    "contacts": "Contacts:",
    "calendar": "Calendar:",
    "airsyncbase": "AirSyncBase:",
}

# EAS folder type codes
# 8 = default Calendar, 13 = user-created Calendar folder
FOLDER_TYPES_CALENDAR = {"8", "13"}
# 9 = default Contacts, 14 = user-created Contacts folder
FOLDER_TYPES_CONTACTS = {"9", "14"}


def _tag(ns_prefix: str, local: str) -> str:
    return f"{{{NS[ns_prefix]}}}{local}"


def _text(el: ET.Element, ns: str, tag: str) -> str | None:
    child = el.find(_tag(ns, tag))
    return child.text if child is not None else None


def parse_provision_response(xml: str) -> dict[str, Any]:
    """Returns {"policy_key": ..., "status": ...} from a Provision response."""
    root = ET.fromstring(xml)
    NS_PROV = "Provision:"
    policy_key = None
    status = None
    for policy in root.iter(f"{{{NS_PROV}}}Policy"):
        key_el = policy.find(f"{{{NS_PROV}}}PolicyKey")
        if key_el is not None:
            policy_key = key_el.text
        status_el = policy.find(f"{{{NS_PROV}}}Status")
        if status_el is not None:
            status = status_el.text
    return {"policy_key": policy_key, "status": status}


def parse_folder_sync(xml: str) -> dict[str, Any]:
    """
    Returns {"contacts_folder_id": ..., "calendar_folder_id": ..., "sync_key": ...}
    """
    root = ET.fromstring(xml)
    sync_key_el = root.find(_tag("fh", "SyncKey"))
    sync_key = sync_key_el.text if sync_key_el is not None else "0"

    contacts_id = None
    calendar_id = None

    # EAS 14.1 uses <Changes><Add>; pre-12.0 used <Folders><Folder>
    candidates = list(root.iter(_tag("fh", "Add"))) or list(root.iter(_tag("fh", "Folder")))

    for folder in candidates:
        ftype = _text(folder, "fh", "Type")
        fid = _text(folder, "fh", "ServerId")
        if ftype in FOLDER_TYPES_CONTACTS and not contacts_id:
            contacts_id = fid
        elif ftype in FOLDER_TYPES_CALENDAR and not calendar_id:
            calendar_id = fid

    return {
        "sync_key": sync_key,
        "contacts_folder_id": contacts_id,
        "calendar_folder_id": calendar_id,
    }


def parse_sync_response(xml: str) -> dict[str, Any]:
    """
    Returns {"sync_key": ..., "items": [...], "added_server_ids": [...]}
    Items are raw dicts of all application data fields found.
    """
    root = ET.fromstring(xml)
    items: list[dict] = []
    added_ids: list[dict] = []
    sync_key = "0"

    for coll in root.iter(_tag("airsync", "Collection")):
        sk_el = coll.find(_tag("airsync", "SyncKey"))
        sync_key = sk_el.text if sk_el is not None else "0"

        for add in coll.iter(_tag("airsync", "Add")):
            server_id = _text(add, "airsync", "ServerId")
            client_id = _text(add, "airsync", "ClientId")
            app_data = add.find(_tag("airsync", "ApplicationData"))
            if app_data is not None:
                item = _parse_app_data(app_data)
                item["id"] = server_id or client_id or ""
                items.append(item)
            # Track server IDs assigned to our Add commands (response to create)
            if client_id and server_id:
                added_ids.append({"client_id": client_id, "server_id": server_id})

        for change in coll.iter(_tag("airsync", "Change")):
            server_id = _text(change, "airsync", "ServerId")
            app_data = change.find(_tag("airsync", "ApplicationData"))
            if app_data is not None:
                item = _parse_app_data(app_data)
                item["id"] = server_id or ""
                items.append(item)

    return {"sync_key": sync_key, "items": items, "added_server_ids": added_ids}


def _parse_app_data(app_data: ET.Element) -> dict[str, Any]:
    item: dict[str, Any] = {}

    # Contact fields
    _map_text(app_data, item, "contacts", "FileAs", "display_name")
    _map_text(app_data, item, "contacts", "FirstName", "first_name")
    _map_text(app_data, item, "contacts", "LastName", "last_name")
    _map_text(app_data, item, "contacts", "Email1Address", "email")
    _map_text(app_data, item, "contacts", "MobilePhoneNumber", "phone")
    _map_text(app_data, item, "contacts", "CompanyName", "company")
    _map_text(app_data, item, "contacts", "JobTitle", "job_title")

    # Calendar fields
    _map_text(app_data, item, "calendar", "Subject", "subject")
    _map_text(app_data, item, "calendar", "StartTime", "start")
    _map_text(app_data, item, "calendar", "EndTime", "end")
    _map_text(app_data, item, "calendar", "Location", "location")
    _map_text(app_data, item, "calendar", "AllDayEvent", "all_day_raw")

    # Body (nested under AirSyncBase in EAS 14.1)
    body_el = app_data.find(f".//{{{NS['airsyncbase']}}}Data")
    if body_el is not None and body_el.text:
        item["body"] = body_el.text
    else:
        _map_text(app_data, item, "calendar", "Body", "body")

    if "all_day_raw" in item:
        item["all_day"] = item.pop("all_day_raw") == "1"

    return item


def _map_text(el: ET.Element, target: dict, ns: str, tag: str, key: str) -> None:
    val = _text(el, ns, tag)
    if val is not None:
        target[key] = val
