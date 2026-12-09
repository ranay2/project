import React, { useState } from "react";
import { apiRequest } from "../api.js";

export default function AuthPage({ onLogin }) {
  const [mode, setMode] = useState("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    try {
      const path = mode === "login" ? "/auth/login" : "/auth/register";
      const body = mode === "login" ? { email, password } : { full_name: fullName, email, password };
      const session = await apiRequest(path, { method: "POST", body });
      onLogin(session);
    } catch (err) {
      setError(err.message);
    }
  };

  const demoLogin = async (demoEmail) => {
    setError("");
    try {
      const session = await apiRequest("/auth/login", {
        method: "POST",
        body: { email: demoEmail, password: "Password123!" },
      });
      onLogin(session);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="grid-2">
      <div className="card">
        <h2>{mode === "login" ? "Sign In" : "Create Passenger Account"}</h2>
        {error && <div className="alert alert-error">{error}</div>}
        <form onSubmit={submit}>
          {mode === "register" && (
            <>
              <label>Full Name</label>
              <input value={fullName} onChange={(e) => setFullName(e.target.value)} required />
            </>
          )}
          <label>Email</label>
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          <label>Password</label>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          <div className="btn-row">
            <button type="submit">{mode === "login" ? "Login" : "Register"}</button>
            <button type="button" className="secondary" onClick={() => setMode(mode === "login" ? "register" : "login")}>
              {mode === "login" ? "Need an account? Register" : "Already have an account? Login"}
            </button>
          </div>
        </form>
      </div>

      <div className="card">
        <h2>Quick Demo Accounts</h2>
        <p style={{ fontSize: "0.9rem", color: "#475569" }}>
          Password for all seeded demo accounts: <code>Password123!</code>
        </p>
        <div className="btn-row" style={{ flexDirection: "column" }}>
          <button onClick={() => demoLogin("passenger@airport.test")}>Login as Passenger (Sara Ali)</button>
          <button onClick={() => demoLogin("passenger2@airport.test")} className="secondary">
            Login as Passenger 2 (Omar Hassan)
          </button>
          <button onClick={() => demoLogin("staff@airport.test")} className="success">
            Login as Lost-Property Staff (Karim Nabil)
          </button>
          <button onClick={() => demoLogin("admin@airport.test")} style={{ background: "#7c3aed" }}>
            Login as System Admin (Mona Adel)
          </button>
        </div>
      </div>
    </div>
  );
}