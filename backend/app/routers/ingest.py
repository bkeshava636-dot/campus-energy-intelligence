from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    AggregateMeterReading,
    Building,
    GroundTruthSubmeterReading,
    TelemetryContext,
)
from app.schemas import AggregateBatchIn, GroundTruthBatchIn, TelemetryContextBatchIn

router = APIRouter(prefix="/api/v1/ingest", tags=["Ingestion"])


def _building_map(db: Session) -> dict[str, int]:
    return {b.code: b.id for b in db.query(Building).all()}


@router.post("/aggregate")
def ingest_aggregate(payload: AggregateBatchIn, db: Session = Depends(get_db)):
    bmap = _building_map(db)
    inserted = 0
    for r in payload.readings:
        bid = bmap.get(r.building_code)
        if bid is None:
            raise HTTPException(status_code=404, detail=f"Unknown building_code: {r.building_code}")
        exists = (
            db.query(AggregateMeterReading)
            .filter_by(building_id=bid, ts=r.ts, source_type=payload.source_type)
            .first()
        )
        if exists:
            exists.total_power_w = r.total_power_w
            exists.energy_kwh = r.energy_kwh
        else:
            db.add(
                AggregateMeterReading(
                    building_id=bid,
                    ts=r.ts,
                    total_power_w=r.total_power_w,
                    energy_kwh=r.energy_kwh,
                    source_type=payload.source_type,
                )
            )
            inserted += 1
    db.commit()
    return {"status": "ok", "source_type": payload.source_type, "inserted": inserted, "total": len(payload.readings)}


@router.post("/ground-truth")
def ingest_ground_truth(payload: GroundTruthBatchIn, db: Session = Depends(get_db)):
    """Isolated ground-truth ingestion for training and validation ONLY."""
    bmap = _building_map(db)
    inserted = 0
    for r in payload.readings:
        bid = bmap.get(r.building_code)
        if bid is None:
            raise HTTPException(status_code=404, detail=f"Unknown building_code: {r.building_code}")
        exists = (
            db.query(GroundTruthSubmeterReading)
            .filter_by(building_id=bid, ts=r.ts, category=r.category, source_type=payload.source_type)
            .first()
        )
        if exists:
            exists.actual_power_w = r.actual_power_w
        else:
            db.add(
                GroundTruthSubmeterReading(
                    building_id=bid,
                    ts=r.ts,
                    category=r.category,
                    actual_power_w=r.actual_power_w,
                    source_type=payload.source_type,
                )
            )
            inserted += 1
    db.commit()
    return {"status": "ok", "source_type": payload.source_type, "inserted": inserted, "total": len(payload.readings)}


@router.post("/context")
def ingest_context(payload: TelemetryContextBatchIn, db: Session = Depends(get_db)):
    bmap = _building_map(db)
    inserted = 0
    for r in payload.readings:
        bid = bmap.get(r.building_code)
        if bid is None:
            raise HTTPException(status_code=404, detail=f"Unknown building_code: {r.building_code}")
        exists = (
            db.query(TelemetryContext)
            .filter_by(building_id=bid, ts=r.ts, source_type=payload.source_type)
            .first()
        )
        if exists:
            exists.occupancy_count = r.occupancy_count
            exists.pir_active = r.pir_active
            exists.water_flow_lpm = r.water_flow_lpm
            exists.water_level_pct = r.water_level_pct
            exists.ambient_temp_c = r.ambient_temp_c
        else:
            db.add(
                TelemetryContext(
                    building_id=bid,
                    ts=r.ts,
                    occupancy_count=r.occupancy_count,
                    pir_active=r.pir_active,
                    water_flow_lpm=r.water_flow_lpm,
                    water_level_pct=r.water_level_pct,
                    ambient_temp_c=r.ambient_temp_c,
                    source_type=payload.source_type,
                )
            )
            inserted += 1
    db.commit()
    return {"status": "ok", "source_type": payload.source_type, "inserted": inserted, "total": len(payload.readings)}
