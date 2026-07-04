import { Link, useLocation, useNavigate } from "react-router-dom";
import { logout } from "../api";

export default function NavBar() {
  const { pathname } = useLocation();
  const navigate = useNavigate();

  async function handleLogout() {
    try { await logout(); } catch { localStorage.removeItem("session_id"); }
    navigate("/login");
  }

  const linkClass = (path: string) =>
    `px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
      pathname === path
        ? "bg-blue-600 text-white"
        : "text-gray-600 hover:bg-gray-100"
    }`;

  return (
    <nav className="bg-white border-b border-gray-200 px-6 py-3 flex items-center justify-between">
      <div className="flex items-center gap-2">
        <span className="font-bold text-gray-800 mr-4">EAS PoC</span>
        <Link to="/contacts" className={linkClass("/contacts")}>Contacts</Link>
        <Link to="/calendar" className={linkClass("/calendar")}>Calendar</Link>
        <Link to="/mail" className={linkClass("/mail")}>Mail</Link>
        <Link to="/rules" className={linkClass("/rules")}>Rules</Link>
      </div>
      <button
        onClick={handleLogout}
        className="text-sm text-gray-500 hover:text-red-600 transition-colors"
      >
        Logout
      </button>
    </nav>
  );
}
