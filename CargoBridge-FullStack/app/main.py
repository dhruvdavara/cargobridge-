
from fastapi.middleware.cors import CORSMiddleware
import os
import secrets
from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Header
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from typing import Literal
from sqlalchemy.orm import Session
from sqlalchemy import or_
from jose import jwt, JWTError
from passlib.context import CryptContext

from .db import Base, engine, get_db
from .models import User, Forwarder, Shipment, Quote, Message, Document


# Database initialization
Base.metadata.create_all(bind=engine)

# FastAPI application
app = FastAPI(title="CargoBridge API", version="1.0.0")


# CORS CONFIGURATION
origins = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:5500"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Prevent public access to uploaded files
@app.get("/static/uploads/{file_path:path}", include_in_schema=False)
def prevent_public_upload_access(file_path: str):
    raise HTTPException(404, "Not found")


app.mount(
    "/static",
    StaticFiles(directory=Path(__file__).parent / "static"),
    name="static"
)


# Security configuration
pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

KEY = os.getenv(
    "SECRET_KEY",
    "local-development-secret-change-before-deploy"
)

UPLOAD = Path(__file__).parent / "uploads"
UPLOAD.mkdir(exist_ok=True)


# REQUEST MODELS

class Register(BaseModel):
    name: str
    email: str
    password: str = Field(min_length=8, max_length=72)
    role: str = "shipper"
    company: str = ""

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value):
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes")
        return value


class Login(BaseModel):
    email: str
    password: str = Field(min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value):
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes")
        return value


class Profile(BaseModel):
    company_name: str
    description: str = ""
    modes: str = "Sea, Air, Road"
    lanes: str = "Worldwide"
    services: str = "Customs clearance, Door-to-door"


class NewShipment(BaseModel):
    title: str
    origin: str
    destination: str
    mode: Literal["Sea", "Air", "Road"] = "Sea"


class NewQuote(BaseModel):
    shipment_id: int
    price: float = Field(gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    transit_days: int = Field(default=0, ge=0)
    notes: str = Field(default="", max_length=2000)


class NewMessage(BaseModel):
    receiver_id: int
    body: str = Field(min_length=1, max_length=5000)


class Status(BaseModel):
    status: Literal[
        "Booked",
        "In transit",
        "At customs",
        "Out for delivery",
        "Delivered",
        "Delayed"
    ]
    eta: str = Field(default="To be confirmed", max_length=60)


# AUTHENTICATION

def token(u):
    return jwt.encode(
        {"sub": str(u.id), "role": u.role},
        KEY,
        algorithm="HS256"
    )


def auth(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db)
):
    if not authorization:
        raise HTTPException(401, "Sign in required")

    try:
        scheme, value = authorization.split(" ", 1)

        if scheme.lower() != "bearer":
            raise ValueError("Invalid authorization scheme")

        uid = jwt.decode(
            value,
            KEY,
            algorithms=["HS256"]
        )["sub"]

        uid = int(uid)

    except (ValueError, KeyError, TypeError, JWTError):
        raise HTTPException(401, "Invalid token")

    u = db.get(User, uid)

    if not u:
        raise HTTPException(401, "User not found")

    return u


def require(u, *roles):
    if roles and u.role not in roles:
        raise HTTPException(403, "Not permitted")


# GENERAL ROUTES

@app.get("/", include_in_schema=False)
def home():
    return FileResponse(
        Path(__file__).parent / "static" / "index.html"
    )


@app.get("/health")
def health():
    return {"status": "ok"}


# REGISTRATION

@app.post("/api/auth/register")
def register(x: Register, db: Session = Depends(get_db)):

    if x.role not in ("shipper", "forwarder"):
        raise HTTPException(
            400,
            "Role must be shipper or forwarder"
        )

    if db.query(User).filter_by(email=x.email.lower()).first():
        raise HTTPException(409, "Email already exists")

    u = User(
        name=x.name,
        email=x.email.lower(),
        password=pwd.hash(x.password),
        role=x.role,
        company=x.company
    )

    db.add(u)
    db.flush()

    if u.role == "forwarder":
        db.add(
            Forwarder(
                user_id=u.id,
                company_name=x.company.strip() or x.name.strip()
            )
        )

    db.commit()
    db.refresh(u)

    return {"message": "Registered", "user_id": u.id}


# LOGIN

@app.post("/api/auth/login")
def login(x: Login, db: Session = Depends(get_db)):

    u = db.query(User).filter_by(
        email=x.email.lower()
    ).first()

    if not u or not pwd.verify(x.password, u.password):
        raise HTTPException(401, "Incorrect email or password")

    return {
        "access_token": token(u),
        "token_type": "bearer",
        "user": {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "role": u.role,
            "company": u.company
        }
    }


@app.get("/api/me")
def me(u: User = Depends(auth)):
    return {
        "id": u.id,
        "name": u.name,
        "email": u.email,
        "role": u.role,
        "company": u.company
    }


# FORWARDERS

@app.get("/api/forwarders")
def forwarders(
    q: str = "",
    mode: str = "",
    db: Session = Depends(get_db)
):
    query = db.query(Forwarder)

    if q:
        query = query.filter(
            or_(
                Forwarder.company_name.ilike(f"%{q}%"),
                Forwarder.services.ilike(f"%{q}%"),
                Forwarder.lanes.ilike(f"%{q}%")
            )
        )

    if mode:
        query = query.filter(
            Forwarder.modes.ilike(f"%{mode}%")
        )

    return [
        {
            "id": p.id,
            "user_id": p.user_id,
            "company_name": p.company_name,
            "description": p.description,
            "modes": p.modes,
            "lanes": p.lanes,
            "services": p.services,
            "rating": p.rating
        }
        for p in query.all()
    ]


@app.post("/api/forwarders/profile")
def profile(
    x: Profile,
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    require(u, "forwarder")

    p = db.query(Forwarder).filter_by(user_id=u.id).first()

    if not p:
        p = Forwarder(user_id=u.id, **x.model_dump())
        db.add(p)
    else:
        for k, v in x.model_dump().items():
            setattr(p, k, v)

    db.commit()

    return {"message": "Profile saved"}


@app.get("/api/forwarders/profile")
def get_profile(
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    require(u, "forwarder")

    p = db.query(Forwarder).filter_by(user_id=u.id).first()

    if not p:
        return {
            "company_name": u.company,
            "description": "",
            "modes": "Sea, Air, Road",
            "lanes": "Worldwide",
            "services": "Customs clearance, Door-to-door"
        }

    return {
        "company_name": p.company_name,
        "description": p.description,
        "modes": p.modes,
        "lanes": p.lanes,
        "services": p.services
    }


# SHIPMENTS

@app.post("/api/shipments")
def create_shipment(
    x: NewShipment,
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    require(u, "shipper")

    s = Shipment(
        reference="CB-" + secrets.token_hex(4).upper(),
        owner_id=u.id,
        **x.model_dump()
    )

    db.add(s)
    db.commit()
    db.refresh(s)

    return shipment_data(s)


def shipment_data(s):
    return {
        "id": s.id,
        "reference": s.reference,
        "title": s.title,
        "origin": s.origin,
        "destination": s.destination,
        "mode": s.mode,
        "status": s.status,
        "eta": s.eta,
        "owner_id": s.owner_id
    }


@app.get("/api/shipments")
def shipments(
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    q = db.query(Shipment)

    if u.role == "shipper":
        q = q.filter_by(owner_id=u.id)
    elif u.role == "forwarder":
        q = q.filter_by(forwarder_id=u.id)

    return [shipment_data(s) for s in q.all()]


@app.get("/api/shipments/open")
def open_shipments(
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    require(u, "forwarder")

    quoted_shipments = db.query(
        Quote.shipment_id
    ).filter_by(forwarder_id=u.id)

    rows = db.query(Shipment).filter(
        Shipment.forwarder_id.is_(None),
        ~Shipment.id.in_(quoted_shipments)
    ).order_by(Shipment.created_at.desc()).all()

    return [shipment_data(s) for s in rows]


@app.get("/api/track/{ref}")
def track(ref: str, db: Session = Depends(get_db)):

    s = db.query(Shipment).filter_by(
        reference=ref.upper()
    ).first()

    if not s:
        raise HTTPException(404, "Tracking reference not found")

    data = shipment_data(s)
    data.pop("owner_id")

    return data


# QUOTES

@app.post("/api/quotes")
def create_quote(
    x: NewQuote,
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    require(u, "forwarder")

    shipment = db.get(Shipment, x.shipment_id)

    if not shipment:
        raise HTTPException(404, "Shipment not found")

    if shipment.forwarder_id is not None:
        raise HTTPException(
            409,
            "Shipment is no longer available for quotes"
        )

    if db.query(Quote).filter_by(
        shipment_id=shipment.id,
        forwarder_id=u.id
    ).first():
        raise HTTPException(
            409,
            "You have already quoted this shipment"
        )

    q = Quote(forwarder_id=u.id, **x.model_dump())

    db.add(q)
    db.commit()
    db.refresh(q)

    return {
        "id": q.id,
        "shipment_id": q.shipment_id,
        "price": q.price,
        "currency": q.currency,
        "transit_days": q.transit_days,
        "notes": q.notes,
        "status": q.status
    }


@app.get("/api/quotes")
def quotes(
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    q = db.query(Quote)

    if u.role == "forwarder":
        q = q.filter_by(forwarder_id=u.id)

    elif u.role == "shipper":
        ids = [
            s.id
            for s in db.query(Shipment).filter_by(owner_id=u.id).all()
        ]

        q = q.filter(Quote.shipment_id.in_(ids))

    return [
        {
            "id": x.id,
            "shipment_id": x.shipment_id,
            "forwarder_id": x.forwarder_id,
            "price": x.price,
            "currency": x.currency,
            "transit_days": x.transit_days,
            "notes": x.notes,
            "status": x.status
        }
        for x in q.all()
    ]


@app.post("/api/quotes/{quote_id}/accept")
def accept_quote(
    quote_id: int,
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    require(u, "shipper")

    quote = db.get(Quote, quote_id)

    if not quote:
        raise HTTPException(404, "Quote not found")

    shipment = db.get(Shipment, quote.shipment_id)

    if not shipment:
        raise HTTPException(404, "Shipment not found")

    if shipment.owner_id != u.id:
        raise HTTPException(403, "Quote belongs to another shipper")

    if shipment.forwarder_id is not None:
        raise HTTPException(
            409,
            "Shipment already has an assigned forwarder"
        )

    quote.status = "Accepted"

    for other in db.query(Quote).filter(
        Quote.shipment_id == shipment.id,
        Quote.id != quote.id,
        Quote.status == "Pending"
    ):
        other.status = "Declined"

    shipment.forwarder_id = quote.forwarder_id
    shipment.status = "Booked"

    db.commit()

    return {"message": "Quote accepted"}


# MESSAGES

@app.post("/api/messages")
def send_message(
    x: NewMessage,
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    if not db.get(User, x.receiver_id):
        raise HTTPException(404, "Recipient not found")

    m = Message(
        sender_id=u.id,
        receiver_id=x.receiver_id,
        body=x.body
    )

    db.add(m)
    db.commit()

    return {"message": "Sent"}


@app.get("/api/messages")
def messages(
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    rows = db.query(Message).filter(
        or_(
            Message.sender_id == u.id,
            Message.receiver_id == u.id
        )
    ).order_by(
        Message.created_at.desc()
    ).limit(100).all()

    return [
        {
            "id": m.id,
            "sender_id": m.sender_id,
            "receiver_id": m.receiver_id,
            "body": m.body,
            "created_at": m.created_at.isoformat()
        }
        for m in rows
    ]


# DOCUMENTS

@app.post("/api/documents")
async def upload(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    data = await file.read(10 * 1024 * 1024 + 1)

    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "Maximum file size is 10 MB")

    name = (
        secrets.token_hex(12)
        + Path(file.filename or "file").suffix[:10]
    )

    (UPLOAD / name).write_bytes(data)

    d = Document(
        owner_id=u.id,
        filename=file.filename or "document",
        stored=name
    )

    db.add(d)
    db.commit()

    return {"id": d.id, "filename": d.filename}


@app.get("/api/documents")
def documents(
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    return [
        {"id": d.id, "filename": d.filename}
        for d in db.query(Document).filter_by(owner_id=u.id).all()
    ]


@app.get("/api/documents/{document_id}")
def download_document(
    document_id: int,
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    document = db.get(Document, document_id)

    if not document or document.owner_id != u.id:
        raise HTTPException(404, "Document not found")

    path = UPLOAD / document.stored

    if not path.is_file():
        path = (
            Path(__file__).parent
            / "static"
            / "uploads"
            / document.stored
        )

        if not path.is_file():
            raise HTTPException(404, "Document file not found")

    return FileResponse(path, filename=document.filename)


# TRACKING STATUS UPDATE

@app.patch("/api/shipments/{sid}/status")
def update_status(
    sid: int,
    x: Status,
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    require(u, "forwarder", "admin")

    s = db.get(Shipment, sid)

    if not s:
        raise HTTPException(404, "Shipment not found")

    if s.forwarder_id != u.id and u.role != "admin":
        raise HTTPException(403, "Shipment is not assigned to you")

    s.status = x.status
    s.eta = x.eta

    db.commit()

    return {"message": "Tracking updated"}


# DASHBOARD

@app.get("/api/dashboard")
def dashboard(
    db: Session = Depends(get_db),
    u: User = Depends(auth)
):
    if u.role == "admin":
        return {
            "users": db.query(User).count(),
            "shipments": db.query(Shipment).count(),
            "quotes": db.query(Quote).count()
        }

    if u.role == "forwarder":
        return {
            "shipments": db.query(Shipment).filter_by(
                forwarder_id=u.id
            ).count()
        }

    return {
        "shipments": db.query(Shipment).filter_by(
            owner_id=u.id
        ).count()
    }
