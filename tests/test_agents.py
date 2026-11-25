from app.agents import triage_agent, log_analysis_agent, orchestrate


def test_triage_critical():
    result = triage_agent({'title': 'Production down', 'description': 'Data corruption in database'})
    assert result['severity'] == 'Critical'
    assert result['priority'] == 'P0'
    assert result['component'] == 'Database'


def test_triage_low():
    result = triage_agent({'title': 'Typo in login button', 'description': 'Cosmetic spacing issue'})
    assert result['severity'] == 'Low'
    assert 0 <= result['confidence'] <= 1


def test_triage_priority_urgency():
    result = triage_agent({'title': 'Minor color mismatch', 'description': 'Urgent deadline'})
    assert result['priority'] == 'P1'


def test_python_stack():
    trace = '''Traceback (most recent call last):
  File "main.py", line 8, in start
    process()
  File "db.py", line 42, in process
    raise ValueError("bad")
ValueError: bad'''
    result = log_analysis_agent({'stack_trace': trace})
    assert result['exception_type'] == 'ValueError'
    assert result['error_message'] == 'bad'
    assert result['failure_point']['file'] == 'db.py'
    assert result['failure_point']['line'] == 42
    assert len(result['code_path']) == 2


def test_java_stack():
    trace = '''java.lang.NullPointerException: missing user
    at com.app.LoginService.check(LoginService.java:27)
    at com.app.Main.run(Main.java:12)'''
    result = log_analysis_agent({'error_logs': trace})
    assert result['exception_type'] == 'java.lang.NullPointerException'
    assert result['failure_point']['line'] == 27


def test_javascript_stack():
    trace = '''TypeError: Cannot read properties of undefined
    at render (src/app.js:17:4)
    at start (src/main.js:5:2)'''
    result = log_analysis_agent({'stack_trace': trace})
    assert result['exception_type'] == 'TypeError'
    assert result['failure_point']['line'] == 17


def test_no_logs_graceful():
    result = orchestrate({'id': 1, 'title': 'Page shows typo', 'description': 'Text is misspelled'})
    assert result['status'] == 'complete'
    assert result['log_analysis']['failure_point']['file'] is None


def test_log_only():
    result = orchestrate({'id': 2, 'error_logs': 'ERROR HTTP 503 service unavailable'})
    assert result['triage'] is not None
    assert result['log_analysis']['exception_type'] == 'HTTP 503'
