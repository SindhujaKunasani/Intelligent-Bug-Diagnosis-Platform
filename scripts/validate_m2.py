"""Evaluate a small, manually labeled benchmark; not production accuracy."""
import csv
from pathlib import Path
from app.agents import triage_agent, log_analysis_agent

DATA = Path(__file__).resolve().parents[1] / 'tests' / 'm2_validation.csv'


def main():
    with DATA.open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    metrics = {'severity': (0, 0), 'priority': (0, 0), 'component': (0, 0),
               'exception_type': (0, 0), 'failure_file': (0, 0)}
    errors = []
    for row in rows:
        bug = {k: row[k] for k in ('title', 'description', 'stack_trace', 'error_logs')}
        triage, logs = triage_agent(bug), log_analysis_agent(bug)
        predicted = {**triage, 'exception_type': logs['exception_type'] or '',
                     'failure_file': logs['failure_point']['file'] or ''}
        for key in metrics:
            expected = row['expected_' + key].strip()
            if not expected:  # skip unlabeled fields rather than counting them as correct
                continue
            hit, total = metrics[key]
            correct = predicted[key].lower() == expected.lower()
            metrics[key] = (hit + int(correct), total + 1)
            if not correct:
                errors.append((row['case_id'], key, expected, predicted[key]))
    print('Milestone 2 evaluation (small curated set; NOT population performance):')
    for key, (correct, total) in metrics.items():
        print(f'  {key}: {correct}/{total} = {correct/total:.1%}' if total else f'  {key}: no labels')
    print('Mismatches:')
    for case, label, expected, predicted in errors:
        print(f'  {case}: {label} expected={expected!r}, actual={predicted!r}')


if __name__ == '__main__':
    main()
