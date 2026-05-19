import { useState, useEffect, FormEvent } from "react";
import type { Contact } from "../api";

interface Props {
  initial?: Contact | null;
  onSave: (data: Omit<Contact, "id">) => void;
  onClose: () => void;
}

const EMPTY: Omit<Contact, "id"> = {
  display_name: "",
  first_name: "",
  last_name: "",
  email: "",
  phone: "",
  company: "",
  job_title: "",
};

export default function ContactModal({ initial, onSave, onClose }: Props) {
  const [form, setForm] = useState<Omit<Contact, "id">>(EMPTY);

  useEffect(() => {
    setForm(initial ? { ...EMPTY, ...initial } : EMPTY);
  }, [initial]);

  function set(field: keyof typeof EMPTY, value: string) {
    setForm((f) => ({ ...f, [field]: value }));
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    onSave(form);
  }

  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-md p-6">
        <h2 className="text-lg font-semibold text-gray-800 mb-4">
          {initial ? "Edit Contact" : "New Contact"}
        </h2>
        <form onSubmit={handleSubmit} className="space-y-3">
          {(
            [
              ["display_name", "Display Name"],
              ["first_name", "First Name"],
              ["last_name", "Last Name"],
              ["email", "Email"],
              ["phone", "Phone"],
              ["company", "Company"],
              ["job_title", "Job Title"],
            ] as [keyof typeof EMPTY, string][]
          ).map(([field, label]) => (
            <div key={field}>
              <label className="block text-xs font-medium text-gray-600 mb-1">{label}</label>
              <input
                type={field === "email" ? "email" : "text"}
                value={form[field] ?? ""}
                onChange={(e) => set(field, e.target.value)}
                className="w-full border border-gray-300 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          ))}
          <div className="flex gap-2 pt-2">
            <button
              type="submit"
              className="flex-1 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg py-2 transition-colors"
            >
              Save
            </button>
            <button
              type="button"
              onClick={onClose}
              className="flex-1 border border-gray-300 text-gray-700 text-sm font-medium rounded-lg py-2 hover:bg-gray-50 transition-colors"
            >
              Cancel
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
