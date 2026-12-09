import React, { useEffect, useState } from "react";
import { apiRequest } from "../api.js";

export default function StaffPortal({ auth }) {
  const [categories, setCategories] = useState([]);
  const [locations, setLocations] = useState([]);
  const [foundItems, setFoundItems] = useState([]);
  const [reports, setReports] = useState([]);
  const [matches, setMatches] = useState([]);
  const [activeItemId, setActiveItemId] = useState(null);

  const [category, setCategory] = useState("");
  const [color, setColor] = useState("");
  const [description, setDescription] = useState("");
  const [foundLocation, setFoundLocation] = useState("");
  const [foundDate, setFoundDate] = useState("2026-12-09");
  const [search, setSearch] = useState("");

  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  const loadAll = async () => {
    try {
      const [cats, locs, items, reps] = await Promise.all([
        apiRequest("/config/categories", { token: auth.access_token }),
        apiRequest("/config/locations", { token: auth.access_token }),
        apiRequest("/found-items", { token: auth.access_token }),
        apiRequest(`/reports${search ? `?search=${encodeURIComponent(search)}` : ""}`, { token: auth.access_token }),
      ]);
      setCategories(cats);
      setLocations(locs);
      setFoundItems(items);
      setReports(reps);
      if (cats.length && !category) setCategory(cats[0].name);
      if (locs.length && !foundLocation) setFoundLocation(locs[0].name);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const registerFoundItem = async (e) => {
    e.preventDefault();
    setError("");
    setMsg("");
    try {
      await apiRequest("/found-items", {
        method: "POST",
        token: auth.access_token,
        body: { category, color, description, found_location: foundLocation, found_date: foundDate },
      });
      setMsg("Found item registered into inventory.");
      setColor("");
      setDescription("");
      loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const viewMatches = async (itemId) => {
    setError("");
    setActiveItemId(itemId);
    try {
      const data = await apiRequest(`/found-items/${itemId}/matches`, { token: auth.access_token });
      setMatches(data);
    } catch (err) {
      setError(err.message);
    }
  };

  const updateCase = async (reportId, newStatus, foundItemId, matchId = null) => {
    setError("");
    setMsg("");
    try {
      await apiRequest(`/cases/${reportId}/status`, {
        method: "PATCH",
        token: auth.access_token,
        body: { new_status: newStatus, found_item_id: foundItemId, match_id: matchId },
      });
      setMsg(`Case updated to '${newStatus}'.`);
      viewMatches(foundItemId);
      loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const recordHandover = async (matchId, foundItemId) => {
    setError("");
    setMsg("");
    try {
      await apiRequest("/handovers", {
        method: "POST",
        token: auth.access_token,
        body: { match_id: matchId },
      });
      setMsg("Handover recorded and case closed!");
      viewMatches(foundItemId);
      loadAll();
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
          <h2>Register Found Item</h2>
          <form onSubmit={registerFoundItem}>
            <label>Category</label>
            <select value={category} onChange={(e) => setCategory(e.target.value)}>
              {categories.map((c) => <option key={c.id} value={c.name}>{c.name}</option>)}
            </select>
            <label>Color</label>
            <input value={color} onChange={(e) => setColor(e.target.value)} required />
            <label>Description</label>
            <textarea rows="2" value={description} onChange={(e) => setDescription(e.target.value)} required />
            <label>Found Location</label>
            <select value={foundLocation} onChange={(e) => setFoundLocation(e.target.value)}>
              {locations.map((l) => <option key={l.id} value={l.name}>{l.name}</option>)}
            </select>
            <label>Date Found</label>
            <input type="date" value={foundDate} onChange={(e) => setFoundDate(e.target.value)} required />
            <div className="btn-row">
              <button type="submit">Register Found Item</button>
            </div>
          </form>
        </div>

        <div className="card">
          <h2>Found Item Inventory</h2>
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Item</th>
                <th>Status</th>
                <th>Matches</th>
              </tr>
            </thead>
            <tbody>
              {foundItems.map((i) => (
                <tr key={i.id}>
                  <td>#{i.id}</td>
                  <td>{i.color} {i.category}<br /><small>{i.found_location}</small></td>
                  <td><span className="badge">{i.availability_status}</span></td>
                  <td><button onClick={() => viewMatches(i.id)}>Find Matches</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {activeItemId && (
        <div className="card">
          <h2>Ranked Match Candidates for Found Item #{activeItemId}</h2>
          <table>
            <thead>
              <tr>
                <th>Case</th>
                <th>Score</th>
                <th>Description</th>
                <th>Claim / Status</th>
                <th>Staff Actions</th>
              </tr>
            </thead>
            <tbody>
              {matches.map((m) => (
                <tr key={m.report_id}>
                  <td><strong>{m.case_reference}</strong></td>
                  <td><strong>{Math.round(m.similarity_score * 100)}%</strong></td>
                  <td>{m.report_color} {m.report_category} — {m.report_description}</td>
                  <td>
                    <span className="badge">{m.report_status}</span>
                    {m.claim_details && <div style={{ fontSize: "0.82rem", marginTop: "4px" }}>Claim: {m.claim_details}</div>}
                  </td>
                  <td>
                    <div className="btn-row" style={{ marginTop: 0 }}>
                      <button onClick={() => updateCase(m.report_id, "Match suggested", activeItemId)}>
                        Suggest Match
                      </button>
                      <button className="success" onClick={() => updateCase(m.report_id, "Ownership verified", activeItemId, m.match_id)}>
                        Verify & Reserve
                      </button>
                      {m.match_id && (
                        <button style={{ background: "#0f766e" }} onClick={() => recordHandover(m.match_id, activeItemId)}>
                          Record Handover
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="card">
        <h2>Lost Reports Queue</h2>
        <div className="btn-row" style={{ marginBottom: "10px" }}>
          <input
            style={{ maxWidth: "280px" }}
            placeholder="Search reference, color, description..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <button onClick={loadAll}>Search</button>
        </div>
        <table>
          <thead>
            <tr>
              <th>Ref</th>
              <th>Item</th>
              <th>Location</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {reports.map((r) => (
              <tr key={r.id}>
                <td>{r.case_reference}</td>
                <td>{r.color} {r.category} — {r.description}</td>
                <td>{r.location}</td>
                <td><span className="badge">{r.status}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}