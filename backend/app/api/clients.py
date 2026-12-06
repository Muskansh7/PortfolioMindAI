from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.domain import Client, InvestmentMandate
from app.schemas.domain import (
    ClientCreate,
    ClientResponse,
    MandateCreate,
    MandateResponse,
    Page,
)
from app.services.clients import ClientService, DuplicateEmailError
from app.services.mandates import MandateService, MandateVersionConflict

router = APIRouter(prefix="/clients", tags=["clients"])


@router.get("", response_model=Page[ClientResponse])
def list_clients(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
) -> Page[ClientResponse]:
    clients, total = ClientService.list(db, offset=offset, limit=limit)
    return Page[ClientResponse](
        items=[ClientResponse.model_validate(client) for client in clients],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.post("", response_model=ClientResponse, status_code=status.HTTP_201_CREATED)
def create_client(payload: ClientCreate, db: Session = Depends(get_db)) -> Client:
    try:
        return ClientService.create(db, payload)
    except DuplicateEmailError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A client with this email already exists",
        ) from error


@router.get("/{client_id}", response_model=ClientResponse)
def get_client(client_id: int, db: Session = Depends(get_db)) -> Client:
    client = ClientService.get(db, client_id)
    if client is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client not found")
    return client


@router.get("/{client_id}/mandate", response_model=MandateResponse)
def get_client_mandate(
    client_id: int, db: Session = Depends(get_db)
) -> InvestmentMandate:
    if db.get(Client, client_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client not found")
    mandate = MandateService.get_current(db, client_id)
    if mandate is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mandate not found")
    return mandate


@router.post(
    "/{client_id}/mandate",
    response_model=MandateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_client_mandate(
    client_id: int,
    payload: MandateCreate,
    db: Session = Depends(get_db),
) -> InvestmentMandate:
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client not found")
    try:
        return MandateService.create(db, client, payload)
    except MandateVersionConflict as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Mandate version conflict; retry the request",
        ) from error
