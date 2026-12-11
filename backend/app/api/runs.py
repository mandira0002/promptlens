from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import database
from app.database import get_db
from app.engine import default_monitor_factory, execute_run, rescore_run, summarize
from app.models import ModelConfig, Run, TestSuite
from app.schemas import ResultOut, RunIn, RunOut

router = APIRouter(prefix="/runs", tags=["runs"])


def _model_config(db: Session, m) -> ModelConfig:
    mc = db.scalar(select(ModelConfig).where(ModelConfig.provider == m.provider, ModelConfig.name == m.name))
    if not mc:
        mc = ModelConfig(**m.model_dump())
        db.add(mc)
    else:
        mc.input_cost_per_mtok, mc.output_cost_per_mtok = m.input_cost_per_mtok, m.output_cost_per_mtok
    db.flush()
    return mc


def _run_in_background(run_id: int, model_ids: list[int]):
    db = database.SessionLocal()
    try:
        run = db.get(Run, run_id)
        mcs = [db.get(ModelConfig, i) for i in model_ids]
        execute_run(db, run, mcs, monitor_factory=default_monitor_factory())
    finally:
        db.close()


def to_out(run: Run) -> RunOut:
    results = [
        ResultOut.model_validate(
            {**{c: getattr(r, c) for c in ResultOut.model_fields if c != "model"},
             "model": f"{r.model_config.provider}:{r.model_config.name}"}
        )
        for r in run.results
    ]
    return RunOut(
        id=run.id, suite_id=run.suite_id, status=run.status, started_at=run.started_at,
        finished_at=run.finished_at, summary=summarize(run), results=results,
    )


@router.post("", response_model=RunOut, status_code=202)
def create_run(body: RunIn, background: BackgroundTasks, db: Session = Depends(get_db)):
    if not db.get(TestSuite, body.suite_id):
        raise HTTPException(404, "Suite not found")
    mcs = [_model_config(db, m) for m in body.models]
    run = Run(suite_id=body.suite_id)
    db.add(run)
    db.commit()
    background.add_task(_run_in_background, run.id, [m.id for m in mcs])
    return to_out(run)


@router.get("", response_model=list[RunOut])
def list_runs(db: Session = Depends(get_db)):
    return [RunOut(id=r.id, suite_id=r.suite_id, status=r.status, started_at=r.started_at, finished_at=r.finished_at)
            for r in db.scalars(select(Run).order_by(Run.id.desc())).all()]


@router.get("/{run_id}", response_model=RunOut)
def get_run(run_id: int, db: Session = Depends(get_db)):
    run = db.get(Run, run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    return to_out(run)


@router.post("/{run_id}/rescore", response_model=RunOut)
def rescore(run_id: int, db: Session = Depends(get_db)):
    run = db.get(Run, run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    if run.status not in ("done", "failed"):
        raise HTTPException(409, "Run is still in progress")
    return to_out(rescore_run(db, run))
