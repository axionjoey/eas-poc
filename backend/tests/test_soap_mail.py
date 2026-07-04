"""
Unit tests for the mail-related SOAP builders/parsers. Pure stdlib — no DB,
no FastAPI, no network.
"""
import pytest

from app.ews import soap_builder as sb
from app.ews import soap_parser as sp

_T = "http://schemas.microsoft.com/exchange/services/2006/types"
_M = "http://schemas.microsoft.com/exchange/services/2006/messages"
_S = "http://schemas.xmlsoap.org/soap/envelope/"


def _envelope(body: str) -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        f'<soap:Envelope xmlns:soap="{_S}" xmlns:t="{_T}" xmlns:m="{_M}">'
        f"<soap:Body>{body}</soap:Body></soap:Envelope>"
    )


# ── Builders ──────────────────────────────────────────────────────────────────

def test_find_messages_builds_folder_and_paging():
    xml = sb.find_messages("inbox", max_entries=50)
    assert '<t:DistinguishedFolderId Id="inbox"/>' in xml
    assert 'MaxEntriesReturned="50"' in xml
    assert "<m:FindItem" in xml


def test_find_messages_custom_folder_uses_folder_id():
    xml = sb.find_messages("AAA123==", max_entries=10)
    assert '<t:FolderId Id="AAA123=="/>' in xml


def test_move_items_includes_all_ids_and_dest_folder():
    xml = sb.move_items(["id-1", "id-2"], "AAA123==")
    assert '<t:ItemId Id="id-1"/>' in xml
    assert '<t:ItemId Id="id-2"/>' in xml
    assert '<t:FolderId Id="AAA123=="/>' in xml
    assert "<m:MoveItem>" in xml


def test_create_mail_folder_escapes_name():
    xml = sb.create_mail_folder('Bills & <Invoices>', parent_folder_id="inbox")
    assert "<t:DisplayName>Bills &amp; &lt;Invoices&gt;</t:DisplayName>" in xml
    assert '<t:DistinguishedFolderId Id="inbox"/>' in xml
    assert "<m:CreateFolder>" in xml


# ── Parsers: FindFolder ───────────────────────────────────────────────────────

def _find_folder_xml(folders_xml: str) -> str:
    return _envelope(
        "<m:FindFolderResponse><m:ResponseMessages>"
        '<m:FindFolderResponseMessage ResponseClass="Success">'
        "<m:ResponseCode>NoError</m:ResponseCode>"
        f"<m:RootFolder><t:Folders>{folders_xml}</t:Folders></m:RootFolder>"
        "</m:FindFolderResponseMessage>"
        "</m:ResponseMessages></m:FindFolderResponse>"
    )


def test_parse_find_folders():
    xml = _find_folder_xml(
        "<t:Folder>"
        '<t:FolderId Id="folder-1"/>'
        "<t:DisplayName>Invoices</t:DisplayName>"
        "<t:TotalCount>12</t:TotalCount>"
        "<t:UnreadCount>3</t:UnreadCount>"
        "<t:FolderClass>IPF.Note</t:FolderClass>"
        "</t:Folder>"
    )
    folders = sp.parse_find_folders(xml)
    assert folders == [
        {"id": "folder-1", "name": "Invoices", "total_count": 12, "unread_count": 3}
    ]


def test_parse_find_folders_skips_non_note_class():
    xml = _find_folder_xml(
        "<t:Folder>"
        '<t:FolderId Id="folder-2"/>'
        "<t:DisplayName>Calendar</t:DisplayName>"
        "<t:TotalCount>0</t:TotalCount>"
        "<t:UnreadCount>0</t:UnreadCount>"
        "<t:FolderClass>IPF.Appointment</t:FolderClass>"
        "</t:Folder>"
    )
    assert sp.parse_find_folders(xml) == []


# ── Parsers: FindItem (messages) ─────────────────────────────────────────────

def _find_item_xml(items_xml: str) -> str:
    return _envelope(
        "<m:FindItemResponse><m:ResponseMessages>"
        '<m:FindItemResponseMessage ResponseClass="Success">'
        "<m:ResponseCode>NoError</m:ResponseCode>"
        f"<m:RootFolder><t:Items>{items_xml}</t:Items></m:RootFolder>"
        "</m:FindItemResponseMessage>"
        "</m:ResponseMessages></m:FindItemResponse>"
    )


def test_parse_find_messages():
    xml = _find_item_xml(
        "<t:Message>"
        '<t:ItemId Id="msg-1" ChangeKey="ck-1"/>'
        "<t:Subject>Hello world</t:Subject>"
        "<t:From><t:Mailbox><t:Name>Alice</t:Name>"
        "<t:EmailAddress>alice@example.com</t:EmailAddress></t:Mailbox></t:From>"
        "<t:DateTimeReceived>2026-07-01T12:00:00Z</t:DateTimeReceived>"
        "<t:IsRead>false</t:IsRead>"
        "</t:Message>"
    )
    messages = sp.parse_find_messages(xml)
    assert messages == [
        {
            "id": "msg-1",
            "subject": "Hello world",
            "sender": "alice@example.com",
            "received": "2026-07-01T12:00:00Z",
            "is_read": False,
        }
    ]


# ── Parsers: GetItem (single message body) ───────────────────────────────────

def test_parse_get_message_includes_body():
    xml = _envelope(
        "<m:GetItemResponse><m:ResponseMessages>"
        '<m:GetItemResponseMessage ResponseClass="Success">'
        "<m:ResponseCode>NoError</m:ResponseCode>"
        "<m:Items><t:Message>"
        '<t:ItemId Id="msg-1" ChangeKey="ck-1"/>'
        "<t:Subject>Invoice #42</t:Subject>"
        "<t:From><t:Mailbox><t:EmailAddress>bill@vendor.com</t:EmailAddress></t:Mailbox></t:From>"
        "<t:DateTimeReceived>2026-07-01T12:00:00Z</t:DateTimeReceived>"
        "<t:IsRead>true</t:IsRead>"
        "<t:Body BodyType=\"Text\">Please pay by Friday.</t:Body>"
        "</t:Message></m:Items>"
        "</m:GetItemResponseMessage>"
        "</m:ResponseMessages></m:GetItemResponse>"
    )
    msg = sp.parse_get_message(xml)
    assert msg["id"] == "msg-1"
    assert msg["subject"] == "Invoice #42"
    assert msg["sender"] == "bill@vendor.com"
    assert msg["body"] == "Please pay by Friday."
    assert msg["is_read"] is True


def test_parse_get_message_missing_raises():
    xml = _envelope(
        "<m:GetItemResponse><m:ResponseMessages>"
        '<m:GetItemResponseMessage ResponseClass="Success">'
        "<m:ResponseCode>NoError</m:ResponseCode>"
        "<m:Items></m:Items>"
        "</m:GetItemResponseMessage>"
        "</m:ResponseMessages></m:GetItemResponse>"
    )
    with pytest.raises(ValueError):
        sp.parse_get_message(xml)


# ── Parsers: MoveItem ─────────────────────────────────────────────────────────

def test_parse_move_items_returns_new_ids():
    xml = _envelope(
        "<m:MoveItemResponse><m:ResponseMessages>"
        '<m:MoveItemResponseMessage ResponseClass="Success">'
        "<m:ResponseCode>NoError</m:ResponseCode>"
        '<m:Items><t:Message><t:ItemId Id="new-1"/></t:Message>'
        '<t:Message><t:ItemId Id="new-2"/></t:Message></m:Items>'
        "</m:MoveItemResponseMessage>"
        "</m:ResponseMessages></m:MoveItemResponse>"
    )
    assert sp.parse_move_items(xml) == ["new-1", "new-2"]


# ── Parsers: CreateFolder ─────────────────────────────────────────────────────

def test_parse_create_folder_returns_id():
    xml = _envelope(
        "<m:CreateFolderResponse><m:ResponseMessages>"
        '<m:CreateFolderResponseMessage ResponseClass="Success">'
        "<m:ResponseCode>NoError</m:ResponseCode>"
        '<m:Folders><t:Folder><t:FolderId Id="new-folder-1"/></t:Folder></m:Folders>'
        "</m:CreateFolderResponseMessage>"
        "</m:ResponseMessages></m:CreateFolderResponse>"
    )
    assert sp.parse_create_folder(xml) == "new-folder-1"


# ── Error ResponseClass ───────────────────────────────────────────────────────

def test_error_response_class_raises_value_error():
    xml = _envelope(
        "<m:MoveItemResponse><m:ResponseMessages>"
        '<m:MoveItemResponseMessage ResponseClass="Error">'
        "<m:ResponseCode>ErrorItemNotFound</m:ResponseCode>"
        "<m:MessageText>The specified object was not found in the store.</m:MessageText>"
        "</m:MoveItemResponseMessage>"
        "</m:ResponseMessages></m:MoveItemResponse>"
    )
    with pytest.raises(ValueError, match="ErrorItemNotFound"):
        sp.parse_move_items(xml)
