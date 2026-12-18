"""Apply only the additive Radar migrations on main-branch Vercel builds."""
from django.db import connection, transaction
from django.db.migrations.executor import MigrationExecutor

TARGETS = [
    ("opportunities", "0003_radarsync_radarlisting_radarpreference"),
    ("opportunities", "0004_radarlisting_suggestions"),
    ("opportunities", "0005_radar_deadline_type"),
    ("notifications", "0006_alter_notification_notification_type"),
]


def migrate_radar():
    with transaction.atomic():
        if connection.vendor == "postgresql":
            with connection.cursor() as cursor:
                cursor.execute("SET LOCAL lock_timeout = '10s'")
                cursor.execute("SELECT pg_advisory_xact_lock(1382863425, 111)")
        executor = MigrationExecutor(connection)
        # Never reverse subsequent deployments by targeting an older migration.
        missing = [target for target in TARGETS if target not in executor.loader.applied_migrations]
        if missing:
            plan = executor.migration_plan(missing)
            if any(reverse or (m.app_label, m.name) not in TARGETS for m, reverse in plan):
                raise RuntimeError("Unexpected migration plan. Check database history before deploying Radar.")
            executor.migrate(missing, plan=plan)
    print("Opportunity Radar database migrations verified")
