"""Job manager em memória: operações longas (detectar/coletar) rodam em uma
thread separada; o cliente consulta o progresso via GET /api/jobs/{id} e
pode pedir cancelamento via POST /api/jobs/{id}/cancelar (cooperativo: o
job para no próximo checkpoint seguro, não instantaneamente)."""

import threading
import traceback
import uuid
from datetime import datetime, timezone

from .config import MAX_JOBS_MANTIDOS
STATUS_ATIVOS = ("pending", "running")

_jobs: dict[str, dict] = {}
_eventos_cancelamento: dict[str, threading.Event] = {}
_lock = threading.Lock()


def _agora():
    return datetime.now(timezone.utc).isoformat()


def _salvar(job_id, **campos):
    with _lock:
        if job_id not in _jobs:
            return
        _jobs[job_id]["atualizado_em"] = _agora()
        _jobs[job_id].update(campos)


def _executar(job_id, func, evento_cancelamento):
    _salvar(job_id, status="running")

    def log(msg):
        with _lock:
            if job_id in _jobs:
                _jobs[job_id]["logs"].append(msg)
                _jobs[job_id]["atualizado_em"] = _agora()

    def progresso(atual, total):
        with _lock:
            if job_id in _jobs:
                _jobs[job_id]["progresso"] = {"atual": atual, "total": total}
                _jobs[job_id]["atualizado_em"] = _agora()

    def cancelado():
        return evento_cancelamento.is_set()

    try:
        resultado = func(log, progresso, cancelado)
        if evento_cancelamento.is_set():
            _salvar(job_id, status="cancelado", resultado=resultado)
        else:
            _salvar(job_id, status="concluido", resultado=resultado)
    except Exception as exc:
        _salvar(job_id, status="erro", erro=f"{type(exc).__name__}: {exc}")
        log(f"Traceback: {traceback.format_exc()[-2000:]}")
    finally:
        with _lock:
            _eventos_cancelamento.pop(job_id, None)


def criar_job(tipo, func, portal_id=None):
    """Cria e dispara um job em background. `func` recebe `(log, progresso,
    cancelado)` e deve devolver o resultado (dict serializável) do job.
    `cancelado()` devolve True quando o usuário pediu pra parar — a função
    deve checar isso periodicamente e encerrar mais cedo (cooperativo)."""
    job_id = uuid.uuid4().hex
    evento_cancelamento = threading.Event()
    with _lock:
        _jobs[job_id] = {
            "id": job_id,
            "tipo": tipo,
            "portal_id": portal_id,
            "status": "pending",
            "resultado": None,
            "erro": None,
            "logs": [],
            "progresso": {"atual": 0, "total": 0},
            "criado_em": _agora(),
            "atualizado_em": _agora(),
        }
        _eventos_cancelamento[job_id] = evento_cancelamento

        if len(_jobs) > MAX_JOBS_MANTIDOS:
            candidatos = [j for j in _jobs.values() if j["status"] not in STATUS_ATIVOS]
            if candidatos:
                mais_antigo = min(candidatos, key=lambda j: j["criado_em"])
                del _jobs[mais_antigo["id"]]

    thread = threading.Thread(target=_executar, args=(job_id, func, evento_cancelamento), daemon=True)
    thread.start()
    return job_id


def cancelar_job(job_id):
    """Sinaliza pedido de cancelamento. Devolve False se o job não existe
    ou já não está mais ativo (já terminou/cancelado/deu erro)."""
    with _lock:
        job = _jobs.get(job_id)
        if not job or job["status"] not in STATUS_ATIVOS:
            return False
        evento = _eventos_cancelamento.get(job_id)
    if not evento:
        return False
    evento.set()
    return True


def obter_job(job_id):
    with _lock:
        job = _jobs.get(job_id)
        return dict(job) if job else None


def listar_jobs(limite=50):
    with _lock:
        jobs = sorted(_jobs.values(), key=lambda j: j["criado_em"], reverse=True)
        return [dict(j) for j in jobs[:limite]]
