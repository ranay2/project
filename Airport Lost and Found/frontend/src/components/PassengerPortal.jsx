import React, { useEffect, useState } from "react";
import { apiRequest } from "../api.js";

export default function PassengerPortal({ auth }) {
  const [step, setStep] = useState(1);
  const [categories, setCategories] = useState([]);
  const [locations, setLocations] = useState([]);
  const [reports, setReports] = useState([]);
  const [selectedReport, setSelectedReport] = useState(null);

  const [category, setCategory] = useState("");
  const [color, setColor] = useState("");
  const [description, setDescription] = useState("");
  const [location, setLocation] = useState("");
  const [lostDate, setLostDate] = useState("2026-12-09");
  const [photo, setPhoto] = useState(null);
  const [claimText, setClaimText] = useState("");

  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  const loadData = async () => {
    try {
      const [cats, locs, reps] = await Promise.all([
        apiRequest("/config/categories", { token: auth.access_token }),
        apiRequest("/config/locations", { token: auth.access_token }),
        apiRequest("/reports", { token: auth.access_token }),
      ]);
      setCategories(cats);
      setLocations(locs);
      setReports(reps);
      if (cats.length && !category) setCategory(cats[0].name);
      if (locs.length && !location) setLocation(locs[0].name);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handlePhotoChange = (e) => {
    setError("");
    const file = e.target.files?.[0];
    if (!file) {
      setPhoto(null);
      return;
    }
    if (!["image/jpeg", "image/png"].includes(file.type)) {
      setError("Only JPEG or PNG images are allowed.");
      e.target.value = "";
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setError("Photo must be 5 MB or smaller.");
      e.target.value = "";
      return;
    }
    setPhoto(file);
  };

  const submitReport = async () => {
    setError("");
    setMsg("");
    try {
      const fd = new FormData();
      fd.append("category", category);
      fd.append("color", color);
      fd.append("description", description);
      fd.append("location", location);
      fd.append("lost_date", lostDate);
      if (photo) fd.append("photo", photo);

      const created = await apiRequest("/reports", {
        method: "POST",
        body: fd,
        token: auth.access_token,
        isFormData: true,
      });
      setMsg(`Report submitted! Case Reference: ${created.case_reference}`);
      setColor("");
      setDescription("");
      setPhoto(null);
      setStep(1);
      loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  const openReportDetail = async (id) => {
    setError("");
    try {
      const detail = await apiRequest(`/reports/${id}`, { token: auth.access_token });
      setSelectedReport(detail);
    } catch (err) {
      setError(err.message);
    }
  };

  const submitClaim = async (reportId, matchId) => {
    setError("");
    setMsg("");
    try {
      await apiRequest(`/reports/${reportId}/claims`, {
        method: "POST",
        token: auth.access_token,
        body: { match_id: matchId, claim_details: claimText },
      });
      setMsg("Ownership claim submitted for staff verification.");
      setClaimText("");
      openReportDetail(reportId);
      loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div>
      {msg && <div className="alert alert-success">{msg}</div>}
      {error && <div className="alert alert-error">{error}</div>}

      <div className="card">
        <h2>Report a Lost Item (3-Step Guided Flow)</h2>
        <div className="steps">
          <span className={`step-pill ${step === 1 ? "active" : ""}`}>1. Item Details</span>
          <span className={`step-pill ${step === 2 ? "active" : ""}`}>2. Place & Photo</span>
          <span className={`step-pill ${step === 3 ? "active" : ""}`}>3. Confirm</span>
        </div>

        {step === 1 && (
          <div>
            <label>Category</label>
            <select value={category} onChange={(e) => setCategory(e.target.value)}>
              {categories.map((c) => (
                <option key={c.id} value={c.name}>{c.name}</option>
              ))}
            </select>
            <label>Primary Color</label>
            <input placeholder="e.g., Black" value={color} onChange={(e) => setColor(e.target.value)} />
            <label>Description</label>
            <textarea rows="3" placeholder="Brand, distinguishing marks, contents..." value={description} onChange={(e) => setDescription(e.target.value)} />
            <div className="btn-row">
              <button disabled={!color || !description} onClick={() => setStep(2)}>Next</button>
            </div>
          </div>
        )}

        {step === 2 && (
          <div>
            <label>Last-Seen Airport Location</label>
            <select value={location} onChange={(e) => setLocation(e.target.value)}>
              {locations.map((l) => (
                <option key={l.id} value={l.name}>{l.name}</option>
              ))}
            </select>
            <label>Date Lost</label>
            <input type="date" value={lostDate} onChange={(e) => setLostDate(e.target.value)} />
            <label>Optional Photo (JPEG/PNG, max 5 MB)</label>
            <input type="file" accept="image/jpeg,image/png" onChange={handlePhotoChange} />
            <div className="btn-row">
              <button className="secondary" onClick={() => setStep(1)}>Back</button>
              <button onClick={() => setStep(3)}>Next</button>
            </div>
          </div>
        )}

        {step === 3 && (
          <div>
            <p><strong>Category:</strong> {category}</p>
            <p><strong>Color:</strong> {color}</p>
            <p><strong>Location:</strong> {location} ({lostDate})</p>
            <p><strong>Description:</strong> {description}</p>
            <p><strong>Photo:</strong> {photo ? photo.name : "None"}</p>
            <div className="btn-row">
              <button className="secondary" onClick={() => setStep(2)}>Back</button>
              <button className="success" onClick={submitReport}>Submit Lost Report</button>
            </div>
          </div>
        )}
      </div>

      <div className="card">
        <h2>My Lost Reports</h2>
        <table>
          <thead>
            <tr>
              <th>Reference</th>
              <th>Item</th>
              <th>Location</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {reports.map((r) => (
              <tr key={r.id}>
                <td><strong>{r.case_reference}</strong></td>
                <td>{r.color} {r.category}</td>
                <td>{r.location}</td>
                <td><span className="badge">{r.status}</span></td>
                <td><button onClick={() => openReportDetail(r.id)}>View / Claim</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {selectedReport && (
        <div className="card">
          <h3>Case {selectedReport.case_reference} — Details & Status History</h3>
          <p>{selectedReport.description}</p>
          <ul>
            {selectedReport.history.map((h) => (
              <li key={h.id}>
                <strong>{h.new_status}</strong> — {h.note} ({new Date(h.timestamp).toLocaleString()})
              </li>
            ))}
          </ul>

          {selectedReport.matches?.length > 0 && (
            <div style={{ marginTop: "14px" }}>
              <h4>Suggested Matches</h4>
              {selectedReport.matches.map((m) => (
                <div key={m.id} style={{ borderTop: "1px solid #e2e8f0", paddingTop: "10px" }}>
                  <p>
                    Found Item #{m.found_item_id} | Similarity: <strong>{Math.round(m.similarity_score * 100)}%</strong> | Outcome: <span className="badge">{m.verification_outcome}</span>
                  </p>
                  {m.verification_outcome === "Suggested" && (
                    <div>
                      <input
                        placeholder="Provide proof of ownership (serial number, contents, stickers...)"
                        value={claimText}
                        onChange={(e) => setClaimText(e.target.value)}
                      />
                      <div className="btn-row">
                        <button disabled={claimText.length < 5} onClick={() => submitClaim(selectedReport.id, m.id)}>
                          Submit Ownership Claim
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}