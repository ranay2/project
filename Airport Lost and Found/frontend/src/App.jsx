import React, { useState } from "react";
import AuthPage from "./components/AuthPage.jsx";
import PassengerPortal from "./components/PassengerPortal.jsx";
import StaffPortal from "./components/StaffPortal.jsx";
import AdminPortal from "./components/AdminPortal.jsx";

export default function App() {
  const [auth, setAuth] = useState(() => {
    const saved = localStorage.getItem("airport_auth");
    return saved ? JSON.parse(saved) : null;
  });

  const handleLogin = (session) => {
    localStorage.setItem("airport_auth", JSON.stringify(session));
    setAuth(session);
  };

  const handleLogout = () => {
    localStorage.removeItem("airport_auth");
    setAuth(null);
  };

  return (
    <div>
      <header className="topbar">
        <h1>Airport Lost Baggage & Lost Property System</h1>
        {auth && (
          <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
            <span>
              {auth.full_name} <strong>({auth.role})</strong>
            </span>
            <button className="secondary" onClick={handleLogout}>
              Logout
            </button>
          </div>
        )}
      </header>

      <main className="container">
        {!auth ? (
          <AuthPage onLogin={handleLogin} />
        ) : auth.role === "Passenger" ? (
          <PassengerPortal auth={auth} />
        ) : auth.role === "Staff" ? (
          <StaffPortal auth={auth} />
        ) : (
          <AdminPortal auth={auth} />
        )}
      </main>
    </div>
  );
}