"""
Pure-Python EAS WBXML codec (decoder + encoder).

EAS 14.1 uses bit 6 (0x40) as the CONTENT bit — the opposite of the WBXML 1.3
spec which uses bit 7 (0x80). This is confirmed empirically: Exchange 2019
responds with tokens like 0x56 (FolderSync=0x16|0x40) and 0x4c (Status=0x0C|0x40).
"""
from __future__ import annotations

from io import BytesIO
from xml.sax.saxutils import escape
import xml.etree.ElementTree as ET

# ── Code-page tables ───────────────────────────────────────────────────────────
# page → (ns_prefix, namespace_uri, {token_code: local_name})

_PAGES: dict[int, tuple[str, str, dict[int, str]]] = {
    0: ("a", "AirSync:", {
        0x05: "Sync",           0x06: "Responses",      0x07: "Add",
        0x08: "Change",         0x09: "Delete",          0x0A: "Fetch",
        0x0B: "SyncKey",        0x0C: "ClientId",        0x0D: "ServerId",
        0x0E: "Status",         0x0F: "Collection",      0x10: "Class",
        0x11: "Version",        0x12: "Collections",     0x13: "ApplicationData",
        0x14: "DeletesAsMoves", 0x15: "GetChanges",      0x16: "MoreAvailable",
        0x17: "WindowSize",     0x18: "Commands",        0x19: "Options",
        0x1A: "FilterType",     0x1D: "Conflict",        0x20: "ContainerClass",
        0x26: "MIMESupport",    0x27: "MIMETruncation",  0x28: "Wait",
        0x29: "Limit",          0x2A: "Partial",         0x2B: "ConversationMode",
        0x2C: "MaxItems",       0x2D: "HeartbeatInterval",
        0x2E: "CollectionId",
    }),
    1: ("c", "Contacts:", {
        0x05: "Anniversary",         0x06: "AssistantName",
        0x07: "AssistantPhoneNumber", 0x08: "Birthday",
        0x09: "Body",                0x0C: "Business2PhoneNumber",
        0x0D: "BusinessAddressCity", 0x0E: "BusinessAddressCountry",
        0x0F: "BusinessAddressPostalCode",
        0x10: "BusinessAddressState", 0x11: "BusinessAddressStreet",
        0x12: "BusinessFaxNumber",   0x13: "BusinessPhoneNumber",
        0x14: "CarPhoneNumber",      0x15: "Categories",
        0x16: "Category",            0x17: "Children",
        0x18: "Child",               0x19: "CompanyName",
        0x1A: "Department",          0x1B: "Email1Address",
        0x1C: "Email2Address",       0x1D: "Email3Address",
        0x1E: "FileAs",              0x1F: "FirstName",
        0x20: "Home2PhoneNumber",    0x21: "HomeAddressCity",
        0x22: "HomeAddressCountry",  0x23: "HomeAddressPostalCode",
        0x24: "HomeAddressState",    0x25: "HomeAddressStreet",
        0x26: "HomeFaxNumber",       0x27: "HomePhoneNumber",
        0x28: "JobTitle",            0x29: "LastName",
        0x2A: "MiddleName",          0x2B: "MobilePhoneNumber",
        0x2C: "OfficeLocation",      0x2D: "OtherAddressCity",
        0x2E: "OtherAddressCountry", 0x2F: "OtherAddressPostalCode",
        0x30: "OtherAddressState",   0x31: "OtherAddressStreet",
        0x32: "PagerNumber",         0x33: "RadioPhoneNumber",
        0x34: "Spouse",              0x35: "Suffix",
        0x36: "Title",               0x37: "Webpage",
        0x38: "YomiCompanyName",     0x39: "YomiFirstName",
        0x3A: "YomiLastName",        0x3C: "Picture",
        0x3D: "Alias",               0x3E: "WeightedRank",
    }),
    3: ("cal", "Calendar:", {
        0x05: "Timezone",        0x06: "AllDayEvent",     0x07: "Attendees",
        0x08: "Attendee",        0x09: "Email",           0x0A: "DisplayName",
        0x0B: "Body",            0x0D: "BusyStatus",      0x0E: "Categories",
        0x0F: "Category",        0x11: "DtStamp",         0x12: "EndTime",
        0x13: "Exception",       0x14: "Exceptions",      0x15: "Deleted",
        0x16: "ExceptionStartTime",                        0x17: "Location",
        0x18: "MeetingStatus",   0x19: "OrganizerEmail",  0x1A: "OrganizerName",
        0x1B: "Recurrence",      0x1C: "Type",            0x1D: "Until",
        0x1E: "Occurrences",     0x1F: "Interval",        0x20: "DayOfWeek",
        0x21: "DayOfMonth",      0x22: "WeekOfMonth",     0x23: "MonthOfYear",
        0x24: "Reminder",        0x25: "Sensitivity",     0x26: "Subject",
        0x27: "StartTime",       0x28: "UID",             0x29: "AttendeeStatus",
        0x2A: "AttendeeType",    0x33: "NativeBodyType",  0x34: "ContentClass",
        0x36: "DisallowNewTimeProposal",
        0x37: "ResponseRequested",
        0x38: "AppointmentReplyTime",
        0x39: "ResponseType",    0x3A: "CalendarType",    0x3B: "IsLeapMonth",
        0x3C: "FirstDayOfWeek",
    }),
    7: ("fh", "FolderHierarchy:", {
        0x05: "Folders",      0x06: "Folder",       0x07: "DisplayName",
        0x08: "ServerId",     0x09: "ParentId",      0x0A: "Type",
        0x0B: "Response",     0x0C: "Status",        0x0D: "ContentClass",
        0x0E: "Changes",      0x0F: "Add",           0x10: "Delete",
        0x11: "Update",       0x12: "SyncKey",       0x13: "FolderCreate",
        0x14: "FolderDelete", 0x15: "FolderUpdate",  0x16: "FolderSync",
        0x17: "Count",        0x18: "Version",
    }),
    14: ("prov", "Provision:", {
        0x05: "Provision",     0x06: "Policies",      0x07: "Policy",
        0x08: "PolicyType",    0x09: "PolicyKey",      0x0A: "Data",
        0x0B: "Status",        0x0C: "RemoteWipe",     0x0D: "EASProvisionDoc",
        0x0E: "DevicePasswordEnabled",
        0x0F: "AlphanumericDevicePasswordRequired",
        0x10: "DeviceEncryptionEnabled",
        0x11: "PasswordRecoveryEnabled",
        0x13: "AttachmentsEnabled",
        0x14: "MinDevicePasswordLength",
        0x15: "MaxInactivityTimeDeviceLock",
        0x16: "MaxDevicePasswordFailedAttempts",
        0x17: "MaxAttachmentSize",
        0x18: "AllowSimpleDevicePassword",
        0x19: "DevicePasswordExpiration",
        0x1A: "DevicePasswordHistory",
    }),
    18: ("asb", "AirSyncBase:", {
        0x05: "BodyPreference",   0x06: "Type",           0x07: "TruncationSize",
        0x08: "AllOrNone",        0x0A: "Body",           0x0B: "Data",
        0x0C: "EstimatedDataSize", 0x0D: "Truncated",     0x0E: "Attachments",
        0x0F: "Attachment",       0x10: "DisplayName",    0x11: "FileReference",
        0x12: "Method",           0x13: "ContentId",      0x14: "ContentLocation",
        0x15: "IsInline",         0x16: "NativeBodyType", 0x17: "ContentType",
        0x18: "Preview",          0x1A: "BodyPart",       0x1B: "Status",
    }),
}

# Reverse lookup: namespace_uri → (page, {local_name: token})
_NS_TO_PAGE: dict[str, tuple[int, dict[str, int]]] = {
    ns: (page, {name: tok for tok, name in tags.items()})
    for page, (_, ns, tags) in _PAGES.items()
}

# ── WBXML token constants ──────────────────────────────────────────────────────
_SWITCH_PAGE = 0x00
_END         = 0x01
_ENTITY      = 0x02
_STR_I       = 0x03
_LITERAL     = 0x04
_EXT_I_0     = 0x40
_EXT_I_1     = 0x41
_EXT_I_2     = 0x42
_EXT_T_0     = 0x80
_EXT_T_1     = 0x81
_EXT_T_2     = 0x82
_STR_T       = 0x83
_LITERAL_A   = 0x84
_EXT_0       = 0xC0
_EXT_1       = 0xC1
_EXT_2       = 0xC2
_OPAQUE      = 0xC3
_LITERAL_C   = 0x44
_LITERAL_AC  = 0xC4

# EAS Exchange uses bit 6 (0x40) as the CONTENT bit (not the standard bit 7).
# Bit 7 (0x80) is used for attributes (which EAS never uses in practice).
_HAS_CONTENT = 0x40
_HAS_ATTRS   = 0x80


# ── Decoder ───────────────────────────────────────────────────────────────────

def decode(data: bytes) -> str:
    """Decode EAS WBXML bytes to an XML string."""
    stream = BytesIO(data)

    # Header
    raw = stream.read(1)
    if not raw:
        raise ValueError("Empty WBXML data")
    _version = raw[0]
    _pub_id = _mb_uint32(stream)
    _charset = _mb_uint32(stream)
    strtbl_len = _mb_uint32(stream)
    string_table = stream.read(strtbl_len) if strtbl_len else b""

    ns_decls = " ".join(
        f'xmlns:{pfx}="{uri}"'
        for _, (pfx, uri, _) in _PAGES.items()
    )

    out: list[str] = ['<?xml version="1.0" encoding="utf-8"?>']
    element_stack: list[str] = []
    current_page = 0
    root_written = False

    def _pfx(page: int) -> str:
        info = _PAGES.get(page)
        return info[0] if info else f"p{page:02X}"

    def _local(page: int, code: int) -> str:
        info = _PAGES.get(page)
        if info:
            name = info[2].get(code)
            if name:
                return name
        return f"Unknown_{code:02X}"

    def _read_str_i() -> str:
        buf: list[int] = []
        while True:
            b = stream.read(1)
            if not b or b[0] == 0x00:
                break
            buf.append(b[0])
        return bytes(buf).decode("utf-8", errors="replace")

    def _read_str_t(offset: int) -> str:
        end = offset
        while end < len(string_table) and string_table[end] != 0:
            end += 1
        return string_table[offset:end].decode("utf-8", errors="replace")

    def _read_opaque() -> bytes:
        length = _mb_uint32(stream)
        return stream.read(length)

    while True:
        raw = stream.read(1)
        if not raw:
            break
        token = raw[0]

        if token == _SWITCH_PAGE:
            current_page = stream.read(1)[0]
            continue

        if token == _END:
            if element_stack:
                qtag = element_stack.pop()
                out.append(f"</{qtag}>")
            continue

        if token == _STR_I:
            out.append(escape(_read_str_i()))
            continue

        if token == _STR_T:
            offset = _mb_uint32(stream)
            out.append(escape(_read_str_t(offset)))
            continue

        if token == _OPAQUE:
            raw_bytes = _read_opaque()
            try:
                out.append(escape(raw_bytes.decode("utf-8")))
            except UnicodeDecodeError:
                import base64
                out.append(base64.b64encode(raw_bytes).decode())
            continue

        if token == _ENTITY:
            _mb_uint32(stream)
            continue

        if token in (_EXT_I_0, _EXT_I_1, _EXT_I_2):
            _read_str_i()
            continue

        if token in (_EXT_T_0, _EXT_T_1, _EXT_T_2):
            _mb_uint32(stream)
            continue

        if token in (_EXT_0, _EXT_1, _EXT_2):
            continue

        if token in (_LITERAL, _LITERAL_C, _LITERAL_A, _LITERAL_AC):
            _mb_uint32(stream)
            continue

        # Tag token
        has_attrs   = bool(token & _HAS_ATTRS)
        has_content = bool(token & _HAS_CONTENT)
        tag_code    = token & 0x3F

        pfx   = _pfx(current_page)
        local = _local(current_page, tag_code)
        qtag  = f"{pfx}:{local}"

        if not root_written:
            extra = f" {ns_decls}"
            root_written = True
        else:
            extra = ""

        if has_attrs:
            # EAS never uses WBXML attributes; skip until END of attr list
            while True:
                ab = stream.read(1)
                if not ab or ab[0] == _END:
                    break
                if ab[0] == _STR_I:
                    _read_str_i()
                elif ab[0] == _STR_T:
                    _mb_uint32(stream)

        if has_content:
            out.append(f"<{qtag}{extra}>")
            element_stack.append(qtag)
        else:
            out.append(f"<{qtag}{extra}/>")

    return "".join(out)


# ── Encoder ───────────────────────────────────────────────────────────────────

def encode(xml_str: str) -> bytes:
    """
    Encode an EAS XML string to WBXML bytes.
    Uses bit 6 (0x40) as the content bit, matching what Exchange expects.
    Raises ValueError for unknown namespaces or element names.
    """
    text = xml_str.strip()
    if text.startswith("<?xml"):
        text = text[text.index("?>") + 2:].strip()

    root = ET.fromstring(text)

    out = bytearray([0x03, 0x01, 0x6A, 0x00])  # WBXML 1.3 header, UTF-8, no strtbl
    cur_page: list[int] = [0]  # page 0 is the implicit default; don't emit SWITCH_PAGE(0)

    def _emit_page(page: int) -> None:
        if page != cur_page[0]:
            out.extend([_SWITCH_PAGE, page])
            cur_page[0] = page

    def _emit_elem(e: ET.Element) -> None:
        tag = e.tag
        if tag.startswith("{"):
            ns  = tag[1:tag.index("}")]
            loc = tag[tag.index("}") + 1:]
        else:
            ns  = ""
            loc = tag

        page_info = _NS_TO_PAGE.get(ns)
        if not page_info:
            raise ValueError(f"Unknown EAS namespace: {ns!r} (element {loc!r})")
        page, name_to_code = page_info
        code = name_to_code.get(loc)
        if code is None:
            raise ValueError(f"Unknown EAS element {loc!r} in namespace {ns!r}")

        _emit_page(page)

        text_content = (e.text or "").strip()
        has_content  = bool(text_content) or len(e) > 0
        out.append(code | (_HAS_CONTENT if has_content else 0x00))

        if has_content:
            if text_content:
                out.append(_STR_I)
                out.extend(text_content.encode("utf-8"))
                out.append(0x00)
            for child in e:
                _emit_elem(child)
            out.append(_END)

    _emit_elem(root)
    return bytes(out)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _mb_uint32(stream: BytesIO) -> int:
    """Read a WBXML multi-byte unsigned integer."""
    result = 0
    while True:
        raw = stream.read(1)
        if not raw:
            break
        b = raw[0]
        result = (result << 7) | (b & 0x7F)
        if not (b & 0x80):
            break
    return result
