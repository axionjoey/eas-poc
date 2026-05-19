"""
Build EAS XML request bodies.
Namespace prefixes match EAS 14.1 codepages.
"""
import uuid


def provision_request() -> str:
    return """<?xml version="1.0" encoding="utf-8"?>
<Provision xmlns="Provision:">
  <Policies>
    <Policy>
      <PolicyType>MS-EAS-Provisioning-WBXML</PolicyType>
    </Policy>
  </Policies>
</Provision>"""


def provision_ack(policy_key: str) -> str:
    return f"""<?xml version="1.0" encoding="utf-8"?>
<Provision xmlns="Provision:">
  <Policies>
    <Policy>
      <PolicyType>MS-EAS-Provisioning-WBXML</PolicyType>
      <PolicyKey>{policy_key}</PolicyKey>
      <Status>1</Status>
    </Policy>
  </Policies>
</Provision>"""


def folder_sync(sync_key: str = "0") -> str:
    return f"""<?xml version="1.0" encoding="utf-8"?>
<FolderSync xmlns="FolderHierarchy:">
  <SyncKey>{sync_key}</SyncKey>
</FolderSync>"""


def sync_get(folder_id: str, sync_key: str) -> str:
    # When SyncKey=0, Collection MUST only contain SyncKey + CollectionId (MS-ASCMD spec).
    if sync_key == "0":
        return f"""<?xml version="1.0" encoding="utf-8"?>
<Sync xmlns="AirSync:">
  <Collections>
    <Collection>
      <SyncKey>0</SyncKey>
      <CollectionId>{folder_id}</CollectionId>
    </Collection>
  </Collections>
</Sync>"""
    return f"""<?xml version="1.0" encoding="utf-8"?>
<Sync xmlns="AirSync:">
  <Collections>
    <Collection>
      <SyncKey>{sync_key}</SyncKey>
      <CollectionId>{folder_id}</CollectionId>
      <GetChanges>1</GetChanges>
      <WindowSize>512</WindowSize>
    </Collection>
  </Collections>
</Sync>"""


def sync_add_contact(folder_id: str, sync_key: str, contact: dict) -> str:
    client_id = str(uuid.uuid4())
    data = _contact_app_data(contact)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<Sync xmlns="AirSync:" xmlns:contacts="Contacts:">
  <Collections>
    <Collection>
      <SyncKey>{sync_key}</SyncKey>
      <CollectionId>{folder_id}</CollectionId>
      <Commands>
        <Add>
          <ClientId>{client_id}</ClientId>
          <ApplicationData>
            {data}
          </ApplicationData>
        </Add>
      </Commands>
    </Collection>
  </Collections>
</Sync>"""


def sync_change_contact(folder_id: str, sync_key: str, server_id: str, contact: dict) -> str:
    data = _contact_app_data(contact)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<Sync xmlns="AirSync:" xmlns:contacts="Contacts:">
  <Collections>
    <Collection>
      <SyncKey>{sync_key}</SyncKey>
      <CollectionId>{folder_id}</CollectionId>
      <Commands>
        <Change>
          <ServerId>{server_id}</ServerId>
          <ApplicationData>
            {data}
          </ApplicationData>
        </Change>
      </Commands>
    </Collection>
  </Collections>
</Sync>"""


def sync_delete(folder_id: str, sync_key: str, server_id: str) -> str:
    return f"""<?xml version="1.0" encoding="utf-8"?>
<Sync xmlns="AirSync:">
  <Collections>
    <Collection>
      <SyncKey>{sync_key}</SyncKey>
      <CollectionId>{folder_id}</CollectionId>
      <Commands>
        <Delete>
          <ServerId>{server_id}</ServerId>
        </Delete>
      </Commands>
    </Collection>
  </Collections>
</Sync>"""


def sync_add_event(folder_id: str, sync_key: str, event: dict) -> str:
    client_id = str(uuid.uuid4())
    data = _event_app_data(event)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<Sync xmlns="AirSync:" xmlns:calendar="Calendar:">
  <Collections>
    <Collection>
      <SyncKey>{sync_key}</SyncKey>
      <CollectionId>{folder_id}</CollectionId>
      <Commands>
        <Add>
          <ClientId>{client_id}</ClientId>
          <ApplicationData>
            {data}
          </ApplicationData>
        </Add>
      </Commands>
    </Collection>
  </Collections>
</Sync>"""


def sync_change_event(folder_id: str, sync_key: str, server_id: str, event: dict) -> str:
    data = _event_app_data(event)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<Sync xmlns="AirSync:" xmlns:calendar="Calendar:">
  <Collections>
    <Collection>
      <SyncKey>{sync_key}</SyncKey>
      <CollectionId>{folder_id}</CollectionId>
      <Commands>
        <Change>
          <ServerId>{server_id}</ServerId>
          <ApplicationData>
            {data}
          </ApplicationData>
        </Change>
      </Commands>
    </Collection>
  </Collections>
</Sync>"""


# ── Private helpers ────────────────────────────────────────────────────────────

def _opt(tag: str, value: str | None) -> str:
    if value is None:
        return ""
    escaped = str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f"<{tag}>{escaped}</{tag}>"


def _contact_app_data(c: dict) -> str:
    return (
        _opt("contacts:FileAs", c.get("display_name"))
        + _opt("contacts:FirstName", c.get("first_name"))
        + _opt("contacts:LastName", c.get("last_name"))
        + _opt("contacts:Email1Address", c.get("email"))
        + _opt("contacts:MobilePhoneNumber", c.get("phone"))
        + _opt("contacts:CompanyName", c.get("company"))
        + _opt("contacts:JobTitle", c.get("job_title"))
    )


def _event_app_data(e: dict) -> str:
    # EAS expects UTC timestamps in format: 20060102T150405Z
    return (
        _opt("calendar:Subject", e.get("subject"))
        + _opt("calendar:StartTime", _to_eas_dt(e.get("start")))
        + _opt("calendar:EndTime", _to_eas_dt(e.get("end")))
        + _opt("calendar:Location", e.get("location"))
        + _opt("calendar:Body", e.get("body"))
        + _opt("calendar:AllDayEvent", "1" if e.get("all_day") else "0")
        + "<calendar:MeetingStatus>0</calendar:MeetingStatus>"
    )


def _to_eas_dt(iso: str | None) -> str | None:
    """Convert ISO 8601 string to EAS compact UTC format."""
    if not iso:
        return None
    from datetime import datetime, timezone
    try:
        # Handle both Z suffix and +00:00 offset
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        dt = dt.astimezone(timezone.utc)
        return dt.strftime("%Y%m%dT%H%M%SZ")
    except ValueError:
        return iso
