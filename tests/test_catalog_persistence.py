"""Actual migrations and separate interpreter restarts retain synthetic master data."""

import json
import os
import subprocess
import sys


def test_master_data_survives_reopening_and_idempotent_migrations(tmp_path):
    environment = os.environ.copy()
    environment.update(
        DJANGO_SETTINGS_MODULE="config.settings",
        NOTENARCHIV_PROFILE="local",
        DEBUG_MODE="FALSE",
        NOTENARCHIV_LOCAL_ROOT=str(tmp_path / "synthetic-roots"),
        DATABASE_PATH=str(tmp_path / "synthetic.sqlite3"),
    )
    migrate = [sys.executable, "manage.py", "migrate", "--noinput"]
    old_schema = """
import django
django.setup()
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
executor=MigrationExecutor(connection)
before={
    'catalog':'0005_association_current_guards','accounts':'0001_initial',
    'archive':'0015_scan_enhancement','projects':'0012_marchbook_position_layout',
    'exports':'0015_project_content_pin_guards',
}
targets=[(app,before.get(app,name)) for app,name in executor.loader.graph.leaf_nodes()]
state=executor.migrate(targets)
Work=state.apps.get_model('catalog','Work')
Arrangement=state.apps.get_model('catalog','Arrangement')
work=Work.objects.create(title='Synthetic before WP-60a',title_key='synthetic before wp-60a')
Arrangement.objects.create(work=work,edition='Earlier identity',edition_key='earlier identity')
"""
    subprocess.run([sys.executable, "-c", old_schema], env=environment, check=True, capture_output=True, timeout=30)
    subprocess.run(migrate, env=environment, check=True, capture_output=True, timeout=30)
    create_script = """
import django,json,sys
django.setup()
from django.contrib.auth import get_user_model
from apps.accounts.models import LibraryFilterPreference
from apps.catalog.models import Classification,Work,Arrangement,InstrumentVariant,Part
from apps.catalog.models import InstrumentationTemplate,TemplatePart
from apps.catalog.services import save_record,apply_template
from apps.members.models import Member
w=save_record(Work(title='Synthetic persisted work',duration_seconds=150))
w.classifications.add(save_record(Classification(kind='TAG',name='Synthetic tag')))
user=get_user_model().objects.create_user('synthetic-persisted-preferences')
LibraryFilterPreference.objects.create(user=user,visible_facets=['duration','tag'])
a=save_record(Arrangement(work=w))
i=save_record(InstrumentVariant(name='Synthetic instrument',transposition='C'))
p=save_record(Part(instrument=i,code='1'))
m=save_record(Member(name='Synthetic persisted member',regular_part=p))
t=save_record(InstrumentationTemplate(name='Synthetic template'))
save_record(TemplatePart(template=t,part=p,required=False))
apply_template(a.pk,t,expected_revision=a.revision)
sys.stdout.write(json.dumps({'member':str(m.pk),'part':str(p.pk),'arrangement':str(a.pk)}))
"""
    created = subprocess.run(
        [sys.executable, "-c", create_script], env=environment, check=True, capture_output=True, text=True, timeout=15
    )
    identities = json.loads(created.stdout)
    repeated = subprocess.run(migrate, env=environment, check=True, capture_output=True, text=True, timeout=30)
    assert "No migrations to apply" in repeated.stdout
    verify_script = """
import django,json,sys
django.setup()
from apps.catalog.models import Arrangement
from apps.accounts.models import LibraryFilterPreference
from apps.members.models import Member
from django.db import connection
data=json.loads(sys.argv[1])
m=Member.objects.get(pk=data['member'])
a=Arrangement.objects.get(pk=data['arrangement'])
assert str(m.regular_part_id)==data['part'] and m.name=='Synthetic persisted member'
assert a.expectations_defined and not a.expected_parts.get().required
assert a.work.duration_seconds==150 and a.work.classifications.get().name=='Synthetic tag'
preference=LibraryFilterPreference.objects.get(user__username='synthetic-persisted-preferences')
assert preference.visible_facets==['duration','tag']
earlier=Arrangement.objects.get(edition_key='earlier identity')
assert earlier.work.title=='Synthetic before WP-60a' and not earlier.work.classifications.exists()
assert earlier.duration_seconds is None and earlier.work.duration_seconds is None and not earlier.duration_unknown
with connection.cursor() as cursor:
    assert cursor.execute('PRAGMA foreign_keys').fetchone()==(1,)
    assert cursor.execute('PRAGMA foreign_key_check').fetchall()==[]
sys.stdout.write('Synthetic identity and assignments persisted')
"""
    verified = subprocess.run(
        [sys.executable, "-c", verify_script, json.dumps(identities)],
        env=environment,
        check=True,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert "assignments persisted" in verified.stdout
