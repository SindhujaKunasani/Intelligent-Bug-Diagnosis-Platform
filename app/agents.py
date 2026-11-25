"""Milestone 2 deterministic, explainable agents. No LLM or network required."""
import re
from typing import Any

SEVERITIES = ("Critical", "High", "Medium", "Low")
COMPONENT_RULES = {
    "Database": [r"\bdatabase\b", r"\bdb\b", r"\bsql\b", r"\bpostgres", r"\bmysql\b", r"\bsqlite", r"\bhibernate\b", r"\bconnection\s+pool"],
    "Authentication": [r"\bauth(?:entication|orization)?\b", r"\blogin\b", r"\blogout\b", r"\btoken\b", r"\bpassword\b", r"\bjwt\b", r"\bsign[ -]?in\b"],
    "API/Backend": [r"\bapi\b", r"\bendpoint\b", r"\bhttp\b", r"\bfastapi\b", r"\bserver\b", r"\brequest\b", r"\brest\b"],
    "Frontend/UI": [
    r"\bui\b",
    r"\bfrontend\b",
    r"\bbrowser\b",
    r"\bbutton\b",
    r"\bpage\b",
    r"\bhomepage\b",
    r"\blayout\b",
    r"\bcss\b",
    r"\breact\b",
    r"\bdisplay\b",
    r"\bcolor\b",
    r"\bspacing\b"
],
    "File/Storage": [r"\bfile\b", r"\bupload\b", r"\bdownload\b", r"\bdisk\b", r"\bfilesystem\b", r"\bpermission denied\b"],
    "Network": [r"\bnetwork\b", r"\bdns\b", r"\bsocket\b", r"\bssl\b", r"\btls\b", r"\bconnection refused\b"],
    "Performance": [r"\bslow\b", r"\blatency\b", r"\bmemory leak\b", r"\bthroughput\b", r"\bperformance\b"],
}


def _matches(patterns, text):
    return sum(bool(re.search(p, text, re.I)) for p in patterns)


def triage_agent(bug: dict[str, Any]) -> dict[str, Any]:
    """Impact-first classification. Conservative confidence: NOT a probability."""
    text = "\n".join(str(bug.get(k) or "") for k in ("title", "description", "stack_trace", "error_logs"))
    low = text.lower()
    critical = [r"\bdata loss\b", r"\bdata corruption\b", r"\bsecurity breach\b", r"\bproduction (?:is )?down\b", r"\btotal outage\b", r"\ball users (?:are )?blocked\b", r"\bpayment(?:s)? (?:are )?down\b"]
    high = [r"\bcrash(?:es|ed|ing)?\b", r"\b500\b", r"\bservice unavailable\b", r"\blogin (?:fails|failure|broken)\b", r"\bcannot log in\b", r"\bblocking\b", r"\btimeout\b", r"\bexception\b", r"\bfailed to start\b", r"\bunhandled\b"]
    low_patterns = [r"\btypo\b", r"\bcosmetic\b", r"\bspacing\b", r"\bminor visual\b", r"\bcolor mismatch\b", r"\bmisalignment\b"]
    if _matches(critical, low):
        severity, reason = "Critical", "Evidence of severe outage, corruption, or security impact"
    elif _matches(high, low):
        severity, reason = "High", "Crash, error, blocked workflow, or availability impact detected"
    elif _matches(low_patterns, low):
        severity, reason = "Low", "Evidence suggests a minor cosmetic or text issue"
    else:
        severity, reason = "Medium", "Issue reported without explicit critical, blocking, or cosmetic impact"
    # Default priority mirrors impact; explicit urgency upgrades priority, not severity.
    priority = {"Critical": "P0", "High": "P1", "Medium": "P2", "Low": "P3"}[severity]
    if severity in ("Medium", "Low") and re.search(r"\burgent\b|\bdeadline\b|\btime-sensitive\b", low):
        priority = "P1"
        reason += "; explicit urgency elevates priority"

    scores = {component: _matches(patterns, text) for component, patterns in COMPONENT_RULES.items()}

    # Give more importance to the actual failure type.
    if re.search(
        r"\b(authentication failure|login failure|login fails|"
        r"cannot log in|invalid token|unauthorized access)\b",
        low
    ):
        scores["Authentication"] += 5

    # Visual issues on login pages belong to Frontend/UI.
    elif re.search(
        r"\b(spacing|layout|color|cosmetic|alignment)\b",
        low
    ) and re.search(r"\b(login page|ui|page)\b", low):
        scores["Frontend/UI"] += 5

    best = max(scores, key=scores.get)
    component = best if scores[best] > 0 else "Unknown"
    evidence = scores[best] if component != "Unknown" else 0
    confidence = min(0.95, 0.52 + 0.10 * min(3, evidence) + (0.08 if severity != "Medium" else 0))
    if component == "Unknown":
        confidence = min(confidence, 0.50)
    return {"severity": severity, "priority": priority, "component": component,
            "confidence": round(confidence, 2),
            "reasoning": f"{reason}. Component: {component} (keyword evidence count: {evidence}).",
            "method": "rule-based-v1"}

# Framework-style stack frames; capture locations when present, rather than fabricate them.
PYTHON_FRAME = re.compile(r'^\s*File ["\'](?P<file>[^"\']+)["\'], line (?P<line>\d+), in (?P<method>[^\s]+)', re.M)
JAVA_FRAME = re.compile(r'^\s*at (?P<qualified>[\w.$<>]+)\((?P<file>[^():]+)(?::(?P<line>\d+))?\)', re.M)
JS_FRAME = re.compile(r'^\s*at (?:(?P<method>[^\n()]+?) \()?((?P<file>(?:[A-Za-z]:)?[^\s()]+):(?P<line>\d+):(?P<column>\d+))\)?\s*$', re.M)
DOTNET_FRAME = re.compile(r'^\s*at (?P<qualified>[\w.`+<>]+)\([^\n]*\) in (?P<file>[^\n:]+):line (?P<line>\d+)', re.M)
PYTHON_EXCEPTION = re.compile(r'^\s*(?P<type>[\w.]+(?:Error|Exception|Warning|Interrupt|Exit))\s*:\s*(?P<message>.*)$', re.M)
JAVA_EXCEPTION = re.compile(r'^\s*(?:Exception in thread ["\'][^"\']+["\']\s+|Caused by:\s*)?(?P<type>[\w.$]+(?:Exception|Error))(?::\s*(?P<message>.*))?$', re.M)
JS_EXCEPTION = re.compile(r'^\s*(?P<type>(?:TypeError|ReferenceError|SyntaxError|RangeError|URIError|EvalError|Error)):\s*(?P<message>.+)$', re.M)
LOG_EXCEPTION = re.compile(r'\b(?P<type>(?:[\w.]+(?:Exception|Error)|TypeError|ReferenceError)):\s*(?P<message>[^\n]+)', re.I)


def _frame(file, line, method=None, cls=None):
    return {"file": file, "class": cls, "method": method, "line": int(line) if line else None}


def log_analysis_agent(bug: dict[str, Any]) -> dict[str, Any]:
    """Extract observable evidence, reporting unknowns explicitly."""
    text = "\n".join(str(bug.get(k) or "") for k in ("stack_trace", "error_logs", "description"))
    text = text[:150_000]
    frames = []
    fmt = "unstructured"
    for m in PYTHON_FRAME.finditer(text):
        frames.append((m.start(), _frame(m['file'], m['line'], m['method'])))
    if frames:
        fmt = "python"
        # Python traceback is outermost first; last frame is failing call.
        failure_index = -1
    else:
        for m in DOTNET_FRAME.finditer(text):
            qualified = m['qualified']
            frames.append((m.start(), _frame(m['file'], m['line'], qualified.split('.')[-1], '.'.join(qualified.split('.')[:-1]) or None)))
        if frames:
            fmt = "dotnet"
        else:
            for m in JAVA_FRAME.finditer(text):
                qualified = m['qualified']
                parts = qualified.rsplit('.', 1)
                frames.append((m.start(), _frame(m['file'], m['line'], parts[-1] if len(parts)>1 else qualified, parts[0] if len(parts)>1 else None)))
            if frames:
                fmt = "java"
            else:
                for m in JS_FRAME.finditer(text):
                    frames.append((m.start(), _frame(m['file'], m['line'], (m['method'] or '').strip() or None)))
                if frames:
                    fmt = "javascript"
        failure_index = 0  # Java, JS, .NET normally show innermost frame first.
    frames.sort(key=lambda x: x[0])
    code_path = [f for _, f in frames[:20]]
    exception_type, message = None, None
    # In Python the last matching exception line tends to be the concrete raised error.
    for pattern in (PYTHON_EXCEPTION, JAVA_EXCEPTION, JS_EXCEPTION, LOG_EXCEPTION):
        found = list(pattern.finditer(text))
        if found:
            selected = found[-1] if fmt == 'python' else found[0]
            exception_type = selected['type']
            message = (selected.groupdict().get('message') or '').strip() or None
            break
    if not exception_type:
        m = re.search(r'\b(?:HTTP\s+)?([45]\d{2})\b[^\n]*', text, re.I)
        if m:
            exception_type = f"HTTP {m.group(1)}"
            message = m.group(0).strip()
    if not message:
        m = re.search(r'^.*\b(?:ERROR|FATAL)\b[^\n]*$', text, re.M | re.I)
        if m:
            message = m.group(0).strip()[:500]
    failure = code_path[failure_index] if code_path else {"file": None, "class": None, "method": None, "line": None}
    evidence_count = int(bool(exception_type)) + int(bool(code_path)) + int(bool(message))
    confidence = round(min(0.95, 0.15 + 0.25 * evidence_count), 2)
    return {"exception_type": exception_type, "error_message": message,
            "failure_point": failure, "code_path": code_path, "format": fmt,
            "confidence": confidence, "method": "regex-parser-v1",
            "notes": "Failure point inferred from stack order; verify source code and nested causes." if code_path else "No parseable stack frames; failure point unknown."}


def orchestrate(bug: dict[str, Any]) -> dict[str, Any]:
    """Independent agents. A failed agent must not prevent the other from running."""
    outputs: dict[str, Any] = {}
    errors: dict[str, str] = {}
    for name, agent in (("triage", triage_agent), ("log_analysis", log_analysis_agent)):
        try:
            outputs[name] = agent(bug)
        except Exception as exc:
            outputs[name] = None
            errors[name] = f"{type(exc).__name__}: agent failed"
    return {"schema_version": "2.0", "bug_id": bug.get("id"),
            "title": bug.get("title", ""), "description": bug.get("description", ""),
            "triage": outputs["triage"], "log_analysis": outputs["log_analysis"],
            "errors": errors,
            "status": "complete" if not errors else "partial_failure"}
