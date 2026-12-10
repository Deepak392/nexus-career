from apps.recruiters.models import WorkflowAuditEvent


VERIFICATION_TARGETS = {
    "Company": WorkflowAuditEvent.ObjectType.COMPANY,
    "AlumniProfile": WorkflowAuditEvent.ObjectType.ALUMNI,
}


def log_verification_audit(*, actor, action, target_type, target_id, details):
    return WorkflowAuditEvent.objects.create(
        actor=actor,
        action=action,
        object_type=VERIFICATION_TARGETS[target_type],
        object_id=target_id,
        details=details,
    )
