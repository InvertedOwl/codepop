from django.db import migrations

class Migration(migrations.Migration):
    dependencies = [
        ("maintenance", "0002_machinestatuslog_maintenanceschedule"),
    ]

    operations = [
        # machineStatusLog is append-only (LLD Conventions).
        migrations.RunSQL(
            sql="""CREATE FUNCTION codepop_reject_machine_status_log_change() RETURNS trigger AS $$
                   BEGIN
                     RAISE EXCEPTION 'machineStatusLog is append-only: % is not allowed', TG_OP;
                   END;
                   $$ LANGUAGE plpgsql;
                   CREATE TRIGGER machine_status_log_append_only
                     BEFORE UPDATE OR DELETE ON "machineStatusLog"
                     FOR EACH ROW EXECUTE FUNCTION codepop_reject_machine_status_log_change();
                   CREATE TRIGGER machine_status_log_no_truncate
                     BEFORE TRUNCATE ON "machineStatusLog"
                     FOR EACH STATEMENT EXECUTE FUNCTION codepop_reject_machine_status_log_change();""",
            reverse_sql="""DROP TRIGGER IF EXISTS machine_status_log_no_truncate ON "machineStatusLog";
                           DROP TRIGGER IF EXISTS machine_status_log_append_only ON "machineStatusLog";
                           DROP FUNCTION IF EXISTS codepop_reject_machine_status_log_change();""",
        ),
    ]