"""Run real PostgreSQL tests in a fresh loopback-only cluster with synthetic data.

Never connects to the application database and never removes the test directory.
"""
import argparse
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--pg-bin', type=Path, required=True)
    args = parser.parse_args()
    stamp = time.strftime('%Y%m%d-%H%M%S')
    directory = ROOT / 'backups' / ('postgres-isolation-' + stamp)
    directory.mkdir(parents=True, exist_ok=False)
    data = directory / 'data'
    log = directory / 'postgres.log'
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

    def run(command, **kwargs):
        return subprocess.run([str(part) for part in command], check=True, creationflags=flags, **kwargs)

    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    executable = lambda name: args.pg_bin / (name + ('.exe' if os.name == 'nt' else ''))
    run([executable('initdb'), '-D', data, '-U', 'phase1_owner', '--auth=trust', '--encoding=UTF8', '--locale=C'],
        stdout=subprocess.DEVNULL)
    started = False
    try:
        run([executable('pg_ctl'), '-D', data, '-l', log, '-o',
             f'-h 127.0.0.1 -p {port} -c max_connections=40', '-w', 'start'])
        started = True
        import psycopg
        with psycopg.connect(host='127.0.0.1', port=port, user='phase1_owner', dbname='postgres', autocommit=True) as conn:
            conn.execute('CREATE ROLE phase1_runtime NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE')
            conn.execute('CREATE DATABASE phase1_synthetic')
        env = os.environ.copy()
        env.update(AGENT_DISPOSABLE_POSTGRES='1', AGENT_TEST_PGPORT=str(port))
        result = subprocess.run(
            [sys.executable, 'manage.py', 'test', 'dashboard', 'documents',
             '--settings=webconfig.postgres_test_settings', '--noinput', '--verbosity=1'],
            cwd=ROOT / 'personal_work_agent', env=env, creationflags=flags,
            capture_output=True, text=True, encoding='utf-8', errors='replace',
        )
        output = result.stdout + result.stderr
        (directory / 'test-result.txt').write_text(output, encoding='utf-8')
        print(output, flush=True)
        return result.returncode
    finally:
        if started:
            run([executable('pg_ctl'), '-D', data, '-m', 'fast', '-w', 'stop'])
        print(f'Test cluster stopped. Synthetic files retained: {directory}')


if __name__ == '__main__':
    raise SystemExit(main())

