import { useState, useEffect } from "react";
import NavBar from "../components/NavBar";
import {
  getMailFolders,
  createMailFolder,
  getMessages,
  moveMessages,
  summarize,
  type MailFolder,
  type MailMessage,
  type SummaryGroup,
} from "../api";

function fmtDate(iso?: string) {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export default function MailPage() {
  const [folders, setFolders] = useState<MailFolder[]>([]);
  const [folderId, setFolderId] = useState("inbox");
  const [messages, setMessages] = useState<MailMessage[]>([]);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [moveTarget, setMoveTarget] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [summarizing, setSummarizing] = useState(false);
  const [groups, setGroups] = useState<SummaryGroup[]>([]);

  useEffect(() => { loadFolders(); }, []);
  useEffect(() => { loadMessages(); }, [folderId]);

  async function loadFolders() {
    try {
      const f = await getMailFolders();
      setFolders(f);
    } catch (err: any) {
      setError(err.response?.data?.detail ?? "Failed to load folders");
    }
  }

  async function loadMessages() {
    setLoading(true);
    setError("");
    setSelected(new Set());
    try {
      setMessages(await getMessages(folderId));
    } catch (err: any) {
      setError(err.response?.data?.detail ?? "Failed to load messages");
    } finally {
      setLoading(false);
    }
  }

  async function handleNewFolder() {
    const name = prompt("New folder name:");
    if (!name) return;
    try {
      await createMailFolder(name);
      await loadFolders();
    } catch (err: any) {
      alert(err.response?.data?.detail ?? "Failed to create folder");
    }
  }

  function toggleSelected(id: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  }

  async function handleMove() {
    if (!moveTarget || selected.size === 0) return;
    try {
      await moveMessages(Array.from(selected), moveTarget);
      await loadMessages();
      await loadFolders();
    } catch (err: any) {
      alert(err.response?.data?.detail ?? "Move failed");
    }
  }

  async function handleSummarize(mode: "selected" | "folder" | "sender") {
    setSummarizing(true);
    setGroups([]);
    setError("");
    try {
      const payload =
        mode === "selected"
          ? { message_ids: Array.from(selected), group_by: "none" }
          : mode === "sender"
          ? { folder_id: folderId, group_by: "sender" }
          : { folder_id: folderId, group_by: "none" };
      const res = await summarize(payload);
      setGroups(res.groups);
    } catch (err: any) {
      setError(err.response?.data?.detail ?? "Summarize failed");
    } finally {
      setSummarizing(false);
    }
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <NavBar />
      <main className="max-w-6xl mx-auto px-6 py-8">
        <h2 className="text-xl font-semibold text-gray-800 mb-6">Mail</h2>

        {error && (
          <p className="text-sm text-red-600 bg-red-50 border border-red-200 rounded-lg px-4 py-3 mb-4">{error}</p>
        )}

        <div className="flex gap-6">
          {/* Sidebar */}
          <div className="w-56 shrink-0">
            <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
              <ul className="divide-y divide-gray-100">
                {folders.map((f) => (
                  <li key={f.id}>
                    <button
                      onClick={() => setFolderId(f.id)}
                      className={`w-full text-left px-4 py-2 text-sm flex justify-between items-center transition-colors ${
                        folderId === f.id ? "bg-blue-50 text-blue-700 font-medium" : "text-gray-700 hover:bg-gray-50"
                      }`}
                    >
                      <span>{f.name}</span>
                      {f.unread_count > 0 && (
                        <span className="text-xs bg-blue-600 text-white rounded-full px-2 py-0.5">{f.unread_count}</span>
                      )}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
            <button
              onClick={handleNewFolder}
              className="mt-3 w-full text-sm text-blue-600 hover:underline"
            >
              + New folder
            </button>
          </div>

          {/* Message list */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-3 mb-4 flex-wrap">
              <select
                value={moveTarget}
                onChange={(e) => setMoveTarget(e.target.value)}
                className="border border-gray-300 rounded-lg px-3 py-1.5 text-sm"
              >
                <option value="">Move to…</option>
                {folders.map((f) => (
                  <option key={f.id} value={f.id}>{f.name}</option>
                ))}
              </select>
              <button
                onClick={handleMove}
                disabled={!moveTarget || selected.size === 0}
                className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium rounded-lg px-3 py-1.5 transition-colors"
              >
                Move
              </button>

              <span className="text-gray-300">|</span>

              <button
                onClick={() => handleSummarize("selected")}
                disabled={summarizing || selected.size === 0}
                className="text-sm text-gray-700 border border-gray-300 rounded-lg px-3 py-1.5 hover:bg-gray-50 disabled:opacity-50"
              >
                Summarize selected
              </button>
              <button
                onClick={() => handleSummarize("folder")}
                disabled={summarizing || messages.length === 0}
                className="text-sm text-gray-700 border border-gray-300 rounded-lg px-3 py-1.5 hover:bg-gray-50 disabled:opacity-50"
              >
                Summarize folder
              </button>
              <button
                onClick={() => handleSummarize("sender")}
                disabled={summarizing || messages.length === 0}
                className="text-sm text-gray-700 border border-gray-300 rounded-lg px-3 py-1.5 hover:bg-gray-50 disabled:opacity-50"
              >
                Summarize per-sender
              </button>
            </div>

            {loading ? (
              <p className="text-sm text-gray-500">Loading…</p>
            ) : messages.length === 0 ? (
              <p className="text-sm text-gray-500">No messages found.</p>
            ) : (
              <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="bg-gray-50 border-b border-gray-200 text-left text-xs font-semibold text-gray-500 uppercase tracking-wide">
                      <th className="px-4 py-3 w-8"></th>
                      <th className="px-4 py-3">From</th>
                      <th className="px-4 py-3">Subject</th>
                      <th className="px-4 py-3">Date</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {messages.map((m) => (
                      <tr key={m.id} className="hover:bg-gray-50">
                        <td className="px-4 py-3">
                          <input
                            type="checkbox"
                            checked={selected.has(m.id)}
                            onChange={() => toggleSelected(m.id)}
                          />
                        </td>
                        <td className={`px-4 py-3 text-gray-700 ${!m.is_read ? "font-bold" : ""}`}>{m.sender || "—"}</td>
                        <td className={`px-4 py-3 text-gray-700 ${!m.is_read ? "font-bold" : ""}`}>{m.subject || "(no subject)"}</td>
                        <td className="px-4 py-3 text-gray-500">{fmtDate(m.received)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {summarizing && <p className="text-sm text-gray-500 mt-4">Summarizing…</p>}

            {groups.length > 0 && (
              <div className="mt-6 space-y-4">
                {groups.map((g, i) => (
                  <div key={i} className="bg-white rounded-xl shadow-sm border border-gray-200 p-4">
                    <h3 className="text-sm font-semibold text-gray-800 mb-2">{g.group}</h3>
                    <pre className="whitespace-pre-wrap text-sm text-gray-700 font-sans">{g.summary}</pre>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
