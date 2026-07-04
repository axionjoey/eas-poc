import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import LoginPage from "./pages/LoginPage";
import ContactsPage from "./pages/ContactsPage";
import CalendarPage from "./pages/CalendarPage";
import MailPage from "./pages/MailPage";
import RulesPage from "./pages/RulesPage";

function RequireAuth({ children }: { children: JSX.Element }) {
  const sessionId = localStorage.getItem("session_id");
  if (!sessionId) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/contacts"
          element={<RequireAuth><ContactsPage /></RequireAuth>}
        />
        <Route
          path="/calendar"
          element={<RequireAuth><CalendarPage /></RequireAuth>}
        />
        <Route
          path="/mail"
          element={<RequireAuth><MailPage /></RequireAuth>}
        />
        <Route
          path="/rules"
          element={<RequireAuth><RulesPage /></RequireAuth>}
        />
        <Route path="*" element={<Navigate to="/contacts" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
