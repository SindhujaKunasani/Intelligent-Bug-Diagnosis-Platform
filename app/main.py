from pathlib import Path
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .core import Retrieval, clean_text, get_submission, init_db, save_submission
from .milestone3_agents import orchestrate
from .analysis_store import init_analysis_db, save_analysis, get_analysis
from .milestone4 import (
    init_milestone4_db,
    get_analytics,
    submit_kb_candidate,
    list_kb_candidates,
    approve_kb_candidate
)

app = FastAPI(title='Intelligent Bug Diagnosis — Milestone 1', version='0.2.0')
app.mount('/static', StaticFiles(directory=Path(__file__).parent / 'static'), name='static')
init_db()
init_analysis_db()
init_milestone4_db()
_retrieval = None
ALLOWED = {'.txt', '.log', '.json', '.csv', '.md'}
MAX_FILE = 2 * 1024 * 1024
MAX_TEXT = 150_000


def retrieval():
    global _retrieval
    if _retrieval is None:
        _retrieval = Retrieval()
    return _retrieval


class SearchBody(BaseModel):
    query: str = Field(min_length=3, max_length=10000)
    top_k: int = Field(default=5, ge=1, le=20)
class KBCandidate(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    description: str = Field(min_length=5)
    component: str = Field(min_length=2)
    error: str = Field(min_length=2)
    root_cause: str = Field(min_length=5)
    resolution: str = Field(min_length=5)
    confirmed_fix: bool


@app.get('/')
def home():
    return FileResponse(Path(__file__).parent / 'static' / 'index.html')


@app.get('/api/health')
def health():
    return {'status': 'ok', 'milestone': 4}


@app.post('/api/bugs', status_code=201)
async def create_bug(title: str = Form(...), description: str = Form(''),
                     stack_trace: str = Form(''), error_logs: str = Form(''),
                     file: UploadFile | None = File(None)):
    title, description = clean_text(title), clean_text(description)
    stack_trace, error_logs = clean_text(stack_trace), clean_text(error_logs)
    if not title or len(title) > 300:
        raise HTTPException(422, 'Title must be 1–300 characters')
    filename = None
    if file and file.filename:
        filename = Path(file.filename).name
        if Path(filename).suffix.lower() not in ALLOWED:
            raise HTTPException(415, 'Allowed file types: .txt, .log, .json, .csv, .md')
        raw = await file.read(MAX_FILE + 1)
        if len(raw) > MAX_FILE:
            raise HTTPException(413, 'Upload must be 2 MB or less')
        try:
            extracted = raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            raise HTTPException(422, 'File must contain UTF-8 text')
        error_logs = (error_logs + '\n' + clean_text(extracted)).strip()
    if not (description or stack_trace or error_logs):
        raise HTTPException(422, 'Add a description, stack trace, error log, or file')
    if sum(map(len, (description, stack_trace, error_logs))) > MAX_TEXT:
        raise HTTPException(413, 'Combined text is too large (150,000 characters)')
    bug_id = save_submission(title, description, stack_trace, error_logs, filename)
    context = orchestrate(get_submission(bug_id), retrieval())
    save_analysis(bug_id, context)
    return {'id': bug_id, 'message': 'Bug submitted and analyzed', 'analysis': context}


@app.get('/api/bugs/{bug_id}')
def read_bug(bug_id: int):
    bug = get_submission(bug_id)
    if not bug:
        raise HTTPException(404, 'Bug not found')
    return bug


@app.post('/api/search')
def search(body: SearchBody):
    try:
        hits = retrieval().search(body.query, body.top_k)
    except Exception as exc:
        raise HTTPException(503, 'Retrieval unavailable. Check embedding model and vector store installation.') from exc
    return {'results': hits, 'count': len(hits),
            'notice': 'Similarity is evidence for review, not an automatic confirmed duplicate or fix.'}


@app.get('/api/bugs/{bug_id}/analysis')
def read_analysis(bug_id: int):
    if not get_submission(bug_id):
        raise HTTPException(404, 'Bug not found')
    result = get_analysis(bug_id)
    if result is None:
        raise HTTPException(404, 'No analysis available for this bug')
    return result


@app.post('/api/bugs/{bug_id}/analyze')
def reanalyze_bug(bug_id: int):
    bug = get_submission(bug_id)
    if not bug:
        raise HTTPException(404, 'Bug not found')
    result = orchestrate(bug, retrieval())
    save_analysis(bug_id, result)
    return result
@app.get('/api/analytics')
def analytics(
    severity: str | None = None,
    component: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None
):
    return get_analytics(severity, component, start_date, end_date)


@app.get('/api/knowledge-base/candidates')
def knowledge_base_candidates():
    return {'candidates': list_kb_candidates()}


@app.post('/api/knowledge-base/candidates', status_code=201)
def create_kb_candidate(body: KBCandidate):
    try:
        return submit_kb_candidate(body.model_dump())
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.post('/api/knowledge-base/candidates/{candidate_id}/approve')
def approve_kb(candidate_id: int):
    try:
        return approve_kb_candidate(candidate_id, retrieval())
    except KeyError as exc:
        raise HTTPException(404, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except Exception as exc:
        raise HTTPException(
            503, 'Knowledge-base indexing failed. Check the retrieval system.'
        ) from exc
