"""Consulta de status/resultado dos jobs assíncronos (detectar/coletar)."""

from fastapi import APIRouter, HTTPException

from .. import jobs as jobs_manager
from ..schemas import JobOut

router = APIRouter()


@router.get("", response_model=list[JobOut])
def listar_jobs(limite: int = 50):
    return jobs_manager.listar_jobs(limite=limite)


@router.get("/{job_id}", response_model=JobOut)
def obter_job(job_id: str):
    job = jobs_manager.obter_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job não encontrado.")
    return job


@router.post("/{job_id}/cancelar", response_model=JobOut)
def cancelar_job(job_id: str):
    job = jobs_manager.obter_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job não encontrado.")
    if not jobs_manager.cancelar_job(job_id):
        raise HTTPException(status_code=409, detail="Job já não está mais ativo.")
    return jobs_manager.obter_job(job_id)
