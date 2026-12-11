from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import TestCase, TestSuite
from app.schemas import TestCaseIn, TestCaseOut, TestSuiteIn, TestSuiteOut, TestSuiteUpdate

router = APIRouter(prefix="/suites", tags=["suites"])


def _suite(db: Session, suite_id: int) -> TestSuite:
    s = db.get(TestSuite, suite_id)
    if not s:
        raise HTTPException(404, "Suite not found")
    return s


@router.get("", response_model=list[TestSuiteOut])
def list_suites(db: Session = Depends(get_db)):
    return db.scalars(select(TestSuite).order_by(TestSuite.id)).all()


@router.post("", response_model=TestSuiteOut, status_code=201)
def create_suite(body: TestSuiteIn, db: Session = Depends(get_db)):
    s = TestSuite(name=body.name, description=body.description, cases=[TestCase(**c.model_dump()) for c in body.cases])
    db.add(s)
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(409, "A suite with that name already exists") from e
    db.refresh(s)
    return s


@router.get("/{suite_id}", response_model=TestSuiteOut)
def get_suite(suite_id: int, db: Session = Depends(get_db)):
    return _suite(db, suite_id)


@router.patch("/{suite_id}", response_model=TestSuiteOut)
def update_suite(suite_id: int, body: TestSuiteUpdate, db: Session = Depends(get_db)):
    s = _suite(db, suite_id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(s, k, v)
    db.commit()
    db.refresh(s)
    return s


@router.delete("/{suite_id}", status_code=204)
def delete_suite(suite_id: int, db: Session = Depends(get_db)):
    db.delete(_suite(db, suite_id))
    db.commit()


@router.post("/{suite_id}/cases", response_model=TestCaseOut, status_code=201)
def add_case(suite_id: int, body: TestCaseIn, db: Session = Depends(get_db)):
    _suite(db, suite_id)
    c = TestCase(suite_id=suite_id, **body.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


@router.put("/{suite_id}/cases/{case_id}", response_model=TestCaseOut)
def update_case(suite_id: int, case_id: int, body: TestCaseIn, db: Session = Depends(get_db)):
    c = db.get(TestCase, case_id)
    if not c or c.suite_id != suite_id:
        raise HTTPException(404, "Case not found")
    for k, v in body.model_dump().items():
        setattr(c, k, v)
    db.commit()
    db.refresh(c)
    return c


@router.delete("/{suite_id}/cases/{case_id}", status_code=204)
def delete_case(suite_id: int, case_id: int, db: Session = Depends(get_db)):
    c = db.get(TestCase, case_id)
    if not c or c.suite_id != suite_id:
        raise HTTPException(404, "Case not found")
    db.delete(c)
    db.commit()
