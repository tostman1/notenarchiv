"""File-SQLite migration, concurrent exactly-once writers and restart proof."""

import os
import subprocess
import sys


def test_numbered_import_concurrent_confirmation_and_restart(tmp_path):
    env = os.environ.copy()
    env.update(
        DJANGO_SETTINGS_MODULE="config.settings",
        NOTENARCHIV_PROFILE="local",
        DEBUG_MODE="FALSE",
        NOTENARCHIV_LOCAL_ROOT=str(tmp_path / "roots"),
        DATABASE_PATH=str(tmp_path / "data" / "synthetic.sqlite3"),
    )
    subprocess.run(
        [sys.executable, "manage.py", "migrate", "projects", "0019_numberedimportdecision_catalog_pins", "--noinput"],
        env=env,
        check=True,
        capture_output=True,
        timeout=30,
    )
    # The projects target only pulls auth's initial dependency; bring unrelated
    # auth schema current before seeding a user with the current ORM.
    subprocess.run(
        [sys.executable, "manage.py", "migrate", "auth", "--noinput"],
        env=env,
        check=True,
        capture_output=True,
        timeout=30,
    )
    seed = """
import django
django.setup()
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import connection
from unittest.mock import patch

from apps.projects.models import Project,ProjectPosition,ProjectRevision
from apps.projects.numbered_import_confirmation import confirm_import
from apps.projects.numbered_import_decisions import capture_decisions
from apps.projects.numbered_import_snapshots import capture_proposal
from tests.test_numbered_import import _scan,_folder,_copy

assert 'projects_projectrevisionstate' not in connection.introspection.table_names()
project=Project.objects.create(name='Synthetic pre-migration history')
ProjectPosition.objects.create(project=project,order=1)
actor=get_user_model().objects.create_user('synthetic-pre-migration')
ProjectRevision.objects.create(project=project,actor=actor,revision=project.revision,event='CREATED',data={'synthetic':True})
historical = Project.objects.create(name='Synthetic historical confirmation')
scan = _scan('default')
folder = _folder('default', 'Stimmen/Historical')
_copy('default', scan, folder, 'Stimmen/Historical/01_Title.pdf')
proposal = capture_proposal(historical.pk, scan.pk, actor=actor, expected_revision=1)
decision = capture_decisions(proposal.pk, actor=actor, expected_revision=1, mode='PRESERVE',
    decisions={1:None}, conflict_acks=set(), renumber_ack=False, excluded_evidence_ids=set())
# The pre-productivity runtime recorded the revision and inserted positions
# without the separate configuration checkpoint introduced by WP-60b.
with patch('apps.projects.productivity_models.capture_state'):
    receipt = confirm_import(historical.pk, proposal.pk, decision.pk, actor=actor, expected_revision=1,
        token=uuid4(), decision_digest=decision.digest)
assert receipt.position_ids and proposal.evidence.count() == 1
"""
    subprocess.run([sys.executable, "-c", seed], env=env, check=True, capture_output=True, timeout=30)
    subprocess.run(
        [sys.executable, "manage.py", "migrate", "--noinput"],
        env=env,
        check=True,
        capture_output=True,
        timeout=30,
    )
    code = """
import django,threading
django.setup()
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from django.contrib.auth import get_user_model
from django.db import connections
from apps.projects import models as m
from apps.projects.numbered_import_confirmation import confirm_import
from apps.projects.numbered_import_snapshots import capture_proposal
from apps.projects.numbered_import_decisions import capture_decisions
from tests.test_numbered_import import _scan,_folder,_copy
assert m.Project.objects.get(name='Synthetic pre-migration history').positions.count()==1
actor=get_user_model().objects.create_user('synthetic-import-persist')
project=m.Project.objects.create(name='Synthetic concurrent import')
scan=_scan('default')
folder=_folder('default','Stimmen/Part')
_copy('default',scan,folder,'Stimmen/Part/01_Title.pdf')
proposal=capture_proposal(project.pk,scan.pk,actor=actor,expected_revision=1)
decision=capture_decisions(proposal.pk,actor=actor,expected_revision=1,mode='PRESERVE',
    decisions={1:None},conflict_acks=set(),renumber_ack=False,excluded_evidence_ids=set())
token=uuid4()
barrier=threading.Barrier(2)
def confirm(_):
    barrier.wait(timeout=10)
    try:
        return str(confirm_import(project.pk,proposal.pk,decision.pk,actor=actor.pk,
            expected_revision=1,token=token,decision_digest=decision.digest).pk)
    finally:
        connections.close_all()
with ThreadPoolExecutor(max_workers=2) as pool:
    results=list(pool.map(confirm,[1,2]))
assert len(set(results))==1,results
assert m.NumberedImportReceipt.objects.count()==2
assert m.ProjectRevision.objects.count()==3
assert m.PositionChange.objects.count()==2
assert project.positions.count()==1
"""
    subprocess.run([sys.executable, "-c", code], env=env, check=True, capture_output=True, timeout=40)
    reopen = """
import django
django.setup()
from django.db import connection
from apps.projects import models as m
from apps.projects.numbered_import_confirmation import confirm_import
receipts=list(m.NumberedImportReceipt.objects.select_related('proposal','decision'))
assert len(receipts)==2
for receipt in receipts:
    assert confirm_import(receipt.proposal.project_id,receipt.proposal_id,receipt.decision_id,
        actor=receipt.creator_id,expected_revision=receipt.expected_revision,token=receipt.token,
        decision_digest=receipt.decision_digest).pk==receipt.pk
    assert receipt.proposal.project.revision==2
assert m.ProjectRevision.objects.count()==3 and m.PositionChange.objects.count()==2
assert m.ProjectPosition.objects.count()==3
assert not m.ProjectRevisionState.objects.filter(project__name='Synthetic historical confirmation').exists()
assert m.ProjectRevisionState.objects.filter(project__name='Synthetic concurrent import').exists()
assert m.Project.objects.get(name='Synthetic pre-migration history').revision==1
assert m.Project.objects.get(name='Synthetic pre-migration history').history.get().event=='CREATED'
with connection.cursor() as cursor:
    assert cursor.execute('PRAGMA foreign_key_check').fetchall()==[]
    assert cursor.execute('PRAGMA integrity_check').fetchone()==('ok',)
"""
    subprocess.run([sys.executable, "-c", reopen], env=env, check=True, capture_output=True, timeout=30)
