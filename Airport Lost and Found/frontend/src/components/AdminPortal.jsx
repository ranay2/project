import React, { useEffect, useState } from "react";
import { apiRequest } from "../api.js";

export default function AdminPortal({ auth }) {
  const [categories, setCategories] = useState([]);
  const [locations, setLocations] = useState([]);
  const [users, setUsers] = useState([]);
  const [outbox, setOutbox] = useState([]);
  const [newCategory, setNewCategory] = useState("");
  const [newLocation, setNewLocation] = useState("");
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  const loadAdminData = async () => {
    try {
      const [cats, locs, usrs, ob] = await Promise.all([
        apiRequest("/config/categories", { token: auth.access_token }),
        apiRequest("/config/locations", { token: auth.access_token }),
        apiRequest("/admin/users", { token: auth.access_token }),
        apiRequest("/admin/outbox", { token: auth.access_token }),
      ]);
      setCategories(cats);
      setLocations(locs);
      setUsers(usrs);
      setOutbox(ob);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadAdminData();
  }, []);

  const addCategory = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await apiRequest("/config/categories", { method: "POST", token: auth.access_token, body: { name: newCategory } });
      setNewCategory("");
      setMsg("Category added dynamically (zero code changes).");
      loadAdminData();
    } catch (err) {
      setError(err.message);
    }
  };

  const addLocation = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await apiRequest("/config/locations", { method: "POST", token: auth.access_token, body: { name: newLocation } });
      setNewLocation("");
      setMsg("Airport location added dynamically (zero code changes).");
      loadAdminData();
    } catch (err) {
      setError(err.message);
    }
  };

  const changeRole = async (userId, role) => {
    setError("");
    try {
      await apiRequest(`/admin/users/${userId}/role`, { method: "PATCH", token: auth.access_token, body: { role } });
      setMsg("User role updated.");
      loadAdminData();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div>
      {msg && <div className="alert alert-success">{msg}</div>}
      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2">
        <div className="card">
          <h2>Dynamic Item Categories (QAS-6)</h2>
          <ul>{categories.map((c) => <li key={c.id}>{c.name}</li>)}</ul>
          <form onSubmit={addCategory}>
            <input placeholder="New category name..." value={newCategory} onChange={(e) => setNewCategory(e.target.value)} required />
            <div className="btn-row"><button type="submit">Add Category</button></div>
          </form>
        </div>

        <div className="card">
          <h2>Dynamic Airport Locations (QAS-6)</h2>
          <ul>{locations.map((l) => <li key={l.id}>{l.name}</li>)}</ul>
          <form onSubmit={addLocation}>
            <input placeholder="New airport location..." value={newLocation} onChange={(e) => setNewLocation(e.target.value)} required />
            <div className="btn-row"><button type="submit">Add Location</button></div>
          </form>
        </div>
      </div>

      <div className="card">
        <h2>Users & Role Management</h2>
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Email</th>
              <th>Role</th>
              <th>Change Role</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id}>
                <td>{u.full_name}</td>
                <td>{u.email}</td>
                <td><span className="badge">{u.role}</span></td>
                <td>
                  <select value={u.role} onChange={(e) => changeRole(u.id, e.target.value)}>
                    <option value="Passenger">Passenger</option>
                    <option value="Staff">Staff</option>
                    <option value="Admin">Admin</option>
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h2>Notification Outbox Queue (QAS-5)</h2>
          <button onClick={loadAdminData}>Refresh</button>
        </div>
        <table>
          <thead>
            <tr>
              <th>Event</th>
              <th>Recipient</th>
              <th>Status</th>
              <th>Retries</th>
            </tr>
          </thead>
          <tbody>
            {outbox.map((o) => (
              <tr key={o.id}>
                <td>{o.event_type}</td>
                <td>{o.recipient_email}</td>
                <td><span className="badge">{o.delivery_status}</span></td>
                <td>{o.retry_count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}