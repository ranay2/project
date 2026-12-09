from datetime import datetime, timezone
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Mock External Email Delivery Service")
SENT_EMAILS: list[dict] = []


class EmailRequest(BaseModel):
    event_id: str
    recipient_email: str
    subject: str
    body: str


@app.post("/send", status_code=202)
def send_email(req: EmailRequest):
    record = {
        "event_id": req.event_id,
        "recipient_email": req.recipient_email,
        "subject": req.subject,
        "body": req.body,
        "received_at": datetime.now(timezone.utc).isoformat(),
    }
    SENT_EMAILS.append(record)
    return {"status": "accepted", "event_id": req.event_id}


@app.get("/emails")
def list_emails():
    return {"count": len(SENT_EMAILS), "emails": SENT_EMAILS}


@app.delete("/emails")
def clear_emails():
    SENT_EMAILS.clear()
    return {"status": "cleared"}