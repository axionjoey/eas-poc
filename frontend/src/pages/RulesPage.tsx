import { useState, useEffect, FormEvent } from "react";
import NavBar from "../components/NavBar";
import {
  getRules,
  createRule,
  updateRule,
  deleteRule,
  runRules,
  getRuleLog,
  getMailFolders,
  type Rule,
  type MailFolder,
  type RuleRunResult,
  type MoveLogEntry,
} from "../api";

function fmtDate(iso?: string) {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

const FIELD_OPTIONS = ["sender", "sender_domain", "subject"];

export default function RulesPage() {
  const [rules, setRules] = useState<Rule[]>([]);
  const [folders, setFolders] = useState<MailFolder[]>([]);
  const [log, setLog] = useState<MoveLogEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [field, setField] = useState("sender");
  const [pattern, setPattern] = useState("");
  const [targetFolderId, setTargetFolderId] = useState("");

  const [useAi, setUseAi] = useState(false);
  const [running, setRunning] = useState(false);
  const [runResult, setRunResult] = useState<RuleRunResult | null>(null);

  useEffect(() => { load(); }, []);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const [r, f, l] = await Promise.all([getRules(), getMailFolders(), getRuleLog()]);
      setRules(r);
      setFolders(f);
      setLog(l);
      if (!targetFolderId && f.length > 0) setTargetFolderId(f[0].id);
    } catch (err: any) {
      setError(err.response?.data?.detail ?? "Failed to load rules");
    } finally {
      setLoading(false);
    }
  }

  async function handleAddRule(e: FormEvent) {
    e.preventDefault();
    if (!pattern.trim() || !targetFolderId) return;
    const folder = folders.find((f) => f.id === targetFolderId);
    if (!folder) return;
    try {
      await createRule({
        field,
        pattern,
        target_folder_id: folder.id,
        target_folder_name: folder.name,
        enabled: true,
      });
      setPattern("");
      await load();
    } catch (err: any) {
      alert(err.response?.data?.detail ?? "Failed to create rule");
    }
  }

  async function handleToggle(rule: Rule) {
    try {
      await updateRule(rule.id, { ...rule, enabled: !rule.enabled });
      await load();
    } catch (err: any) {
      alert(err.response?.data?.detail ?? "Failed to update rule");
    }
  }

  async function handleDelete(id: string) {
    if (!confirm("Delete this rule?")) return;
    try {
      await deleteRule(id);
      await load();
    } catch (err: any) {
      alert(err.response?.data?.detail ?? "Failed to delete rule");
    }
  }

  async function handleRun() {
    setRunning(true);
    setRunResult(null);
    setError("");
    try {
      const result = await runRules(useAi);
      setRunResult(result);
      await load();
    } catch (err: any) {
      setError(err.response?.data?.detail ?? "Rule run failed");
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <NavBar />
      <main className="max-w-5xl mx-auto px-6 py-8">
        <h2 className="text-xl font-semibold text-gray-800 mb-6">Mail Rules</h2>

        {error && (
          <p className="text-sm text-red-600 bg-red-50 border border-red-200 rounded-lg px-4 py-3 mb-4">{error}</p>
        )}

        <form
          onSubmit={handleAddRule}
          className="bg-white rounded-xl shadow-sm border border-gray-200 p-4 mb-6 flex items-end gap-3 flex-wrap"
        >
          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1">Field</label>
            <select
              value={field}
              onChange={(e) => setField(e.target.value)}
              className="border border-gray-300 rounded-lg px-3 py-1.5 text-sm"
            >
              {FIELD_OPTIONS.map((f) => (
                <option key={f} value={f}>{f}</option>
              ))}
            </select>
          </div>
          <div className="flex-1 min-w-[160px]">
            <label className="block text-xs font-medium text-gray-500 mb-1">Pattern</label>
            <input
              value={pattern}
              onChange={(e) => setPattern(e.target.value)}
              placeholder="e.g. billing@vendor.com"
              className="w-full border border-gray-300 rounded-lg px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1">Target folder</label>
            <select
              value={targetFolderId}
              onChange={(e) => setTargetFolderId(e.target.value)}
              className="border border-gray-300 rounded-lg px-3 py-1.5 text-sm"
            >
              {folders.map((f) => (
                <option key={f.id} value={f.id}>{f.name}</option>
              ))}
            </select>
          </div>
          <button
            type="submit"
            className="bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg px-4 py-2 transition-colors"
          >
            + Add Rule
          </button>
        </form>

        {loading ? (
          <p className="text-sm text-gray-500">Loading…</p>
        ) : rules.length === 0 ? (
          <p className="text-sm text-gray-500 mb-6">No rules yet.</p>
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden mb-6">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-gray-50 border-b border-gray-200 text-left text-xs font-semibold text-gray-500 uppercase tracking-wide">
                  <th className="px-4 py-3">Field</th>
                  <th className="px-4 py-3">Pattern</th>
                  <th className="px-4 py-3">Target folder</th>
                  <th className="px-4 py-3">Enabled</th>
                  <th className="px-4 py-3"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {rules.map((r) => (
                  <tr key={r.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 text-gray-700">{r.field}</td>
                    <td className="px-4 py-3 text-gray-700">{r.pattern}</td>
                    <td className="px-4 py-3 text-gray-700">{r.target_folder_name}</td>
                    <td className="px-4 py-3">
                      <input type="checkbox" checked={r.enabled} onChange={() => handleToggle(r)} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => handleDelete(r.id)}
                        className="text-red-500 hover:underline text-xs"
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex items-center gap-3 mb-4">
          <button
            onClick={handleRun}
            disabled={running}
            className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium rounded-lg px-4 py-2 transition-colors"
          >
            {running ? "Running…" : "Run rules now"}
          </button>
          <label className="flex items-center gap-2 text-sm text-gray-600">
            <input type="checkbox" checked={useAi} onChange={(e) => setUseAi(e.target.checked)} />
            Use AI for unmatched
          </label>
        </div>

        {runResult && (
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-4 mb-6">
            <p className="text-sm text-gray-700 mb-2">
              Scanned {runResult.scanned} message(s), moved {runResult.moved.length} ({runResult.ai_moved} by AI).
            </p>
            {runResult.moved.length > 0 && (
              <ul className="text-sm text-gray-600 space-y-1">
                {runResult.moved.map((m, i) => (
                  <li key={i}>
                    {m.subject || "(no subject)"} from {m.sender || "—"} → {m.folder_name}
                    {m.by_ai ? " (AI)" : ""}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        <h3 className="text-lg font-semibold text-gray-800 mb-3">Recent activity</h3>
        {log.length === 0 ? (
          <p className="text-sm text-gray-500">No moves logged yet.</p>
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-gray-50 border-b border-gray-200 text-left text-xs font-semibold text-gray-500 uppercase tracking-wide">
                  <th className="px-4 py-3">Subject</th>
                  <th className="px-4 py-3">Sender</th>
                  <th className="px-4 py-3">Folder</th>
                  <th className="px-4 py-3">When</th>
                  <th className="px-4 py-3">By</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {log.map((entry, i) => (
                  <tr key={i} className="hover:bg-gray-50">
                    <td className="px-4 py-3 text-gray-700">{entry.subject || "(no subject)"}</td>
                    <td className="px-4 py-3 text-gray-700">{entry.sender || "—"}</td>
                    <td className="px-4 py-3 text-gray-700">{entry.folder_name}</td>
                    <td className="px-4 py-3 text-gray-500">{fmtDate(entry.moved_at)}</td>
                    <td className="px-4 py-3 text-gray-500">{entry.by_ai ? "AI" : "Rule"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </main>
    </div>
  );
}
